import pathlib
import tempfile
import unittest
from unittest.mock import patch
import os
from research.lojban_tavi import local_information_gpu_flat_stage as s


@unittest.skipUnless(hasattr(os,'copy_file_range'),'Linux kernel copy required')
class StageTest(unittest.TestCase):
    def fixture(self,root):
        source=root/'source';source.mkdir(); evidence=root/'inputs';evidence.mkdir()
        expected={};candidates={}
        for n,b in [('a.so',b'abc'),('a.so.1',b'abc')]:
            p=source/n;p.write_bytes(b);expected[n]={'bytes':len(b),'sha256':s.r.digest(b)}
            candidates[n]={'path':str(p),'evidence':{'path':str(evidence/'dummy')}}
        inv={'schema':'E1-FINAL-LAYOUT/1','expected':expected,'candidates':candidates};f=evidence/'inventory.json';f.write_bytes(s.r.encoded(inv));pin=s.r.digest(f.read_bytes())
        def candidate(n,p,e):
            path=pathlib.Path(e['path']);return {'path':path,'stat':s.layout.snapshot(path)}
        for m in (patch.object(s.layout,'historical_inventory_matches',return_value=True),patch.object(s.layout,'candidate',side_effect=candidate),patch.object(s.prefix,'check_capacity')):
            m.start();self.addCleanup(m.stop)
        return f,pin,source

    def test_stage_and_continuity(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);inv,pin,source=self.fixture(root);out=root/'out'
            result=s.stage(inv,pin,out,['a.so','a.so.1']);rp=s.r.digest(s.r.encoded(result))
            v=s.validate_stage(inv,pin,out,rp);self.assertEqual(v['verified_bytes'],6);self.assertFalse(v['full_flat_isolation_verified'])
            self.assertTrue(v['private_owner_mode_verified'])
            self.assertNotEqual((out/'flat/a.so').stat().st_ino,(out/'flat/a.so.1').stat().st_ino)
            self.assertNotEqual((out/'flat/a.so').stat().st_ino,(source/'a.so').stat().st_ino)
            with self.assertRaises(ValueError):s.stage(inv,pin,out,['a.so'])
            (out/'flat/extra.so').touch()
            with self.assertRaises(ValueError):s.validate_stage(inv,pin,out,rp)
            (out/'flat/extra.so').unlink()
            (out/'flat/a.so').chmod(0o700)
            with self.assertRaises(ValueError):s.validate_stage(inv,pin,out,rp)

    def test_budget_and_failure_no_retry(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);inv,pin,source=self.fixture(root);out=root/'out'
            with self.assertRaises(ValueError):s.stage(inv,pin,out,['a.so'],payload_limit=2)
            self.assertFalse(out.exists())
            with self.assertRaises(ValueError):s.stage(inv,pin,source/'new',['a.so'])
            self.assertFalse((source/'new').exists())
            with patch.object(s.os,'copy_file_range',return_value=0):
                with self.assertRaises(ValueError):s.stage(inv,pin,out,['a.so'])
            self.assertTrue((out/'evidence/failure.json').is_file());self.assertFalse((out/'evidence/report.json').exists())
            with self.assertRaises(ValueError):s.stage(inv,pin,out,['a.so'])

