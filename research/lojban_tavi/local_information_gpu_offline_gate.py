"""Offline E1 admission: placement, dependency candidates and resource gates.

No target execution or automatic placement. A passed synthetic admission is
never live authorization. The pinned bridge remains unchanged; historical
placement evidence and static candidate graphs are not runtime identity.
"""
import argparse
from pathlib import Path

from . import local_information_gpu_resume as r
from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_e1_contract_bridge as bridge
from . import local_information_gpu_diagnostic_adapter as adapter
from . import local_information_gpu_environment as env
from . import local_information_publication as publication

PROGRESS_PIN = "36b1aa2e808be118a966d27506a35f4c20470c9b7071f7f98b0860d677003b0f"
LOCK_PIN = "6475826fa1cce5585140c4ee958388281c704681bd297b50562c3b9f2d17c1b0"
MAX_RECORD = 256 * 1024


def pinned_record(path, expected_sha256):
    r.require(isinstance(expected_sha256, str) and r.HEX.fullmatch(expected_sha256), "record pin")
    f, before = r.open_regular(Path(path))
    with f:
        r.require(0 < before["st_size"] <= MAX_RECORD, "record size")
        raw = f.read(MAX_RECORD + 1)
        r.unchanged(Path(path), f, before)
    r.require(len(raw) == before["st_size"] and r.digest(raw) == expected_sha256, "record digest")
    value = r.strict_json(raw)
    r.require(type(value) is dict, "record object")
    return value, raw


def fixed_binding():
    """Reproduce the already pinned public binding, without model I/O."""
    lock, _ = pinned_record(bridge.HERE / "local_information_gpu_e1_contract_bridge_lock.json", LOCK_PIN)
    _, raw = pinned_record(bridge.HERE / "local_information_gpu_e1_progress_v4.json", PROGRESS_PIN)
    bound = bridge.reproduce_public(raw, PROGRESS_PIN)
    encoded = bridge.e1.pilot.old.encoded(bound)
    r.require(r.digest(encoded) == lock["sha256"] and len(encoded) == lock["bytes"]
              and bound["source_pins"] == lock["source_pins"] and bound["bridge_source_sha256"] == lock["bridge_source_sha256"], "binding lock")
    r.require(bound["request_count"] == 180 and bound["semantic_requests"] == 144 and bound["latent_requests"] == 36
              and bound["planned_wire_bytes"] == 442066 and bound["completion_token_ceiling"] == 5760
              and bound["requested_context"] == 4096 and bound["retry_after_failure"] is False
              and bound["diagnostic_attempts"] == 3 and bound["diagnostic_deadline_seconds"] == 300
              and bound["diagnostic_required_ready"] == 3, "fixed experiment contract")
    return lock["sha256"]


def initial_resource_gate(observation):
    try:
        point = adapter.resource_snapshot(observation)
    except (ValueError, TypeError):
        return {"status": "BLOCKED", "reasons": ["missing-or-invalid-resources"], "deficits_mib": None}
    assessed = env.assess_resources(point)
    return {"status": assessed["status"], "reasons": assessed["reasons"],
            "deficits_mib": {"vram": max(0, env.MIN_VRAM_FREE_MIB - point["vram_free_mib"]),
                             "wsl": max(0, env.MIN_WSL_AVAILABLE_MIB - point["wsl_available_mib"]),
                             "host": max(0, env.MIN_HOST_AVAILABLE_MIB - point["host_available_mib"])}}


def decision(*, placement, model, candidate_graph, static_closure, point_pass):
    """Necessary-condition classifier; never an actual startup grant."""
    facts = {"flat-independent-placement": placement, "independent-model": model,
             "candidate-dependency-graph": candidate_graph, "full-static-closure": static_closure,
             "initial-resources": point_pass}
    r.require(all(type(v) is bool for v in facts.values()), "gate boolean schema")
    return [k for k, v in facts.items() if not v]


