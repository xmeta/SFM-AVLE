"""Public-development short-answer controls; not a language-wide evaluation."""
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

from . import local_discrimination_pilot as parent
from . import local_short_answer_analysis as analysis

old = parent.old
require = parent.require
http, stop, verify_runtime = parent.http, parent.stop, parent.verify_runtime
utc, remaining, Failure = parent.utc, parent.remaining, parent.Failure
artifact, hex_digest, failure_code = parent.artifact, parent.hex_digest, parent.failure_code
http_client = parent.http_client
HOST, PORT = parent.HOST, parent.PORT
AXES, VALUES, LABELS = parent.AXES, parent.VALUES, parent.LABELS
HERE = parent.HERE
PROTOCOL = "MATCHED-WORLD-LOCAL-SHORT-ANSWER/0.3.0"
PARENT_PIN = "f800f833b2c34859361b2429fadd620120e3f6cb61210eed42dab4cc43a05f49"
PARENT_MANIFEST_PIN = "e70b80a779a8c8f283d23149f22f9fc8486f772a33e160208e37c20d9e5eecd9"
PARENT_RUNNER_PIN = "cc84ca1f6202235879ec9fac0e4ee839891fe92f2180b45d9860057fe7307caf"
ANCHORS = ("en", "ast", "scope-2")
ITEM_IDS = ("scope-00", "scope-15")
LIMITS = ("One fixed CPU model, eight threads, public structures and worlds, no independent holdout. "
          "scope-15 was not presented in either prior pilot but is public. "
          "Single-world prompts contain one world; batch prompts contain four worlds, so context and output length are confounded. "
          "Grammar changes decoding constraints, not semantic resources; no causal attribution or generalization.")


def parents():
    require(old.file_digest(Path(parent.__file__)) == PARENT_RUNNER_PIN, "parent runner pin")
    p = parent.load_plan((HERE / "local_discrimination_plan.json").read_bytes(), PARENT_PIN)
    m = parent.load_manifest((HERE / "local_discrimination_manifest.json").read_bytes(), PARENT_MANIFEST_PIN, PARENT_PIN)
    return p, m


