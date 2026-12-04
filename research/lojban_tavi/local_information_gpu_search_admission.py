"""Read-only E1 search and relocation-surface admission.

Rebind the fixed offline contract and the authenticated partial layout.
The new observations are necessary-condition evidence, never a runtime
loader result. No target execution, copy, payload rehash or network.
Use an external wall-clock supervisor for the entire invocation.
"""
import argparse
from collections import Counter
from pathlib import Path

from . import local_information_gpu_flat_admission as flat
from . import local_information_gpu_host_search as host
from . import local_information_gpu_missing_dependencies as missing
from . import local_information_gpu_relocation_surface as surface

r = flat.r


def validate_required_staged_edges(prior, local, host_names, adjacency):
    """A proposed graph must cover every observed edge of its staged consumers."""
    staged = set(prior["partial_flat"]["verified_names"])
    consumers = set(local) & staged
    expected = {}
    for consumer in consumers:
        for edge in adjacency[consumer]:
            name = edge["needed"]
            key = (consumer, name)
            r.require(key not in expected, "duplicate proposed staged edge")
            r.require(name in local or name in host_names, "unknown proposed staged dependency")
            expected[key] = ("LOCAL-STAGED-CANDIDATE" if name in staged else "LOCAL-NOT-PLACED") if name in local else "HOST-PROPOSED-NONISOLATED"
    observed = {}
    for edge in prior["actual_flat_direct_dependency_rows"]:
        if edge["consumer"] in consumers:
            key = (edge["consumer"], edge["needed"])
            r.require(key not in observed, "duplicate observed staged edge")
            observed[key] = edge["status"]
    r.require(expected == observed, "proposed/actual staged dependency mismatch")


