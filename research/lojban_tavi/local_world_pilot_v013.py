"""Runtime-only revision of the preregistered local world pilot; Linux/WSL."""
import argparse
from datetime import datetime, timezone
import http.client as http_client
import json
import os
from pathlib import Path
import platform
import re
import signal
import socket
import subprocess
import time

from . import local_world_pilot as old

PROTOCOL = "MATCHED-WORLD-LOCAL-PILOT/0.1.3"
PLAN_PIN = "1a106de3b5db32116788bd8956256ed61bc7a047a6ed6be6a86c702e8f351d43"
RUNNER_PIN = "03a64cbf1bbcc549b237dc3c5749c97857ce0892e79fdf3f84fac7a85b7109c2"
CONTRACT_PIN = "52c0f4728a93f43faf456b5b4c75007c274b186b28bc65de7d68cf2bef5c8cb0"
HOST, PORT = "127.0.0.1", 18082
LIMIT = 2 * 1024 * 1024
require = old.require


def utc():
    return datetime.now(timezone.utc).isoformat()


def hex_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def load_plan(raw):
    require(old.digest(raw) == PLAN_PIN, "plan digest")
    require(old.file_digest(Path(old.__file__)) == RUNNER_PIN, "old runner digest")
    require(old.file_digest(old.CONTRACT) == CONTRACT_PIN, "old contract digest")
    plan = old.strict_json(raw)
    require(plan["runner_sha256"] == RUNNER_PIN and plan["contract_sha256"] == CONTRACT_PIN,
            "parent identity")
    for req in plan["requests"]:
        wire = old.encoded(req["wire"])
        require(old.digest(wire) == req["wire_sha256"] and len(wire) == req["wire_utf8_bytes"], "wire")
    return plan


def load_manifest(raw, pin):
    require(hex_digest(pin) and old.digest(raw) == pin, "manifest digest")
    m = old.strict_json(raw)
    keys = {"protocol", "plan_sha256", "model_sha256", "server_sha256", "server_args",
            "ready_seconds", "request_timeout_seconds", "total_execution_seconds", "runtime_dependencies"}
    require(type(m) is dict and keys <= set(m) <= keys | {"diagnostics"}, "manifest fields")
    c = old.strict_json(old.CONTRACT.read_bytes())
    require(m["protocol"] == PROTOCOL and m["plan_sha256"] == PLAN_PIN, "manifest identity")
    require(m["model_sha256"] == c["model"]["model_sha256"] and hex_digest(m["server_sha256"]), "model/server pin")
    require(m["server_args"] == c["model"]["server_args"], "server args")
    for key in ("ready_seconds", "request_timeout_seconds", "total_execution_seconds"):
        require(type(m[key]) is int and m[key] > 0, "budget")
    require(max(m["ready_seconds"], m["request_timeout_seconds"]) <= m["total_execution_seconds"], "total budget")
    deps = m["runtime_dependencies"]
    require(type(deps) is dict and bool(deps), "runtime dependencies")
    for name, pin in deps.items():
        require(name and not name.startswith("/") and "\\" not in name and ":" not in name
                and all(part not in ("", ".", "..") for part in name.split("/")) and hex_digest(pin), "dependency pin")
    require(type(m.get("diagnostics", {})) is dict, "diagnostics")
    return m


def verify_runtime(m, model, server):
    require(os.name == "posix", "Linux/WSL required")
    require(old.file_digest(model) == m["model_sha256"], "model digest")
    require(old.file_digest(server) == m["server_sha256"], "server digest")
    root = server.resolve().parent
    for name, pin in m["runtime_dependencies"].items():
        path = (root / name).resolve()
        require(path.is_relative_to(root) and old.file_digest(path) == pin, "runtime dependency digest")


class Failure(Exception):
    pass


def remaining(deadline):
    value = deadline - time.monotonic()
    if value <= 0:
        raise Failure("DEADLINE")
    return value


def http(method, path, body, deadline, raw_path):
    """Save bytes as received, including partial/error bodies; no redirects/retries."""
    # Socket timeouts alone are inactivity limits, not absolute deadlines:
    # a peer trickling headers/body could otherwise extend a request indefinitely.
    require(os.name == "posix", "Linux/WSL required")
    def expired(_signum, _frame):
        raise Failure("DEADLINE")
    timeout = remaining(deadline)
    conn = http_client.HTTPConnection(HOST, PORT, timeout=timeout)
    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, timeout)
        conn.request(method, path, body=body, headers={"Content-Type": "application/json"} if body is not None else {})
        res = conn.getresponse()
        size = 0
        with raw_path.open("xb") as f:
            while True:
                remaining(deadline)
                chunk = res.read1(min(65536, LIMIT + 1 - size))
                if not chunk:
                    break
                f.write(chunk)
                size += len(chunk)
                if size > LIMIT:
                    raise Failure("RESPONSE_LIMIT")
        remaining(deadline)
        if res.length not in (None, 0):
            raise Failure("TRANSPORT")
        return res.status, raw_path.read_bytes()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        conn.close()


