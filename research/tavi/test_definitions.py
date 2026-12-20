from itertools import product
import unittest

from research.tavi.concept_use import Object
from research.tavi.definitions import Session
from research.tavi.semantic import analyze


class Definitions(unittest.TestCase):
    def test_turn(self):
        s = Session()
        for bad in ["vivi @pa va @pa", "vivi mi va pani", "vivi @pa va @mi"]:
            with self.assertRaises(ValueError):
                s.interpret(bad)
        s.interpret("vivi @mi va da pani kopa")
        s.interpret("vivi @pa va di @mi peko")
        self.assertEqual(s.interpret("va pa doli tu mi @pa"),
                         analyze("va pa doli tu mi di da pani kopa peko"))

    def test_transfer(self):
        sender, receiver = Session(), Session()
        for name, text in [("mi", "va da pani kopa"), ("pa", "va di @mi peko")]:
            self.assertEqual(sender.define(name, text), receiver.define(name, text))
        self.assertEqual(analyze(receiver.expand("va @pa")),
                         analyze("va ri peko noka re ri kopa reka re pani"))
        water = Object("water")
        cup = Object("cup", purpose=(water,))
        wrong = Object("cup", contents=(water,))
        a = Object("box", contents=(cup,))
        b = Object("box", contents=(wrong,))
        self.assertEqual(receiver.select("va @pa", [b, a]), (1,))
        self.assertEqual(receiver.select("va @pa", [a, b]), (0,))
        self.assertEqual(receiver.request("va pa doli tu mi @mi", [cup, wrong]), (0,))
        self.assertEqual(receiver.request("va pa doli tu mi kopa", [cup, wrong],
                                          clarification="va @mi"), (0,))
        self.assertEqual(receiver.expand('va za "A @mi B"'), 'va za "A @mi B"')
        self.assertEqual(receiver.expand("va mi"), "va mi")

    def test_closed(self):
        s = Session()
        for text in ("va @pa", "va @mi", "va ri kopa noka re @mi", "va mi",
                     "va re", "va ku pani kopa", "va hi", "va ta pani", "va pani "):
            with self.assertRaises(ValueError):
                s.define("mi", text)
        s.define("mi", "va pani")
        with self.assertRaises(ValueError):
            s.define("mi", "va kopa")
        with self.assertRaises(ValueError):
            Session().expand("va @mi")
        with self.assertRaises(ValueError):
            s.expand("va " + "ku @mi "*1100 + "@mi")
        self.assertEqual(s.expand("va @mi"), "va pani")

    def test_limits(self):
        s = Session()
        for name in ("", "1", "ka ki", "@ka", "ka"*5):
            with self.assertRaises(ValueError):
                s.define(name, "va pani")
        for letters in product("ktpm", repeat=3):
            s.define("".join(c+"a" for c in letters), "va pani")
        with self.assertRaises(ValueError):
            s.define("ki", "va pani")