def combine(prior, host_observation, missing_observation, relocations):
    """Keep the old direct-symbol and startup gates; refine only evidence."""
    r.require(prior["schema"] == "E1-PARTIAL-FLAT-ADMISSION/1"
              and prior["status"] == "BLOCKED" and prior["partial_flat_only"] is True,
              "partial admission boundary")
    r.require(all(prior[k] is False for k in
                  ("physical_isolation_verified", "model_independent_placement_verified",
                   "actual_target_gguf_metadata_verified", "actual_loader_verified",
                   "actual_cuda_abi_verified", "actual_runtime_identity_verified",
                   "actual_stability_verified", "readiness_verified", "startup_authorized",
                   "evaluation_posts_authorized"))
              and prior["fixed_gguf_contract_bound"] is True
              and prior["gpu_startup_count"] == prior["evaluation_posts"] == 0
              and prior["actual_server_context_equivalence"] is None
              and prior["actual_observed_cost"] is None
              and prior["frontier_status"] == "INCOMPLETE"
              and prior["fidelity_constrained_front"] is None
              and prior["descriptive_front"] is None
              and prior["offline_blockers"], "prior execution/scientific boundary")
    for row, schema in ((host_observation, "E1-HOST-SEARCH-OBSERVATION/1"),
                        (missing_observation, "E1-MISSING-DEPENDENCIES/1"),
                        (relocations, "E1-RELOCATION-SURFACE/1")):
        r.require(row["schema"] == schema and row["actual_loader_verified"] is False
                  and row["abi_verified"] is False and row["startup_authorized"] is False
                  and row["evaluation_posts"] == 0, "observation boundary")
    r.require(host_observation["fallback_credit"] is False
              and host_observation["search_precedence_verified"] is False
              and missing_observation["actual_flat_placement_verified"] is False
              and missing_observation["direct_closure_verified"] is False
              and relocations["relocation_applied"] is False
              and relocations["symbol_resolution_verified"] is False, "no gate credit")
    staged = prior["partial_flat"]["verified_names"]
    r.require(missing_observation["inventory_sha256"] == prior["layout_inventory_sha256"]
              and missing_observation["provider_sha256"] == prior["provider_record_sha256"]
              and missing_observation["staged_names"] == staged, "missing graph binding")
    rows = relocations["rows"]
    r.require([x["name"] for x in rows] == staged and relocations["observed_file_count"] == len(staged)
              and len(set(staged)) == len(staged), "actual relocation census")
    hosts = {x["name"]: x for x in host_observation["providers"]}
    r.require(len(hosts) == len(host_observation["providers"])
              and set(hosts) == host.loader.HOST_NAMES, "host observation census")
    candidates = {x["name"]: x for x in missing_observation["rows"]}
    local_names = set(missing_observation["required_local_names"])
    required_hosts = set(missing_observation["required_host_names"])
    r.require(len(local_names) == len(missing_observation["required_local_names"])
              and len(required_hosts) == len(missing_observation["required_host_names"])
              and "llama-server" in local_names and not local_names & required_hosts
              and required_hosts <= set(hosts)
              and set(missing_observation["missing_names"]) == local_names-set(staged),
              "required dependency census")
    r.require(set(candidates) == set(missing_observation["missing_names"])
              and len(candidates) == len(missing_observation["rows"])
              and not set(candidates) & set(staged), "missing candidate census")
    for edge in prior["actual_flat_direct_dependency_rows"]:
        if edge["consumer"] in local_names & set(staged):
            need, status = edge["needed"], edge["status"]
            r.require((status == "LOCAL-NOT-PLACED" and need in candidates)
                      or (status == "LOCAL-STAGED-CANDIDATE" and need in local_names & set(staged))
                      or (status == "HOST-PROPOSED-NONISOLATED" and need in required_hosts),
                      "required actual staged dependency omitted or unverified")
    edges = []
    for old in prior["actual_flat_direct_dependency_rows"]:
        evidence = "UNCHANGED-UNVERIFIED"
        name = old["needed"]
        if old["status"] == "HOST-PROPOSED-NONISOLATED":
            h = hosts.get(name)
            if h and h["cache_entry_count"] == len(h["entries"]) == 1 and h["entries"][0]["alias_status"] == "PINNED-CANONICAL-ALIAS":
                evidence = "SINGLE-CACHE-ALIAS-OBSERVED-NONISOLATED"
            else:
                evidence = "HOST-CACHE-SELECTION-UNVERIFIED"
        elif old["status"] == "LOCAL-NOT-PLACED":
            if name in candidates and candidates[name]["pin_match"] is True:
                evidence = ("AUTHENTICATED-MISSING-OVER-FILE-CAP"
                            if name in missing_observation["missing_over_file_cap"] else
                            "AUTHENTICATED-MISSING")
        elif old["status"] == "LOCAL-STAGED-CANDIDATE":
            evidence = "STAGED-STATIC-CANDIDATE-ONLY"
        edges.append({**old, "additional_search_evidence": evidence})
    servers = [x for x in rows if x["name"] == "llama-server"]
    interpreter = (len(servers) == 1 and servers[0]["interpreter"] == "FIXED-X86-64-ALIAS"
                   and host_observation["interpreter"]["alias_status"] == "PINNED-CANONICAL-ALIAS"
                   and host_observation["interpreter"]["canonical_stat_matched"] is True
                   and host_observation["interpreter"]["provider_id"] == hosts["ld-linux-x86-64.so.2"]["provider_id"])
    distinct = {}
    for row in rows:
        content = row["content_sha256"]
        normalized = {k: v for k, v in row.items() if k != "name"}
        r.require(content not in distinct or distinct[content] == normalized, "same-content surface discrepancy")
        distinct[content] = normalized
    r.require(relocations["distinct_content_count"] == len(distinct), "content census")
    def totals(items):
        return {k: sum(x[k] for x in items) for k in
                ("rela_count", "undefined_referenced_symbols", "versioned_undefined_referenced_symbols",
                 "unversioned_undefined_referenced_symbols", "weak_undefined_referenced_symbols")}
    return {**prior, "schema": "E1-SEARCH-ADMISSION/1",
            "host_search": host_observation, "missing_server_dependencies": missing_observation,
            "relocation_surface": relocations,
            "actual_flat_search_edges": edges,
            "actual_flat_search_evidence_counts": dict(Counter(x["additional_search_evidence"] for x in edges)),
            "interpreter_alias_consistent_at_observation": interpreter,
            "relocation_surface_file_totals": totals(rows),
            "relocation_surface_distinct_content_totals": totals(list(distinct.values())),
            "new_elf_metadata_read_bytes": (host_observation["elf_logical_read_bytes"]
                                            + missing_observation["total_elf_metadata_bytes"]
                                            + relocations["logical_read_bytes"]),
            "new_payload_bytes_written": 0, "new_archive_payload_read_bytes": 0,
            "additional_copy_authorized": False,
            "resource_observation_reused": True,
            "observations_atomic": False, "actual_search_precedence_verified": False,
            "actual_relocation_verified": False, "actual_loader_verified": False,
            "startup_authorized": False, "evaluation_posts_authorized": False}


