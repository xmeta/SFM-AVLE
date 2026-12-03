import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.tavi import scope_phoneme as p


class ScopePhonemeTest(unittest.TestCase):
    def test_census(self):
        report = p.run()
        self.assertEqual(report["contract_blob"], "914a33d855032cc0f3d2f12bc46d0f40b4b70992")
        self.assertEqual(report["contract_sha256"], sha256(p.PATH.read_bytes()).hexdigest())
        self.assertEqual(report["execution_status"], "NOT-RUN")
        self.assertEqual(report["approved_audio_trials"], 0)
        self.assertEqual(report["certification_effect"], "NONE")
        self.assertEqual(report["official_scores"], "NOT-ASSESSED")
        self.assertEqual(report["registers"], {
            "scope-2": {"phonemes":128,"minimum_distance":1,"events":1152,"legal_cv_events":512,
                        "strict":{"correct":0,"wrong":288,"rejected":864},
                        "phoneme":{"correct":0,"wrong":288,"rejected":864}},
            "scope-3": {"phonemes":192,"minimum_distance":2,"events":1728,"legal_cv_events":768,
                        "strict":{"correct":0,"wrong":0,"rejected":1728},
                        "phoneme":{"correct":0,"wrong":0,"rejected":1728}},
            "scope-4": {"phonemes":256,"minimum_distance":3,"events":2304,"legal_cv_events":1024,
                        "strict":{"correct":1024,"wrong":0,"rejected":1280},
                        "phoneme":{"correct":2304,"wrong":0,"rejected":0}},
        })
        self.assertEqual(len(report["stimuli"]),96)
        self.assertEqual({r["id"] for r in report["stimuli"]},set(report["gold_by_id"]))
        for r in report["stimuli"]:
            self.assertEqual(set(r),{"id","register","text","phi"})
            self.assertEqual(list(p.phoneme_decode(r["register"],r["phi"])),
                             report["gold_by_id"][r["id"]])

    def test_rhotic_and_roles(self):
        text = "rakara"
        phi = ("ɾ","a","k","a","ɾ","a")
        self.assertEqual(p.text_to_phi("scope-3",text),phi)
        self.assertEqual(p.phi_to_text("scope-3",phi),text)
        wanted = ("assert","help","yx","xy",False)
        self.assertEqual(p.phoneme_decode("scope-3",phi),wanted)
        clean = tuple("kakakaka")
        corrupted = ("a",)+clean[1:]
        self.assertFalse(p.legal_cv(corrupted))
        with self.assertRaises(ValueError):
            p.strict_decode("scope-4",corrupted)
        self.assertEqual(p.phoneme_decode("scope-4",corrupted),
                         ("assert","see","xy","xy",False))
        with self.assertRaises(ValueError):
            p.phi_to_text("scope-4",corrupted)
        with self.assertRaises(ValueError):
            p.text_to_phi("scope-4","kikakaka")

    def test_outside_model(self):
        with self.assertRaises(ValueError):
            p.phoneme_decode("scope-4",tuple("kakakak"))
        with self.assertRaises(ValueError):
            p.phoneme_decode("scope-4",tuple("xakakaka"))
        # Two vowel substitutions move toward a different valid meaning.
        self.assertEqual(p.phoneme_decode("scope-4",tuple("kikakika")),
                         ("assert","see","xy","xy",True))

    def test_contract_change(self):
        raw = p.PATH.read_bytes()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"contract.json"
            with patch.object(p,"PATH",path):
                with self.assertRaises(FileNotFoundError):
                    p.run()
                path.write_bytes(raw+b" ")
                with self.assertRaisesRegex(ValueError,"contract changed"):
                    p.run()


if __name__=="__main__":
    unittest.main()
