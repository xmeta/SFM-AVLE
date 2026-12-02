"""Unit controls for the finite scope lowering; actual LVL execution is separate."""
from hashlib import sha256
import json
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
                  "freshness":"not_checked","authorization":"not_checked",
                  "ids":{"program":"a"*64,"facts":"b"*64,"query":"c"*64}}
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
        ids = {"program":"a"*64,"facts":"b"*64,"query":"c"*64}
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
                return dict(no_proof_resp, ids=dict(ids, facts="d"*64))
            with mock.patch.object(bridge, "execute", side_effect=fake_exec_mismatch):
                with self.assertRaisesRegex(ValueError,"proof context mismatch"):
                    bridge.run_lvl(str(fake_bin), "/nemo", "b"*64, doc, True, folder, cell)


    def test_strict_ids_and_version(self):
        result = {"format_version":1,"status":"unverified_result",
                  "answer":{"kind":"exists","value":False},
                  "freshness":"not_checked","authorization":"not_checked",
                  "ids":{"program":"a"*64,"facts":"b"*64,"query":"c"*64}}
        bridge.check_result(result,False,"unverified_result")
        for version in (True,1.0,"1",None):
            with self.assertRaisesRegex(ValueError,"LVL result mismatch"):
                bridge.check_result(dict(result,format_version=version),False,"unverified_result")
        for ids in (None,[],{"program":"a"*64},dict(result["ids"],facts="A"*64),
                    dict(result["ids"],query="c"*63),dict(result["ids"],extra="d"*64),
                    dict(result["ids"],program=1)):
            with self.assertRaisesRegex(ValueError,"bad LVL IDs"):
                bridge.check_result(dict(result,ids=ids),False,"unverified_result")

    def test_retained_evidence_and_call_order(self):
        doc = bridge.lower(("assert","see","xy","xy",False),bridge.DOMAINS,
                           bridge.world("see","xy",9))
        response = {"format_version":1,"status":"verified_complete",
                    "answer":{"kind":"exists","value":True},
                    "freshness":"not_checked","authorization":"not_checked",
                    "ids":{"program":"a"*64,"facts":"b"*64,"query":"c"*64},
                    "closure_id":"d"*64}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            calls = []
            def fake_exec(argv):
                calls.append(argv)
                if argv[1] == "run":
                    (folder/"proof.bin").write_bytes(b"mock proof, not LVL evidence")
                return response
            with mock.patch.object(bridge,"execute",side_effect=fake_exec):
                record = bridge.run_lvl("/lvl","/nemo","e"*64,doc,True,folder,
                                        {"mask":9},retain=True)
            self.assertEqual(calls,[
                ["/lvl","run",str(folder/"input.json"),"--nemo","/nemo",
                 "--nemo-sha256","e"*64,"--out",str(folder/"proof.bin")],
                ["/lvl","verify",str(folder/"input.json"),"--proof",str(folder/"proof.bin"),
                 "--id","d"*64,"--kind","closure"]])
            for filename,key in (("input.json","input_sha256"),("proof.bin","proof_sha256"),
                                 ("run.json","run_response_sha256"),("verify.json","verify_response_sha256")):
                self.assertEqual(record[key],sha256((folder/filename).read_bytes()).hexdigest())
            self.assertEqual(json.loads((folder/"run.json").read_bytes()),response)
            self.assertEqual(json.loads((folder/"verify.json").read_bytes()),response)
            self.assertEqual((folder/"input.json").read_bytes(),bridge.encoded(doc))
            with self.assertRaises(FileExistsError):
                bridge.run_lvl("/lvl","/nemo","e"*64,doc,True,folder,retain=True)

    def test_reject_changed_proof(self):
        doc = bridge.lower(("assert","see","xy","xy",False),bridge.DOMAINS,
                           bridge.world("see","xy",9))
        response = {"format_version":1,"status":"verified_complete",
                    "answer":{"kind":"exists","value":True},
                    "freshness":"not_checked","authorization":"not_checked",
                    "ids":{"program":"a"*64,"facts":"b"*64,"query":"c"*64},
                    "closure_id":"d"*64}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            def fake_exec(argv):
                (folder/"proof.bin").write_bytes(argv[1].encode())
                return response
            with mock.patch.object(bridge,"execute",side_effect=fake_exec):
                with self.assertRaisesRegex(ValueError,"LVL verify changed input or proof"):
                    bridge.run_lvl("/lvl","/nemo","e"*64,doc,True,folder,retain=True)
            self.assertFalse((folder/"verify.json").exists())


    def test_bundle_completion_and_interruption(self):
        # Mock the external parser and LVL only; exercise the real 256-cell
        # bridge and file writes. These are not real external proof results.
        decoded = []
        for row in bridge.paired_scope.build()["items"]:
            p,d,s,n = bridge.paired_scope.axes(row["ast"])
            decoded.append(dict(status="OK",act="assert",predicate=p,direction=d,scope=s,negated=n))
        parser = mock.Mock(stdout=json.dumps(decoded))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root/"lvl"
            binary.write_bytes(b"mock LVL")
            digest = sha256(binary.read_bytes()).hexdigest()
            playground = root/"playground.html"
            playground.write_bytes(b"mock parser")
            def fake_exec(argv):
                doc = json.loads(Path(argv[2]).read_bytes())
                return {"format_version":1,"status":"unverified_result",
                        "answer":{"kind":"exists","value":bridge.local_fixed_point(doc)},
                        "ids":{"program":"a"*64,"facts":"b"*64,"query":"c"*64},
                        "freshness":"not_checked","authorization":"not_checked"}
            target = root/"complete"
            with mock.patch.object(bridge.subprocess,"run",return_value=parser), \
                 mock.patch.object(bridge,"execute",side_effect=fake_exec):
                report = bridge.run(playground,binary,digest,evidence_dir=target)
                self.assertEqual(report["lvl_status"],"REFERENCE-UNVERIFIED")
                self.assertEqual(report["lvl_cells"],256)
                self.assertEqual(json.loads((target/"manifest.json").read_bytes()),report)
                self.assertEqual(report["evidence_context_sha256"],
                                 sha256((target/"context.json").read_bytes()).hexdigest())
                self.assertEqual(len({r["directory"] for r in report["lvl_records"]}),256)
                for rec in report["lvl_records"]:
                    folder = target/rec["directory"]
                    self.assertIn("tavi_surface",rec["cell"])
                    self.assertIn("lojban_surface",rec["cell"])
                    self.assertEqual(rec["input_sha256"],sha256((folder/"input.json").read_bytes()).hexdigest())
                    self.assertEqual(rec["run_response_sha256"],sha256((folder/"run.json").read_bytes()).hexdigest())
                    self.assertFalse((folder/"proof.bin").exists())
                with self.assertRaises(FileExistsError):
                    bridge.run(playground,binary,digest,evidence_dir=target)
                with self.assertRaisesRegex(ValueError,"requires new evidence directory"):
                    bridge.run(playground,binary,digest)
            interrupted = root/"interrupted"
            with mock.patch.object(bridge.subprocess,"run",return_value=parser), \
                 mock.patch.object(bridge,"execute",side_effect=ValueError("mock interruption")):
                with self.assertRaisesRegex(ValueError,"mock interruption"):
                    bridge.run(playground,binary,digest,evidence_dir=interrupted)
            self.assertTrue((interrupted/"context.json").exists())
            self.assertFalse((interrupted/"manifest.json").exists())


    def test_external_json_boundaries(self):
        for raw in ('{"x":1,"x":2}','{"x":1e999}','{"x":-1e999}'):
            with mock.patch.object(bridge.subprocess,"run",return_value=mock.Mock(stdout=raw)):
                with self.assertRaises(ValueError):
                    bridge.execute(["/mock-lvl","run","input.json"])
                with self.assertRaises(ValueError):
                    bridge.run(Path("/mock-playground.html"))
        with mock.patch.object(bridge.subprocess,"run",
                               return_value=mock.Mock(stdout='{"x":1e3}')):
            self.assertEqual(bridge.execute(["/mock-lvl","run","input.json"]),{"x":1000.0})


if __name__ == "__main__":
    unittest.main()
