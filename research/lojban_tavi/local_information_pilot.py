"""Draft public-development information discrimination v0.5.0.

No real evaluation is authorized by this draft. Preserve v0.4.0 exactly.
"""
import argparse
import json
import math
import os
from pathlib import Path
import platform
import re
import signal
import socket
import subprocess
import time

from . import local_axis_pilot as parent
from . import local_information_panel as panel
from . import local_information_analysis as analysis

old = parent.old
require = parent.require
http, verify_runtime = parent.http, parent.verify_runtime
utc, remaining, Failure = parent.utc, parent.remaining, parent.Failure
artifact, hex_digest, failure_code = parent.artifact, parent.hex_digest, parent.failure_code
http_client = parent.http_client
HOST, PORT, HERE = parent.HOST, parent.PORT, parent.HERE
PROTOCOL = "MATCHED-WORLD-LOCAL-INFORMATION/0.5.0"
PARENT_PIN = "9dcbc9b35a6fa1158f669b8c409f5dfd543c2da25a4c3d9ba5302702b63ae770"
PARENT_MANIFEST_PIN = "1970f784601e21d57a69f567bf1645e9c313dd261bcd22c9ffd4a356c640e207"
PARENT_RUNNER_PIN = "afbc02779d93c12972bc96fa1b68cc6a9a8f4b2ff0c8abc70714a6c7d163ca09"
N = 180
EXECUTION_READY = False
LIMITS = parent.LIMITS + " Withheld controls retain public IDs and rules, shorten the input, and run last. Latent label agreement is not semantic accuracy. No causal identification. Draft only; readiness and context validation pending."
CONTRACT = {
    **parent.CONTRACT,
    "controls": "126 unchanged v040 controls and 36 matched withheld-information controls; original 144 exact, tail fixed seed",
    "stopping": "Draft only; proposed single sequential localhost run at most 180 POST, no retry, first transport/HTTP/envelope/deadline failure stops; missing suffix retained",
    "budget": "Proposed 180 requests, 5760 maximum completion tokens, 4096 context, 90s request, 3600s overall; readiness deadline NOT FIXED",
    "budget_basis": "Prior 120s readiness stop and new 300s GET-only timeout; no supported readiness deadline yet",
    "diagnostic": "Order-following, format rescue, strict original score versus withheld latent-label agreement, shared world pairs; no causal inference",
    "fidelity": parent.CONTRACT["fidelity"] + "; only original primary requests, never withheld controls",
    "execution_status": "DRAFT-NOT-AUTHORIZED",
    "context_validation": "PENDING; verify exact rendered prompt tokens plus completion cap before evaluation",
}


def parents():
    require(old.file_digest(Path(parent.__file__)) == PARENT_RUNNER_PIN, "parent runner pin")
    p = parent.load_plan((HERE / "local_axis_plan.json").read_bytes(), PARENT_PIN)
    m = parent.load_manifest((HERE / "local_axis_manifest.json").read_bytes(), PARENT_MANIFEST_PIN, PARENT_PIN)
    return p, m


def build():
    p, _ = parents()
    requests = panel.build_requests(p)
    require(requests[:144] == p["requests"], "parent request identity")
    require(len(requests) == N and sum(r["wire"]["max_tokens"] for r in requests) == 5760, "extended census")
    return {**p, "protocol": PROTOCOL, "parent_plan_sha256": PARENT_PIN,
            "parent_manifest_sha256": PARENT_MANIFEST_PIN, "parent_runner_sha256": PARENT_RUNNER_PIN,
            "runner_sha256": old.file_digest(Path(__file__)),
            "panel_sha256": old.file_digest(Path(panel.__file__)),
            "analysis_sha256": old.file_digest(Path(analysis.__file__)),
            "contract": CONTRACT, "limits": LIMITS, "seed": panel.SEED,
            "requests": requests, "completion_token_ceiling": 5760,
            "information_control": {"original_requests": 144, "withheld_requests": 36,
                "seed": panel.SEED, "scoring_role": panel.ROLE, "mask": panel.MASK,
                "interpretation": "latent-label agreement only; no semantic correctness"},
            "planned_wire_utf8_bytes": sum(r["wire_utf8_bytes"] for r in requests)}


def build_manifest(plan_pin):
    _, m = parents()
    return {**m, "protocol": PROTOCOL, "plan_sha256": plan_pin,
            "ready_seconds": None, "execution_status": "DRAFT-NOT-AUTHORIZED"}


def load_plan(raw, pin):
    require(hex_digest(pin) and old.digest(raw) == pin and raw == old.encoded(build()), "registered plan mismatch")
    return old.strict_json(raw)


def load_manifest(raw, pin, plan_pin):
    require(hex_digest(pin) and old.digest(raw) == pin and raw == old.encoded(build_manifest(plan_pin)), "registered manifest mismatch")
    return old.strict_json(raw)


