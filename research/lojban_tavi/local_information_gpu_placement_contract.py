"""Finite E1 whole-layout dry-run contract. This module cannot transfer bytes.

The old per-file/lifetime limits stay in force. The arithmetic for a possible
future, separately reviewed and authorized protocol is not a grant to create
another target or reuse the old root. No file is opened for writing here.
"""
from collections import defaultdict
from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_kernel_prefix as prefix
from . import local_information_gpu_flat_stage as stage

r = layout.r
UNIT = prefix.UNIT
UNITS = 4
DEADLINE = 20
RESERVE = 512*UNIT


def chunks(n):
    r.require(type(n) is int and 0 < n <= layout.MODEL_BYTES, "payload size")
    return (n+UNIT-1)//UNIT


def file_plan(name, pin, prior_bytes, staged):
    layout.pin(pin)
    n = pin["bytes"]
    r.require(type(prior_bytes) is int and 0 <= prior_bytes <= n
              and type(staged) is bool, "prior bytes")
    units = chunks(n)
    calls = (units+UNITS-1)//UNITS
    return {"name": name, "pin": pin, "prior_confirmed_bytes_separate": prior_bytes,
            "prior_in_partial_flat": staged, "fresh_target_confirmed_bytes": 0,
            "future_chunk_count": units, "future_copy_calls_minimum": calls,
            "future_whole_hash_calls_minimum": calls,
            "future_copy_and_range_readback_logical_bytes": 4*n,
            "future_separate_source_target_hash_logical_bytes": 2*n,
            "future_total_logical_bytes": 6*n,
            "current_transfer_authorized": False}


def plan(inv, prior):
    expected = inv["expected"]
    r.require(inv["schema"] == "E1-FINAL-LAYOUT/1"
              and layout.historical_inventory_matches(expected), "historical inventory")
    p = prior["partial_flat"]
    names = p["verified_names"]
    r.require(prior["status"] == "BLOCKED" and p["current_stat_continuity_verified"] is True
              and p["historical_whole_file_target_sha256_verified"] is True
              and p["full_flat_isolation_verified"] is False
              and p["physical_block_independence_verified"] is False
              and p["current_payload_rehashed"] is False
              and len(names) == len(set(names)) == p["verified_count"]
              and set(names) <= set(expected), "validated partial flat")
    old_total = sum(expected[n]["bytes"] for n in names)
    runtime = sum(v["bytes"] for v in expected.values())
    r.require(old_total == p["verified_bytes"] and runtime-old_total == p["remaining_runtime_bytes"],
              "partial byte census")
    bp, mp = prior["prefixes"]["backend"], prior["prefixes"]["model"]
    for entry, pin in ((bp, expected["libggml-cuda.so"]),
                       (mp, {"sha256": r.MODEL_PIN, "bytes": layout.MODEL_BYTES})):
        r.require(entry["source_bytes"] == pin["bytes"] and entry["source_sha256"] == pin["sha256"]
                  and entry["historical_reread_verified"] is True
                  and entry["current_stat_continuity_verified"] is True
                  and entry["current_payload_reread_performed"] is False
                  and entry["whole_file_sha256"] is None
                  and entry["independent_full_file_verified"] is False
                  and entry["unconfirmed_target_bytes"] == 0
                  and 0 < entry["prefix_bytes"] <= prefix.MAX_PREFIX
                  and entry["prefix_bytes"]+entry["remaining_source_bytes"] == pin["bytes"],
                  "separate prefix evidence")
    r.require(bp["prefix_bytes"] == prefix.MAX_PREFIX and "libggml-cuda.so" not in names,
              "backend lifetime cap/nonadditivity")
    rows = [file_plan(n, pin, pin["bytes"] if n in names else
                      bp["prefix_bytes"] if n == "libggml-cuda.so" else 0, n in names)
            for n, pin in sorted(expected.items())]
    rows.append(file_plan("model", {"sha256": r.MODEL_PIN, "bytes": layout.MODEL_BYTES},
                          mp["prefix_bytes"], False))
    by_content = defaultdict(list)
    for name, pin in expected.items():
        by_content[pin["sha256"]].append((name, pin["bytes"]))
    alias_groups = []
    for pin, values in sorted(by_content.items()):
        r.require(len({v[1] for v in values}) == 1, "content digest size conflict")
        if len(values) > 1:
            alias_groups.append({"content_sha256": pin, "names": sorted(v[0] for v in values),
                                 "each_bytes": values[0][1], "separate_regular_inodes_required": True,
                                 "deduplication_credit_bytes": 0})
    total = runtime+layout.MODEL_BYTES
    remaining = sorted(set(expected)-set(names))
    small = [n for n in remaining if expected[n]["bytes"] <= stage.MAX_FILE]
    too_large = [n for n in remaining if expected[n]["bytes"] > stage.MAX_FILE]
    return {"schema": "E1-WHOLE-PLACEMENT-DRY-RUN/1", "status": "BLOCKED",
            "inventory_sha256": prior["layout_inventory_sha256"],
            "partial_stage_sha256": p["report_sha256"],
            "existing_flat_count": len(names), "existing_flat_bytes": old_total,
            "missing_flat_count": len(remaining), "missing_flat_bytes": runtime-old_total,
            "missing_over_old_file_cap": too_large, "missing_within_old_file_cap": small,
            "missing_within_old_file_cap_bytes": sum(expected[n]["bytes"] for n in small),
            "existing_small_stage_hard_cap": stage.CAP,
            "existing_backend_lifetime_cap": prefix.MAX_PREFIX,
            "existing_backend_remaining_authorized_bytes": 0,
            "existing_model_prefix_bytes": mp["prefix_bytes"],
            "old_flat_restage_permitted": False, "separate_target_cap_bypass_permitted": False,
            "hypothetical_new_layout_files": rows, "alias_groups": alias_groups,
            "fresh_layout_payload_bytes": total, "fresh_layout_confirmed_bytes": 0,
            "fresh_layout_minimum_free_bytes": total+RESERVE,
            "future_chunk_bytes": UNIT, "future_units_per_call_max": UNITS,
            "future_external_wall_seconds_per_call_max": DEADLINE,
            "future_chunk_count": sum(x["future_chunk_count"] for x in rows),
            "future_copy_calls_minimum": sum(x["future_copy_calls_minimum"] for x in rows),
            "future_whole_hash_calls_minimum": sum(x["future_whole_hash_calls_minimum"] for x in rows),
            "future_copy_and_range_readback_logical_bytes": 4*total,
            "future_separate_source_target_hash_logical_bytes": 2*total,
            "future_total_logical_bytes": 6*total,
            "future_journal_requirements": [
                "externally-pinned-plan-and-canonical-source-identity",
                "fresh-private-owned-root-disjoint-from-all-originals",
                "exact-name-census-and-distinct-regular-single-link-nonexec-inodes",
                "exclusive-intent-before-unit-and-fsync-before-commit",
                "source-and-target-range-readback-with-exact-stat-continuity",
                "externally-pinned-contiguous-commit-chain",
                "independent-bounded-source-and-target-whole-sha256-passes",
                "terminal-stop-on-short-io-timeout-digest-stat-resource-or-journal-failure",
                "no-automatic-retry-or-repair-of-unmatched-intent",
                "owned-supervisor-cleanup-and-no-other-process-interference",
                "no-final-publication-until-exact-whole-layout-and-model-pins"],
            "physical_block_independence_verified": False, "vhd_allocation_verified": False,
            "sustained_io_verified": False, "future_protocol_implemented": False,
            "requires_separate_placement_review_and_authorization": True,
            "payload_reads": 0, "payload_writes": 0, "transfer_authorized": False,
            "startup_authorized": False, "evaluation_posts": 0}


