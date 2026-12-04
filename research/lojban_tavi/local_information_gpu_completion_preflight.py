"""Offline completion preflight for the immutable E1 experiment.

This binds prior authenticated records and current metadata continuity,
not a transfer, loader, runtime or GPU startup. Output is stdout only.
Run with an external wall-clock supervisor.
"""
import argparse
from collections import deque
from pathlib import Path

from . import local_information_gpu_flat_admission as flat
from . import local_information_gpu_placement_contract as contract
from . import local_information_gpu_search_admission as search
from . import local_information_gpu_symbol_scope as symbols

r = flat.r
a = flat.a
V7 = "b0d9ed3ce744f370edae110371b5dda86039d7947bacc2656abf1b149ac57f1c"
V8 = "440fe2b0bdc2ae28e5c8d3b64adcd626607dde537e2f85aee618cd56864a7c33"
HERE = Path(__file__).parent
ROOTS = ("llama-server", "libggml-cuda.so")


def dependency_plan(expected, pair, evidence, staged, host_rows):
    """Exact-name BFS for the pinned two-root candidate graph, not ld.so.

    Reject competing provider identities across roots, conflicting scope or
    actual staged edge evidence (the latter is checked by evaluate).
    """
    r.require([g["root_id"] for g in pair["graphs"]] == list(ROOTS), "paired roots")
    host = {x["name"]: x for x in host_rows}
    r.require(len(host) == len(host_rows) and set(host) == flat.p.loader.HOST_NAMES, "host census")
    r.require(not set(expected) & set(host), "local/host name collision")
    roots, identities, ordered = [], {}, []
    for g in pair["graphs"]:
        nodes = {x["id"]: x for x in g["nodes"]}
        r.require(len(nodes) == len(g["nodes"]) <= 128 and g["root_id"] in nodes, "node census")
        by_name = {}
        for i, n in nodes.items():
            name = n["filename"]
            r.require(flat.p.loader.safe(name) and name not in by_name, "ambiguous filename")
            by_name[name] = i
            local = n["provider_class"] == "EXPLICIT-LOCAL-CANDIDATE"
            ev = evidence[i]
            r.require(n["metadata_sha256"] == ev["proposed_metadata_sha256"], "metadata pin")
            if local:
                r.require(i == name and name in expected and ev["content_pin"] == expected[name],
                          "local pin/name")
                key = ("LOCAL", expected[name]["sha256"], i)
            else:
                r.require(n["provider_class"] == "WSL-HOST-SYSTEM" and name in host
                          and ev["kind"] == "HOST-NONISOLATED"
                          and host[name]["provider_id"] == i, "host pin/name")
                key = ("HOST-NONISOLATED", n["metadata_sha256"], i)
            r.require(name not in identities or identities[name] == key, "cross-root provider collision")
            identities[name] = key
        adj = {i: [] for i in nodes}
        seen_edges = set()
        for e in g["edges"]:
            c, p, need = e["consumer"], e["provider"], e["needed"]
            r.require(c in nodes and p in nodes and by_name.get(need) == p
                      and e["status"] == "CANDIDATE" and e["inherited_rpath"] is False,
                      "unresolved or ambiguous edge")
            local = nodes[p]["provider_class"] == "EXPLICIT-LOCAL-CANDIDATE"
            r.require(e["search"] == ("ORIGIN" if local else "EXPLICIT-HOST")
                      and (not local or nodes[c]["provider_class"] == "EXPLICIT-LOCAL-CANDIDATE"),
                      "unsupported search policy")
            r.require((c, need) not in seen_edges, "duplicate dependency")
            seen_edges.add((c, need))
            adj[c].append(p)
        queue, visited, discovery = deque([g["root_id"]]), set(), []
        while queue:
            i = queue.popleft()
            if i in visited:
                continue
            visited.add(i)
            discovery.append(i)
            queue.extend(adj[i])
        r.require(visited == set(nodes), "disconnected graph")
        locals_ = [i for i in discovery if nodes[i]["provider_class"] == "EXPLICIT-LOCAL-CANDIDATE"]
        absent = [i for i in locals_ if i not in staged]
        ordered.extend(i for i in locals_ if i not in ordered)
        # Reachability restricted to actual local staged names; host paths are
        # nonisolated candidates even when the recorded cache alias is unique.
        reach = set()
        queue = deque([g["root_id"]])
        while queue:
            i = queue.popleft()
            if i in reach or (i in locals_ and i not in staged):
                continue
            reach.add(i)
            queue.extend(adj[i])
        roots.append({"root": g["root_id"], "candidate_discovery_order": discovery,
                      "required_local_names": locals_, "missing_required_local_names": absent,
                      "missing_required_local_bytes": sum(expected[i]["bytes"] for i in absent),
                      "local_names_reachable_without_missing_local": [i for i in locals_ if i in reach],
                      "static_candidate_order_only": True,
                      "actual_loader_order_verified": False})
    remainder = sorted(set(expected)-set(ordered))
    absent = [i for i in ordered if i not in staged]
    return {"roots": roots, "paired_required_local_names": ordered,
            "paired_missing_local_names": absent,
            "paired_missing_local_bytes": sum(expected[i]["bytes"] for i in absent),
            "outside_two_root_static_graph_names": remainder,
            "outside_two_root_static_graph_bytes": sum(expected[i]["bytes"] for i in remainder),
            "future_fresh_layout_order": ordered+remainder,
            "provider_name_identity_conflicts": 0,
            "dynamic_loads_unverified": True, "alias_reuse_unverified": True,
            "actual_search_precedence_verified": False, "actual_loader_verified": False,
            "fallback_authorized": False}