def build():
    previous, _ = parents()
    _, _, census = old.matched.prepare()
    lookup = {r["id"]: r for r in census}
    rows = [lookup[k] for k in ITEM_IDS]
    require(all(tuple(r["meaning"][1:]) == parent.independent_gold.axes(r["id"]) for r in rows), "semantic gold disagreement")
    rng = random.Random(2026120403)
    decode_cells = []
    # Same options in both complementary structures; each structure and axis
    # is balanced. Neither a constant nor an alternating string can pass.
    while True:
        options = [list(reversed(v)) if rng.randrange(2) else list(v) for v in VALUES]
        gold0 = "".join("AB"[o.index(v)] for o,v in zip(options, rows[0]["meaning"][1:]))
        if gold0.count("A") == 2 and gold0 not in ("ABAB", "BABA"):
            break
    for i, row in enumerate(rows):
        meaning = list(row["meaning"][1:])
        decode_cells.append({"item_index": i, "meaning": meaning, "options": options,
                             "gold": "".join("AB"[o.index(v)] for o,v in zip(options, meaning))})
    worlds = old.world.worlds
    truths = {}
    for w in worlds.WORLDS:
        t = parent.independent_gold.truth(ITEM_IDS[0], w)
        require(t == old.matched.independent_truth(rows[0]["meaning"][1:], w) == worlds.evaluate(rows[0]["ast"], w), "world gold disagreement")
        truths[w] = "T" if t else "F"
    # Preselect two worlds per truth category, then shuffle presentation.
    selected = []
    for t in ("T", "F"):
        pool = [w for w in truths if truths[w] == t]
        rng.shuffle(pool)
        selected.extend(pool[:2])
    while True:
        rng.shuffle(selected)
        if "".join(truths[w] for w in selected) not in ("TFTF", "FTFT"):
            break
    world_cells = [{"item_index": 0, "world": w, "gold": truths[w]} for w in selected]
    require(sorted(c["gold"] for c in world_cells) == ["F","F","T","T"], "world balance")
    world_pairs = [{"positions": [i,j], "pattern": world_cells[i]["gold"]+world_cells[j]["gold"]}
                   for i,j in combinations(range(4),2)]
    # Directed pairs retain both orientations; overlapping pairs are not independent.
    directed_world_pairs = [{"positions": [i,j], "pattern": world_cells[i]["gold"]+world_cells[j]["gold"]}
                            for i in range(4) for j in range(4) if i != j]
    perm = list(range(4))
    original_gold = "".join(c["gold"] for c in world_cells)
    while True:
        rng.shuffle(perm)
        if "".join(world_cells[i]["gold"] for i in perm) not in (original_gold, "TFTF", "FTFT"):
            break
    prior = parent.runtime.load_plan((HERE / "local_world_pilot_plan.json").read_bytes())
    requests = []
    for req in prior["requests"]:
        arm = req["arm"]
        rules0 = req["wire"]["messages"][0]["content"].split("\n\nRules:\n",1)[1].split("\n\nWorld tables:\n",1)[0]
        surfaces = [json.dumps(r["ast"],sort_keys=True,separators=(",",":")) if arm=="ast" else r["surfaces"][arm] for r in rows]

        def add(task, mode, indices, constraint="free"):
            rules = rules0
            if task == "decode":
                rules = rules.replace("Variables are bound; use the complete supplied world.", "Variables are bound.")
                lines = []
                for j,i in enumerate(indices):
                    cell = decode_cells[i]
                    opts = ["%s: %s" % (AXES[a], ", ".join(letter+"="+LABELS[a][VALUES[a].index(v)] for letter,v in zip("AB",o))) for a,o in enumerate(cell["options"])]
                    lines.append(str(j+1)+". "+surfaces[i]+"\n"+"; ".join(opts))
                gold = "".join(decode_cells[i]["gold"] for i in indices)
                prompt = parent.COMMON+"\n\nRules:\n"+rules+"\n\nDecode the four semantic attributes (predicate, direction, scope, negation) of each assertion. No world is needed. Choose A or B using the options. Return exactly "+str(len(gold))+" uppercase A/B characters in listed order, no spaces or explanation.\n"+"\n".join(lines)
                surface_bytes = sum(len(surfaces[i].encode()) for i in indices)
                max_tokens = 16 if mode=="single" else 32
                alphabet = "AB"
            else:
                tables = "\n\n".join(world_cells[i]["world"]+"\n"+worlds.world_text(world_cells[i]["world"]) for i in indices)
                questions = "\n".join(f"{j+1}. world {world_cells[i]['world']}" for j,i in enumerate(indices))
                gold = "".join(world_cells[i]["gold"] for i in indices)
                prompt = parent.COMMON+"\n\nRules:\n"+rules+"\n\nWorld tables:\n"+tables+"\n\nAssertion:\n"+surfaces[0]+"\n\nEvaluate the assertion in each listed world. Return exactly "+str(len(gold))+" uppercase T/F characters in listed order, no spaces or explanation.\n"+questions
                surface_bytes = len(surfaces[0].encode())
                max_tokens = 8 if mode=="single" else 32
                alphabet = "TF"
            wire = {**req["wire"], "max_tokens":max_tokens, "messages":[{"role":"user","content":prompt}]}
            if constraint == "grammar":
                wire["grammar"] = "root ::= "+" ".join(["["+alphabet+"]"]*len(gold))
            raw = old.encoded(wire)
            requests.append({"sequence":len(requests),"arm":arm,"task":task,"mode":mode,"constraint":constraint,
                             "cell_indices":list(indices),"gold":gold,"wire":wire,"wire_sha256":old.digest(raw),
                             "wire_utf8_bytes":len(raw),"surface_utf8_bytes":surface_bytes,"rule_utf8_bytes":len(rules.encode())})
        for i in range(2):
            add("decode","single",[i])
        for i in range(4):
            add("world","single",[i])
        if arm in ANCHORS:
            add("decode","batch",[0,1])
            add("world","batch",range(4))
            add("world","batch-permuted",perm)
            add("decode","single",[0],"grammar")
            add("world","single",[0],"grammar")
            add("decode","batch",[0,1],"grammar")
            add("world","batch",range(4),"grammar")
    # Complete common free-single census first, then anchor diagnostics, to limit
    # damage from an unsupported grammar feature or a late budget exhaustion.
    requests.sort(key=lambda r: (r["mode"]!="single" or r["constraint"]!="free", r["constraint"]!="free"))
    for i,r in enumerate(requests):
        r["sequence"] = i
    require(len(requests)==75, "request census")
    return {"protocol":PROTOCOL,"parent_plan_sha256":PARENT_PIN,"parent_manifest_sha256":PARENT_MANIFEST_PIN,
            "parent_runner_sha256":PARENT_RUNNER_PIN,"runner_sha256":old.file_digest(Path(__file__)),
            "analysis_sha256":old.file_digest(Path(analysis.__file__)),"analysis_contract":analysis.CONTRACT,
            "gold_sha256":old.file_digest(Path(parent.independent_gold.__file__)),
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE","limits":LIMITS,
            "items":[{"item_id":r["id"],"meaning":list(r["meaning"][1:])} for r in rows],
            "anchors":list(ANCHORS),"decode_cells":decode_cells,"world_cells":world_cells,
            "world_pairs":world_pairs,"directed_world_pairs":directed_world_pairs,"world_permutation":perm,
            "requests":requests}


