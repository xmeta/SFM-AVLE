import copy
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_completion_preflight as c


def graph_fixture():
    names = ("llama-server","libggml-cuda.so","liba.so")
    expected = {n: {"bytes": 7, "sha256": "a"*64} for n in names}
    hosts = [{"name": n,"provider_id": "host-"+n} for n in sorted(c.flat.p.loader.HOST_NAMES)]
    host_id = "host-libc.so.6"
    ev = {n: {"proposed_metadata_sha256":"b"*64,"content_pin":expected[n]} for n in names}
    ev[host_id] = {"proposed_metadata_sha256":"c"*64,"kind":"HOST-NONISOLATED","content_pin":None}
    def node(n):
        return {"id":n,"filename":n,"provider_class":"EXPLICIT-LOCAL-CANDIDATE","metadata_sha256":"b"*64}
    def edge(x,y,need,search):
        return {"consumer":x,"provider":y,"needed":need,"status":"CANDIDATE","inherited_rpath":False,"search":search}
    h = {"id":host_id,"filename":"libc.so.6","provider_class":"WSL-HOST-SYSTEM","metadata_sha256":"c"*64}
    pair = {"graphs":[{"root_id":n,"nodes":[node(n),node("liba.so"),h],
                       "edges":[edge(n,"liba.so","liba.so","ORIGIN"),edge(n,host_id,"libc.so.6","EXPLICIT-HOST")]}
                      for n in names[:2]]}
    return expected,pair,ev,{"llama-server","liba.so"},hosts


class CompletionPreflightTest(unittest.TestCase):
    def test_conditional_pair_order(self):
        args=graph_fixture()
        out=c.dependency_plan(*args)
        self.assertEqual(out["paired_missing_local_names"],["libggml-cuda.so"])
        self.assertEqual(out["paired_missing_local_bytes"],7)
        self.assertEqual(out["roots"][0]["candidate_discovery_order"],["llama-server","liba.so","host-libc.so.6"])
        self.assertFalse(out["actual_loader_verified"])
        self.assertTrue(out["dynamic_loads_unverified"])

    def test_conflicting_provider_and_policy(self):
        for field,value in (("provider",None),("search","EXPLICIT-HOST"),("inherited_rpath",True)):
            expected,pair,ev,staged,hosts=graph_fixture()
            pair["graphs"][0]["edges"][0][field]=value
            with self.assertRaises(ValueError):
                c.dependency_plan(expected,pair,ev,staged,hosts)
        expected,pair,ev,staged,hosts=graph_fixture()
        pair["graphs"][1]["nodes"][2]["metadata_sha256"]="d"*64
        with self.assertRaises(ValueError):
            c.dependency_plan(expected,pair,ev,staged,hosts)

    def test_scope_unknown_and_multiple_no_selection(self):
        expected,pair,ev,staged,hosts=graph_fixture()
        dep=c.dependency_plan(expected,pair,ev,staged,hosts)
        ob={"schema":"E1-STATIC-SYMBOL-SCOPE/1","rela_referenced_obligations_verified":True,
            "direct_symbol_credit_added":0,"search_order_verified":False,
            "observations":{"liba.so":{},"host-libc.so.6":{}},
            "observed_host_ids":["host-libc.so.6"],
            "rows":[{"consumer":"liba.so","symbol_sha256":"e"*64,"binding":2,
                     "candidate_names":["liba.so","host-libc.so.6"]}]}
        result=c.conditional_symbol_scope(ob,dep,expected,staged)
        self.assertEqual(len(result["scope_rows"]),2)
        self.assertTrue(all(x["selected_provider"] is None for x in result["scope_rows"]))
        self.assertIn("libggml-cuda.so",result["scope_rows"][1]["unobserved_provider_ids"])
        ob["direct_symbol_credit_added"]=1
        with self.assertRaises(ValueError):
            c.conditional_symbol_scope(ob,dep,expected,staged)

    def test_resources_sequential_and_insufficient(self):
        point={"observation":{"gpu_name":"NVIDIA GeForce RTX 2070 SUPER","compute_capability":"7.5",
                "vram_total_mib":8192,"vram_free_mib":4064,"wsl_available_mib":4822,
                "host_available_mib":5503,"dxg_present":True,"model_filesystem":"ext4"},
               "ext4_free_bytes":9999999999,"sequential_not_simultaneous":True,
               "backing_free_bytes_current":None}
        out=c.resources(point,{"storage":{"backing_free_bytes":9999999999}},{"fresh_layout_minimum_free_bytes":3815539072})
        self.assertEqual(out["assessment"]["deficits_mib"],{"vram":1056,"wsl":0,"host":641})
        self.assertTrue(out["ext4_logical_point_pass"])
        self.assertFalse(out["joint_current_storage_point_verified"])
        self.assertFalse(out["startup_authorized"])

    def test_cli_bad_pin_no_write_or_path(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"input.json"
            p.write_bytes(b"{}")
            stream=io.StringIO()
            with patch("sys.argv",["preflight","--config",str(p),"--config-sha256","0"*64]), redirect_stdout(stream):
                self.assertEqual(c.main(),2)
            self.assertNotIn(str(p),stream.getvalue())
            self.assertFalse(c.r.strict_json(stream.getvalue())["startup_authorized"])
            self.assertEqual(p.read_bytes(),b"{}")