def stop(proc):
    if proc is None:
        return
    # Dedicated process group, including descendants even if leader already exited.
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


def failure_code(exc):
    if isinstance(exc, (KeyboardInterrupt, SystemExit)):
        return "INTERRUPTED"
    if isinstance(exc, Failure) and str(exc) in {"DEADLINE", "RESPONSE_LIMIT", "TRANSPORT", "SERVER_EXIT", "HTTP_STATUS", "ENVELOPE", "MODEL_ENDPOINT"}:
        return str(exc)
    if isinstance(exc, TimeoutError):
        return "DEADLINE"
    if isinstance(exc, (OSError, http_client.HTTPException)):
        return "TRANSPORT"
    return "INTERNAL"


def artifact(path):
    return {"sha256": old.file_digest(path), "bytes": path.stat().st_size} if path.exists() else None


def run(args):
    plan_raw, manifest_raw = args.plan.read_bytes(), args.manifest.read_bytes()
    plan = load_plan(plan_raw)
    m = load_manifest(manifest_raw, args.manifest_pin)
    verify_runtime(m, args.model, args.server)
    out = args.output
    out.mkdir(exist_ok=False)
    (out / "plan.json").write_bytes(plan_raw)
    (out / "runtime-manifest.json").write_bytes(manifest_raw)
    for i, req in enumerate(plan["requests"]):
        (out / f"{i:02d}-wire.json").write_bytes(old.encoded(req["wire"]))
    started = time.monotonic()
    start = {"protocol": PROTOCOL, "plan_sha256": PLAN_PIN, "manifest_sha256": args.manifest_pin,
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
                a = {"sequence": i, "arm": req["arm"], "wire_sha256": req["wire_sha256"], "started_utc": utc(), "http_status": None, "state": "FAILED", "failure_message": None}
                t = time.monotonic_ns()
                try:
                    code, raw = http("POST", "/v1/chat/completions", old.encoded(req["wire"]), min(deadline, time.monotonic()+m["request_timeout_seconds"]), path)
                    a["http_status"] = code
                    if code != 200:
                        raise Failure("HTTP_STATUS")
                    try:
                        old.score_response(raw, req["wire"]["model"], plan["cells"], plan["pairs"])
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
    report = replay(out, args.manifest_pin)
    old.write(out / "summary.json", report)
    return 0 if error is None and report["observed_batches"] == 9 else 2


def memory_bytes():
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def replay(out, manifest_pin, omitted=()):
    plan = load_plan((out / "plan.json").read_bytes())
    m = load_manifest((out / "runtime-manifest.json").read_bytes(), manifest_pin)
    start = old.strict_json((out / "start.json").read_bytes())
    end = old.strict_json((out / "end.json").read_bytes())
    require(start["protocol"] == PROTOCOL and start["plan_sha256"] == PLAN_PIN and start["manifest_sha256"] == manifest_pin, "start pins")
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
    require(len(attempts) <= 9, "attempt census")
    for i, req in enumerate(plan["requests"]):
        require((out / f"{i:02d}-wire.json").read_bytes() == old.encoded(req["wire"]), "wire replay")
        response = out / f"{i:02d}-response.json"
        attempt = out / f"{i:02d}-attempt.json"
        if i >= len(attempts):
            require(not response.exists() and not attempt.exists(), "unregistered attempt")
            continue
        a = attempts[i]
        require(old.strict_json(attempt.read_bytes()) == a and a["sequence"] == i and a["arm"] == req["arm"] and a["wire_sha256"] == req["wire_sha256"] and a["response"] == artifact(response), "attempt identity")
        if a["state"] == "OBSERVED":
            require(a["http_status"] == 200 and a["failure_message"] is None, "observed status")
            responses[req["arm"]] = response.read_bytes()
        else:
            require(a["state"] == "FAILED" and i == len(attempts)-1, "failed attempt must stop")
    require((end["run_status"] == "COMPLETE") == (len(responses) == 9), "completion census")
    result = old.summarize(plan, responses)
    result.update(protocol=PROTOCOL, parent_protocol=plan["protocol"], plan_sha256=PLAN_PIN, manifest_sha256=manifest_pin,
                  **{k: end[k] for k in ("run_status", "failure_stage", "failure_message", "ended_utc", "elapsed_seconds", "attempts")}, started_utc=start["started_utc"])
    result.update(omitted_artifacts=sorted(omitted_set), artifact_verification="PARTIAL-ORIGINALS-NOT-VERIFIED" if omitted_set else "ALL-LISTED-DIGESTS-MATCH")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("run", "replay"):
        p = sub.add_parser(cmd)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--manifest-pin", required=True)
        if cmd == "run":
            for key in ("plan", "manifest", "model", "server"):
                p.add_argument("--"+key, type=Path, required=True)
        else:
            p.add_argument("--omit", action="append", default=[], help="Explicitly name an absent health/models/log artifact; scores only")
    args = parser.parse_args()
    if args.command == "run":
        return run(args)
    print(json.dumps(replay(args.output, args.manifest_pin, args.omit), ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