def conditional_symbol_scope(observed, dep, expected, staged):
    """Constrain the observed exports to each proposed root's BFS census.

    Same-content representatives are used only for static export observations
    of exact staged names. They never become interchangeable loader inodes.
    Unobserved providers remain possible; first hit is not a selection.
    """
    r.require(observed["schema"] == "E1-STATIC-SYMBOL-SCOPE/1"
              and observed["rela_referenced_obligations_verified"] is True
              and observed["direct_symbol_credit_added"] == 0
              and observed["search_order_verified"] is False, "symbol observation boundary")
    representatives = {n: expected[n] for n in observed["observations"] if n in staged}
    host_ids = set(observed["observed_host_ids"])
    results = []
    for row in observed["rows"]:
        consumer = row["consumer"]
        r.require(consumer in representatives, "consumer observation")
        candidates = set(row["candidate_names"])
        r.require(candidates <= set(representatives)|host_ids, "candidate observation census")
        local_hits = {n for n in staged if any(expected[n] == representatives[k]
                                               for k in candidates & set(representatives))}
        known_hits = local_hits|(candidates&host_ids)
        for root in dep["roots"]:
            locals_ = set(root["required_local_names"])
            if not any(expected[n] == representatives[consumer] for n in locals_ & staged):
                continue
            discovery = root["candidate_discovery_order"]
            observed_local = {n for n in locals_ & staged if any(expected[n] == p for p in representatives.values())}
            observed_ids = observed_local|host_ids
            hits = [i for i in discovery if i in known_hits]
            unknown = [i for i in discovery if i not in observed_ids]
            results.append({"root": root["root"], "consumer_content_representative": consumer,
                            "symbol_sha256": row["symbol_sha256"], "binding": row["binding"],
                            "candidate_ids_in_conditional_order": hits,
                            "unobserved_provider_ids": unknown,
                            "classification": ("MULTIPLE-CONDITIONAL-CANDIDATES" if len(hits)>1
                                               else "ONE-CONDITIONAL-CANDIDATE" if hits
                                               else "NO-CONDITIONAL-CANDIDATE-OBSERVED"),
                            "selected_provider": None})
    return {"scope_rows": results, "candidate_order_is_not_loader_order": True,
            "unobserved_providers_not_excluded": True, "actual_symbol_resolution_verified": False,
            "direct_symbol_credit_added": 0}


