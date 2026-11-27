"""Public-development, one-direction decoder trials. Not a profile score or certificate."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import platform
import subprocess
import sys
import time
import tempfile
from pathlib import Path

from . import SPEC_VERSION, __version__
from .certification import implementation_source_sha256
from .cmr import canonicalize
from .contracts import validate_benchmark, validate_cmr
from .util import canonical_json, sha256_json

PROTOCOL = "SFM-AVLE-DECODER-TRIAL/1.0.0"
MAX_RESPONSE_BYTES = 1_000_000


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError(f"nonfinite JSON: {value}")


def finite_float(value):
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("nonfinite JSON number")
    return n


def parse_json(raw):
    # Require UTF-8 and Unicode scalar values even in ignored metadata and keys.
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                     parse_constant=reject_constant, parse_float=finite_float)
    stack = [obj]
    while stack:
        value = stack.pop()
        if isinstance(value, str):
            value.encode("utf-8", errors="strict")
        elif isinstance(value, dict):
            stack.extend(value.keys())
            stack.extend(value.values())
        elif isinstance(value, list):
            stack.extend(value)
    return obj


def identifier(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: nonempty string required")
    return value


def check_cmr(value):
    errors = validate_cmr(value)
    if errors:
        raise ValueError("; ".join(errors))
    for prop in value["propositions"]:
        if not isinstance(prop, dict) or not isinstance(prop.get("predicate"), str) or not isinstance(prop.get("arguments"), list):
            raise ValueError("invalid proposition")
        if "negated" in prop and type(prop["negated"]) is not bool:
            raise ValueError("negated must be boolean")
    if "entities" in value and (not isinstance(value["entities"], list) or
                                any(not isinstance(e, dict) or not isinstance(e.get("id"), str) for e in value["entities"])):
        raise ValueError("invalid entities")
    if "critical_features" in value and (not isinstance(value["critical_features"], list) or
                                        any(not isinstance(x, str) for x in value["critical_features"])):
        raise ValueError("invalid critical_features")


def check_manifest(raw, plan):
    if digest(raw) != plan["adapter_manifest_sha256"]:
        raise ValueError("adapter_manifest_sha256: exact-byte digest mismatch")
    manifest = parse_json(raw)
    if not isinstance(manifest, dict) or manifest.get("schema") != "sfm-avle-adapter-evidence/v1":
        raise ValueError("invalid adapter evidence manifest")
    for key in ("adapter_id", "adapter_revision", "model_family", "model_id", "model_revision"):
        if manifest.get(key) != plan[key]:
            raise ValueError(f"adapter manifest {key} mismatch")
    if manifest.get("model_config_sha256") != sha256_json(plan["model_config"]):
        raise ValueError("adapter manifest model_config mismatch")
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("adapter evidence artifacts required")
    seen, roles = set(), set()
    for item in artifacts:
        if not isinstance(item, dict) or set(item) != {"artifact_id", "role", "sha256"}:
            raise ValueError("invalid adapter evidence artifact")
        ident = identifier(item["artifact_id"], "artifact_id")
        if ident in seen or item["role"] not in ("ADAPTER-CODE", "ADAPTER-CONFIG", "MODEL-REVISION-EVIDENCE"):
            raise ValueError("duplicate artifact ID or invalid artifact role")
        if not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"]):
            raise ValueError("invalid adapter evidence digest")
        seen.add(ident)
        roles.add(item["role"])
    if roles != {"ADAPTER-CODE", "ADAPTER-CONFIG", "MODEL-REVISION-EVIDENCE"}:
        raise ValueError("adapter manifest must describe code, config and model revision evidence")
    return manifest


def prepare(plan_raw, benchmark_raw, surface_raw, specification_raw, manifest_raw):
    plan = parse_json(plan_raw)
    if not isinstance(plan, dict) or plan.get("protocol_id") != PROTOCOL:
        raise ValueError("unsupported trial protocol")
    for key in ("trial_id", "leu_id", "model_family", "model_id", "model_revision",
                "adapter_id", "adapter_revision", "preregistration_id"):
        identifier(plan[key], key)
    if plan["execution_kind"] not in ("MODEL-ATTESTED", "SYNTHETIC-CONFORMANCE"):
        raise ValueError("invalid execution kind")
    if not isinstance(plan["model_config"], dict) or not plan["model_config"]:
        raise ValueError("model_config must be nonempty object")
    timeout = plan["timeout_seconds"]
    if type(timeout) not in (int, float) or not 0 < timeout <= 3600:
        raise ValueError("invalid timeout_seconds")
    if plan["channel_scope"] != "TEXT-DECODER-ONLY" or plan["benchmark_role"] != "PUBLIC-DEVELOPMENT":
        raise ValueError("only public development text decoder trials supported")
    for key, raw in (("benchmark_sha256", benchmark_raw), ("surface_sha256", surface_raw),
                     ("specification_sha256", specification_raw)):
        if plan[key] != digest(raw):
            raise ValueError(f"{key}: exact-byte digest mismatch")
    check_manifest(manifest_raw, plan)
    benchmark = parse_json(benchmark_raw)
    if (not isinstance(benchmark, dict) or benchmark.get("benchmark_role") != "PUBLIC-DEVELOPMENT"
            or benchmark.get("family") != "KNOWN" or benchmark.get("spec_version") != SPEC_VERSION
            or benchmark.get("split_id") != "public-development"
            or type(benchmark.get("seed")) is not int
            or "seed_commitment_sha256" not in benchmark
            or benchmark["seed_commitment_sha256"] is not None):
        raise ValueError("only public-development KNOWN benchmark supported; hidden data prohibited")
    for key in ("generator", "generator_id", "generator_version"):
        identifier(benchmark.get(key), key)
    if benchmark["generator"] != f'{benchmark["generator_id"]}/{benchmark["generator_version"]}':
        raise ValueError("inconsistent benchmark generator identity")
    if benchmark.get("content_sha256") != sha256_json({k: v for k, v in benchmark.items() if k != "content_sha256"}):
        raise ValueError("benchmark content digest mismatch")
    errors = validate_benchmark(benchmark)
    if errors:
        raise ValueError("; ".join(errors))
    items = {}
    for item in benchmark["items"]:
        ident = identifier(item["id"], "item_id")
        if item.get("family") != "KNOWN":
            raise ValueError("item family mismatch")
        if not isinstance(item.get("text_surface"), str):
            raise ValueError("benchmark item text_surface required")
        check_cmr(item["cmr"])
        items[ident] = item["cmr"]
    surface_doc = parse_json(surface_raw)
    if (not isinstance(surface_doc, dict) or surface_doc.get("schema") != "sfm-avle-decoder-surfaces/v1"
            or surface_doc.get("leu_id") != plan["leu_id"] or surface_doc.get("benchmark_sha256") != digest(benchmark_raw)
            or not isinstance(surface_doc.get("items"), list)):
        raise ValueError("invalid surface bundle or binding")
    surfaces = {}
    for row in surface_doc["items"]:
        if not isinstance(row, dict) or set(row) != {"item_id", "surface"}:
            raise ValueError("surface row must contain exactly item_id and surface")
        ident = identifier(row["item_id"], "item_id")
        if ident in surfaces:
            raise ValueError("duplicate surface item")
        surfaces[ident] = identifier(row["surface"], "surface")
    if set(surfaces) != set(items):
        raise ValueError("surface item set does not match benchmark")
    specification = identifier(specification_raw.decode("utf-8"), "specification")
    return plan, items, surfaces, specification


def request_for(surface, specification):
    # Never send item ID, benchmark metadata, gold, or expected output.
    return {"schema": "sfm-avle-decoder-request/v1", "task": "decode the surface into CMR",
            "language_specification": specification, "surface": surface}


def judge(raw, gold):
    """Strict canonical CMR JSON equality; no semantic proof or fuzzy matching."""
    try:
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("response exceeds size contract")
        obj = parse_json(raw)
        if not isinstance(obj, dict):
            raise ValueError("response must be an object")
        if obj == {"status": "abstain"}:
            return "ABSTAIN", None
        if set(obj) != {"status", "cmr"} or obj["status"] != "ok":
            raise ValueError("invalid response envelope")
        cmr = obj["cmr"]
        check_cmr(cmr)
        # Compare canonical JSON bytes, avoiding Python's bool/int equality.
        same = canonical_json(canonicalize(cmr)) == canonical_json(canonicalize(gold))
        return ("EXACT-MATCH" if same else "NONMATCH"), cmr
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
        return "INVALID-RESPONSE", None


def execution_identity():
    root = Path(__file__).resolve().parents[2]
    source = root / "reference/sfm_avle_ref"
    if not (source / "decoder_trial.py").is_file() or not (root / "reference/pyproject.toml").is_file():
        raise ValueError("reference source checkout or complete source bundle required")
    for directory in ("schemas", "profiles"):
        if not any((root / "reference" / directory).glob("*.json")):
            raise ValueError("incomplete reference source bundle")
    commit, dirty = None, None
    try:
        top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=root,
                                      stderr=subprocess.DEVNULL, text=True).strip()
        if Path(top).resolve() == root.resolve():
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root,
                                             stderr=subprocess.DEVNULL, text=True).strip()
            dirty = bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"],
                                                 cwd=root, stderr=subprocess.DEVNULL, text=True).strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    return {"execution_commit": commit, "tracked_checkout_dirty": dirty,
            "reference_source_sha256": implementation_source_sha256(root),
            "python": platform.python_version(), "python_implementation": platform.python_implementation(),
            "platform": platform.platform(), "machine": platform.machine(),
            "github_run_id": os.environ.get("GITHUB_RUN_ID"),
            "github_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "github_sha": os.environ.get("GITHUB_SHA")}


def run(plan_raw, benchmark_raw, surface_raw, specification_raw, adapter, *, manifest_raw, diagnostics_parser=None, expected_reference_sha256=None,
        stop_on_infrastructure_error=False, minimum_gap_seconds=0, diagnostic_validator=None):
    plan, golds, surfaces, specification = prepare(plan_raw, benchmark_raw, surface_raw, specification_raw, manifest_raw)
    manifest = check_manifest(manifest_raw, plan)
    identity = execution_identity()
    if expected_reference_sha256 is not None and identity["reference_source_sha256"] != expected_reference_sha256:
        raise ValueError("prepared reference source digest mismatch before adapter launch")
    if not isinstance(adapter, (tuple, list)) or not adapter or any(not isinstance(a, str) or not a for a in adapter):
        raise ValueError("explicit adapter argv required")
    if type(minimum_gap_seconds) not in (int, float) or not 0 <= minimum_gap_seconds <= 60:
        raise ValueError("invalid inter-request gap")
    rows = []
    for ident in sorted(golds):
        if rows and minimum_gap_seconds:
            time.sleep(minimum_gap_seconds)
        req = request_for(surfaces[ident], specification)
        request_bytes = (canonical_json(req) + "\n").encode("utf-8")
        start = time.monotonic()
        response = None
        stderr = None
        returncode = None
        try:
            proc = subprocess.run(adapter, input=request_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  timeout=plan["timeout_seconds"], check=False, shell=False)
            returncode = proc.returncode
            response, stderr = proc.stdout, proc.stderr
            if returncode != 0:
                status, cmr = "ADAPTER-ERROR", None
            else:
                status, cmr = judge(response, golds[ident])
        except subprocess.TimeoutExpired as exc:
            status, cmr = "TIMEOUT", None
            response, stderr = exc.stdout, exc.stderr
        except OSError as exc:
            status, cmr = "ADAPTER-ERROR", None
            stderr = str(exc).encode("utf-8", errors="replace")
        rows.append({"item_id": ident, "request_sha256": digest(request_bytes),
                     "surface": surfaces[ident], "gold": golds[ident], "status": status,
                     "decoded_cmr": cmr, "returncode": returncode,
                     "stdout_sha256": digest(response) if response is not None else None,
                     "stdout_bytes": len(response) if response is not None else None,
                     "stdout_hex": response.hex() if response is not None and len(response) <= MAX_RESPONSE_BYTES else None,
                     "stderr_sha256": digest(stderr) if stderr is not None else None,
                     "stderr_bytes": len(stderr) if stderr is not None else None,
                     "elapsed_seconds": time.monotonic() - start})
        if diagnostics_parser is not None:
            rows[-1]["adapter_diagnostic"] = diagnostics_parser(stderr, status)
        if diagnostic_validator is not None:
            try:
                diagnostic_validator(rows[-1])
            except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
                rows[-1]["diagnostic_contract_failure"] = True
                break
        if stop_on_infrastructure_error and status in ("TIMEOUT", "ADAPTER-ERROR"):
            break
    counts = {s: sum(r["status"] == s for r in rows) for s in
              ("EXACT-MATCH", "NONMATCH", "ABSTAIN", "INVALID-RESPONSE", "TIMEOUT", "ADAPTER-ERROR")}
    complete = (len(rows) == len(golds) and counts["TIMEOUT"] == counts["ADAPTER-ERROR"] == 0
                and not any(row.get("diagnostic_contract_failure") for row in rows))
    if execution_identity() != identity:
        raise ValueError("reference execution identity changed during trial")
    return {"protocol_id": PROTOCOL, "reference_version": __version__,
            "runner_sha256": digest(Path(__file__).read_bytes()),
            "reference_spec_version": SPEC_VERSION, "plan_sha256": digest(plan_raw),
            "plan": plan, "execution_environment": identity,
            "reference_source_sha256": identity["reference_source_sha256"],
            "input_sha256": {"plan": digest(plan_raw), "benchmark": digest(benchmark_raw),
                             "surfaces": digest(surface_raw), "specification": digest(specification_raw),
                             "adapter_manifest": digest(manifest_raw)},
            "adapter_manifest": manifest, "adapter_manifest_sha256": digest(manifest_raw),
            "adapter_argv_sha256": sha256_json(list(adapter)), "adapter_identity_status": "CALLER-ATTESTED-NOT-VERIFIED",
            "adapter_artifact_verification": "DECLARED-DIGESTS-NOT-CHECKED-AGAINST-ARTIFACT-BYTES",
            "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
            "metric_scope": "C1 exact-recovery component; decoder only; no canonical channel/profile score",
            "status": "COMPUTED" if complete else "NOT-ASSESSABLE",
            "exact_recovery_rate": counts["EXACT-MATCH"] / len(rows) if complete else None,
            "counts": counts, "n_planned": len(golds), "rows": rows,
            "limitations": ["No proof checker, independent gold audit, model identity verification or process isolation",
                            "No retries; adapter infrastructure errors invalidate complete rate",
                            "Abstention and invalid model responses count as zero on successful transport",
                            "No inference, full C1, CVL promotion or certification"]}


def preflight_report(path):
    """Probe same-directory publication before invoking an external decoder."""
    if path.exists() or path.is_symlink():
        raise ValueError("output already exists; use a fresh report path for each trial")
    # Private temporary directory under the destination parent, same filesystem.
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".decoder-preflight-") as directory:
        probe = Path(directory) / "probe.json"
        publish_report(probe, {"preflight": True})
    # A concurrent writer can still create the actual destination after preflight.


def publish_report(path, report):
    # Serialize before touching any destination. Same-directory hard link atomically
    # publishes a complete file and fails if a previous report already exists.
    payload = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2,
                          allow_nan=False) + "\n").encode("utf-8")
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".decoder-trial-", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("plan", "benchmark", "surfaces", "specification", "adapter-manifest", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--adapter", nargs=argparse.REMAINDER, required=True,
                        help="trusted executable and arguments; must be last")
    args = parser.parse_args(argv)
    try:
        inputs = [args.plan, args.benchmark, args.surfaces, args.specification, args.adapter_manifest]
        if args.output.exists() or args.output.is_symlink():
            raise ValueError("output already exists; use a fresh report path for each trial")
        if args.output.resolve() in {p.resolve() for p in inputs}:
            raise ValueError("output must not overwrite trial inputs")
        preflight_report(args.output)
        report = run(*(p.read_bytes() for p in inputs[:4]), args.adapter,
                     manifest_raw=inputs[4].read_bytes())
        publish_report(args.output, report)
    except (ValueError, OSError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        parser.error(str(exc))
    return 0 if report["status"] == "COMPUTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
