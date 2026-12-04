"""Exact arithmetic for a prospective *clean* restart policy, not a live executor.

Process each file in canonical plan order: copy/readback, then independent
whole SHA, using full four-unit batches except the final batch. On a single
externally acknowledged clean pause, re-read all confirmed source/target
ranges and separately replay the volatile in-progress whole-hash prefix.
Unacknowledged interruption is terminal; no retries, new target or cap bypass.
This is a conditional scheduling envelope, not actual production time/I/O.
"""
import hashlib
import re
import sys
from . import local_information_gpu_durable_admission as prior
from . import local_information_gpu_placement_dependency_gate as gate
from . import local_information_publication as pub

PARENT_PIN = "84895964a8ea740e8d7485cd31d7c32c6b0fc51a1959d75a9dc2940ed145c40b"
UNIT = 1048576
UNITS = 4
SECONDS = 20


def _require(ok):
    if not ok:
        raise ValueError("finite schedule contract mismatch")


def _batches(n):
    _require(type(n) is int and 0 < n <= 2104932768)
    return [min(UNIT * UNITS, n-start) for start in range(0,n,UNIT*UNITS)]


def _envelope(sizes):
    """Enumerate only possible acknowledged batch boundaries, not data.

    Independent maxima of payload and dispatch reservation are safe even if
    attained at different cutpoints. Metadata/journal/control overhead is
    excluded and must receive its own hard budget before implementation.
    """
    _require(type(sizes) is list and 0 < len(sizes) <= 44)
    copied = copy_calls = whole_calls = 0
    extra_bytes = extra_calls = 0
    boundaries = 0
    for n in sizes:
        batches = _batches(n)
        for length in batches:
            copied += length
            copy_calls += 1
            # Clean copy checkpoint, no volatile whole-hash state.
            extra_bytes = max(extra_bytes, 2*copied)
            extra_calls = max(extra_calls, copy_calls)
            boundaries += 1
        hashed = prefix_calls = 0
        for length in batches:
            hashed += length
            whole_calls += 1
            prefix_calls += 1
            # A completed whole digest is pinned in the acknowledgement.
            # An unfinished one is volatile and must be independently replayed.
            volatile = hashed if hashed < n else 0
            replay_calls = prefix_calls if hashed < n else 0
            extra_bytes = max(extra_bytes,2*(copied+volatile))
            extra_calls = max(extra_calls,copy_calls+replay_calls)
            boundaries += 1
    base_calls = copy_calls+whole_calls
    return {"acknowledged_boundaries":boundaries,"payload_bytes":copied,
            "copy_calls":copy_calls,"whole_calls":whole_calls,
            "base_logical_payload_io_bytes":6*copied,
            "one_clean_restart_extra_payload_io_ceiling_bytes":extra_bytes,
            "one_clean_restart_extra_calls_ceiling":extra_calls,
            "one_clean_restart_total_payload_io_ceiling_bytes":6*copied+extra_bytes,
            "one_clean_restart_total_calls_ceiling":base_calls+extra_calls,
            "no_restart_dispatch_window_ceiling_seconds":base_calls*SECONDS,
            "one_clean_restart_dispatch_window_ceiling_seconds":(base_calls+extra_calls)*SECONDS}