def evaluate(*, inventory, inventory_sha256, closure_record, closure_sha256, observation, flat_root=None):
    """Validate layout records and bind a pinned static dependency observation.

    The graph's layout pin is a cross-reference, not proof that its providers
    are the actual selected binaries. Therefore no graph record alone can
    establish full static closure or actual runtime identity in this wrapper.
    """
    binding = fixed_binding()
    placed = layout.validate_layout(inventory, expected_inventory_sha256=inventory_sha256, flat_root=flat_root)
    graph, raw = pinned_record(closure_record, closure_sha256)
    publication.privacy_scan("closure.json", raw)
    r.require(graph.get("schema") == "E1-LOADER-CLOSURE-SET/1" and graph.get("startup_authorized") is False
              and graph.get("actual_loader_verified") is False and graph.get("relocation_verified") is False
              and graph.get("abi_verified") is False and graph.get("static_closure_verified") is False
              and graph.get("gnu_version_imports_verified") is False and graph.get("evaluation_posts") == 0,
              "static observation boundary")
    r.require(type(graph.get("unresolved_count")) is int and 0 <= graph["unresolved_count"] <= 65536,
              "graph unresolved count")
    graphs=graph.get("graphs")
    r.require(type(graphs) is list and len(graphs)==2 and [g.get("root_id") for g in graphs]==["llama-server","libggml-cuda.so"], "paired roots")
    r.require(r.HEX.fullmatch(graph["candidate_inventory_sha256"]), "candidate inventory pin")
    for g in graphs:
        r.require(g.get("schema")=="E1-LOADER-CLOSURE/1" and g.get("candidate_inventory_sha256")==graph["candidate_inventory_sha256"]
                  and g.get("flat_layout_sha256")==graph.get("flat_layout_sha256") and g.get("flat_layout_verified") is False
                  and all(g.get(k) is False for k in ("static_closure_verified","gnu_version_imports_verified","actual_loader_verified","relocation_verified","abi_verified","startup_authorized"))
                  and g.get("evaluation_posts")==0, "root evidence boundary")
        r.require(type(g.get("nodes")) is list and 0<len(g["nodes"])<=128 and type(g.get("edges")) is list and len(g["edges"])<=32768, "root graph census")
        from . import local_information_gpu_loader_closure as closure
        r.require(all(type(n) is dict and closure.safe(n.get("id")) and closure.safe(n.get("filename"))
                      and closure.safe(n.get("group")) and n.get("provider_class") in ("EXPLICIT-LOCAL-CANDIDATE","WSL-HOST-SYSTEM")
                      and closure.pin(n.get("metadata_sha256")) and type(n.get("source_bytes")) is int and n["source_bytes"]>0
                      and type(n.get("stat_pin_matched")) is bool
                      and n.get("isolated") is (False if n["provider_class"]=="WSL-HOST-SYSTEM" else None) for n in g["nodes"]),"graph node schema")
        nodes={n["id"]:n for n in g["nodes"]}
        r.require(len(nodes)==len(g["nodes"]),"duplicate graph node")
        roots=[n for n in g["nodes"] if n.get("id")==g["root_id"]]
        r.require(len(roots)==1 and roots[0].get("filename")==g["root_id"] and roots[0].get("provider_class")=="EXPLICIT-LOCAL-CANDIDATE", "root candidate identity")
        r.require(type(g.get("node_issues")) is list and all(type(g.get(k)) is int and g[k]>=0 for k in ("missing_count","ambiguous_count","unsupported_count","unresolved_count")),"root graph counts")
        r.require(all(e.get("status") in ("CANDIDATE","MISSING","AMBIGUOUS","UNSUPPORTED") for e in g["edges"]),"edge status")
        edge_keys=set()
        adjacency={n:set() for n in nodes}
        for e in g["edges"]:
            r.require(e.get("consumer") in nodes and closure.safe(e.get("needed")) and type(e.get("inherited_rpath")) is bool,"edge identity")
            key=(e["consumer"],e["needed"],e["inherited_rpath"])
            r.require(key not in edge_keys,"duplicate edge")
            edge_keys.add(key)
            if e["status"]=="CANDIDATE":
                r.require(e.get("provider") in nodes and nodes[e["provider"]]["filename"]==e["needed"],"edge provider identity")
                provider=nodes[e["provider"]]
                r.require((e.get("search")=="ORIGIN" and provider["provider_class"]=="EXPLICIT-LOCAL-CANDIDATE" and provider["group"]==nodes[e["consumer"]]["group"])
                          or (e.get("search")=="EXPLICIT-HOST" and provider["provider_class"]=="WSL-HOST-SYSTEM"),"edge search scope")
                adjacency[e["consumer"]].add(e["provider"])
            else:
                r.require(e.get("provider") is None,"unresolved edge provider")
        reached=set(); pending=[g["root_id"]]
        while pending:
            node=pending.pop()
            if node not in reached:
                reached.add(node); pending.extend(adjacency[node]-reached)
        r.require(reached==set(nodes) and all(type(n) is dict and n.get("node") in nodes for n in g["node_issues"]),"graph reachability")
        r.require(g["missing_count"]==sum(e["status"]=="MISSING" for e in g["edges"]) and g["ambiguous_count"]==sum(e["status"]=="AMBIGUOUS" for e in g["edges"])
                  and g["unsupported_count"]==sum(e["status"]=="UNSUPPORTED" for e in g["edges"])+len(g["node_issues"])
                  and g["unresolved_count"]==g["missing_count"]+g["ambiguous_count"]+g["unsupported_count"],"edge count mismatch")
        r.require(g.get("status")==("INCOMPLETE" if g["unresolved_count"] else "STATIC-CANDIDATE-GRAPH-COMPLETE"),"root status mismatch")
    r.require(graph["unresolved_count"]==sum(g["unresolved_count"] for g in graphs),"paired unresolved count")
    r.require(graph.get("status")==("INCOMPLETE" if graph["unresolved_count"] else "STATIC-CANDIDATE-GRAPH-COMPLETE"),"paired status mismatch")
    linked = graph.get("flat_layout_sha256") == inventory_sha256
    complete = (linked and graph.get("status") == "STATIC-CANDIDATE-GRAPH-COMPLETE"
                and graph["unresolved_count"] == 0 and not graph.get("observation_failures"))
    resources = initial_resource_gate(observation)
    physical = (placed["historical_inventory_verified"] is True and placed["verified_count"] == 43
                and placed["reference_count"] == 0 and placed["flat_layout_verified"] is True
                and placed["physical_isolation"] is True)
    reasons = decision(placement=physical, model=placed["model_independent_placement_verified"] is True,
                       candidate_graph=complete, static_closure=False,
                       point_pass=resources["status"] == "RESOURCE-PREFLIGHT-PASS")
    return {"schema": "E1-OFFLINE-ADMISSION/1", "status": "BLOCKED", "binding_sha256": binding,
            "inventory_sha256": inventory_sha256, "closure_sha256": closure_sha256,
            "closure_layout_reference_matches": linked, "candidate_graph_complete": complete,
            "candidate_graph_unresolved_count": graph["unresolved_count"],
            "root_unresolved_counts": {g["root_id"]:g["unresolved_count"] for g in graphs},
            "placement_graph_same_inode_verified": False,
            "historical_file_count": placed["verified_count"], "independent_candidate_count": placed["independent_placement_count"],
            "physical_isolation_verified": physical, "model_independent_placement_verified": placed["model_independent_placement_verified"],
            "resources": resources, "single_point_only": True, "offline_blockers": reasons,
            "full_static_closure_verified": False, "actual_loader_verified": False, "actual_cuda_abi_verified": False,
            "general_gnu_version_imports_verified": False, "prior_pinned_cuda_version_matches": 97,
            "actual_runtime_identity_verified": False, "actual_stability_verified": False,
            "actual_server_context_equivalence": None, "readiness_verified": False,
            "startup_authorized": False, "gpu_startup_count": 0, "evaluation_posts_authorized": False,
            "evaluation_posts": 0, "actual_observed_cost": None, "frontier_status": "INCOMPLETE",
            "fidelity_constrained_front": None, "descriptive_front": None}


