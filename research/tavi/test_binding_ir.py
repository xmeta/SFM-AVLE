import unittest

from research.tavi.semantic import analyze, selection_warnings
from research.tavi.unified import parse, render
from research.tavi.unified_context import Frame, ground


class SharedIR(unittest.TestCase):
    def test_context(self):
        a = Frame("A", "B")
        self.assertEqual(ground(a, "va pa doli tu mi pani"), ground(a, "va pa tori mi tu pani"))
        self.assertEqual(ground(a, 'va xo "kata"'), ground(a, 'va vi "ti"'))
        self.assertEqual(ground(a, "va da pani kopa"), ground(a, "va ri kopa reka re pani"))
        with self.assertRaises(ValueError):
            ground(a, "va ta mi")
        self.assertEqual(selection_warnings("va ta go pani mi"),
                         (((0, 0), "unusual agent"), ((0, 1), "unusual destination")))
        self.assertEqual(selection_warnings('va ta go za "R2" seki'), ())

    def test_nested(self):
        a = "va ri pana suki ri pana mafu re ru re"
        b = "va ri pana suki ri pana mafu ru re re"
        self.assertNotEqual(analyze(a), analyze(b))
        self.assertEqual(render(parse(a)), a)
        meet = analyze(a).args[1].args[0].args[1]
        self.assertEqual([x.args for x in meet.args], [(0,), (1,)])
        deep = "va ri pana suki ri pana suki ri pana me mafu re ru re suki ru ru re"
        self.assertEqual(analyze(deep).op, "relative")
        for invalid in ["va ru re", "va ri pana suki ru re", "va ru mi",
                        "va ri pana suki ri pana mafu re re",
                        "va ri pana suki ri pana mafu ru re ru re"]:
            with self.assertRaises(ValueError):
                analyze(invalid)
