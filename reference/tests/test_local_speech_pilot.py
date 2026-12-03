import json
import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

from research.tavi import local_speech_pilot as p


class LocalSpeechPilotTest(unittest.TestCase):
    def test_plan(self):
        stimuli,gold=p.plan()
        rows=stimuli["rows"]
        self.assertEqual(len(rows),32)
        self.assertEqual({r["id"] for r in rows},{f"stim-{i:03d}" for i in range(65,97)})
        self.assertEqual([r["id"] for r in rows],sorted(gold["by_id"],
                         key=lambda s:sha256(("SCOPE-LOCAL-SPEECH-PILOT/0.1.0:"+s).encode()).hexdigest()))
        self.assertEqual(gold["by_id"]["stim-065"],{"phi":list("kakakaka"),
                        "meaning":["assert","see","xy","xy",False]})
        self.assertEqual(gold["by_id"]["stim-066"]["phi"],list("kakikita"))
        for r in rows:
            self.assertEqual(set(r),{"id","text"})
            self.assertEqual(p.replay.PHI.text_to_phi("scope-4",r["text"]),
                             tuple(gold["by_id"][r["id"]]["phi"]))

    def test_ctc(self):
        vocab={"<pad>":0,"k":1,"a":2,"tʃ":3,"<unk>":4,"|":5}
        self.assertEqual(p.ctc_tokens([1,1,0,1,2,2,3,3,4,5,0],vocab,0),
                         ([1,1,2,3,4,5],["k","k","a","tʃ","<unk>","|"]))
        self.assertEqual(p.ctc_tokens([0,0],vocab,0),([],[]))
        self.assertEqual(p.ctc_tokens([],vocab,0),([],[]))
        for ids,v,blank in (([6],vocab,0),([True],vocab,0),([0],vocab,7),
                            ([0],{"a":0,"b":0},0)):
            with self.subTest(ids=ids,v=v,blank=blank),self.assertRaises(ValueError):
                p.ctc_tokens(ids,v,blank)

    def test_prepare_no_audio(self):
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/"pilot"
            with patch.object(p.subprocess,"run",side_effect=AssertionError("no subprocess")):
                p.prepare(out)
            self.assertEqual({f.name for f in out.iterdir()},{"stimuli.json","gold.json","plan.json"})
            manifest=json.loads((out/"plan.json").read_bytes())
            self.assertEqual(manifest["stimuli_sha256"],p.file_hash(out/"stimuli.json"))
            self.assertEqual(manifest["gold_sha256"],p.file_hash(out/"gold.json"))
            self.assertEqual(manifest["planned_trials"],32)
            self.assertEqual(manifest["approved_audio_trials"],0)
            with self.assertRaises(FileExistsError):
                p.prepare(out)

    def test_execute_rejects_digest_before_execution(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"preflight.json"
            path.write_bytes(b"{}")
            with patch.object(p,"preflight",side_effect=AssertionError("no preflight")):
                with self.assertRaisesRegex(ValueError,"approved manifest digest"):
                    p.execute(Path(tmp)/"out",path,"bad")
            self.assertFalse((Path(tmp)/"out").exists())

    def test_execute_success_and_failure_evidence(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            out=root/"run"
            registered={"paths":{"exe":"local-espeak","data":"espeak-ng-data",
                                 "model":"local-model"},"blank":0}
            # Deliberately different key order, indentation and no trailing LF.
            raw=json.dumps(registered,indent=4).encode()
            manifest=root/"approved.json"
            manifest.write_bytes(raw)
            self.assertNotEqual(raw,p.encoded(registered))
            ids=[r["id"] for r in p.plan()[0]["rows"]]
            calls=[]
            def command(args,**kw):
                calls.append(args)
                self.assertEqual(kw,{"capture_output":True,"check":True,"timeout":30})
                if "-w" in args:
                    wav=Path(args[args.index("-w")+1])
                    wav.write_bytes(b"partial-or-complete-wave")
                    sid=wav.parent.name
                    if sid==ids[0]:
                        raise subprocess.CalledProcessError(7,args,output=b"tts partial out",
                                                            stderr=b"tts error bytes")
                    if sid==ids[1]:
                        raise subprocess.TimeoutExpired(args,30,output=b"timeout out",
                                                         stderr=b"timeout err")
                    return subprocess.CompletedProcess(args,0,b"tts out",b"tts err")
                if len(calls)==4:
                    raise subprocess.CalledProcessError(8,args,output=b"ipa partial",
                                                        stderr=b"ipa failed")
                return subprocess.CompletedProcess(args,0,b"diagnostic IPA",b"ipa stderr")
            def recognize(listener,trial,x,actual,rec):
                if trial.name==ids[3]:
                    raise RuntimeError("ASR failed")
                z=[]  # successful empty recognition is observed, not missing.
                p.write_new(trial/"recognition.json",
                            {"frame_ids":[0],"collapsed_ids":[],"tokens":z})
                return z
            with patch.object(p,"preflight",return_value=registered), \
                 patch.object(p,"load_listener",return_value=object()) as load, \
                 patch.object(p.subprocess,"run",side_effect=command), \
                 patch.object(p,"audio_input",return_value=(Mock(tobytes=lambda:b"input"),{})), \
                 patch.object(p,"recognize",side_effect=recognize) as asr:
                p.execute(out,manifest,p.digest(raw))
            self.assertEqual((out/"preflight.json").read_bytes(),raw)
            self.assertEqual(p.file_hash(out/"preflight.json"),p.digest(raw))
            self.assertEqual((out/"preflight.recomputed.json").read_bytes(),p.encoded(registered))
            self.assertTrue((out/"start.json").is_file())
            self.assertTrue((out/"initialized.json").is_file())
            load.assert_called_once()
            self.assertEqual(sum("-w" in x for x in calls),32)
            self.assertEqual(sum("--ipa=1" in x for x in calls),30)
            self.assertEqual(asr.call_count,29)
            def read(sid,name):
                return json.loads((out/sid/name).read_bytes())
            first=out/ids[0]
            self.assertEqual((first/"tts.stdout").read_bytes(),b"tts partial out")
            self.assertEqual((first/"tts.stderr").read_bytes(),b"tts error bytes")
            info=read(ids[0],"tts.command.json")
            self.assertEqual((info["status"],info["returncode"]),("FAILED",7))
            self.assertEqual(info["stderr_sha256"],p.digest(b"tts error bytes"))
            self.assertEqual(read(ids[0],"status.json")["wav_sha256"],
                             p.file_hash(first/"original.wav"))
            info=read(ids[1],"tts.command.json")
            self.assertEqual((info["status"],info["timeout_seconds"]),("TIMEOUT",30))
            self.assertEqual((out/ids[1]/"tts.stderr").read_bytes(),b"timeout err")
            self.assertEqual((out/ids[2]/"tts.ipa.txt").read_bytes(),b"ipa partial")
            self.assertEqual(read(ids[2],"status.json")["stage"],"ipa-diagnostic")
            self.assertIn("asr_wall_ns",read(ids[3],"status.json"))
            self.assertEqual(read(ids[3],"status.json")["stage"],"asr")
            self.assertEqual(read(ids[4],"status.json")["status"],"OBSERVED")
            summary=json.loads((out/"summary.json").read_bytes())
            self.assertEqual(summary["run_status"],"COMPLETED")
            self.assertEqual(summary["preflight_sha256"],p.file_hash(out/"preflight.json"))
            self.assertEqual(summary["observations_sha256"],p.file_hash(out/"observations.json"))
            self.assertEqual(len(summary["trial_status"]),32)
            for mode in summary["paired_diagnostic"]["totals"].values():
                self.assertEqual((mode["missing"],mode["rejected"]),(4,28))

    def test_initialization_failure_and_output_collision(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            manifest=root/"approved.json"
            registered={"paths":{"exe":"x","data":"y","model":"z"}}
            raw=p.encoded(registered)
            manifest.write_bytes(raw)
            out=root/"run"
            with patch.object(p,"preflight",return_value=registered) as pre, \
                 patch.object(p,"load_listener",side_effect=RuntimeError("load failed")) as load, \
                 patch.object(p.subprocess,"run",side_effect=AssertionError("no audio")):
                with self.assertRaisesRegex(RuntimeError,"load failed"):
                    p.execute(out,manifest,p.digest(raw))
                self.assertEqual(pre.call_count,1)
                load.assert_called_once()
                with self.assertRaises(FileExistsError):
                    p.execute(out,manifest,p.digest(raw))
                self.assertEqual(pre.call_count,1)
                load.assert_called_once()
            self.assertEqual((out/"preflight.json").read_bytes(),raw)
            self.assertTrue((out/"start.json").exists())
            self.assertTrue((out/"initialization-timing.json").exists())
            self.assertFalse((out/"initialized.json").exists())
            summary=json.loads((out/"summary.json").read_bytes())
            self.assertEqual((summary["run_status"],summary["run_stage"]),("FAILED","initialization"))
            self.assertEqual(len(summary["trial_status"]),32)
            self.assertTrue(all(x["status"]=="NOT-STARTED" for x in summary["trial_status"]))
            self.assertEqual(summary["paired_diagnostic"]["totals"]["selective"]["missing"],32)

    def test_stop_retains_denominator(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            registered={"paths":{"exe":"x","data":"y","model":"z"}}
            raw=p.encoded(registered)
            manifest=root/"approved.json"
            manifest.write_bytes(raw)
            out=root/"run"
            with patch.object(p,"preflight",return_value=registered), \
                 patch.object(p,"load_listener",return_value=object()), \
                 patch.object(p.subprocess,"run",side_effect=KeyboardInterrupt) as run:
                with self.assertRaises(KeyboardInterrupt):
                    p.execute(out,manifest,p.digest(raw))
                run.assert_called_once()
            summary=json.loads((out/"summary.json").read_bytes())
            self.assertEqual((summary["run_status"],summary["run_stage"]),("STOPPED","trials"))
            self.assertEqual(summary["trial_status"][0]["status"],"STOPPED")
            self.assertTrue(all(x["status"]=="NOT-STARTED" for x in summary["trial_status"][1:]))
            self.assertEqual(summary["paired_diagnostic"]["totals"]["selective"]["missing"],32)

    def test_contract_change(self):
        raw=p.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            with patch.object(p,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    p.plan()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    p.plan()


if __name__=="__main__":
    unittest.main()