def evaluate():
    _require(gate.PINS[9]==PARENT_PIN)
    v9=prior.read_pin("local_information_gpu_e1_progress_v9.json",PARENT_PIN)
    p=v9["admission"]["placement"]
    _require(p["future_chunk_bytes"]==UNIT and p["future_units_per_call_max"]==UNITS
             and p["future_external_wall_seconds_per_call_max"]==SECONDS)
    rows=p["hypothetical_new_layout_files"]
    _require(len(rows)==44 and len({r["name"] for r in rows})==44 and
             rows[-1]["name"]=="model" and
             [r["name"] for r in rows[:-1]]==sorted(r["name"] for r in rows[:-1]))
    sizes=[]
    for row in rows:
        n=row["pin"]["bytes"]
        _require(type(n) is int and 0<n<=2104932768 and
                 type(row["pin"]["sha256"]) is str and
                 re.fullmatch("[0-9a-f]{64}",row["pin"]["sha256"]) is not None)
        units=(n+UNIT-1)//UNIT
        calls=(units+UNITS-1)//UNITS
        _require(row["future_chunk_count"]==units and
                 row["future_copy_calls_minimum"]==row["future_whole_hash_calls_minimum"]==calls
                 and row["future_copy_and_range_readback_logical_bytes"]==4*n
                 and row["future_separate_source_target_hash_logical_bytes"]==2*n
                 and row["future_total_logical_bytes"]==6*n
                 and row["fresh_target_confirmed_bytes"]==0
                 and row["current_transfer_authorized"] is False)
        sizes.append(n)
    result=_envelope(sizes)
    _require(result["payload_bytes"]==p["fresh_layout_payload_bytes"]==3278668160
             and result["copy_calls"]==result["whole_calls"]==811
             and sum((n+UNIT-1)//UNIT for n in sizes)==p["future_chunk_count"]==3147
             and result["base_logical_payload_io_bytes"]==p["future_total_logical_bytes"]==19672008960
             and p["fresh_layout_minimum_free_bytes"]==3815539072
             and p["existing_backend_remaining_authorized_bytes"]==0
             and p["transfer_authorized"] is False)
    gap=v9["admission"]["gguf_metadata_gap"]
    _require(gap["metadata_bytes_beyond_confirmed_prefix"]==688310
             and gap["target_metadata_verified"] is False
             and p["existing_model_prefix_bytes"]==5242880)
    return {"schema":"E1-CONDITIONAL-FINITE-SCHEDULE/1","status":"BLOCKED",
            "plan_sha256":PARENT_PIN,"ordered_sizes_sha256":hashlib.sha256(pub.encoded(sizes)).hexdigest(),
            "object_count":44,"chunks":3147,"unit_bytes":UNIT,"units_per_call":UNITS,
            "external_seconds_per_call":SECONDS,"maximum_clean_restarts_proposed":1,
            "copy_call_payload_io_cap_bytes":4*UNIT*UNITS,
            "hash_or_reauth_call_payload_io_cap_bytes":2*UNIT*UNITS,
            **result,
            "metadata_gap_bytes":688310,"metadata_end_minimum_offset_bytes":5242880+688310,
            "remaining_model_bytes":2104932768-5242880,
            "metadata_gap_coverage_does_not_prove_whole_model":True,
            "external_latest_acknowledgement_required":True,
            "restart_requires_clean_acknowledged_boundary":True,
            "unacknowledged_outcome_is_terminal":True,
            "same_journal_latest_pin_not_a_trust_root":True,
            "actual_external_trust_root_verified":False,
            "metadata_journal_control_io_upper_bound_bytes":None,
            "actual_production_reauth_io_bytes":None,"actual_total_io_upper_bound_bytes":None,
            "actual_total_elapsed_upper_bound_seconds":None,"sustained_io_verified":False,
            "production_executor_implemented":False,"live_transfer_authorized":False,
            "existing_backend_cap_remaining_bytes":0,"new_payload_read_bytes":0,
            "new_payload_write_bytes":0,"runtime_placement_credit":0,
            "gpu_startup_count":0,"evaluation_posts":0}


if __name__ == "__main__":
    try:
        result=evaluate()
        raw=pub.encoded(result)
        pub.privacy_scan("conditional-schedule.json",raw)
    except (OSError,ValueError,KeyError,TypeError):
        raw=pub.encoded({"schema":"E1-CONDITIONAL-FINITE-SCHEDULE-FAILURE/1",
                         "status":"BLOCKED","live_transfer_authorized":False,
                         "gpu_startup_count":0,"evaluation_posts":0})
    sys.stdout.buffer.write(raw)
    raise SystemExit(2)
