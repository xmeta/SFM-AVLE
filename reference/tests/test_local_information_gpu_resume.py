"""Small synthetic filesystem tests; no actual runtime/model files."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_resume as p


class ResumeTest(unittest.TestCase):
    def fixture(self,root):
        source=root/"r2"
        (source/"private-static").mkdir(parents=True)
        (source/"runtime").mkdir()
        data={"liba.so":b"first","libb.so":b"second"}
        pins={"llama-server":p.CPU_SERVER_PIN}
        for name,raw in data.items():
            (source/"runtime"/name).write_bytes(raw)
            rec={"sha256":p.digest(raw),"bytes":len(raw)}
            pins[name]=rec["sha256"]
            p.exclusive(source/"private-static"/(name+".staged.json"),rec)
        cat=p.catalog(source,pins)
        checkpoint=root/"checkpoint.json"
        p.exclusive(checkpoint,cat)
        return source,checkpoint,p.digest(checkpoint.read_bytes()),cat

    def test_incremental_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,cat=self.fixture(root)
            out=root/"new"
            self.assertFalse(cat["content_verified_this_catalog"])
            kw=dict(checkpoint=cp,checkpoint_pin=pin)
            r=p.resume(src,out,**kw)
            self.assertEqual(r["verified_names"],["liba.so"])
            self.assertEqual(r["pending_names"],["libb.so"])
            with patch.object(p,"hash_unit",wraps=p.hash_unit) as hash_unit:
                r=p.resume(src,out,**kw)
                hash_unit.assert_called_once()
                self.assertEqual(hash_unit.call_args.args[0].name,"libb.so")
            with patch.object(p,"hash_unit",side_effect=AssertionError("blind rehash")):
                r=p.resume(src,out,**kw)
            self.assertEqual(r["verified_names"],["liba.so","libb.so"])
            self.assertFalse(r["full_runtime_identity_verified"])
            self.assertFalse(r["staged_census_verified"])
            self.assertIsNone(r["official_archive_member_provenance"])
            self.assertEqual(r["new_units_attempted"],0)

    def test_pin_and_toctou(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            with self.assertRaises(ValueError):
                p.resume(src,root/"new",checkpoint=cp,checkpoint_pin="0"*64)
            (src/"runtime"/"liba.so").write_bytes(b"other")
            with self.assertRaises(ValueError):
                p.resume(src,root/"new",checkpoint=cp,checkpoint_pin=pin)
            self.assertFalse((root/"new").exists())

    def test_timeout_keeps_partial_and_no_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            kw=dict(checkpoint=cp,checkpoint_pin=pin)
            out=root/"new"
            with patch.object(p,"hash_unit",side_effect=TimeoutError):
                r=p.resume(src,out,**kw)
            self.assertEqual(r["blocked_names"],["liba.so"])
            self.assertTrue(out.joinpath("units","liba.so","failure.json").is_file())
            self.assertFalse(out.joinpath("units","liba.so","verified.json").exists())
            r=p.resume(src,out,**kw)
            self.assertEqual(r["verified_names"],["libb.so"])
            self.assertEqual(r["blocked_names"],["liba.so"])

    def test_reflink_failure_no_copy_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            out=root/"new"
            def fail(src,dst,fp,deadline):
                dst.write_bytes(b"partial")
                raise OSError("unsupported")
            with patch.object(p,"clone_unit",side_effect=fail),patch.object(p,"hash_unit") as h:
                r=p.resume(src,out,checkpoint=cp,checkpoint_pin=pin,mode="reflink")
                h.assert_not_called()
            self.assertEqual(r["blocked_names"],["liba.so"])
            self.assertEqual(out.joinpath("units","liba.so","clone").read_bytes(),b"partial")
            self.assertFalse(out.joinpath("units","liba.so","verified.json").exists())

    def test_hardlink_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            os.link(src.joinpath("runtime","liba.so"),root/"hardlink")
            with self.assertRaises(ValueError):
                p.resume(src,root/"new",checkpoint=cp,checkpoint_pin=pin)

    def test_no_runtime_dependency(self):
        self.assertNotIn("local_information_gpu_runtime",p.__dict__)

    def test_explicit_selection_and_byte_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            out=root/"new"
            kw=dict(checkpoint=cp,checkpoint_pin=pin)
            with patch.object(p,"hash_unit") as h:
                r=p.resume(src,out,**kw,units=["libb.so"],max_bytes=5)
                h.assert_not_called()
            self.assertEqual(r["byte_budget_deferred_names"],["libb.so"])
            r=p.resume(src,out,**kw,units=["libb.so"],max_bytes=6)
            self.assertEqual(r["verified_names"],["libb.so"])
            self.assertEqual(r["new_unit_bytes_reserved"],6)
            self.assertEqual(r["pending_names"],["liba.so"])
            r=p.resume(src,out,**kw,max_bytes=5)
            self.assertEqual(r["reused_local_result_names"],["libb.so"])
            self.assertEqual(r["new_unit_bytes_reserved"],5)
            for selection in (["unknown"],["liba.so","liba.so"],[]):
                with self.assertRaises(ValueError):
                    p.resume(src,out,**kw,units=selection)
            with self.assertRaises(ValueError):
                p.resume(src,out,**kw,max_bytes=p.MAX_BYTES+1)

    def test_prior_intent_and_failure_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            out=root/"new"
            kw=dict(checkpoint=cp,checkpoint_pin=pin)
            p.resume(src,out,**kw)
            unit=out/"units"/"liba.so"
            intent=unit/"intent.json"
            raw=intent.read_bytes()
            intent.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                p.resume(src,out,**kw)
            intent.write_bytes(raw)
            p.exclusive(unit/"failure.json",{"synthetic":True})
            with self.assertRaises(ValueError):
                p.resume(src,out,**kw)

    def test_symlink_root_before_resolve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,_=self.fixture(root)
            link=root/"link"
            try:
                link.symlink_to(src,target_is_directory=True)
            except OSError:
                self.skipTest("symlink unavailable on host")
            with self.assertRaises(ValueError):
                p.resume(link,root/"new",checkpoint=cp,checkpoint_pin=pin)
            with self.assertRaises(ValueError):
                p.resume(src,link/"new",checkpoint=cp,checkpoint_pin=pin)

    def test_catalog_inventory_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,cat=self.fixture(root)
            pins={"llama-server":p.CPU_SERVER_PIN,**{f"lib{i}.so":"0"*64 for i in range(40)}}
            with self.assertRaisesRegex(ValueError,"inventory limit"):
                p.catalog(src,pins)
            oversized={**cat,"expected_names":[f"lib{i}.so" for i in range(44)]}
            with self.assertRaisesRegex(ValueError,"inventory limit"):
                p.verify_catalog(src,oversized)
            for i in range(42):
                (src/"private-static"/f"lib-extra-{i}.so.staged.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError,"checkpoint inventory limit"):
                p.catalog(src,{"llama-server":p.CPU_SERVER_PIN})

    def test_catalog_and_verify_reject_linked_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,cp,pin,cat=self.fixture(root)
            pins={"llama-server":p.CPU_SERVER_PIN,**{n:v["record"]["sha256"] for n,v in cat["items"].items()}}
            # Exercise both entry points even on hosts without symlink creation privileges.
            original=Path.is_symlink
            for linked in (src.parent,src,src/"runtime",src/"private-static"):
                with self.subTest(linked=linked.name),patch.object(Path,"is_symlink",lambda q: q==linked or original(q)):
                    with self.assertRaisesRegex(ValueError,"symlink root or ancestor"):
                        p.catalog(src,pins)
                    with self.assertRaisesRegex(ValueError,"symlink root or ancestor"):
                        p.verify_catalog(src,cat)
            if hasattr(Path,"is_junction"):
                with patch.object(Path,"is_junction",lambda q:q==src/"runtime"):
                    with self.assertRaisesRegex(ValueError,"symlink root or ancestor"):
                        p.verify_catalog(src,cat)

    def test_nonblock_open_flags(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"small"
            path.write_bytes(b"x")
            with patch.object(p.os,"open",wraps=os.open) as opened:
                self.assertEqual(p.small(path),b"x")
                flags=opened.call_args.args[1]
                if os.name=="posix":
                    self.assertTrue(flags & os.O_NONBLOCK)
                else:
                    self.assertTrue(flags & getattr(os,"O_BINARY",0))


if __name__=="__main__":
    unittest.main()
