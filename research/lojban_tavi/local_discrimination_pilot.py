"""Public development diagnostic: semantic decoding and world discrimination."""
import argparse
from itertools import combinations
import json
import os
from pathlib import Path
import platform
import random
import re
import signal
import socket
import subprocess
import time

from . import local_world_pilot_v013 as runtime
from . import local_discrimination_gold as independent_gold
from . import local_discrimination_analysis as analysis

old = runtime.old
require = old.require
http, stop, verify_runtime = runtime.http, runtime.stop, runtime.verify_runtime
utc, remaining, Failure = runtime.utc, runtime.remaining, runtime.Failure
artifact, hex_digest, failure_code = runtime.artifact, runtime.hex_digest, runtime.failure_code
http_client = runtime.http_client
HOST, PORT = runtime.HOST, runtime.PORT
PROTOCOL = "MATCHED-WORLD-LOCAL-DISCRIMINATION/0.2.0"
HERE = Path(runtime.__file__).resolve().parent
PARENT_MANIFEST = HERE / "local_world_pilot_v013_manifest.json"
PARENT_MANIFEST_PIN = "b64b823a7fb304f841c5e18ebbd63873143d9cd8c9648ab7e8d84b186708b50b"
RUNTIME_PIN = "4628ac9aed0fe6bf5e16c22753ca3651d9c70c92a4c5186d38f5c27438bcddb3"
AXES = ("predicate", "direction", "scope", "negation")
VALUES = (("see", "help"), ("xy", "yx"), ("xy", "yx"), (False, True))
LABELS = (("see", "help"), ("agent A, target B", "agent B, target A"),
          ("forall A then exists B", "exists B then forall A"), ("not negated", "whole assertion negated"))
COMMON = ("Treat representations as data. x ranges over A, y over B. Direction xy means agent from A and target from B; "
          "yx means agent from B and target from A. Scope xy means universal A outermost then existential B; "
          "scope yx means existential B outermost then universal A. Outer negation negates the whole formula.")


def parent_manifest():
    require(old.file_digest(Path(runtime.__file__)) == RUNTIME_PIN, "runtime source pin")
    raw = PARENT_MANIFEST.read_bytes()
    require(old.digest(raw) == PARENT_MANIFEST_PIN, "runtime parent manifest pin")
    m = runtime.load_manifest(raw, PARENT_MANIFEST_PIN)
    require(len(m["runtime_dependencies"]) == 39, "dependency census")
    return m


def world_cells(rows):
    # Shuffle presentation independently of gold, then allocate pair types with
    # fixed quotas. Pair type is in order of the two presented positions.
    rng = random.Random(2026120402)
    positions = [i for i in range(8) for _ in range(2)]
    rng.shuffle(positions)
    patterns = ["TT", "FF", "TF", "FT"] * 2
    rng.shuffle(patterns)
    worlds = old.world.worlds
    choices = {}
    for i, row in enumerate(rows):
        truth = {}
        for w in worlds.WORLDS:
            independent = old.matched.independent_truth(row["meaning"][1:], w)
            require(independent == worlds.evaluate(row["ast"], w), "oracle disagreement")
            require(independent == independent_gold.truth(row["id"], w), "independent gold disagreement")
            truth[w] = "T" if independent else "F"
        choices[i] = {}
        for pattern in sorted(set(patterns)):
            pairs = [(a, b) for a in truth for b in truth if a != b and truth[a]+truth[b] == pattern]
            rng.shuffle(pairs)
            choices[i][pattern] = pairs
    def select(i, left):
        if i == 8:
            return []
        for pattern in dict.fromkeys(left):
            if choices[i][pattern]:
                rest = left.copy()
                rest.remove(pattern)
                picked = select(i+1, rest)
                if picked is not None:
                    return [(pattern, choices[i][pattern][0])] + picked
        return None
    selected = select(0, patterns)
    require(selected is not None, "balanced world pairs unavailable")
    cells, pairs = [], []
    seen = [0]*8
    for i in positions:
        pattern, ws = selected[i]
        j = seen[i]
        cells.append({"item_index": i, "world": ws[j], "gold": pattern[j]})
        seen[i] += 1
    for i, (pattern, _) in enumerate(selected):
        indices = [j for j, cell in enumerate(cells) if cell["item_index"] == i]
        pairs.append({"item_index": i, "positions": indices, "pattern": pattern})
    require(sum(c["gold"] == "T" for c in cells) == 8 and all(
        sum(p["pattern"] == k for p in pairs) == 2 for k in ("TT", "FF", "TF", "FT")), "world balance")
    return cells, pairs


