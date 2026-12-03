"""Synthetic-only tests. No model, server, POST or repository writes."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_publication as p


class PublicationTest(unittest.TestCase):
    def fixture(self,root,complete=False):
        plan=p.encoded({"protocol":p.PROTOCOL,"requests":[{} for _ in range(p.N)]})
        manifest=p.encoded({"synthetic":True})
        pin=p.metadata(plan)["sha256"]
        mpin=p.metadata(manifest)["sha256"]
        blobs={"plan.json":plan,"runtime-manifest.json":manifest,"start.json":b"{}\n",
               "models.json":b'{"private":"not published"}',"server-local.log":b"/home/private-user/private.log",
               "health-00000.json":b"{}"}
        attempts=[]
        n=p.N if complete else 3
        for i in range(p.N):
            blobs[f"{i:03d}-wire.json"]=b"{}\n"
            if i>=n:
                continue
            failed=not complete and i==n-1
            raw=b"bad envelope" if failed else b'{"content":"ABBA"}\n'
            blobs[f"{i:03d}-response.json"]=raw
            a={"sequence":i,"state":"FAILED" if failed else "OBSERVED","response":p.metadata(raw),
               "http_status":200,"failure_message":"ENVELOPE" if failed else None}
            attempts.append(a)
            blobs[f"{i:03d}-attempt.json"]=p.encoded(a)
        status="COMPLETE" if complete else "STOPPED"
        summary={"protocol":p.PROTOCOL,"run_status":status,"observed_batches":n if complete else n-1,
                 "plan_sha256":pin,"manifest_sha256":mpin,"omitted_artifacts":[],
                 "artifact_verification":"ALL-LISTED-DIGESTS-MATCH"}
        blobs["end.json"]=p.encoded({"run_status":status,"attempts":attempts,
                                     "artifacts":{k:p.metadata(v) for k,v in blobs.items()}})
        blobs["summary.json"]=p.encoded(summary)
        for k,v in blobs.items():
            (root/k).write_bytes(v)
        def replay(path,pp,mp,omitted=()):
            self.assertEqual((pp,mp),(pin,mpin))
            self.assertEqual(p.census(path),{k:v for k,v in blobs.items() if k not in omitted})
            return {**summary,"omitted_artifacts":list(omitted),"artifact_verification":
                    "PARTIAL-ORIGINALS-NOT-VERIFIED" if omitted else "ALL-LISTED-DIGESTS-MATCH"}
        return blobs,pin,mpin,replay

    def test_complete_and_stopped(self):
        for complete in (True,False):
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                b,pin,mpin,replay=self.fixture(root,complete)
                m,mapping=p.build_publication(root,pin,mpin,replay=replay)
                self.assertFalse(m["observed_evidence"])
                self.assertFalse(m["real_run_record"])
                self.assertEqual(m["publication_module_sha256"],hashlib.sha256(Path(p.__file__).read_bytes()).hexdigest())
                self.assertIsNone(m["observed_batches"])
                self.assertEqual(m["synthetic_observed_batches"],180 if complete else 2)
                self.assertEqual(m["publication_status"],"SYNTHETIC-NOT-FOR-PUBLICATION")
                self.assertEqual(set(m["omitted_records"]),{"models.json","server-local.log","health-00000.json"})
                self.assertEqual(mapping,{ "synthetic-only/local_information_v050_evidence/"+k:v for k,v in b.items() if p.allowed(k)})
                self.assertEqual(m["public_records"],{k:p.record(v) for k,v in mapping.items()})
                for k,v in mapping.items():
                    self.assertEqual(m["public_records"][k]["git_blob_sha1"],hashlib.sha1(b"blob "+str(len(v)).encode()+b"\0"+v).hexdigest())
                self.assertEqual(m["replay_argv"].count("--omit"),3)
                self.assertEqual(m["replay_cwd"],".")
                self.assertEqual(p.census(root),b)
                with self.assertRaises(ValueError):
                    p.build_publication(root,pin,mpin,evidence_kind="OBSERVED",replay=replay)

    def test_unknown_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            b,pin,mpin,replay=self.fixture(root)
            (root/"180-wire.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                p.build_publication(root,pin,mpin,replay=replay)
            (root/"180-wire.json").unlink()
            (root/"000-wire.json").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                p.build_publication(root,pin,mpin,replay=replay)

    def test_privacy(self):
        for payload in ({"content":"/home/person/file"},{"content":"person@example.com"},
                        {"content":"C:\\Users\\person\\file"},{"api_key":"test"},
                        {"content":"Bearer fake_secret_1234"},{"content":"090-1234-5678"}):
            with self.assertRaises(ValueError):
                p.privacy_scan("000-response.json",p.encoded(payload))
        p.privacy_scan("000-response.json",b"bad envelope")
        p.privacy_scan("000-wire.json",b'{"content":"A/B, T/F, ABBA"}')

    def test_actual_fixture_plan_privacy(self):
        # Existing parent is public; do not load the model or execute a runner.
        from research.lojban_tavi import local_information_panel as panel
        plan=panel.build_panel()
        for r in plan["requests"]:
            p.privacy_scan(f"{r['sequence']:03d}-wire.json",p.encoded(r["wire"]))

    def test_real_runner_replay_synthetic_integration(self):
        # Use the actual pinned plan/manifest loaders and replay, never run().
        from research.lojban_tavi import local_information_pilot as runner
        plan=runner.build()
        raw=runner.old.encoded(plan)
        pin=runner.old.digest(raw)
        manifest=runner.build_manifest(pin)
        mraw=runner.old.encoded(manifest)
        mpin=runner.old.digest(mraw)
        now="2026-01-01T00:00:00+00:00"
        for count in (0,145,180):
            with self.subTest(count=count),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                complete=count==180
                start={"protocol":runner.PROTOCOL,"plan_sha256":pin,"manifest_sha256":mpin,
                       "wrapper_sha256":runner.old.file_digest(Path(runner.__file__)),"started_utc":now,
                       **{k:manifest[k] for k in ("model_sha256","server_sha256","runtime_dependencies")}}
                blobs={"plan.json":raw,"runtime-manifest.json":mraw,"start.json":runner.old.encoded(start),
                       "server-local.log":b"synthetic private log", "models.json":b"{}", "health-00000.json":b"{}"}
                attempts=[]
                for i,r in enumerate(plan["requests"]):
                    blobs[f"{i:03d}-wire.json"]=runner.old.encoded(r["wire"])
                    if i>=count:
                        continue
                    response=runner.old.encoded({"model":r["wire"]["model"],"choices":[
                        {"message":{"role":"assistant","content":r["gold"]},"finish_reason":"stop"}],
                        "usage":{"prompt_tokens":10,"completion_tokens":8,"total_tokens":18}})
                    a={"sequence":i,"arm":r["arm"],"task":r["task"],"wire_sha256":r["wire_sha256"],
                       "state":"OBSERVED","http_status":200,"failure_message":None,"response":p.metadata(response),
                       "elapsed_ns":1,"started_utc":now,"ended_utc":now}
                    attempts.append(a)
                    blobs[f"{i:03d}-attempt.json"]=runner.old.encoded(a)
                    blobs[f"{i:03d}-response.json"]=response
                end={"run_status":"COMPLETE" if complete else "STOPPED","failure_stage":None if complete else "REQUEST" if count else "STARTUP",
                     "failure_message":None if complete else "DEADLINE" if count else "STARTUP-ERROR",
                     "cleanup":{"status":"OWNED-LEADER-EXITED" if count else "NOT-STARTED","failure":None},
                     "elapsed_seconds":1,"ended_utc":now,"attempts":attempts,
                     "artifacts":{k:p.metadata(v) for k,v in blobs.items()}}
                blobs["end.json"]=runner.old.encoded(end)
                for n,v in blobs.items():
                    (root/n).write_bytes(v)
                with patch.object(runner,"run",side_effect=AssertionError("run forbidden")), \
                     patch.object(runner,"http",side_effect=AssertionError("HTTP forbidden")), \
                     patch.object(runner.subprocess,"Popen",side_effect=AssertionError("spawn forbidden")):
                    summary=runner.replay(root,pin,mpin)
                    blobs["summary.json"]=runner.old.encoded(summary)
                    (root/"summary.json").write_bytes(blobs["summary.json"])
                    m,mapping=p.build_publication(root,pin,mpin,replay=runner.replay)
                    self.assertFalse(m["real_run_record"])
                    self.assertFalse(m["observed_evidence"])
                    self.assertEqual(m["synthetic_observed_batches"],count)
                    self.assertEqual(summary["observed_batches"],count)
                    self.assertTrue(m["public_replay_equal_except_omission_metadata"])
                    self.assertEqual(p.census(root),blobs)
                    self.assertTrue(all(v==blobs[k.rsplit("/",1)[1]] for k,v in mapping.items()))
                    # Draft cannot be reclassified as real evidence.
                    if not runner.EXECUTION_READY:
                        with self.assertRaises(ValueError):
                            p.build_publication(root,pin,mpin,evidence_kind="OBSERVED")


if __name__=="__main__":
    unittest.main()
