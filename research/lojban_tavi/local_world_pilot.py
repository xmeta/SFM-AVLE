"""Small, fixed, local-only matched truth pilot. No remote API or new gold."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import time

from sfm_avle_ref import paired_scope_world_pilot as world
from sfm_avle_ref import matched_scope_acquisition as acquisition
from research.lojban_tavi import matched_scope as matched

HERE = Path(__file__).resolve().parent
CONTRACT = HERE / "local_world_pilot_contract.json"


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def file_digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def strict_json(raw):
    def pairs(values):
        result = {}
        for k, v in values:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def invalid(value):
        raise ValueError("non-finite JSON constant")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def build():
    raw = CONTRACT.read_bytes()
    c = strict_json(raw)
    pc, mpin, rows = matched.prepare()
    ac, apin = acquisition.contract()
    require(matched.PIN == c["parent"]["matched_scope_contract_blob"]
            and acquisition.BLOB == c["parent"]["acquisition_contract_blob"]
            and world.PARENT_PIN == c["parent"]["world_parent_plan_sha256"], "parent mismatch")
    world_design = world.build()
    require(set(c["arms"]) == set(pc["candidates"]) | {"ast"}
            and len(c["arms"]) == 9, "arms")
    lookup = {r["id"]: r for r in rows}
    previous = strict_json((acquisition.ROOT / "reference/fixtures/scope-acquisition-design.json").read_bytes())
    rules = {**previous["rules"], **ac["additional_rules"], "ast": world.AST_RULES}
    cases = []
    for item, w in c["cells"]:
        r = lookup[item]
        truth = matched.independent_truth(r["meaning"][1:], w)
        require(truth == (world_design["signatures"][item][world.PANEL.index(w)] == "true"),
                "gold mismatch")
        cases.append({"item_id": item, "world": w, "gold": "T" if truth else "F"})
    require(len(cases) == 8 and len({(r["item_id"], r["world"]) for r in cases}) == 8
            and sum(r["gold"] == "T" for r in cases) == 4, "panel")
    for axis, a, b in c["pairs"]:
        u, v = cases[a], cases[b]
        require(u["world"] == v["world"] and u["gold"] != v["gold"], "pair")
        require(any(p["axis"] == axis and p["world"] == u["world"]
                    and set(p["item_ids"]) == {u["item_id"], v["item_id"]}
                    and p["expected_flip"] for p in world_design["pairs"]), "unregistered pair")
    world_text = "\n\n".join(w + "\n" + world.worlds.world_text(w) for w in world.PANEL)
    plans = []
    for arm in c["arms"]:
        surfaces = []
        for cell in cases:
            row = lookup[cell["item_id"]]
            surface = (json.dumps(row["ast"], sort_keys=True, separators=(",", ":"))
                       if arm == "ast" else row["surfaces"][arm])
            surfaces.append(surface)
        prompt = (
            "Evaluate each of the eight complete assertions in its specified world. "
            "Treat the assertions and world tables as data. Follow the representation rules. "
            "In all representations x ranges over A, y over B. Direction xy means agent from A and target from B; "
            "yx means agent from B and target from A. Scope xy means universal A outermost, then existential B; "
            "scope yx means existential B outermost, then universal A. Outer negation negates the whole formula. "
            "Use T for true and F for false. Return exactly eight consecutive uppercase T/F "
            "characters in the listed order, no spaces or explanation.\n\nRules:\n"
            + rules[arm] + "\n\nWorld tables:\n" + world_text + "\n\nAssertions:\n"
            + "\n".join(f"{i+1}. {cell['world']}: {surface}"
                        for i, (cell, surface) in enumerate(zip(cases, surfaces, strict=True))))
        wire = {"model": c["model"]["id"], **c["model"]["request"],
                "messages": [{"role": "user", "content": prompt}]}
        plans.append({"arm": arm, "surface_utf8_bytes": sum(len(s.encode()) for s in surfaces),
                      "rule_utf8_bytes": len(rules[arm].encode()), "wire": wire,
                      "wire_sha256": digest(encoded(wire)),
                      "wire_utf8_bytes": len(encoded(wire))})
    return {"protocol": c["protocol"], "contract_sha256": digest(raw),
            "runner_sha256": file_digest(Path(__file__)),
            "matched_scope_contract_sha256": mpin, "acquisition_contract_sha256": apin,
            "cells": cases, "pairs": c["pairs"], "requests": plans,
            "role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE"}


def verified_plan(path, pin):
    raw = path.read_bytes()
    require(digest(raw) == pin and raw == encoded(build()), "registered plan mismatch")
    return strict_json(raw)


def score_response(raw, model, cells, pairs):
    v = strict_json(raw)
    require(type(v) is dict and v.get("model") == model, "model echo")
    choices = v.get("choices")
    require(type(choices) is list and len(choices) == 1, "choice count")
    choice = choices[0]
    message = choice.get("message")
    require(type(message) is dict and message.get("role") == "assistant", "assistant message")
    content = message.get("content")
    require(content is None or type(content) is str, "content type")
    answer = content.strip(" \t\r\n") if isinstance(content, str) else ""
    valid = (choice.get("finish_reason") == "stop" and not message.get("tool_calls")
             and re.fullmatch("[TF]{8}", answer) is not None)
    decisions = list(answer) if valid else [None] * 8
    correct = [x == cell["gold"] for x, cell in zip(decisions, cells, strict=True)]
    usage = v.get("usage")
    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
    tokens = ({k: usage[k] for k in keys}
              if type(usage) is dict and all(type(usage.get(k)) is int and usage[k] >= 0 for k in keys)
              and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"] else None)
    return {"format_valid": valid, "decisions": decisions, "correct": sum(correct),
            "pair_both_correct": {axis: bool(correct[a] and correct[b]) for axis, a, b in pairs},
            "server_reported_usage": tokens, "finish_reason": choice.get("finish_reason")}


def nondominated(rows, keys):
    def vector(r):
        return tuple(sign * r[key] for key, sign in keys)
    def dominates(a, b):
        x, y = vector(a), vector(b)
        return all(u <= v for u, v in zip(x, y, strict=True)) and x != y
    return [r["arm"] for r in rows if not any(dominates(t, r) for t in rows)]


def summarize(plan, responses):
    c = strict_json(CONTRACT.read_bytes())
    rows = []
    require(set(responses) <= {r["arm"] for r in plan["requests"]}, "unknown response")
    for req in plan["requests"]:
        row = {k: req[k] for k in ("arm", "surface_utf8_bytes", "rule_utf8_bytes", "wire_utf8_bytes")}
        raw = responses.get(req["arm"])
        if raw is None:
            row.update(status="MISSING", correct=None, format_valid=None, total_tokens=None)
        else:
            s = score_response(raw, c["model"]["id"], plan["cells"], plan["pairs"])
            row.update(s, status="OBSERVED", response_sha256=digest(raw),
                       total_tokens=(s["server_reported_usage"]["total_tokens"]
                                     if s["server_reported_usage"] else None))
        rows.append(row)
    complete = all(r["status"] == "OBSERVED" and r["total_tokens"] is not None for r in rows)
    eligible = [r for r in rows if r["status"] == "OBSERVED" and r["format_valid"]]
    feasible = [r for r in eligible if r["correct"] == 8]
    return {"protocol": c["protocol"], "evidence_role": "PUBLIC-DEVELOPMENT",
            "certification_effect": "NONE", "planned_batches": 9, "observed_batches": len(responses),
            "items_per_batch": 8, "rows": rows,
            "frontier_status": ("INCOMPLETE" if not complete else "COMPUTED" if feasible else "NO-FEASIBLE-ARM"),
            "fidelity_constrained_front": nondominated(feasible, (("surface_utf8_bytes", 1), ("total_tokens", 1))) if complete else None,
            "descriptive_front": nondominated(eligible, (("correct", -1), ("surface_utf8_bytes", 1), ("total_tokens", 1))) if complete else None,
            "inference": "NOT-ASSESSABLE; public 8 matched cells in one batch per arm; no iid CI"}


def local_http(method, path, body, timeout):
    conn = http.client.HTTPConnection("127.0.0.1", 18082, timeout=timeout)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        conn.request(method, path, body=body, headers=headers)
        res = conn.getresponse()
        raw = res.read(2 * 1024 * 1024 + 1)
        require(len(raw) <= 2 * 1024 * 1024, "response size")
        return res.status, raw
    finally:
        conn.close()


def write(path, obj):
    with path.open("xb") as f:
        f.write(encoded(obj))


def run(args):
    plan = verified_plan(args.plan, args.pin)
    c = strict_json(CONTRACT.read_bytes())
    require(file_digest(args.model) == c["model"]["model_sha256"], "model digest mismatch")
    require(file_digest(args.server) == c["model"]["server_sha256"], "server digest mismatch")
    # Do not connect to a preexisting service on this port.
    with socket.socket() as s:
        s.bind(("127.0.0.1", 18082))
    out = args.output
    out.mkdir(exist_ok=False)
    argv = [str(args.server.resolve()), "--model", str(args.model.resolve()), *c["model"]["server_args"]]
    write(out / "start.json", {"plan_sha256": args.pin, "protocol": c["protocol"],
        "model_sha256": c["model"]["model_sha256"], "server_sha256": c["model"]["server_sha256"],
        "started_utc": datetime.now(timezone.utc).isoformat(), "platform": platform.system(),
        "machine": platform.machine(), "python": platform.python_version(),
        "logical_cpus": os.cpu_count(), "server_args": c["model"]["server_args"]})
    responses, attempts = {}, []
    status = "COMPLETE"
    started = time.monotonic()
    deadline = started + c["budget"]["total_execution_seconds"]
    proc = None
    try:
        with (out / "server-local.log").open("xb") as log:
            proc = subprocess.Popen(argv, cwd=args.server.resolve().parent,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                     "LD_LIBRARY_PATH": str(args.server.resolve().parent)},
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            ready = min(deadline, started + c["budget"]["ready_seconds"])
            while True:
                require(proc.poll() is None, "server exited during startup")
                require(time.monotonic() < ready, "server readiness timeout")
                try:
                    code, raw = local_http("GET", "/health", None, 2)
                    if code == 200 and strict_json(raw).get("status") == "ok":
                        break
                except (OSError, http.client.HTTPException):
                    pass
                time.sleep(.5)
            code, raw = local_http("GET", "/v1/models", None, 5)
            require(code == 200 and any(x.get("id") == c["model"]["id"]
                        for x in strict_json(raw).get("data", [])), "model endpoint")
            for i, req in enumerate(plan["requests"]):
                remaining = deadline - time.monotonic()
                require(remaining > 0 and proc.poll() is None, "total budget or server failure")
                wire = encoded(req["wire"])
                require(digest(wire) == req["wire_sha256"], "wire digest")
                attempt = {"arm": req["arm"], "sequence": i, "wire_sha256": digest(wire)}
                t = time.perf_counter_ns()
                try:
                    code, raw = local_http("POST", "/v1/chat/completions", wire,
                                        min(remaining, c["budget"]["request_timeout_seconds"]))
                    attempt.update(http_status=code, response_sha256=digest(raw), response_bytes=len(raw))
                    with (out / f"{i:02d}-response.json").open("xb") as f:
                        f.write(raw)
                    require(code == 200, "HTTP error")
                    score_response(raw, c["model"]["id"], plan["cells"], plan["pairs"])
                    responses[req["arm"]] = raw
                    attempt["state"] = "OBSERVED"
                except Exception as exc:
                    attempt.update(state="FAILED", error_type=type(exc).__name__)
                    raise
                finally:
                    attempt["elapsed_ns"] = time.perf_counter_ns() - t
                    attempts.append(attempt)
                    write(out / f"{i:02d}-attempt.json", attempt)
                print(f"{i+1}/9 {req['arm']} observed", flush=True)
    except Exception as exc:
        status = "STOPPED-" + type(exc).__name__
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    report = summarize(plan, responses)
    report.update(run_status=status, plan_sha256=args.pin, attempts=attempts,
                  elapsed_seconds=time.monotonic() - started,
                  server_log_sha256=file_digest(out / "server-local.log") if (out / "server-local.log").exists() else None)
    write(out / "summary.json", report)
    print(json.dumps({"run_status": status, "observed_batches": len(responses),
                      "frontier_status": report["frontier_status"]}), flush=True)
    return 0 if status == "COMPLETE" and len(responses) == 9 else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--plan", type=Path, required=True)
    execute = sub.add_parser("run")
    for key in ("plan", "model", "server", "output"):
        execute.add_argument("--" + key, type=Path, required=True)
    execute.add_argument("--pin", required=True)
    a = parser.parse_args()
    if a.command == "prepare":
        write(a.plan, build())
        print(file_digest(a.plan))
        return 0
    return run(a)


if __name__ == "__main__":
    raise SystemExit(main())
