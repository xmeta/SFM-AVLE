import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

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