def resources(point, prior, placement):
    r.require(set(point) == {"observation", "ext4_free_bytes", "sequential_not_simultaneous",
                             "backing_free_bytes_current"}, "resource record")
    r.require(point["sequential_not_simultaneous"] is True and point["backing_free_bytes_current"] is None
              and type(point["ext4_free_bytes"]) is int and point["ext4_free_bytes"] >= 0,
              "resource observation boundary")
    observation = a.old.adapter.resource_snapshot(point["observation"])
    check = a.old.initial_resource_gate(observation)
    return {"observation": observation, "assessment": check,
            "ext4_free_bytes_current": point["ext4_free_bytes"],
            "ext4_logical_point_pass": point["ext4_free_bytes"] >= placement["fresh_layout_minimum_free_bytes"],
            "backing_free_bytes_historical": prior["storage"]["backing_free_bytes"],
            "backing_free_bytes_current": None, "joint_current_storage_point_verified": False,
            "sequential_not_simultaneous": True, "sustained_io_verified": False,
            "physical_allocation_verified": False, "actual_stability_verified": False,
            "transfer_authorized": False, "startup_authorized": False}


def gguf_gap(source, prior):
    meta = source["gguf"]
    a.old.bridge.validate_metadata(meta, meta["completed_chain"])
    mp = prior["prefixes"]["model"]
    r.require(mp["source_sha256"] == meta["model_sha256"] and mp["source_bytes"] == meta["model_bytes"],
              "model metadata binding")
    return {"source_metadata_bytes": meta["metadata_bytes_read"],
            "source_metadata_sha256": meta["metadata_prefix_sha256"],
            "target_confirmed_prefix_bytes": mp["prefix_bytes"],
            "metadata_bytes_beyond_confirmed_prefix": max(0, meta["metadata_bytes_read"]-mp["prefix_bytes"]),
            "target_metadata_verified": False, "declared_model_context": meta["selected"]["qwen2.context_length"],
            "requested_context": 4096, "actual_context_equivalence": None,
            "metadata_gap_not_transfer_authorization": True}