score_response = parent.score_response


def stop(proc):
    """Bounded termination of the process this runner created.

    Never target an unrelated process by name or a reused process-group ID.
    A reaped leader is not proof that every possible descendant has exited.
    """
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def summarize(plan, responses):
    require(set(responses) <= set(range(N)), "unknown response")
    rows = []
    for req in plan["requests"]:
        raw = responses.get(req["sequence"])
        row = {k: v for k, v in req.items() if k not in ("wire", "gold")}
        row["decision_denominator"] = len(req["gold"])
        if raw is None:
            row.update(status="MISSING", format_valid=None, correct=None, decisions=None,
                       server_reported_usage=None, response_sha256=None, finish_reason=None)
        else:
            s = score_response(raw, req)
            correct = s.pop("correct")
            row.update(s, status="OBSERVED", correct=sum(correct), response_sha256=old.digest(raw))
        if req["sequence"] >= 144:
            require(row.get("information") == "withheld" and row.get("scoring_role") == panel.ROLE, "withheld role")
            row.update(semantic_correct=None, latent_label_matches=row["correct"])
        rows.append(row)
    comparison = analysis.summarize(rows, plan)
    # The internal legacy scorer's 'correct' is used only to compute latent
    # agreement for withheld requests. Do not publish it as semantic correctness.
    for row in rows[144:]:
        row.pop("correct")
    for row in comparison["masked_controls"]:
        row.pop("correct", None)
    return {"protocol": PROTOCOL, "planned_batches": N, "observed_batches": len(responses),
            "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
            "inference": "NOT-ASSESSABLE", "limits": plan["limits"], "rows": rows, "comparison": comparison}