def build_manifest(plan_pin):
    _, m = parents()
    return {**m,"protocol":PROTOCOL,"plan_sha256":plan_pin,"total_execution_seconds":2400}


def load_plan(raw,pin):
    require(hex_digest(pin) and old.digest(raw)==pin and raw==old.encoded(build()),"registered plan mismatch")
    return old.strict_json(raw)


def load_manifest(raw,pin,plan_pin):
    require(hex_digest(pin) and old.digest(raw)==pin and raw==old.encoded(build_manifest(plan_pin)),"registered manifest mismatch")
    return old.strict_json(raw)


def score_response(raw,req):
    v=old.strict_json(raw)
    require(type(v) is dict and v.get("model")==req["wire"]["model"],"model echo")
    choices=v.get("choices")
    require(type(choices) is list and len(choices)==1 and type(choices[0]) is dict,"choice count")
    choice=choices[0]
    msg=choice.get("message")
    require(type(msg) is dict and msg.get("role")=="assistant","assistant message")
    content=msg.get("content")
    require(content is None or type(content) is str,"content type")
    alphabet="AB" if req["task"]=="decode" else "TF"
    valid=(choice.get("finish_reason")=="stop" and not msg.get("tool_calls") and isinstance(content,str)
           and re.fullmatch("["+alphabet+"]{"+str(len(req["gold"]))+"}",content) is not None)
    decisions=list(content) if valid else [None]*len(req["gold"])
    correct=[a==b for a,b in zip(decisions,req["gold"],strict=True)]
    usage=v.get("usage")
    keys=("prompt_tokens","completion_tokens","total_tokens")
    tokens={k:usage[k] for k in keys} if type(usage) is dict and all(type(usage.get(k)) is int and usage[k]>=0 for k in keys) and usage["total_tokens"]==usage["prompt_tokens"]+usage["completion_tokens"] else None
    return {"format_valid":valid,"decisions":decisions,"correct":correct,"server_reported_usage":tokens,"finish_reason":choice.get("finish_reason")}


def summarize(plan,responses):
    require(set(responses)<=set(range(len(plan["requests"]))),"unknown response")
    rows=[]
    for req in plan["requests"]:
        raw=responses.get(req["sequence"])
        row={k:v for k,v in req.items() if k not in ("wire","gold")}
        row.update(decision_denominator=len(req["gold"]),attribute_correct=None,structure_correct=None,decoded_meanings=None)
        if raw is None:
            row.update(status="MISSING",format_valid=None,correct=None,decisions=None,server_reported_usage=None,response_sha256=None,finish_reason=None)
        else:
            result=score_response(raw,req)
            correct=result.pop("correct")
            row.update(result,status="OBSERVED",correct=sum(correct),response_sha256=old.digest(raw))
            if req["task"]=="decode":
                row["attribute_correct"]={axis:sum(correct[j::4]) for j,axis in enumerate(AXES)}
                row["structure_correct"]=sum(all(correct[j:j+4]) for j in range(0,len(correct),4))
                row["decoded_meanings"]=[[o["AB".index(letter)] if letter is not None else None for o,letter in zip(plan["decode_cells"][i]["options"],row["decisions"][j*4:j*4+4])] for j,i in enumerate(req["cell_indices"])]
        rows.append(row)
    return {"protocol":PROTOCOL,"planned_batches":75,"observed_batches":len(responses),"evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE","inference":"NOT-ASSESSABLE","limits":plan["limits"],"rows":rows,"comparison":analysis.summarize(rows,plan)}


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
    return 0 if error is None and report["observed_batches"] == 75 else 2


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
    require(len(attempts) <= 75, "attempt census")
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
            responses[i] = response.read_bytes()
        else:
            require(a["state"] == "FAILED" and i == len(attempts)-1, "failed attempt must stop")
    require((end["run_status"] == "COMPLETE") == (len(responses) == 75), "completion census")
    result = summarize(plan, responses)
    result.update(protocol=PROTOCOL, parent_protocol=parent.PROTOCOL, plan_sha256=plan_pin, manifest_sha256=manifest_pin,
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
