"""Offline synthetic GPU replay. No runtime startup, POST, or observed publication."""
import argparse
import math
from pathlib import Path
import re
import tempfile

from . import local_information_gpu_contract as contract
from . import local_information_publication as publication

old, require = contract.old, contract.require
PROTOCOL, N = contract.PROTOCOL, contract.N
artifact, hex_digest, score_response = contract.cpu.artifact, contract.cpu.hex_digest, contract.cpu.score_response
PREFIX = "synthetic-only/local_information_gpu_e1_evidence/"

def replay(out, plan_pin, manifest_pin, omitted=()):
    """Validate synthetic GPU originals only, never infer actual provenance."""
    out = Path(out)
    require(out.is_dir() and not out.is_symlink(), "evidence directory")
    plan_raw = (out / "plan.json").read_bytes()
    manifest_raw = (out / "runtime-manifest.json").read_bytes()
    context_raw = (out / "context-evidence.json").read_bytes()
    require(hex_digest(plan_pin) and old.digest(plan_raw) == plan_pin and hex_digest(manifest_pin) and old.digest(manifest_raw) == manifest_pin, "registered pins")
    plan = old.strict_json(plan_raw)
    m = old.strict_json(manifest_raw)
    context = old.strict_json(context_raw)
    runtime = m["runtime_static_manifest"]
    require(plan_raw == old.encoded(contract.build(runtime)), "registered GPU plan mismatch")
    require(manifest_raw == old.encoded(contract.build_manifest(plan, runtime, context)), "registered GPU manifest mismatch")
    require(context_raw == old.encoded(context), "context exact bytes")
    start = old.strict_json((out / "start.json").read_bytes())
    end = old.strict_json((out / "end.json").read_bytes())
    require(start["protocol"] == PROTOCOL and start["plan_sha256"] == plan_pin and start["manifest_sha256"] == manifest_pin, "start pins")
    require(start["wrapper_sha256"] == old.file_digest(Path(__file__)), "wrapper pin")
    require(start.get("evidence_kind") == end.get("evidence_kind") == "SYNTHETIC", "draft synthetic only")
    require(start["runtime_manifest_sha256"] == plan["runtime_manifest_sha256"] and start["context_evidence_sha256"] == m["context_evidence_sha256"], "runtime/context binding")
    files = end["artifacts"]
    require(type(files) is dict, "inventory type")
    required = {"plan.json", "runtime-manifest.json", "start.json", "context-evidence.json"} | {f"{i:03d}-wire.json" for i in range(N)}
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
    result = contract.summarize(plan, responses, runtime)
    result.update(protocol=PROTOCOL, parent_protocol=contract.cpu.PROTOCOL, evidence_kind="SYNTHETIC", observed_evidence=False, real_run_record=False, certification_effect="NONE", plan_sha256=plan_pin, manifest_sha256=manifest_pin,
                  **{k: end[k] for k in ("run_status", "failure_stage", "failure_message", "ended_utc", "elapsed_seconds", "attempts", "cleanup")}, started_utc=start["started_utc"])
    result.update(omitted_artifacts=sorted(omitted_set), artifact_verification="PARTIAL-ORIGINALS-NOT-VERIFIED" if omitted_set else "ALL-LISTED-DIGESTS-MATCH")
    return result


def census(source):
    require(source.is_dir() and not source.is_symlink(), "invalid evidence directory")
    blobs = {}
    for p in source.iterdir():
        require(p.is_file() and not p.is_symlink(), "nonregular evidence entry")
        require(publication.allowed(p.name) or publication.auxiliary(p.name) or p.name == "context-evidence.json", "unknown artifact")
        blobs[p.name] = p.read_bytes()
    return blobs


def build_publication(source, plan_pin, manifest_pin, *, evidence_kind="SYNTHETIC"):
    require(evidence_kind == "SYNTHETIC", "GPU draft observed publication prohibited")
    source = Path(source)
    blobs = census(source)
    full = replay(source, plan_pin, manifest_pin)
    require(blobs.get("summary.json") == old.encoded(full), "full replay differs from summary")
    omitted = sorted(n for n in blobs if publication.auxiliary(n))
    names = sorted(set(blobs) - set(omitted))
    for n in names:
        publication.privacy_scan(n, blobs[n])
    with tempfile.TemporaryDirectory(prefix="gpu-e1-public-") as tmp:
        stage = Path(tmp)
        for n in names:
            (stage / n).write_bytes(blobs[n])
        publication.equivalent(full, replay(stage, plan_pin, manifest_pin, omitted), omitted)
        require(census(stage) == {n: blobs[n] for n in names}, "staged bytes changed")
    require(census(source) == blobs, "originals changed")
    mapping = {PREFIX + n: blobs[n] for n in names}
    argv = ["python3", "-B", "-m", "research.lojban_tavi.local_information_gpu_replay", "--output", PREFIX.rstrip("/"), "--plan-pin", plan_pin, "--manifest-pin", manifest_pin]
    for n in omitted:
        argv.extend(("--omit", n))
    return {"protocol": PROTOCOL, "evidence_kind": "SYNTHETIC",
            "publication_status": "SYNTHETIC-NOT-FOR-PUBLICATION", "observed_evidence": False,
            "real_run_record": False, "observed_batches": None, "synthetic_observed_batches": full["observed_batches"],
            "plan_sha256": plan_pin, "manifest_sha256": manifest_pin,
            "replay_module_sha256": old.file_digest(Path(__file__)),
            "public_records": {n: publication.record(b) for n,b in mapping.items()},
            "omitted_records": {n: publication.record(blobs[n]) for n in omitted},
            "full_replay_summary_equal": True, "public_replay_equal_except_omission_metadata": True,
            "replay_cwd": ".", "replay_env": {"PYTHONPATH": "reference:."}, "replay_argv": argv,
            "privacy": "heuristic screening only; manual review required",
            "certification_effect": "NONE"}, mapping


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--plan-pin", required=True)
    p.add_argument("--manifest-pin", required=True)
    p.add_argument("--omit", action="append", default=[])
    a = p.parse_args()
    print(old.encoded(replay(a.output, a.plan_pin, a.manifest_pin, a.omit)).decode(), end="")


if __name__ == "__main__":
    main()