def run(args):
    require(EXECUTION_READY, "draft execution prohibited; readiness, registration, independent review, CI and individual approval required")
    plan_raw, manifest_raw = args.plan.read_bytes(), args.manifest.read_bytes()
    plan = load_plan(plan_raw, args.plan_pin)
    m = load_manifest(manifest_raw, args.manifest_pin, args.plan_pin)
    require(type(m['ready_seconds']) is int and m['ready_seconds'] > 0, "readiness deadline not fixed")
    verify_runtime(m, args.model, args.server)
    out = args.output
    out.mkdir(exist_ok=False)
    (out / "plan.json").write_bytes(plan_raw)
    (out / "runtime-manifest.json").write_bytes(manifest_raw)
    for i, req in enumerate(plan["requests"]):
        (out / f"{i:03d}-wire.json").write_bytes(old.encoded(req["wire"]))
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
    cleanup = {"status": "NOT-STARTED", "failure": None}
    stage, error = "STARTUP", None
    def interrupted(_signum, _frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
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
                path = out / f"{i:03d}-response.json"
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
                    old.write(out / f"{i:03d}-attempt.json", a)
    except BaseException as exc:
        error = failure_code(exc)
    finally:
        try:
            stop(proc)
            if proc is not None:
                cleanup["status"] = "OWNED-LEADER-EXITED"
        except BaseException as exc:
            cleanup = {"status": "UNCONFIRMED", "failure": failure_code(exc)}
        finally:
            signal.signal(signal.SIGTERM, previous)
    end = {"run_status": "COMPLETE" if error is None else "STOPPED", "failure_stage": stage if error else None,
           "failure_message": error, "ended_utc": utc(), "elapsed_seconds": time.monotonic()-started,
           "cleanup": cleanup, "attempts": attempts, "artifacts": {p.name: artifact(p) for p in sorted(out.iterdir())}}
    old.write(out / "end.json", end)
    report = replay(out, args.plan_pin, args.manifest_pin)
    old.write(out / "summary.json", report)
    return 0 if error is None and report["observed_batches"] == N and cleanup["status"] == "OWNED-LEADER-EXITED" else 2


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
    require(type(files) is dict, "inventory type")
    required = {"plan.json", "runtime-manifest.json", "start.json"} | {f"{i:03d}-wire.json" for i in range(N)}
    require(required <= set(files), "required inventory")
    def allowed(name):
        match = re.fullmatch(r"([0-9]{3})-(wire|attempt|response)\.json", name)
        return name in required or name in {"server-local.log", "models.json"} or bool(re.fullmatch(r"health-[0-9]{5}\.json", name)) or bool(match and int(match[1]) < N)
    require(all(allowed(name) for name in files), "unregistered artifact")
    require(all(p.is_file() and not p.is_symlink() for p in out.iterdir()), "nonregular artifact")
    omitted_set = set(omitted)
    require(len(omitted_set) == len(omitted) and all(name in files and (name in {"server-local.log", "models.json"} or re.fullmatch(r"health-[0-9]{5}\.json", name)) for name in omitted_set), "omitted artifact scope")
    require(set(files) - omitted_set == {p.name for p in out.iterdir()} - {"end.json", "summary.json"}, "artifact census")
    for name, expected in files.items():
        require(Path(name).name == name and type(expected) is dict and hex_digest(expected.get("sha256")) and type(expected.get("bytes")) is int and expected["bytes"] >= 0, "artifact metadata")
        if name not in omitted_set:
            require(artifact(out / name) == expected, "artifact digest")
    responses = {}
    attempts = end["attempts"]
    require(type(attempts) is list and len(attempts) <= N, "attempt census")
    require(end["run_status"] in ("COMPLETE", "STOPPED"), "run status")
    cleanup = end["cleanup"]
    require(type(cleanup) is dict and set(cleanup) == {"status", "failure"}, "cleanup metadata")
    require(cleanup["status"] in ("NOT-STARTED", "OWNED-LEADER-EXITED", "UNCONFIRMED"), "cleanup status")
    require((cleanup["failure"] is None and cleanup["status"] != "UNCONFIRMED") or
            (cleanup["status"] == "UNCONFIRMED" and cleanup["failure"] in ("INTERRUPTED", "DEADLINE", "TRANSPORT", "INTERNAL")), "cleanup failure")
    require(cleanup["status"] != "NOT-STARTED" or (not attempts and end["failure_stage"] == "STARTUP"), "cleanup/startup consistency")
    elapsed = end["elapsed_seconds"]
    require(type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed >= 0, "elapsed seconds")
    if end["run_status"] == "COMPLETE":
        require(end["failure_stage"] is None and end["failure_message"] is None and len(attempts) == N, "complete metadata")
    else:
        require(end["failure_stage"] in ("STARTUP", "READINESS", "MODEL_ENDPOINT", "REQUEST") and isinstance(end["failure_message"], str) and bool(end["failure_message"]), "stopped metadata")
        require(end["failure_stage"] == "REQUEST" or not attempts, "pre-request attempts")
    for i, req in enumerate(plan["requests"]):
        require((out / f"{i:03d}-wire.json").read_bytes() == old.encoded(req["wire"]), "wire replay")
        response = out / f"{i:03d}-response.json"
        attempt = out / f"{i:03d}-attempt.json"
        if i >= len(attempts):
            require(not response.exists() and not attempt.exists(), "unregistered attempt")
            continue
        a = attempts[i]
        require(type(a) is dict and type(a.get("sequence")) is int and type(a.get("elapsed_ns")) is int and a["elapsed_ns"] >= 0, "attempt metadata")
        require(a.get("http_status") is None or (type(a["http_status"]) is int and 100 <= a["http_status"] <= 599), "attempt HTTP status")
        require(old.strict_json(attempt.read_bytes()) == a and a["sequence"] == i and a["arm"] == req["arm"] and a["task"] == req["task"] and a["wire_sha256"] == req["wire_sha256"] and a["response"] == artifact(response), "attempt identity")
        if a["state"] == "OBSERVED":
            require(a["http_status"] == 200 and a["failure_message"] is None and response.is_file(), "observed status")
            responses[i] = response.read_bytes()
        else:
            require(a["state"] == "FAILED" and i == len(attempts)-1, "failed attempt must stop")
            require(end["run_status"] == "STOPPED" and end["failure_stage"] == "REQUEST" and a["failure_message"] == end["failure_message"], "failed attempt metadata")
            if a["failure_message"] == "HTTP_STATUS":
                require(a["http_status"] is not None and a["http_status"] != 200 and response.is_file(), "failed HTTP metadata")
            if a["failure_message"] == "ENVELOPE":
                require(a["http_status"] == 200 and response.is_file(), "failed envelope metadata")
                try:
                    score_response(response.read_bytes(), req)
                except Exception:
                    pass
                else:
                    raise ValueError("failed envelope actually valid")
    require((end["run_status"] == "COMPLETE") == (len(responses) == N), "completion census")
    result = summarize(plan, responses)
    result.update(protocol=PROTOCOL, parent_protocol=parent.PROTOCOL, plan_sha256=plan_pin, manifest_sha256=manifest_pin,
                  **{k: end[k] for k in ("run_status", "failure_stage", "failure_message", "ended_utc", "elapsed_seconds", "attempts", "cleanup")}, started_utc=start["started_utc"])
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
        with args.plan.open('xb') as f:
            f.write(old.encoded(plan))
        pin = old.file_digest(args.plan)
        with args.manifest.open('xb') as f:
            f.write(old.encoded(build_manifest(pin)))
        print(json.dumps({"plan_sha256": pin, "manifest_sha256": old.file_digest(args.manifest)}))
        return 0
    if args.command == "run":
        return run(args)
    print(json.dumps(replay(args.output, args.plan_pin, args.manifest_pin, args.omit), ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

