"""Frozen Tier 0 semantics and phoneme checks, with no runtime dependency."""
import json
from itertools import combinations
from pathlib import Path
import unittest

DIR = Path(__file__).resolve().parents[2] / "research/tavi/roots"
SIGNATURES = """
exists referent:entity
identical left:entity right:entity
member element:entity collection:set
subset smaller:set larger:set
before earlier:time later:time
holds claim:proposition instant:time
persists claim:proposition start:time end:time
changes subject:entity initial:proposition final:proposition
causes cause:proposition effect:proposition
observes observer:entity fact:proposition
confirms agent:entity claim:proposition
satisfies candidate:entity constraint:proposition
speaker message:utterance agent:entity
source message:utterance declared:entity
quotes message:utterance original:utterance
endorses agent:entity claim:proposition
"""


class TierZero(unittest.TestCase):
    def test_contract(self):
        data = json.loads((DIR / "roots_tier0.json").read_text(encoding="utf8"))
        schema = json.loads((DIR / "roots.schema.json").read_text(encoding="utf8"))
        spec = schema["properties"]["roots"]["items"]
        self.assertEqual(set(data), {"tier", "roots"})
        self.assertIs(type(data["tier"]), int)
        self.assertEqual(data["tier"], 0)
        signatures = []
        decoder = {}
        for root in data["roots"]:
            self.assertEqual(set(root), {"id", "form", "arity", "args", "opposite"})
            self.assertIsNone(root["opposite"])
            self.assertIs(type(root["arity"]), int)
            self.assertEqual(root["arity"], len(root["args"]))
            signature = [root["id"]]
            for arg in root["args"]:
                self.assertEqual(set(arg), {"role", "type"})
                self.assertIn(arg["type"], spec["properties"]["args"]["items"]["properties"]["type"]["enum"])
                signature.append(arg["role"] + ":" + arg["type"])
            signatures.append(" ".join(signature))
            form = root["form"]
            self.assertEqual(len(form), 4)
            self.assertRegex(form, "^[ktpmnsrf][aeiou][ktpmnsrf][aeiou]$")
            self.assertRegex(form, spec["properties"]["form"]["pattern"])
            self.assertTrue(set(form[1::2]) - set("ai"), form)
            self.assertNotIn(form, decoder)
            decoder[form] = root["id"]
        self.assertCountEqual(signatures, SIGNATURES.strip().splitlines())
        for a, b in combinations(decoder, 2):
            self.assertGreaterEqual(sum(x != y for x, y in zip(a, b)), 3, (a, b))
        for root in data["roots"]:
            self.assertEqual(decoder[root["form"]], root["id"])