def evaluate(config):
    r.require(set(config) == {"flat_admission", "prior_admission_sha256", "host_inventory"}, "search admission config")
    cfg = flat.a.pinned(config["flat_admission"])
    placement = flat.a.pinned(cfg["placement"])
    inventory = flat.a.pinned(placement["inventory"])
    provider = flat.a.pinned(placement["provider"])
    h = config["host_inventory"]
    r.require(h["sha256"] == provider["host_inventory_sha256"], "host inventory binding")
    prior = flat.evaluate(cfg)
    r.require(r.digest(r.encoded(prior)) == config["prior_admission_sha256"], "prior admission pin")
    stage_root = Path(cfg["stage"]["root"])
    stage_report, _ = flat.a.old.pinned_record(stage_root/"evidence/report.json", cfg["stage"]["report_sha256"])
    host_result = host.observe(Path(h["path"]), inventory_sha256=h["sha256"])
    r.require(host_result["inventory_sha256"] == h["sha256"], "host observation binding")
    i, p = placement["inventory"], placement["provider"]
    missing_names, local_names, host_names, adjacency = missing.missing_graph(
        inventory, provider, i["sha256"], prior["partial_flat"]["verified_names"])
    validate_required_staged_edges(prior, local_names, host_names, adjacency)
    missing_result = missing.observe(Path(i["path"]), i["sha256"], Path(p["path"]), p["sha256"],
                                     prior["partial_flat"]["verified_names"])
    r.require(missing_result["missing_names"] == missing_names
              and set(missing_result["required_local_names"]) == local_names
              and set(missing_result["required_host_names"]) == host_names,
              "missing graph observation mismatch")
    relocations = surface.observe(stage_root, stage_report, inventory["expected"])
    # Recheck journal and stat continuity after the additional metadata reads.
    # This does not rehash a staged payload or make the observations atomic.
    current = flat.stage.validate_stage(Path(i["path"]), i["sha256"], stage_root, cfg["stage"]["report_sha256"])
    r.require(current == prior["partial_flat"], "stage continuity")
    result = combine(prior, host_result, missing_result, relocations)
    result["staged_names_bound_to_validated_stage"] = True
    result["prior_admission_sha256"] = config["prior_admission_sha256"]
    result["host_inventory_sha256"] = h["sha256"]
    result["input_config_sha256"] = r.digest(r.encoded(config))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--config", type=Path, required=True)
    cli.add_argument("--config-sha256", required=True)
    args = cli.parse_args()
    try:
        cfg, _ = flat.a.old.pinned_record(args.config, args.config_sha256)
        result = evaluate(cfg)
        result["external_config_sha256"] = args.config_sha256
        raw = r.encoded(result)
        flat.p.pub.privacy_scan("search-admission.json", raw)
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        raw = r.encoded({"schema": "E1-SEARCH-ADMISSION-FAILURE/1", "status": "BLOCKED",
                         "failure_type": type(exc).__name__, "startup_authorized": False,
                         "evaluation_posts": 0})
    print(raw.decode(), end="")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
