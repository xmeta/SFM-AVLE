import unittest
import copy
from research.lojban_tavi import local_information_gpu_execution_dependencies as d


class DependencyPolicyTest(unittest.TestCase):
    def setUp(self):
        self.local={"root":{"soname":None,"rpath":"ABSENT","runpath":"ORIGIN","unsupported_dynamic":[]},
                    "liba.so":{"soname":"liba.so","rpath":"ABSENT","runpath":"ABSENT","unsupported_dynamic":[]}}
        self.host={"libc.so.6":{"provider_id":"host-libc.so.6","cache_entry_count":1,
                             "entries":[{"alias_status":"PINNED-CANONICAL-ALIAS"}]}}

    def test_absent_local_never_host_fallback(self):
        self.assertEqual(d.classify_edge("root","liba.so","liba.so","ORIGIN",self.local,set(),self.host),
                         "EXACT-LOCAL-ABSENT-NO-FALLBACK")
        with self.assertRaises(ValueError):
            d.classify_edge("root","host-libc.so.6","liba.so","EXPLICIT-HOST",self.local,set(),self.host)

    def test_runpath_and_soname_conflict(self):
        args=("root","liba.so","liba.so","ORIGIN",self.local,{"liba.so"},self.host)
        self.assertEqual(d.classify_edge(*args),"EXACT-LOCAL-CANDIDATE-CONDITIONAL")
        self.local["root"]["runpath"]="UNSUPPORTED"
        self.assertEqual(d.classify_edge(*args),"UNSUPPORTED-SEARCH")
        self.local["root"]["runpath"]="ABSENT"
        self.assertEqual(d.classify_edge(*args),"NO-EXACT-ORIGIN-POLICY")
        self.local["root"]["runpath"]="ORIGIN"
        self.local["root"]["unsupported_dynamic"]=None
        self.assertEqual(d.classify_edge(*args),"PRIOR-DYNAMIC-FLAGS-UNOBSERVED")
        self.local["liba.so"]["soname"]="libb.so"
        with self.assertRaises(ValueError):
            d.classify_edge(*args)

    def test_host_precedence_never_verified(self):
        args=("root","host-libc.so.6","libc.so.6","EXPLICIT-HOST",self.local,{"root"},self.host)
        self.assertEqual(d.classify_edge(*args),"EXPLICIT-HOST-NONISOLATED-PRECEDENCE-UNKNOWN")
        self.host["libc.so.6"]["cache_entry_count"]=2
        self.assertEqual(d.classify_edge(*args),"HOST-CACHE-AMBIGUOUS")
        self.host["libc.so.6"]["cache_entry_count"]=1
        self.host["libc.so.6"]["entries"][0]["alias_status"]="UNVERIFIED"
        self.assertEqual(d.classify_edge(*args),"HOST-CACHE-IDENTITY-UNVERIFIED")
        self.local["root"]["unsupported_dynamic"]=["DYNAMIC-FILTER-OR-AUDIT"]
        self.assertEqual(d.classify_edge(*args),"UNSUPPORTED-DYNAMIC")
        self.local["root"]["unsupported_dynamic"]=[]
        self.local["root"]["rpath"]="UNSUPPORTED"
        self.assertEqual(d.classify_edge(*args),"UNSUPPORTED-SEARCH")

    def test_exact_order_and_version_edge_binding(self):
        roots=("llama-server","libggml-cuda.so")
        expected={n:{"bytes":7,"sha256":"a"*64} for n in (*roots,"liba.so")}
        hosts=[{"name":n,"provider_id":"host-"+n,"cache_entry_count":1,
                "entries":[{"alias_status":"PINNED-CANONICAL-ALIAS"}]}
               for n in sorted(d.p.loader.HOST_NAMES)]
        host="host-libc.so.6"
        evidence={n:{"proposed_metadata_sha256":"b"*64,"content_pin":pin}
                  for n,pin in expected.items()}
        evidence[host]={"proposed_metadata_sha256":"c"*64,"kind":"HOST-NONISOLATED","content_pin":None}
        def local(n):
            return {"id":n,"filename":n,"provider_class":"EXPLICIT-LOCAL-CANDIDATE","metadata_sha256":"b"*64}
        def edge(c,p,n,s):
            return {"consumer":c,"provider":p,"needed":n,"search":s,"status":"CANDIDATE","inherited_rpath":False}
        h={"id":host,"filename":"libc.so.6","provider_class":"WSL-HOST-SYSTEM","metadata_sha256":"c"*64}
        pair={"graphs":[{"root_id":root,"nodes":[local(root),local("liba.so"),h],
                         "edges":[edge(root,"liba.so","liba.so","ORIGIN"),edge(root,host,"libc.so.6","EXPLICIT-HOST")]}
                        for root in roots]}
        staged={"llama-server","liba.so"}
        report={"proposed_graph":pair,"provider_evidence":evidence,
                "version_label_rows":[{"root":"llama-server","consumer":"llama-server",
                    "needed":"libc.so.6","provider":host,"version":"V1","status":"VERSION-LABEL-MISSING"}],
                "symbol_rows":[{"root":"llama-server","consumer":"llama-server","unmatched":1,
                    "other_reachable_export_observed":1,"missing_by_required_provider":{
                        "libc.so.6":{"direct_missing":1,"other_reachable_export_observed":1}}}],
                "version_label_matches":0,"version_label_unmatched":1,"versioned_symbol_matches":0,
                "versioned_symbol_unmatched":1}
        obs={"rows":{n:{"name":n,"pin":pin,"soname":"liba.so" if n=="liba.so" else None,
                         "metadata_sha256":"b"*64,"needed":[] if n=="liba.so" else ["liba.so","libc.so.6"],
                         "runpath":"ORIGIN","rpath":"ABSENT","unsupported_dynamic":[]}
                     for n,pin in expected.items()}}
        v8={"host_search":{"providers":hosts}}
        v9={"dependency_plan":d.pre.dependency_plan(expected,pair,evidence,staged,hosts)}
        args=({"expected":expected},report,v8,v9,obs,staged)
        result=d.assess(*args)
        self.assertEqual(result["version_labels_bound"],1)
        row=next(r for r in result["edge_rows"] if r["version_label_missing"])
        self.assertIn("version-label-mismatch",row["block_reasons"])
        self.assertIn("direct-versioned-symbol-missing",row["block_reasons"])
        self.assertFalse(row["eligible_for_actual_selection"])
        self.assertFalse(row["provider_reachable_conditionally"])
        self.assertEqual(result["direct_symbol_credit_added"],0)
        bad=copy.deepcopy(report)
        bad["version_label_rows"][0]["provider"]="liba.so"
        with self.assertRaises(ValueError):
            d.assess(args[0],bad,*args[2:])
        bad=copy.deepcopy(obs)
        bad["rows"]["llama-server"]["needed"].reverse()
        with self.assertRaises(ValueError):
            d.assess(*args[:4],bad,staged)
