"""Mock external dependencies; exercise full bundle generation and independent revalidation."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from research.lojban_tavi import lvl_scope_bridge as bridge, lvl_bundle_verify as verifier


class BundleTest(unittest.TestCase):
    def test_strict_json(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}',
                    b'{"x":-Infinity}',b'{"x":1e999}',b'{"x":-1e999}',
                    b'{"nested":[{"x":1e999}]}'):
            with self.assertRaises(ValueError):
                verifier.strict_json(raw)
        self.assertEqual(verifier.strict_json(b'{"x":1e3,"y":-1e3}'),{"x":1000.0,"y":-1000.0})
        with self.assertRaises(ValueError):
            verifier.exact({"x":True},{"x":1},"type mismatch")
        for value in (float("inf"),float("-inf"),float("nan")):
            with self.assertRaises(ValueError):
                bridge.encoded({"x":value})

    def test_full_closure_bundle_and_tampering(self):
        decoded = []
        for row in bridge.paired_scope.build()["items"]:
            p,d,s,n = bridge.paired_scope.axes(row["ast"])
            decoded.append(dict(status="OK",act="assert",predicate=p,direction=d,scope=s,negated=n))
        parser = mock.Mock(stdout=json.dumps(decoded))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary,nemo,playground = (root/name for name in ("lvl","nmo","playground.html"))
            for path in (binary,nemo,playground):
                path.write_bytes(path.name.encode())
            lv,nm = (sha256(path.read_bytes()).hexdigest() for path in (binary,nemo))
            bundle = root/"bundle"
            calls = []
            def fake_exec(argv):
                calls.append(argv[1])
                doc = json.loads(Path(argv[2]).read_bytes())
                proof = b"mock-proof-" + sha256(Path(argv[2]).read_bytes()).digest()
                cid = sha256(proof).hexdigest()
                if argv[1]=="run":
                    Path(argv[argv.index("--out")+1]).write_bytes(proof)
                else:
                    self.assertEqual(Path(argv[argv.index("--proof")+1]).read_bytes(),proof)
                    self.assertEqual(argv[argv.index("--id")+1],cid)
                return {"format_version":1,"status":"verified_complete",
                        "answer":{"kind":"exists","value":bridge.local_fixed_point(doc)},
                        "ids":{"program":"a"*64,"facts":"b"*64,"query":"c"*64},
                        "closure_id":cid,"freshness":"not_checked","authorization":"not_checked"}
            with mock.patch.object(bridge.subprocess,"run",return_value=parser), \
                 mock.patch.object(bridge,"execute",side_effect=fake_exec):
                report = bridge.run(playground,binary,lv,nemo,nm,bundle)
                self.assertEqual(calls,["run","verify"]*256)
                result = verifier.verify(bundle,playground)
                self.assertEqual(result["independent_proof_replay"],"NOT-RUN")
                self.assertEqual(result["bundle_cells"],256)
                self.assertEqual(verifier.verify(bundle,playground,binary,lv)["independent_proof_cells"],256)
                self.assertEqual(calls,["run","verify"]*256+["verify"]*256)
                manifest = bundle/"manifest.json"
                original = manifest.read_bytes()
                for key,value in (("lvl_cells",256.0),("certification_effect","VERIFIED")):
                    bad = dict(report,**{key:value})
                    manifest.write_bytes(bridge.encoded(bad))
                    with self.assertRaises(ValueError):
                        verifier.verify(bundle,playground)
                bad = dict(report,lvl_records=[report["lvl_records"][0]]*256)
                manifest.write_bytes(bridge.encoded(bad))
                with self.assertRaises(ValueError):
                    verifier.verify(bundle,playground)
                manifest.write_bytes(original)
                proof = bundle/"cell-000"/"proof.bin"
                original_proof = proof.read_bytes()
                proof.write_bytes(b"tampered")
                with self.assertRaisesRegex(ValueError,"file digest mismatch"):
                    verifier.verify(bundle,playground)
                proof.write_bytes(original_proof)
                source = bundle/"cell-000"/"input.json"
                original_input = source.read_bytes()
                source.write_bytes(b"{}")
                bad = json.loads(original)
                bad["lvl_records"][0]["input_sha256"] = sha256(b"{}").hexdigest()
                manifest.write_bytes(bridge.encoded(bad))
                with self.assertRaisesRegex(ValueError,"not reconstructed target"):
                    verifier.verify(bundle,playground)
                source.write_bytes(original_input)
                manifest.write_bytes(original)
                # Rehash the tampered response so the JSON guard, not the digest
                # check, must reject positive and negative exponent overflow.
                for filename,key in (("run.json","run_response_sha256"),
                                     ("verify.json","verify_response_sha256")):
                    response_path = bundle/"cell-000"/filename
                    response_raw = response_path.read_bytes()
                    for token in (b"1e999",b"-1e999"):
                        tampered = response_raw.rstrip()[:-1] + b',"model_atoms":' + token + b'}'
                        response_path.write_bytes(tampered)
                        bad = json.loads(original)
                        bad["lvl_records"][0][key] = sha256(tampered).hexdigest()
                        manifest.write_bytes(bridge.encoded(bad))
                        with self.assertRaisesRegex(ValueError,"nonfinite JSON number"):
                            verifier.verify(bundle,playground)
                    response_path.write_bytes(response_raw)
                    manifest.write_bytes(original)
                self.assertEqual(verifier.verify(bundle,playground)["bundle_cells"],256)
                extra = bundle/"extra"
                extra.write_bytes(b"unexpected")
                with self.assertRaisesRegex(ValueError,"inventory"):
                    verifier.verify(bundle,playground)
                extra.unlink()
                # Inject a publication failure; no complete manifest may appear.
                incomplete = root/"interrupted"
                with mock.patch.object(bridge.os,"replace",side_effect=OSError("mock rename failure")):
                    with self.assertRaisesRegex(OSError,"mock rename failure"):
                        bridge.run(playground,binary,lv,nemo,nm,incomplete)
                self.assertFalse((incomplete/"manifest.json").exists())
                self.assertTrue((incomplete/"manifest.pending").exists())


if __name__ == "__main__":
    unittest.main()
