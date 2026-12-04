"""Strict conditional name/edge admission, with no actual loader invocation.

New bounded metadata observations fill the policy gaps in the two-root
closure. The already pinned four missing server observations are reused.
The candidate graph is never promoted to a real loader search result.
"""
from collections import Counter, deque
from pathlib import Path
import time
from . import local_information_gpu_completion_preflight as pre
from . import local_information_gpu_missing_dependencies as missing

a=pre.a
r=pre.r
p=pre.flat.p
FILE_CAP=missing.FILE_CAP
TOTAL_CAP=missing.TOTAL_CAP


def observe_local(inv,report,stage_root,stage_report,prior_v8,prior_v9):
    expected=inv["expected"]
    required=set(prior_v9["dependency_plan"]["paired_required_local_names"])
    staged={row["name"]:row for row in stage_report["rows"]}
    reused={row["name"]:row for row in prior_v8["missing_server_dependencies"]["rows"]}
    r.require(len(reused)==len(prior_v8["missing_server_dependencies"]["rows"])
              and set(reused)<=required-set(staged),"reused server census")
    observations={}
    used=total=0
    deadline=time.monotonic()+20
    def charge(n):
        nonlocal used,total
        r.require(type(n) is int and n>=0 and used+n<=FILE_CAP
                  and total+n<=TOTAL_CAP and time.monotonic()<deadline,"dynamic observation budget")
        used+=n
        total+=n
    for name in sorted(required):
        ev=report["provider_evidence"][name]
        pin=expected[name]
        if name in reused:
            row=reused[name]
            r.require(row["pin_match"] is True and row["pin"]==pin==ev["content_pin"]
                      and row["metadata_sha256"]==ev["proposed_metadata_sha256"]
                      and row["version_metadata_sha256"]==ev["version_metadata_sha256"],
                      "reused source metadata pin")
            observations[name]={"name":name,"pin":pin,"soname":row["soname"],
                "needed":row["needed"],"rpath":row["rpath"],"runpath":row["runpath"],
                "metadata_sha256":row["metadata_sha256"],"unsupported_dynamic":None,
                "origin":"PINNED-PRIOR-MISSING-SERVER-SOURCE","new_metadata_bytes":0}
            continue
        used=0
        if name in staged:
            row=staged[name]
            r.require(row["pin"]==pin and row["source_and_target_sha256_verified"] is True,"staged evidence")
            path=Path(stage_root)/"flat"/name
            fp=row["target_stat"]
            origin="CURRENT-STAGED-TARGET"
        else:
            c=p.layout.candidate(name,pin,inv["candidates"][name])
            path,fp=c["path"],c["stat"]
            origin="CURRENT-PINNED-UNPLACED-SOURCE"
        r.require(path.is_absolute() and path.resolve(strict=True)==path,"canonical observation path")
        f,before=r.open_regular(path)
        with f:
            r.require(before==fp,"dynamic stat pin")
            rd=missing.CappedReader(f,fp["st_size"],charge)
            ob=p.loader.parse(rd)
            r.unchanged(path,f,fp)
            r.require(path.resolve(strict=True)==path and used==ob["logical_read_bytes"],"dynamic continuity")
        ob.update(filename=path.name,source_bytes=fp["st_size"],
                  provider_class="EXPLICIT-LOCAL-CANDIDATE",stat_pin_matched=True,stat_continuity=True)
        if name not in staged:
            r.require(p.loader.sha(ob)==ev["source_metadata_sha256"],"source metadata pin")
        ob["filename"]=name
        digest=p.loader.sha(ob)
        r.require(digest==ev["proposed_metadata_sha256"] and ev["content_pin"]==pin,"proposed metadata pin")
        observations[name]={"name":name,"pin":pin,"soname":ob["soname"],"needed":ob["needed"],
            "rpath":ob["rpath"],"runpath":ob["runpath"],"metadata_sha256":digest,
            "unsupported_dynamic":ob["unsupported_dynamic"],"origin":origin,"new_metadata_bytes":used}
    return {"rows":observations,"logical_read_bytes":total,
            "new_observations":len(required)-len(reused),"reused_observations":len(reused),
            "per_file_cap":FILE_CAP,"aggregate_cap":TOTAL_CAP}