def synthetic_admission(output, *, placement, model, candidate_graph, static_closure, observation):
    """Exercise the existing in-memory adapter only; no external driver accepted."""
    reasons = decision(placement=placement, model=model, candidate_graph=candidate_graph,
                       static_closure=static_closure, point_pass=initial_resource_gate(observation)["status"] == "RESOURCE-PREFLIGHT-PASS")
    if reasons:
        return {"evidence_kind": "SYNTHETIC-ONLY", "status": "BLOCKED", "reasons": reasons,
                "startup_authorized": False, "evaluation_posts": 0}
    return adapter.simulate(adapter.SyntheticReady(), output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("inventory", "closure-record", "observation", "output"):
        p.add_argument("--" + key, required=True, type=Path)
    for key in ("inventory-sha256", "closure-sha256", "observation-sha256"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--flat-root", type=Path)
    a = p.parse_args()
    r.reject_symlink_root(a.output)
    r.require(not a.output.exists(), "exclusive output")
    for source in (a.inventory.parent, a.closure_record.parent, a.observation.parent, a.flat_root):
        if source is not None:
            r.require(not a.output.resolve().is_relative_to(source.resolve()), "output outside evidence roots")
    observation, _ = pinned_record(a.observation, a.observation_sha256)
    result = evaluate(inventory=a.inventory, inventory_sha256=a.inventory_sha256, closure_record=a.closure_record,
                      closure_sha256=a.closure_sha256, observation=observation, flat_root=a.flat_root)
    publication.privacy_scan("admission.json", r.encoded(result))
    r.exclusive(a.output, result)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
