"""Synthetic offline evidence binding; no real runtime/model data."""
import hashlib
import platform
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_final_layout as p
from research.lojban_tavi import local_information_gpu_materialize as m
from research.lojban_tavi import local_information_gpu_exact_copy as c

def spec(path):
    return {"path":str(path),"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}

class LayoutTest(unittest.TestCase):
    def fixture(self,root):
        data=b"synthetic"*19
        source=root/"source"
        source.write_bytes(data)
        pin={"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)}
        flat=root/"flat"
        flat.mkdir()
        candidates={}
        for name in ("liba.so","libalias.so"):
            out=root/name
            c.exact_copy(source,out,target_name=name,sha256=pin["sha256"],size=pin["bytes"])
            (out/name).rename(flat/name)
            # Linux rename may alter ctime; construct a synthetic current-stat
            # record rather than assert that historical evidence survives move.
            ev=p.r.strict_json((out/"complete.json").read_bytes())
            ev["target_stat"]=p.snapshot(flat/name)
            path=root/(name+".evidence.json")
            p.r.exclusive(path,ev)
            candidates[name]={"path":str(flat/name),"kind":"exact-copy","evidence":spec(path),"chain_sha256":None}
        model=root/"model"
        a=m.materialize(source,model,sha256=pin["sha256"],size=pin["bytes"],expected_chain="")
        model_entry={"path":str(model/"materialized.partial"),"kind":"materialized",
                     "evidence":spec(model/"complete.json"),"chain_sha256":a["chain_sha256"]}
        inv={"schema":"E1-FINAL-LAYOUT/1","expected":{n:pin for n in candidates},"candidates":candidates,"model":model_entry}
        return inv,flat,pin

    def validate(self,root,inv,pin,flat=None):
        path=root/"inventory.json"
        path.write_bytes(p.r.encoded(inv))
        with patch.object(p.r,"MODEL_PIN",pin["sha256"]),patch.object(p,"MODEL_BYTES",pin["bytes"]):
            return p.validate_layout(path,expected_inventory_sha256=spec(path)["sha256"],flat_root=flat)

    def test_flat_and_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            a=self.validate(root,inv,pin)
            self.assertEqual(a["status"],"BLOCKED")
            self.assertEqual(a["verified_count"],2)
            self.assertTrue(a["model_completion_verified"])
            self.assertFalse(a["physical_isolation"])
            b=self.validate(root,inv,pin,flat)
            self.assertEqual(b["status"],"BLOCKED")
            self.assertTrue(b["flat_candidate_layout_verified"])
            self.assertFalse(b["physical_isolation"])
            self.assertFalse(b["historical_inventory_verified"])
            self.assertTrue(b["model_independent_placement_verified"])
            self.assertFalse(b["runtime_identity_verified"])
            self.assertFalse(b["current_payload_sha256_verified"])
            self.assertEqual(b["independent_target_hash_evidence_count"],2)

    def test_missing_and_tampered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            inv["candidates"]["liba.so"]=None
            (flat/"libalias.so").write_bytes(b"x"*pin["bytes"])
            a=self.validate(root,inv,pin,flat)
            self.assertEqual(a["status"],"BLOCKED")
            self.assertEqual(a["missing_names"],["liba.so"])
            self.assertEqual(a["blocked_names"],["libalias.so"])
            self.assertEqual(a["verified_count"],0)

    def test_bad_model_chain_and_extra_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            inv["model"]["chain_sha256"]="0"*64
            (flat/"extra").write_bytes(b"extra")
            a=self.validate(root,inv,pin,flat)
            self.assertEqual(a["status"],"BLOCKED")
            self.assertFalse(a["physical_isolation"])
            self.assertFalse(a["model_completion_verified"])

    def test_reference_not_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            path=flat/"liba.so"
            record={"mode":"reference","name":path.name,"record":pin,"source_stat":p.snapshot(path),"clone_stat":None,
                    "official_member_provenance":None,"official_archive_sha256":None}
            ev=root/"reference.json"
            p.r.exclusive(ev,record)
            inv["candidates"][path.name]={"path":str(path),"kind":"reference","evidence":spec(ev),"chain_sha256":None}
            a=self.validate(root,inv,pin,flat)
            self.assertEqual(a["reference_count"],1)
            self.assertTrue(a["flat_candidate_layout_verified"])
            self.assertFalse(a["physical_isolation"])

    def test_hardlink_and_inventory_pin(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            os.link(flat/"liba.so",root/"hardlink")
            a=self.validate(root,inv,pin,flat)
            self.assertEqual(a["blocked_names"],["liba.so"])
            b=p.validate_layout(root/"inventory.json",expected_inventory_sha256="0"*64)
            self.assertEqual(b["status"],"BLOCKED")
            self.assertEqual(b["verified_count"],0)

    @unittest.skipUnless(platform.system()=="Linux" and platform.machine()=="x86_64","Linux digest backend required")
    def test_digest_reference(self):
        from research.lojban_tavi import local_information_gpu_digest as d
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            source=flat/"liba.so"
            checkpoint=root/"digest"
            first=d.advance(source,checkpoint,expected_chain="",chunk_bytes=63,expected_sha256=pin["sha256"])
            entry={"path":str(source),"kind":"digest-reference","evidence":spec(checkpoint/"000000000000.json"),"chain_sha256":first["chain"]}
            inv["candidates"][source.name]=entry
            partial=self.validate(root,inv,pin,flat)
            self.assertEqual(partial["blocked_names"],[source.name])
            final=d.advance(source,checkpoint,expected_chain=first["chain"],expected_sha256=pin["sha256"])
            entry.update(evidence=spec(checkpoint/"000000000001.json"),chain_sha256=final["chain"])
            completed=self.validate(root,inv,pin,flat)
            self.assertEqual(completed["verified_count"],2)
            self.assertEqual(completed["reference_count"],1)
            self.assertEqual(completed["independent_placement_count"],1)
            self.assertTrue(completed["flat_candidate_layout_verified"])
            self.assertFalse(completed["physical_isolation"])
            self.assertEqual(completed["status"],"BLOCKED")
            entry["chain_sha256"]="0"*64
            self.assertEqual(self.validate(root,inv,pin,flat)["blocked_names"],[source.name])
            entry["chain_sha256"]=final["chain"]
            last=checkpoint/"000000000001.json"
            raw=last.read_bytes()
            last.write_bytes(raw+b"\n")
            self.assertEqual(self.validate(root,inv,pin,flat)["blocked_names"],[source.name])
            last.write_bytes(raw)
            source.write_bytes(b"x"*pin["bytes"])
            self.assertEqual(self.validate(root,inv,pin,flat)["blocked_names"],[source.name])

    def test_historical_census(self):
        parent={f"lib-test-{i}.so":"0"*64 for i in range(40)}
        expected={**{n:{"sha256":h,"bytes":1} for n,h in parent.items()},**p.CUDA_LOCAL_PINS}
        with patch.object(p.r,"parent_pins",return_value=parent):
            self.assertTrue(p.historical_inventory_matches(expected))
            self.assertFalse(p.historical_inventory_matches({**expected,"libcublas.so.12":{"sha256":"0"*64,"bytes":1}}))
            self.assertFalse(p.historical_inventory_matches({n:v for n,v in expected.items() if n!="lib-test-0.so"}))

    def test_materialized_shared_source_and_bad_stat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            model=root/"model"
            contract=p.r.strict_json((model/"contract.json").read_bytes())
            initial=p.r.strict_json((model/"initial.json").read_bytes())["target_stat"]
            # A forged historical source must not share the target inode,
            # even if the external manifest and the whole chain are re-pinned.
            contract["source_stat"]["st_dev"]=initial["st_dev"]
            contract["source_stat"]["st_ino"]=initial["st_ino"]
            (model/"contract.json").write_bytes(p.r.encoded(contract))
            self.assertFalse(self.validate(root,inv,pin,flat)["model_completion_verified"])
            for key,value in (("st_nlink",2),("st_mode",0o040600),("st_mode",0o100700)):
                with self.assertRaises(ValueError):
                    p.checked_stat({**initial,key:value},nonexec=True)

    @unittest.skipUnless(platform.system()=="Linux","POSIX mode required")
    def test_executable_exact_copy_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            inv,flat,pin=self.fixture(root)
            target=flat/"liba.so"
            target.chmod(0o700)
            entry=inv["candidates"][target.name]
            ev=Path(entry["evidence"]["path"])
            record=p.r.strict_json(ev.read_bytes())
            record["target_stat"]=p.snapshot(target)
            ev.write_bytes(p.r.encoded(record))
            entry["evidence"]=spec(ev)
            self.assertEqual(self.validate(root,inv,pin,flat)["blocked_names"],[target.name])

if __name__=="__main__":
    unittest.main()
