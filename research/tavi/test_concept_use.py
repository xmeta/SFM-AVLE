import unittest

from research.tavi.concept_panel import measure
from research.tavi.concept_use import Object, select, resolve_request
from research.tavi.semantic import analyze, receive, seal


class RelationalTerms(unittest.TestCase):
    def test_panel(self):
        self.assertEqual(measure(1), (24, 144, 216))
        self.assertEqual(measure(2), (144, 1296, 2160))

    def test_crossed_roles(self):
        water, tea = Object("water"), Object("tea")
        a = Object("cup", (water,), (tea,))
        b = Object("cup", (tea,), (water,))
        c = Object("cup", (water,), ())
        self.assertEqual(select("va da pani kopa", [a, b, c]), (0, 2))
        self.assertEqual(select("va di pani kopa", [a, b, c]), (1,))
        self.assertEqual(select("va di kafi kopa", [a, b, c]), ())
        self.assertEqual(select("va di pani kopa", [Object("cup", (), (tea, water))]), (0,))
        self.assertEqual(select("va di pani da pani kopa", [a, b, c]), ())
        for text in ("va ku pani kopa", "va ri kopa noka pani re", "va hi", "va mi"):
            with self.assertRaises(ValueError):
                select(text, [])
        with self.assertRaises(ValueError):
            select("va di pani kopa", [Object("cup", (), (Object("unlisted"),))])

    def test_reuse(self):
        a = "va pa doli tu mi di pani kopa"
        b = "va pa tori mi tu ri kopa noka re pani"
        self.assertEqual(receive(seal(a)), analyze(b))
        self.assertNotEqual(analyze(a), analyze(a.replace("di ", "da ")))
        with self.assertRaises(ValueError):
            analyze("va ri pana moti mi di re kopa")

    def test_clarification(self):
        water, tea = Object("water"), Object("tea")
        scene = [Object("cup", (water,), (tea,)), Object("cup", (water,), (water,)),
                 Object("cup", (tea,), (water,))]
        request = "va pa doli tu mi da pani kopa"
        self.assertEqual(resolve_request(request, scene), (0, 1))
        self.assertEqual(resolve_request(request, scene, clarification="va di pani kopa"), (1,))
        self.assertEqual(resolve_request(request, scene, clarification="va di kafi kopa"), ())
        for wrong in ("va pu doli tu mi pani", "va pa doli mi tu pani", "va pa no suki mi"):
            with self.assertRaises(ValueError):
                resolve_request(wrong, scene)