def classify_edge(consumer,provider,needed,search,local_rows,staged,host_rows):
    """A restricted *conditional* policy, not glibc emulation.

    An absent exact local name cannot use an alias or a host fallback.
    Local ORIGIN search requires the consumer's observed policy. Host cache
    alias observations cannot exclude other search directories or interposition.
    """
    c=local_rows.get(consumer)
    if provider in local_rows:
        v=local_rows[provider]
        r.require(provider==needed and search=="ORIGIN" and c is not None,
                  "local exact provider conflict")
        r.require(v["soname"] in (None,needed),"SONAME conflicts with exact required name")
        if c["unsupported_dynamic"] not in (None,[]):
            return "UNSUPPORTED-DYNAMIC"
        if c["runpath"]=="UNSUPPORTED" or c["rpath"]=="UNSUPPORTED":
            return "UNSUPPORTED-SEARCH"
        if not (c["runpath"]=="ORIGIN" or (c["runpath"]=="ABSENT" and c["rpath"]=="ORIGIN")):
            return "NO-EXACT-ORIGIN-POLICY"
        if provider not in staged:
            return "EXACT-LOCAL-ABSENT-NO-FALLBACK"
        if c["unsupported_dynamic"] is None:
            return "PRIOR-DYNAMIC-FLAGS-UNOBSERVED"
        return "EXACT-LOCAL-CANDIDATE-CONDITIONAL"
    r.require(search=="EXPLICIT-HOST" and needed in host_rows
              and host_rows[needed]["provider_id"]==provider,"host exact provider conflict")
    if c is not None:
        if c["unsupported_dynamic"] not in (None,[]):
            return "UNSUPPORTED-DYNAMIC"
        if c["runpath"]=="UNSUPPORTED" or c["rpath"]=="UNSUPPORTED":
            return "UNSUPPORTED-SEARCH"
        if c["unsupported_dynamic"] is None:
            return "PRIOR-DYNAMIC-FLAGS-UNOBSERVED"
    h=host_rows[needed]
    if h["cache_entry_count"]!=1 or len(h["entries"])!=1:
        return "HOST-CACHE-AMBIGUOUS"
    if h["entries"][0]["alias_status"]!="PINNED-CANONICAL-ALIAS":
        return "HOST-CACHE-IDENTITY-UNVERIFIED"
    return "EXPLICIT-HOST-NONISOLATED-PRECEDENCE-UNKNOWN"