def dry_run_journal(file, records, *, payload_limit, logical_io_limit, seconds):
    """Validate a bounded *synthetic* attempt transcript, not real evidence.

    An interrupted/unmatched intent is terminal and its bytes remain unknown.
    Whole-file digest is a separate obligation, never inferred from chunk hashes.
    """
    r.require(type(records) is list and len(records) <= 2*UNITS
              and type(payload_limit) is int and 0 < payload_limit <= UNITS*UNIT
              and type(logical_io_limit) is int and 0 < logical_io_limit <= 4*UNITS*UNIT
              and type(seconds) in (float, int) and 0 <= seconds <= DEADLINE,
              "synthetic invocation bounds")
    n = file["pin"]["bytes"]
    chunks(n)
    confirmed = reserved = 0
    pending = None
    chain = r.digest(r.encoded(file))
    for rec in records:
        r.require(type(rec) is dict, "journal schema")
        if pending is None:
            length = min(UNIT, n-confirmed)
            r.require(length > 0 and type(rec.get("offset")) is int
                      and type(rec.get("length")) is int and rec == {"kind": "intent", "offset": confirmed,
                      "length": length, "previous": chain}, "intent continuity")
            reserved += length
            r.require(reserved <= payload_limit and 4*reserved <= logical_io_limit,
                      "synthetic payload/I/O limit")
            pending = rec
        else:
            r.require(set(rec) == {"kind", "intent_sha256", "end", "source_sha256",
                                  "target_sha256", "io_bytes"} and rec["kind"] == "commit"
                      and rec["intent_sha256"] == r.digest(r.encoded(pending))
                      and type(rec["end"]) is int and rec["end"] == confirmed+pending["length"]
                      and type(rec["io_bytes"]) is int and rec["io_bytes"] == 4*pending["length"]
                      and type(rec["source_sha256"]) is str and r.HEX.fullmatch(rec["source_sha256"])
                      and rec["target_sha256"] == rec["source_sha256"], "commit/readback mismatch")
            confirmed = rec["end"]
            chain = r.digest(r.encoded(rec))
            pending = None
    return {"evidence_kind": "SYNTHETIC-ONLY", "confirmed_prefix_bytes": confirmed,
            "unconfirmed_intent_bytes": 0 if pending is None else pending["length"],
            "remaining_file_bytes": n-confirmed, "logical_io_reserved_bytes": 4*reserved,
            "chain": chain, "terminal_stop": pending is not None or seconds == DEADLINE,
            "whole_file_sha256_verified": False, "real_target_confirmed_bytes": 0,
            "transfer_authorized": False, "startup_authorized": False}
