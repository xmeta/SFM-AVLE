"""Synthetic controls for the common-scope report; real parser run is separate in CI."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from research.lojban_tavi import matched_scope as m


class MatchedScopeTest(unittest.TestCase):
    def test_registered_population_and_independent_truth(self):
        c,_,rows=m.prepare()
        self.assertEqual(len(rows),16)
        self.assertEqual(len(c["candidates"]),8)
        for row in rows:
            for w in c["population"]["world_ids"]:
                self.assertEqual(m.independent_truth(row["meaning"][1:],w),
                                 m.worlds.evaluate(row["ast"],w))

    def test_inherited_compact_source_mutation_rejected(self):
        # Simulate a changed file read, without modifying the working tree
        # or the directly pinned contract. The mapping remains a bijection.
        read_bytes = Path.read_bytes
        target = m.ROOT / "research/tavi/compact.py"
        raw = read_bytes(target)
        changed = raw.replace(b'for v in "ai"', b'for v in "ia"')
        self.assertNotEqual(raw,changed)
        def altered(path):
            return changed if path==target else read_bytes(path)
        with patch.object(Path,"read_bytes",altered):
            for call in (m.contract,m.prepare,lambda:m.run("unused")):
                with self.subTest(call=call),self.assertRaisesRegex(ValueError,
                        "scope-code parent changed: research/tavi/compact.py"):
                    call()

    def test_runtime_alphabet_mismatch_rejected(self):
        alphabet=m.code.ALPHABET
        with patch.object(m.code,"ALPHABET",(alphabet[1],alphabet[0],*alphabet[2:])):
            with self.assertRaisesRegex(ValueError,"scope-code alphabet changed"):
                m.contract()

    def test_report_preserves_failed_denominator(self):
        _,_,rows=m.prepare()
        observations=[]
        for row in rows:
            observations.append(dict(zip(("act","predicate","direction","scope","negated"),
                                         row["meaning"],strict=True),status="OK"))
        observations[0]={"status":"UNSUPPORTED_FRAGMENT"}
        # Synthetic parser response exercises failure reporting only.
        with patch.object(m.subprocess,"run",return_value=SimpleNamespace(stdout=json.dumps(observations))):
            result=m.run("unused-synthetic-parser")
        bad=result["candidates"]["lojban"]
        self.assertEqual((bad["structure_matches"],bad["structure_denominator"]),(15,16))
        self.assertEqual((bad["world_matches"],bad["world_denominator"]),(120,128))
        self.assertFalse(bad["cost_qualified"])
        self.assertNotIn("lojban",[arm for group in result["qualified_length_order"] for arm in group["candidates"]])
        for arm in ("ja","en","mini","tavi","scope-2","scope-3","scope-4"):
            self.assertTrue(result["candidates"][arm]["cost_qualified"])
        self.assertEqual(result["questions"],"NOT-COMPARABLE-NOT-REGISTERED-FOR-ALL")
        self.assertEqual(result["audio"],"NOT-MEASURED")
        self.assertEqual(result["certification_effect"],"NONE")


if __name__=="__main__":
    unittest.main()