def evaluate(config):
    r.require(set(config) == {"flat_admission", "resource_point", "host_inventory"}, "completion config")
    v7,_ = a.old.pinned_record(HERE/"local_information_gpu_e1_progress_v7.json", V7)
    v8,_ = a.old.pinned_record(HERE/"local_information_gpu_e1_progress_v8.json", V8)
    v4,_ = a.old.pinned_record(HERE/"local_information_gpu_e1_progress_v4.json", a.old.PROGRESS_PIN)
    prior = v7["admission"]
    r.require(v8["prior_progress_sha256"] == V7 and v8["prior_admission_sha256"] == r.digest(r.encoded(prior))
              and v8["offline_blockers"] == prior["offline_blockers"]
              and v8["binding_sha256"] == prior["binding_sha256"], "prior v8 binding")
    flat_cfg = a.pinned(config["flat_admission"])
    cfg = a.pinned(flat_cfg["placement"])
    inv = a.pinned(cfg["inventory"])
    report = a.pinned(cfg["provider"])
    pair = a.pinned(cfg["pair"])
    # Metadata-only continuity and fixed bridge. No old ELF or payload read.
    current = a.evaluate(cfg)
    r.require(all(prior[k] == v for k, v in current.items() if k != "schema"), "prior placement continuity")
    legacy = flat.check_legacy(a.pinned(flat_cfg["legacy"]), report, cfg["provider"]["sha256"], cfg["inventory"]["sha256"])
    r.require(legacy == prior["legacy_symbol_observation"], "prior symbol binding")
    spec = flat_cfg["stage"]
    stage_root = Path(spec["root"])
    staged = flat.stage.validate_stage(Path(cfg["inventory"]["path"]), cfg["inventory"]["sha256"],
                                       stage_root, spec["report_sha256"])
    r.require(staged == prior["partial_flat"], "stage continuity")
    names = staged["verified_names"]
    _, local, hosts, adj = search.missing.missing_graph(inv, report, cfg["inventory"]["sha256"], names)
    search.validate_required_staged_edges(prior, local, hosts, adj)
    placement = contract.plan(inv, prior)
    dep = dependency_plan(inv["expected"], pair, report["provider_evidence"], set(names), v8["host_search"]["providers"])
    for graph in pair["graphs"]:
        local_names = {n["id"] for n in graph["nodes"] if n["provider_class"] == "EXPLICIT-LOCAL-CANDIDATE"}
        host_names = {n["filename"] for n in graph["nodes"] if n["provider_class"] == "WSL-HOST-SYSTEM"}
        adjacency = {n["id"]: [] for n in graph["nodes"]}
        for e in graph["edges"]:
            adjacency[e["consumer"]].append(e)
        search.validate_required_staged_edges(prior, local_names, host_names, adjacency)
    h = config["host_inventory"]
    r.require(h["sha256"] == report["host_inventory_sha256"] == v8["host_search"]["inventory_sha256"],
              "host inventory pin")
    stage_record,_ = a.old.pinned_record(stage_root/"evidence/report.json", spec["report_sha256"])
    scope = symbols.observe(stage_root, stage_record, inv["expected"], Path(h["path"]), h["sha256"],
                            report, v8["relocation_surface"])
    r.require(scope["rela_referenced_obligation_count"] == v8["relocation_surface_distinct_content_totals"]["unversioned_undefined_referenced_symbols"],
              "prior unversioned RELA census")
    conditional = conditional_symbol_scope(scope, dep, inv["expected"], set(names))
    r.require(flat.stage.validate_stage(Path(cfg["inventory"]["path"]), cfg["inventory"]["sha256"],
                                        stage_root, spec["report_sha256"]) == staged, "stage continuity after scope")
    point = resources(a.pinned(config["resource_point"]), prior, placement)
    gap = gguf_gap(v4, prior)
    result = {"schema": "E1-COMPLETION-PREFLIGHT/1", "status": "BLOCKED",
              "prior_progress_v7_sha256": V7, "prior_progress_v8_sha256": V8,
              "binding_sha256": current["binding_sha256"], "placement": placement, "dependency_plan": dep,
              "resources": point, "resource_point_sha256": config["resource_point"]["sha256"],
              "gguf_metadata_gap": gap, "offline_blockers": list(prior["offline_blockers"]),
              "direct_versioned_symbols": current["provider"], "legacy_symbol_observation": legacy,
              "symbol_observation": scope, "conditional_symbol_scope": conditional,
              "actual_loader_verified": False, "actual_cuda_abi_verified": False,
              "actual_runtime_identity_verified": False, "actual_server_context_equivalence": None,
              "actual_stability_verified": False, "readiness_verified": False,
              "startup_authorized": False, "gpu_startup_count": 0,
              "evaluation_posts_authorized": False, "evaluation_posts": 0,
              "actual_observed_cost": None, "frontier_status": "INCOMPLETE",
              "fidelity_constrained_front": None, "descriptive_front": None,
              "candidate_language_changed": False, "fixed_180_contract_unchanged": True}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--config-sha256", required=True)
    args = p.parse_args()
    try:
        cfg,_ = a.old.pinned_record(args.config, args.config_sha256)
        result = evaluate(cfg)
        result["external_config_sha256"] = args.config_sha256
        raw = r.encoded(result)
        flat.p.pub.privacy_scan("completion-preflight.json", raw)
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        raw = r.encoded({"schema": "E1-COMPLETION-PREFLIGHT-FAILURE/1", "status": "BLOCKED",
                         "failure_type": type(exc).__name__, "startup_authorized": False,
                         "evaluation_posts": 0})
    print(raw.decode(), end="")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