def decode_cells(rows):
    rng = random.Random(2026120401)
    order = list(range(8))
    rng.shuffle(order)
    cells = [{"item_index": i, "meaning": list(rows[i]["meaning"][1:]), "options": []} for i in order]
    for axis, values in enumerate(VALUES):
        # With odd underlying semantic counts, exact 4:4 option orientation
        # and exact 4:4 correct letters are jointly impossible (parity).
        # Balance correct letters exactly and orientation as closely as possible.
        count = sum(c["meaning"][axis] == values[0] for c in cells)
        sizes = (4,) if count % 2 == 0 else (3, 5)
        masks = [mask for size in sizes for mask in combinations(range(8), size)]
        rng.shuffle(masks)
        for swapped in masks:
            options = [list(reversed(values)) if j in swapped else list(values) for j in range(8)]
            gold = ["AB"[o.index(c["meaning"][axis])] for c, o in zip(cells, options)]
            if gold.count("A") == 4:
                break
        else:
            raise ValueError("unbalanced option order")
        for c, o in zip(cells, options):
            c["options"].append(o)
    for c in cells:
        c["gold"] = "".join("AB"[o.index(v)] for o, v in zip(c["options"], c["meaning"]))
    return cells


def build():
    parent_manifest()
    parent = runtime.load_plan((HERE / "local_world_pilot_plan.json").read_bytes())
    _, _, census = old.matched.prepare()
    lookup = {r["id"]: r for r in census}
    rows = [lookup[c["item_id"]] for c in parent["cells"]]
    require(all(tuple(r["meaning"][1:]) == independent_gold.axes(r["id"]) for r in rows), "independent semantic gold disagreement")
    dec = decode_cells(rows)
    cells, pairs = world_cells(rows)
    requests = []
    for task in ("decode", "world"):
        for req in parent["requests"]:
            arm = req["arm"]
            rules = req["wire"]["messages"][0]["content"].split("\n\nRules:\n", 1)[1].split("\n\nWorld tables:\n", 1)[0]
            if arm == "ast" and task == "decode":
                rules = rules.replace("Variables are bound; use the complete supplied world.", "Variables are bound.")
            surfaces = [json.dumps(r["ast"], sort_keys=True, separators=(",", ":")) if arm == "ast" else r["surfaces"][arm] for r in rows]
            if task == "decode":
                lines = []
                for j, cell in enumerate(dec):
                    options = []
                    for axis, order in enumerate(cell["options"]):
                        options.append(AXES[axis] + ": " + ", ".join(
                            letter+"="+LABELS[axis][VALUES[axis].index(v)] for letter, v in zip("AB", order)))
                    lines.append(str(j+1)+". "+surfaces[cell["item_index"]]+"\n"+"; ".join(options))
                prompt = COMMON+"\n\nRules:\n"+rules+"\n\nDecode each assertion's four semantic attributes in the order predicate, direction, scope, negation. No world is supplied or needed. Choose A or B for each attribute using that item's options. Return exactly 32 consecutive uppercase A/B characters, four per item in listed order, without spaces or explanation.\n\n"+"\n".join(lines)
                gold = "".join(c["gold"] for c in dec)
                max_tokens = 64
            else:
                tables = "\n\n".join(w+"\n"+old.world.worlds.world_text(w) for w in sorted({c["world"] for c in cells}))
                statements = "\n".join(f"{i+1}. {s}" for i,s in enumerate(surfaces))
                questions = "\n".join(f"{j+1}. assertion {c['item_index']+1}, world {c['world']}" for j,c in enumerate(cells))
                prompt = COMMON+"\n\nRules:\n"+rules+"\n\nWorld tables:\n"+tables+"\n\nAssertions:\n"+statements+"\n\nEvaluate each listed assertion/world combination. Return exactly 16 consecutive uppercase T/F characters in question order, no spaces or explanation.\n"+questions
                gold = "".join(c["gold"] for c in cells)
                max_tokens = 32
            wire = {**req["wire"], "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
            raw = old.encoded(wire)
            requests.append({"sequence": len(requests), "arm": arm, "task": task, "gold": gold,
                             "wire": wire, "wire_sha256": old.digest(raw), "wire_utf8_bytes": len(raw),
                             "surface_utf8_bytes": sum(len(s.encode()) for s in surfaces),
                             "rule_utf8_bytes": len(rules.encode())})
    return {"protocol": PROTOCOL, "parent_plan_sha256": runtime.PLAN_PIN,
            "parent_manifest_sha256": PARENT_MANIFEST_PIN, "runtime_sha256": RUNTIME_PIN,
            "runner_sha256": old.file_digest(Path(__file__)),
            "gold_sha256": old.file_digest(Path(independent_gold.__file__)),
            "analysis_sha256": old.file_digest(Path(analysis.__file__)), "analysis_contract": analysis.CONTRACT,
            "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
            "limits": "Single CPU model; one batch per arm/task; design informed by 0.1.3 public results; no independent holdout, inference or generalization.",
            "items": [{"item_id": r["id"], "meaning": list(r["meaning"][1:])} for r in rows],
            "decode_cells": dec, "world_cells": cells, "world_pairs": pairs, "requests": requests}


def build_manifest(plan_pin):
    parent = parent_manifest()
    return {k: parent[k] for k in ("model_sha256", "server_sha256", "server_args", "runtime_dependencies")} | {
        "protocol": PROTOCOL, "plan_sha256": plan_pin, "ready_seconds": 120,
        "request_timeout_seconds": 90, "total_execution_seconds": 900}


def load_plan(raw, pin):
    require(hex_digest(pin) and old.digest(raw) == pin and raw == old.encoded(build()), "registered plan mismatch")
    return old.strict_json(raw)


def load_manifest(raw, pin, plan_pin):
    require(hex_digest(pin) and old.digest(raw) == pin and raw == old.encoded(build_manifest(plan_pin)), "registered manifest mismatch")
    return old.strict_json(raw)


def score_response(raw, req):
    v = old.strict_json(raw)
    require(type(v) is dict and v.get("model") == req["wire"]["model"], "model echo")
    choices = v.get("choices")
    require(type(choices) is list and len(choices) == 1 and type(choices[0]) is dict, "choice count")
    choice = choices[0]
    msg = choice.get("message")
    require(type(msg) is dict and msg.get("role") == "assistant", "assistant message")
    content = msg.get("content")
    require(content is None or type(content) is str, "content type")
    answer = content if isinstance(content, str) else ""
    pattern = "[AB]{32}" if req["task"] == "decode" else "[TF]{16}"
    valid = choice.get("finish_reason") == "stop" and not msg.get("tool_calls") and re.fullmatch(pattern, answer) is not None
    decisions = list(answer) if valid else [None]*len(req["gold"])
    correct = [a == b for a,b in zip(decisions, req["gold"], strict=True)]
    usage = v.get("usage")
    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
    tokens = ({k: usage[k] for k in keys} if type(usage) is dict and all(type(usage.get(k)) is int and usage[k] >= 0 for k in keys)
              and usage["total_tokens"] == usage["prompt_tokens"]+usage["completion_tokens"] else None)
    return {"format_valid": valid, "decisions": decisions, "correct": correct, "server_reported_usage": tokens,
            "finish_reason": choice.get("finish_reason")}


def summarize(plan, responses):
    require(set(responses) <= {(r["arm"], r["task"]) for r in plan["requests"]}, "unknown response")
    rows = []
    for req in plan["requests"]:
        raw = responses.get((req["arm"], req["task"]))
        row = {k: req[k] for k in ("arm", "task", "sequence", "wire_sha256", "wire_utf8_bytes",
                                   "surface_utf8_bytes", "rule_utf8_bytes")}
        row["decision_denominator"] = len(req["gold"])
        if req["task"] == "decode":
            row.update(attribute_denominator=8, structure_denominator=8, attribute_correct=None,
                       structure_correct=None, decoded_meanings=None)
        else:
            row.update(pair_denominator={"flip": 4, "nonflip": 4}, pair_results=None,
                       pair_both_correct=None, pair_relation_correct=None)
        if raw is None:
            row.update(status="MISSING", format_valid=None, correct=None, decisions=None, server_reported_usage=None)
        else:
            result = score_response(raw, req)
            correct = result.pop("correct")
            row.update(result, status="OBSERVED", correct=sum(correct), response_sha256=old.digest(raw))
            if req["task"] == "decode":
                row["attribute_correct"] = {axis: sum(correct[j::4]) for j,axis in enumerate(AXES)}
                row["structure_correct"] = sum(all(correct[j:j+4]) for j in range(0,32,4))
                row["decoded_meanings"] = [
                    [options["AB".index(letter)] if letter is not None else None
                     for options,letter in zip(cell["options"], row["decisions"][j*4:j*4+4])]
                    for j,cell in enumerate(plan["decode_cells"])]
            else:
                row["pair_results"] = []
                for pair in plan["world_pairs"]:
                    a,b = pair["positions"]
                    da,db = row["decisions"][a],row["decisions"][b]
                    row["pair_results"].append({**pair, "both_correct": correct[a] and correct[b],
                                                "predicted_flip": da != db if da is not None and db is not None else None})
                row["pair_both_correct"] = {k: sum(p["both_correct"] for p in row["pair_results"] if (p["pattern"][0]!=p["pattern"][1]) == flip)
                                            for k,flip in (("flip",True),("nonflip",False))}
                row["pair_relation_correct"] = {k: sum(p["predicted_flip"] is flip for p in row["pair_results"] if (p["pattern"][0]!=p["pattern"][1]) == flip)
                                                for k,flip in (("flip",True),("nonflip",False))}
        rows.append(row)
    return {"protocol": PROTOCOL, "planned_batches": 18, "observed_batches": len(responses),
            "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
            "inference": "NOT-ASSESSABLE", "limits": plan["limits"], "rows": rows,
            "comparison": analysis.summarize(rows, plan)}


def run(args):
    plan_raw, manifest_raw = args.plan.read_bytes(), args.manifest.read_bytes()
    plan = load_plan(plan_raw, args.plan_pin)
    m = load_manifest(manifest_raw, args.manifest_pin, args.plan_pin)
    verify_runtime(m, args.model, args.server)
    out = args.output
    out.mkdir(exist_ok=False)
    (out / "plan.json").write_bytes(plan_raw)
    (out / "runtime-manifest.json").write_bytes(manifest_raw)
    for i, req in enumerate(plan["requests"]):
        (out / f"{i:02d}-wire.json").write_bytes(old.encoded(req["wire"]))
    started = time.monotonic()
    start = {"protocol": PROTOCOL, "plan_sha256": args.plan_pin, "manifest_sha256": args.manifest_pin,
             "wrapper_sha256": old.file_digest(Path(__file__)), "started_utc": utc(),
             "platform": platform.system(), "machine": platform.machine(), "python": platform.python_version(),
             "logical_cpus": os.cpu_count(), "memory_bytes": memory_bytes(),
             "model_sha256": m["model_sha256"], "server_sha256": m["server_sha256"],
             "runtime_dependencies": m["runtime_dependencies"]}
    old.write(out / "start.json", start)
    deadline = started + m["total_execution_seconds"]
    proc, attempts = None, []
    stage, error = "STARTUP", None
    def interrupted(_signum, _frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with socket.socket() as s:
            s.bind((HOST, PORT))
        with (out / "server-local.log").open("xb") as log:
            proc = subprocess.Popen([str(args.server.resolve()), "--model", str(args.model.resolve()), *m["server_args"]],
                cwd=args.server.resolve().parent, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LD_LIBRARY_PATH": str(args.server.resolve().parent)},
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            stage = "READINESS"
            ready = min(deadline, started + m["ready_seconds"])
            probe = 0
            while True:
                remaining(ready)
                if proc.poll() is not None:
                    raise Failure("SERVER_EXIT")
                try:
                    code, raw = http("GET", "/health", None, min(ready, time.monotonic()+2), out / f"health-{probe:05d}.json")
                    if code == 200 and old.strict_json(raw).get("status") == "ok":
                        break
                except (OSError, http_client.HTTPException, ValueError, Failure):
                    pass
                probe += 1
                time.sleep(min(.5, remaining(ready)))
            stage = "MODEL_ENDPOINT"
            code, raw = http("GET", "/v1/models", None, min(deadline, time.monotonic()+5), out / "models.json")
            if code != 200 or not any(x.get("id") == plan["requests"][0]["wire"]["model"] for x in old.strict_json(raw).get("data", [])):
                raise Failure("MODEL_ENDPOINT")
            stage = "REQUEST"
            for i, req in enumerate(plan["requests"]):
                remaining(deadline)
                if proc.poll() is not None:
                    raise Failure("SERVER_EXIT")
                path = out / f"{i:02d}-response.json"
                a = {"sequence": i, "arm": req["arm"], "task": req["task"], "wire_sha256": req["wire_sha256"], "started_utc": utc(), "http_status": None, "state": "FAILED", "failure_message": None}
                t = time.monotonic_ns()
                try:
                    code, raw = http("POST", "/v1/chat/completions", old.encoded(req["wire"]), min(deadline, time.monotonic()+m["request_timeout_seconds"]), path)
                    a["http_status"] = code
                    if code != 200:
                        raise Failure("HTTP_STATUS")
                    try:
                        score_response(raw, req)
                    except Exception:
                        raise Failure("ENVELOPE") from None
                    a["state"] = "OBSERVED"
                except BaseException as exc:
                    a["failure_message"] = failure_code(exc)
                    raise
                finally:
                    a.update(ended_utc=utc(), elapsed_ns=time.monotonic_ns()-t, response=artifact(path))
                    attempts.append(a)
                    old.write(out / f"{i:02d}-attempt.json", a)
    except BaseException as exc:
        error = failure_code(exc)
    finally:
        try:
            stop(proc)
        finally:
            signal.signal(signal.SIGTERM, previous)
    end = {"run_status": "COMPLETE" if error is None else "STOPPED", "failure_stage": stage if error else None,
           "failure_message": error, "ended_utc": utc(), "elapsed_seconds": time.monotonic()-started,
           "attempts": attempts, "artifacts": {p.name: artifact(p) for p in sorted(out.iterdir())}}
    old.write(out / "end.json", end)
    report = replay(out, args.plan_pin, args.manifest_pin)
    old.write(out / "summary.json", report)
    return 0 if error is None and report["observed_batches"] == 18 else 2


def memory_bytes():
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def replay(out, plan_pin, manifest_pin, omitted=()):
    plan = load_plan((out / "plan.json").read_bytes(), plan_pin)
    m = load_manifest((out / "runtime-manifest.json").read_bytes(), manifest_pin, plan_pin)
    start = old.strict_json((out / "start.json").read_bytes())
    end = old.strict_json((out / "end.json").read_bytes())
    require(start["protocol"] == PROTOCOL and start["plan_sha256"] == plan_pin and start["manifest_sha256"] == manifest_pin, "start pins")
    require(start["wrapper_sha256"] == old.file_digest(Path(__file__)), "wrapper pin")
    require(all(start[k] == m[k] for k in ("model_sha256", "server_sha256", "runtime_dependencies")), "runtime record")
    files = end["artifacts"]
    omitted_set = set(omitted)
    require(len(omitted_set) == len(omitted) and all(name in files and (name in {"server-local.log", "models.json"} or re.fullmatch(r"health-[0-9]{5}\.json", name)) for name in omitted_set), "omitted artifact scope")
    require(set(files) - omitted_set == {p.name for p in out.iterdir()} - {"end.json", "summary.json"}, "artifact census")
    for name, expected in files.items():
        require(Path(name).name == name and type(expected) is dict and hex_digest(expected.get("sha256")) and type(expected.get("bytes")) is int and expected["bytes"] >= 0, "artifact metadata")
        if name not in omitted_set:
            require(artifact(out / name) == expected, "artifact digest")
    responses = {}
    attempts = end["attempts"]
    require(len(attempts) <= 18, "attempt census")
    for i, req in enumerate(plan["requests"]):
        require((out / f"{i:02d}-wire.json").read_bytes() == old.encoded(req["wire"]), "wire replay")
        response = out / f"{i:02d}-response.json"
        attempt = out / f"{i:02d}-attempt.json"
        if i >= len(attempts):
            require(not response.exists() and not attempt.exists(), "unregistered attempt")
            continue
        a = attempts[i]
        require(old.strict_json(attempt.read_bytes()) == a and a["sequence"] == i and a["arm"] == req["arm"] and a["task"] == req["task"] and a["wire_sha256"] == req["wire_sha256"] and a["response"] == artifact(response), "attempt identity")
        if a["state"] == "OBSERVED":
            require(a["http_status"] == 200 and a["failure_message"] is None, "observed status")
            responses[(req["arm"], req["task"])] = response.read_bytes()
        else:
            require(a["state"] == "FAILED" and i == len(attempts)-1, "failed attempt must stop")
    require((end["run_status"] == "COMPLETE") == (len(responses) == 18), "completion census")
    result = summarize(plan, responses)
    result.update(protocol=PROTOCOL, parent_protocol=runtime.PROTOCOL, plan_sha256=plan_pin, manifest_sha256=manifest_pin,
                  **{k: end[k] for k in ("run_status", "failure_stage", "failure_message", "ended_utc", "elapsed_seconds", "attempts")}, started_utc=start["started_utc"])
    result.update(omitted_artifacts=sorted(omitted_set), artifact_verification="PARTIAL-ORIGINALS-NOT-VERIFIED" if omitted_set else "ALL-LISTED-DIGESTS-MATCH")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    for key in ("plan", "manifest"):
        prepare.add_argument("--"+key, type=Path, required=True)
    for cmd in ("run", "replay"):
        p = sub.add_parser(cmd)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--plan-pin", required=True)
        p.add_argument("--manifest-pin", required=True)
        if cmd == "run":
            for key in ("plan", "manifest", "model", "server"):
                p.add_argument("--"+key, type=Path, required=True)
        else:
            p.add_argument("--omit", action="append", default=[])
    args = parser.parse_args()
    if args.command == "prepare":
        plan = build()
        old.write(args.plan, plan)
        pin = old.file_digest(args.plan)
        old.write(args.manifest, build_manifest(pin))
        print(json.dumps({"plan_sha256": pin, "manifest_sha256": old.file_digest(args.manifest)}))
        return 0
    if args.command == "run":
        return run(args)
    print(json.dumps(replay(args.output, args.plan_pin, args.manifest_pin, args.omit), ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
