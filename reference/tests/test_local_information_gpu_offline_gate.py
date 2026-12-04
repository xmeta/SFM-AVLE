import tempfile
from pathlib import Path
import unittest

from research.lojban_tavi import local_information_gpu_offline_gate as gate
from research.lojban_tavi import local_information_gpu_loader_closure as closure


class AdmissionTest(unittest.TestCase):
    def test_resource_gate(self):
        o = gate.adapter.SyntheticReady().snapshot()
        self.assertEqual(gate.initial_resource_gate(o)["status"], "RESOURCE-PREFLIGHT-PASS")
        o.update(vram_free_mib=3965, wsl_available_mib=3955, host_available_mib=1848)
        result = gate.initial_resource_gate(o)
        self.assertEqual(result["deficits_mib"], {"vram":1155, "wsl":141, "host":4296})
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(gate.initial_resource_gate({**o,"host_available_mib":True})["status"], "BLOCKED")

    def test_synthetic_reject_and_admit(self):
        o = gate.adapter.SyntheticReady().snapshot()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "synthetic"
            conditions = dict(placement=True, model=True, candidate_graph=True, static_closure=True, observation=o)
            for key in ("placement", "model", "candidate_graph", "static_closure"):
                rejected = gate.synthetic_admission(target, **{**conditions,key:False})
                self.assertEqual(rejected["status"], "BLOCKED")
                self.assertFalse(target.exists())
            rejected = gate.synthetic_admission(target, **{**conditions,"observation":{**o,"host_available_mib":0}})
            self.assertEqual(rejected["status"], "BLOCKED")
            self.assertFalse(target.exists())
            result = gate.synthetic_admission(target, **conditions)
            self.assertEqual(result["evidence_kind"], "SYNTHETIC-ONLY")
            self.assertEqual([t["status"] for t in result["trials"]], ["READY"]*3)
            self.assertFalse(result["startup_authorized"])
            self.assertFalse(result["actual_stability_verified"])
            self.assertEqual(result["evaluation_posts"], 0)

    def test_actual_offline_binding_with_missing_placement(self):
        o = gate.adapter.SyntheticReady().snapshot()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inv = {"schema":"E1-FINAL-LAYOUT/1","expected":{"llama-server":{"sha256":"1"*64,"bytes":100}},
                   "candidates":{},"model":None}
            invraw = gate.r.encoded(inv)
            invpath = root / "layout.json"
            invpath.write_bytes(invraw)
            pin = gate.r.digest(invraw)
            obs = dict(filename="llama-server", soname=None, needed=[], rpath="ABSENT", runpath="ABSENT",
                       unsupported_dynamic=[], dynamic_tables_sha256="0"*64, logical_read_bytes=100,
                       source_bytes=100, provider_class="EXPLICIT-LOCAL-CANDIDATE", stat_pin_matched=False, stat_continuity=True)
            obs["metadata_sha256"] = closure.sha(obs)
            backend={**obs,"filename":"libggml-cuda.so"}
            backend.pop("metadata_sha256")
            backend["metadata_sha256"]=closure.sha(backend)
            observations={"llama-server":{"group":"local","observation":obs},
                          "libggml-cuda.so":{"group":"local","observation":backend}}
            report = closure.resolve_pair(observations,{k:v["observation"]["metadata_sha256"] for k,v in observations.items()},flat_layout_sha256=pin)
            record = root / "closure.json"
            raw = gate.r.encoded(report)
            record.write_bytes(raw)
            kwargs = dict(inventory=invpath, inventory_sha256=pin, closure_record=record,
                          closure_sha256=gate.r.digest(raw), observation=o)
            result = gate.evaluate(**kwargs)
            self.assertTrue(result["closure_layout_reference_matches"])
            self.assertTrue(result["candidate_graph_complete"])
            self.assertFalse(result["physical_isolation_verified"])
            self.assertFalse(result["startup_authorized"])
            self.assertIn("full-static-closure",result["offline_blockers"])
            self.assertEqual(result["evaluation_posts"],0)
            self.assertIsNone(result["fidelity_constrained_front"])
            with self.assertRaises(ValueError):
                gate.evaluate(**{**kwargs,"closure_sha256":"0"*64})
            report["graphs"][0]["edges"].append({"consumer":"llama-server","provider":"absent","needed":"libx.so","status":"CANDIDATE","search":"ORIGIN","inherited_rpath":False})
            bad=gate.r.encoded(report); record.write_bytes(bad)
            with self.assertRaisesRegex(ValueError,"edge provider identity"):
                gate.evaluate(**{**kwargs,"closure_sha256":gate.r.digest(bad)})
            report["graphs"][0]["edges"].pop()
            report["graphs"].pop()
            bad=gate.r.encoded(report); record.write_bytes(bad)
            with self.assertRaises(ValueError):
                gate.evaluate(**{**kwargs,"closure_sha256":gate.r.digest(bad)})


if __name__ == "__main__":
    unittest.main()
