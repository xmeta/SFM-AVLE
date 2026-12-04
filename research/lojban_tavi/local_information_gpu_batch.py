"""Bounded continuation supervisor journal for the existing SHA-256 checkpoints.

No retry, no model execution. A caller must retain the external chain pin and
apply a finite external supervisor: cooperative limits cannot bound blocked I/O.
An intent without a checkpoint event is unresolved, not a verified byte count.
"""
import argparse
import hashlib
import os
from pathlib import Path
import time

from . import local_information_gpu_digest as digest
from . import local_information_gpu_resume as r

MAX_UNIT = 16 * 1024**2
MAX_UNITS = 16
MIN_AVAILABLE_KIB = 2 * 1024**2


def available_kib():
    with Path("/proc/meminfo").open("rt", encoding="ascii") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])
    raise ValueError("memory observation unavailable")


def run_batch(source, checkpoints, output, *, sha256, size, expected_chain,
              unit_bytes=MAX_UNIT, units=MAX_UNITS, budget_seconds=45):
    r.require(type(unit_bytes) is int and 0 < unit_bytes <= MAX_UNIT and
              type(units) is int and 0 < units <= MAX_UNITS, "finite unit limits")
    r.require(type(budget_seconds) is int and 1 <= budget_seconds <= 45, "cooperative budget")
    r.require(type(size) is int and size > 0 and isinstance(sha256, str) and r.HEX.fullmatch(sha256),
              "external source pins")
    r.require(isinstance(expected_chain, str) and (expected_chain == "" or r.HEX.fullmatch(expected_chain)),
              "external chain pin")
    source, checkpoints, output = map(Path, (source, checkpoints, output))
    for path in (source, checkpoints, output):
        r.reject_symlink_root(path)
    r.require(not output.exists() and not output.resolve().is_relative_to(checkpoints.resolve()) and
              output.resolve() != source.resolve(), "exclusive journal location")
    f, fp = r.open_regular(source)
    with f:
        r.require(fp["st_size"] == size, "source size")
        r.unchanged(source, f, fp)
    started = time.monotonic()
    chain = expected_chain
    completed = 0
    confirmed = 0
    final = None
    with output.open("xb") as out:
        def emit(value):
            out.write(r.encoded(value))
            out.flush()
            os.fsync(out.fileno())
        emit({"event": "CONTRACT", "source_bytes": size, "source_sha256": sha256,
              "initial_chain": chain, "unit_bytes": unit_bytes, "units": units,
              "byte_cap": unit_bytes * units, "budget_seconds": budget_seconds,
              "min_available_kib": MIN_AVAILABLE_KIB, "retry": False})
        status = "UNIT-LIMIT"
        for i in range(units):
            try:
                mem = available_kib()
            except Exception:
                status = "RESOURCE-OBSERVATION-BLOCKED"
                break
            if mem < MIN_AVAILABLE_KIB or time.monotonic()-started >= budget_seconds:
                status = "RESOURCE-OR-DEADLINE-BLOCKED"
                break
            emit({"event": "INTENT", "unit": i, "expected_chain": chain, "available_kib": mem})
            try:
                value = digest.advance(source, checkpoints, expected_chain=chain,
                                       chunk_bytes=unit_bytes, expected_sha256=sha256)
                r.require(value["source"]["size"] == size and
                          0 <= value["end"]-value["start"] <= unit_bytes, "unit result")
            except Exception as exc:
                emit({"event": "FAILURE", "unit": i, "type": type(exc).__name__, "retry": False})
                status = "BLOCKED"
                break
            # Calling advance on an already complete chain performs no payload read.
            if value["chain"] != chain:
                completed += 1
                confirmed += value["end"] - value["start"]
            chain = value["chain"]
            final = value["final_sha256"]
            emit({"event": "CHECKPOINT", "unit": i, "start": value["start"], "end": value["end"],
                  "chain": chain, "chunk_sha256": value["chunk_sha256"], "final_sha256": final,
                  "elapsed_seconds": time.monotonic()-started})
            if final is not None:
                status = "FULL-PIN-MATCH"
                break
        result = {"event": "END", "status": status, "confirmed_new_bytes": confirmed,
                  "completed_new_units": completed, "final_chain": chain, "final_sha256": final,
                  "elapsed_seconds": time.monotonic()-started, "startup_authorized": False,
                  "evaluation_posts": 0}
        emit(result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "checkpoints", "output"):
        p.add_argument("--"+key, required=True, type=Path)
    for key in ("sha256", "expected-chain"):
        p.add_argument("--"+key, required=True)
    p.add_argument("--size", type=int, required=True)
    p.add_argument("--unit-bytes", type=int, default=MAX_UNIT)
    p.add_argument("--units", type=int, default=MAX_UNITS)
    p.add_argument("--budget-seconds", type=int, default=45)
    a = p.parse_args()
    result = run_batch(**vars(a))
    print(r.encoded(result).decode(), end="")
    return 2 if "BLOCKED" in result["status"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