def assess(inv,report,prior_v8,prior_v9,observation,staged_names):
    pair=report["proposed_graph"]
    expected=inv["expected"]
    staged=set(staged_names)
    old=prior_v9["dependency_plan"]
    hosts={h["name"]:h for h in prior_v8["host_search"]["providers"]}
    dep=pre.dependency_plan(expected,pair,report["provider_evidence"],staged,list(hosts.values()))
    r.require(dep==old,"v9 exact dependency binding")
    local=observation["rows"]
    r.require(set(local)==set(dep["paired_required_local_names"]),"required local metadata census")
    sonames={}
    for name,row in local.items():
        r.require(name==row["name"] and row["pin"]==expected[name]
                  and row["metadata_sha256"]==report["provider_evidence"][name]["proposed_metadata_sha256"],
                  "local metadata binding")
        soname=row["soname"]
        if soname is not None:
            r.require(soname not in hosts and (soname not in sonames or sonames[soname]==name),
                      "SONAME provider collision")
            sonames[soname]=name
    edges={}
    root_adjacency={}
    for graph in pair["graphs"]:
        root=graph["root_id"]
        nodes={x["id"]:x for x in graph["nodes"]}
        adj={i:[] for i in nodes}
        for e in graph["edges"]:
            key=(root,e["consumer"],e["needed"])
            r.require(key not in edges,"duplicate root edge")
            status=classify_edge(e["consumer"],e["provider"],e["needed"],e["search"],local,staged,hosts)
            edges[key]={"root":root,"consumer":e["consumer"],"needed":e["needed"],"provider":e["provider"],
                        "conditional_policy":status,"version_label_matches":0,"version_label_missing":0,
                        "direct_versioned_symbol_missing":0,"other_reachable_export_candidate":0}
            adj[e["consumer"]].append(e)
        for c in set(nodes)&set(local):
            # DT_NEEDED order is relevant, not merely the set of names.
            r.require([e["needed"] for e in adj[c]]==local[c]["needed"],"ordered DT_NEEDED mismatch")
        root_adjacency[root]=(nodes,adj)
    labels=set()
    for v in report["version_label_rows"]:
        key=(v["root"],v["consumer"],v["needed"])
        r.require(key in edges and v["provider"]==edges[key]["provider"],"version label provider/edge mismatch")
        identity=(*key,v["version"])
        r.require(identity not in labels,"duplicate version label")
        labels.add(identity)
        r.require(v["status"] in ("MATCH","VERSION-LABEL-MISSING","PROVIDER-UNVERIFIED","UNOBSERVED-VERSION-TABLE"),
                  "version status")
        edges[key]["version_label_matches" if v["status"]=="MATCH" else "version_label_missing"]+=1
    for row in report["symbol_rows"]:
        group=row["missing_by_required_provider"]
        r.require(all(type(v["direct_missing"]) is int and type(v["other_reachable_export_observed"]) is int
                      and 0<=v["other_reachable_export_observed"]<=v["direct_missing"]
                      for v in group.values()),"symbol missing provider counts")
        r.require(sum(v["direct_missing"] for v in group.values())==row["unmatched"]
                  and sum(v["other_reachable_export_observed"] for v in group.values())==row["other_reachable_export_observed"],
                  "symbol missing provider census")
        for needed,v in group.items():
            key=(row["root"],row["consumer"],needed)
            r.require(key in edges and 0<=v["other_reachable_export_observed"]<=v["direct_missing"],"symbol edge binding")
            edges[key]["direct_versioned_symbol_missing"]=v["direct_missing"]
            edges[key]["other_reachable_export_candidate"]=v["other_reachable_export_observed"]
    rows=list(edges.values())
    r.require(sum(x["version_label_matches"] for x in rows)==report["version_label_matches"]
              and sum(x["version_label_missing"] for x in rows)==report["version_label_unmatched"]
              and sum(x["direct_versioned_symbol_missing"] for x in rows)==report["versioned_symbol_unmatched"],
              "edge obligation totals")
    roots=[]
    for root,(nodes,adj) in root_adjacency.items():
        reached=set()
        pending=deque([root])
        while pending:
            c=pending.popleft()
            if c in reached or (c in local and c not in staged):
                continue
            reached.add(c)
            for e in adj[c]:
                row=edges[(root,c,e["needed"])]
                if (row["conditional_policy"] in ("EXACT-LOCAL-CANDIDATE-CONDITIONAL",
                                                  "EXPLICIT-HOST-NONISOLATED-PRECEDENCE-UNKNOWN")
                        and row["version_label_missing"]==0 and row["direct_versioned_symbol_missing"]==0):
                    pending.append(e["provider"])
        for c in nodes:
            for e in adj[c]:
                row=edges[(root,c,e["needed"])]
                row["consumer_reachable_conditionally"]=c in reached
                row["provider_reachable_conditionally"]=e["provider"] in reached
        roots.append({"root":root,"reachable_local_names":sorted(reached&set(local)),
                      "conditionally_reachable_host_ids":sorted(reached-set(local)),
                      "unreachable_nodes":sorted(set(nodes)-reached)})
    for row in rows:
        row["eligible_for_actual_selection"]=False
        row["block_reasons"]=(["consumer-not-conditionally-reachable"] if not row["consumer_reachable_conditionally"] else [])
        if row["conditional_policy"]!="EXACT-LOCAL-CANDIDATE-CONDITIONAL":
            row["block_reasons"].append(row["conditional_policy"])
        if row["version_label_missing"]:
            row["block_reasons"].append("version-label-mismatch")
        if row["direct_versioned_symbol_missing"]:
            row["block_reasons"].append("direct-versioned-symbol-missing")
        # Even a local ORIGIN candidate may be shadowed by earlier lookup,
        # loaded objects, preload, audit, hwcaps or environment variables.
        row["block_reasons"].append("actual-search-precedence-unverified")
    return {"schema":"E1-EXECUTION-DEPENDENCIES/1","status":"BLOCKED",
            "dynamic_metadata":observation,"roots":roots,"edge_rows":rows,
            "edge_policy_counts":dict(Counter(x["conditional_policy"] for x in rows)),
            "edge_count":len(rows),"version_labels_bound":len(labels),
            "direct_symbol_matches":report["versioned_symbol_matches"],
            "direct_symbol_missing":report["versioned_symbol_unmatched"],
            "direct_symbol_credit_added":0,"required_environment_conditions":[
                "explicit-clean-loader-environment-no-preload-no-audit",
                "exact-private-origin-census-and-exact-provider-pins",
                "no-ambient-library-path-or-unapproved-host-fallback",
                "actual-cache-hwcaps-loaded-object-precedence-and-version-binding",
                "actual-loader-relocation-and-cuda-abi-separate-proof"],
            "actual_loader_verified":False,"actual_search_precedence_verified":False,
            "actual_relocation_verified":False,"actual_cuda_abi_verified":False,
            "fallback_authorized":False,"startup_authorized":False,"evaluation_posts":0}
