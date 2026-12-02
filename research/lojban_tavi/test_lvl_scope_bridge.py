"""Unit controls for the finite scope lowering; actual LVL execution is separate."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from research.lojban_tavi import lvl_scope_bridge as bridge


class FiniteScopeBridgeTest(unittest.TestCase):
    def test_distinct_scope_and_negation(self):
        w = bridge.world("see","xy",9)
        for s,n,gold in (("xy",False,True),("yx",False,False),
                         ("xy",True,False),("yx",True,True)):
            d = bridge.lower(("assert","see","xy",s,n),bridge.DOMAINS,w)
            self.assertEqual(bridge.local_fixed_point(d),gold)
            self.assertEqual(len(d["facts"]),16)
            self.assertEqual(d["query"],{"kind":"exists","atom":bridge.atom("sat","ok")})

    def test_complete_world_required(self):
        w = bridge.world("see","xy",9)
        axes = ("assert","see","xy","xy",False)
        key = next(iter(w))
        missing = dict(w)
        del missing[key]
        nonbool = dict(w)
        nonbool[key] = 1
        extra = dict(w)
        extra[("see","xy","a0","b9")] = False
        for invalid in (missing,nonbool,extra):
            with self.assertRaisesRegex(ValueError,"complete and Boolean"):
                bridge.lower(axes,bridge.DOMAINS,invalid)

    def test_reject_unsupported_inputs(self):
        w = bridge.world("see","xy",9)
        for axes in (("ask","see","xy","xy",False),
                     ("assert","unknown","xy","xy",False),
                     ("assert","see","xx","xy",False),
                     ("assert","see","xy","xx",False),
                     ("assert","see","xy","xy",1)):
            with self.assertRaisesRegex(ValueError,"unsupported axes"):
                bridge.lower(axes,bridge.DOMAINS,w)
        with self.assertRaisesRegex(ValueError,"unsupported domains"):
            bridge.lower(("assert","see","xy","xy",False),{"x":("a0",),"y":("b0",)},w)

    def test_explicit_dual_rails(self):
        w = bridge.world("help","yx",5)
        d = bridge.lower(("assert","help","yx","yx",True),bridge.DOMAINS,w)
        keys = {bridge.ground_key(d,a) for a in d["facts"]}
        for (p,e,a,b),truth in w.items():
            self.assertIn((bridge.rail(p,e,truth),a,b),keys)
            self.assertNotIn((bridge.rail(p,e,not truth),a,b),keys)
        self.assertEqual(len(keys),16)

    def test_unverified_status_is_not_verified(self):
        result = {"format_version":1,"status":"unverified_result",
                  "answer":{"kind":"exists","value":False},
                  "freshness":"not_checked","authorization":"not_checked"}
        bridge.check_result(result,False,"unverified_result")
        with self.assertRaisesRegex(ValueError,"LVL result mismatch"):
            bridge.check_result(result,False,"verified_complete")
        with self.assertRaisesRegex(ValueError,"LVL result mismatch"):
            bridge.check_result(result,True,"unverified_result")
        for bad in (
            None,
            [],
            dict(result, answer={"kind":"exists","value":0}),
            dict(result, answer={"kind":"exists","value":1}),
            dict(result, answer="False"),
        ):
            with self.assertRaisesRegex(ValueError,"LVL result mismatch"):
                bridge.check_result(bad,False,"unverified_result")

    def test_checked_binary_and_run_lvl_controls(self):
        w = bridge.world("see","xy",9)
        doc = bridge.lower(("assert","see","xy","xy",False),bridge.DOMAINS,w)
        cell = {"predicate":"see","direction":"xy","scope":"xy","negated":False,"mask":9}
        cid = "a" * 64
        ids = {"schema":"s1","rules":"r1"}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            fake_bin = folder / "fake-lvl"
            fake_bin.write_bytes(b"stub-binary")
            good_hash = sha256(b"stub-binary").hexdigest()
            self.assertEqual(bridge.checked_binary(fake_bin, good_hash), str(fake_bin.resolve()))
            with self.assertRaisesRegex(ValueError,"unapproved executable digest"):
                bridge.checked_binary(fake_bin, "0" * 64)
            with self.assertRaisesRegex(ValueError,"unapproved executable digest"):
                bridge.checked_binary(fake_bin, good_hash[:16])

            # Reference-only path records cell metadata and input digest.
            ref_resp = {"format_version":1,"status":"unverified_result",
                        "answer":{"kind":"exists","value":True},"ids":ids,
                        "freshness":"not_checked","authorization":"not_checked"}
            with mock.patch.object(bridge, "execute", return_value=ref_resp):
                rec = bridge.run_lvl(str(fake_bin), None, None, doc, True, folder, cell)
            self.assertEqual(rec["cell"], cell)
            self.assertEqual(rec["status"], "unverified_result")
            self.assertEqual(rec["input_sha256"], sha256(bridge.encoded(doc)).hexdigest())
            self.assertNotIn("closure_id", rec)

            # Verified path requires valid closure_id, proof file, and matching verify response.
            def fake_exec_ok(argv):
                if argv[1] == "run":
                    (folder / "proof.bin").write_bytes(b"proof-bytes")
                return {"format_version":1,"status":"verified_complete",
                        "answer":{"kind":"exists","value":True},"ids":ids,
                        "closure_id":cid,"freshness":"not_checked","authorization":"not_checked"}
            with mock.patch.object(bridge, "execute", side_effect=fake_exec_ok):
                rec_v = bridge.run_lvl(str(fake_bin), "/nemo", "b"*64, doc, True, folder, cell)
            self.assertEqual(rec_v["closure_id"], cid)
            self.assertEqual(rec_v["proof_sha256"], sha256(b"proof-bytes").hexdigest())
            self.assertFalse((folder / "proof.bin").exists())

            # Reject non-string closure_id.
            bad_cid_resp = {"format_version":1,"status":"verified_complete",
                            "answer":{"kind":"exists","value":True},"ids":ids,
                            "closure_id":None,"freshness":"not_checked","authorization":"not_checked"}
            with mock.patch.object(bridge, "execute", return_value=bad_cid_resp):
                with self.assertRaisesRegex(ValueError,"bad closure ID"):
                    bridge.run_lvl(str(fake_bin), "/nemo", "b"*64, doc, True, folder, cell)

            # Reject missing proof file.
            no_proof_resp = dict(bad_cid_resp, closure_id=cid)
            with mock.patch.object(bridge, "execute", return_value=no_proof_resp):
                with self.assertRaisesRegex(ValueError,"missing closure proof"):
                    bridge.run_lvl(str(fake_bin), "/nemo", "b"*64, doc, True, folder, cell)

            # Reject proof context mismatch on verify.
            def fake_exec_mismatch(argv):
                if argv[1] == "run":
                    (folder / "proof.bin").write_bytes(b"proof-bytes")
                    return no_proof_resp
                return dict(no_proof_resp, ids={"schema":"other"})
            with mock.patch.object(bridge, "execute", side_effect=fake_exec_mismatch):
                with self.assertRaisesRegex(ValueError,"proof context mismatch"):
                    bridge.run_lvl(str(fake_bin), "/nemo", "b"*64, doc, True, folder, cell)


if __name__ == "__main__":
    unittest.main()
