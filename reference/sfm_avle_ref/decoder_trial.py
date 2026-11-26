"""Public-development, one-direction decoder trials. Not a profile score or certificate."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from pathlib import Path

from . import SPEC_VERSION, __version__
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
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=reject_constant, parse_float=finite_float)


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


def prepare(plan_raw, benchmark_raw, surface_raw, specification_raw):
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
    benchmark = parse_json(benchmark_raw)
    if (not isinstance(benchmark, dict) or benchmark.get("benchmark_role") != "PUBLIC-DEVELOPMENT"
            or benchmark.get("family") != "KNOWN" or benchmark.get("spec_version") != SPEC_VERSION
            or benchmark.get("seed_commitment_sha256") is not None):
        raise ValueError("only public-development KNOWN benchmark supported; hidden data prohibited")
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


def run(plan_raw, benchmark_raw, surface_raw, specification_raw, adapter):
    plan, golds, surfaces, specification = prepare(plan_raw, benchmark_raw, surface_raw, specification_raw)
    if not isinstance(adapter, (tuple, list)) or not adapter or any(not isinstance(a, str) or not a for a in adapter):
        raise ValueError("explicit adapter argv required")
    rows = []
    for ident in sorted(golds):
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
    counts = {s: sum(r["status"] == s for r in rows) for s in
              ("EXACT-MATCH", "NONMATCH", "ABSTAIN", "INVALID-RESPONSE", "TIMEOUT", "ADAPTER-ERROR")}
    complete = counts["TIMEOUT"] == counts["ADAPTER-ERROR"] == 0
    return {"protocol_id": PROTOCOL, "reference_version": __version__,
            "runner_sha256": digest(Path(__file__).read_bytes()),
            "reference_spec_version": SPEC_VERSION, "plan_sha256": digest(plan_raw),
            "plan": plan, "execution_environment": {"python": platform.python_version(), "platform": platform.platform()},
            "adapter_argv_sha256": sha256_json(list(adapter)), "adapter_identity_status": "CALLER-ATTESTED-NOT-VERIFIED",
            "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
            "metric_scope": "C1 exact-recovery component; decoder only; no canonical channel/profile score",
            "status": "COMPUTED" if complete else "NOT-ASSESSABLE",
            "exact_recovery_rate": counts["EXACT-MATCH"] / len(rows) if complete else None,
            "counts": counts, "n_planned": len(golds), "rows": rows,
            "limitations": ["No proof checker, independent gold audit, model identity verification or process isolation",
                            "No retries; adapter infrastructure errors invalidate complete rate",
                            "Abstention and invalid model responses count as zero on successful transport",
                            "No inference, full C1, CVL promotion or certification"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("plan", "benchmark", "surfaces", "specification", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--adapter", nargs=argparse.REMAINDER, required=True,
                        help="trusted executable and arguments; must be last")
    args = parser.parse_args(argv)
    try:
        inputs = [args.plan, args.benchmark, args.surfaces, args.specification]
        if args.output.resolve() in {p.resolve() for p in inputs}:
            raise ValueError("output must not overwrite trial inputs")
        report = run(*(p.read_bytes() for p in inputs), args.adapter)
        args.output.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
                               encoding="utf-8")
    except (ValueError, OSError, KeyError, TypeError, RecursionError, OverflowError) as exc:
        parser.error(str(exc))
    return 0 if report["status"] == "COMPUTED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
