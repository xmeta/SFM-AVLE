import unittest
from itertools import product
from pathlib import Path
import re

from research.tavi import language, compact, protected
from research.tavi.concepts import scope, join, context
from research.tavi.semantic import analyze, Meaning, P, U
from research.tavi.unified import parse, render


class MeaningTests(unittest.TestCase):
    def test_profiles(self):
        self.assertNotEqual(analyze('va xo "ti"'), analyze('va vi "ti"'))
        for states in product((-1, 0, 1), repeat=8):
            if not any(states):
                continue
            expected = Meaning("property", "physical8", states)
            for tag, word in (("xo", language.encode(states)), ("vi", compact.encode(states)),
                              ("ve", protected.encode(states)), ("vu", protected.encode(states, wide=True))):
                self.assertEqual(analyze(f'va {tag} "{word}"'), expected)

    def test_roles_and_types(self):
        self.assertEqual(analyze("va pa doli tu mi pani"), analyze("va pa tori mi tu pani"))
        self.assertNotEqual(analyze("va pa doli tu mi pani"), analyze("va pa doli mi tu pani"))
        self.assertNotEqual(analyze("va pe gona tu"), analyze("va pino gona tu"))
        self.assertNotEqual(analyze("va no fo rani"), analyze("va fo no rani"))
        self.assertNotEqual(analyze('va kasu xu "gu" buka'), analyze('va kasu xu "gi" buka'))
        for text in ["va ta mi", "va no pani", "va suki rani", "va doli mi tu hi",
                     "va pa hi", "va ni pani rani", "va kasu mi pani", 'va xu "lazagigigu"',
                     "va ri pana re", "va ri buka me re re", 'va ta xo "ka"', "va momo mi pani"]:
            parse(text)
            with self.assertRaises(ValueError):
                analyze(text)

    def test_embedded(self):
        clause = scope.Clause("all_rows", "some_cols", "reported", "yes")
        expr = join.Join(clause, clause, "cell", "and")
        data = context.pack((expr,), [[scope.Cell(True, None, None)]])
        self.assertEqual(analyze(f'va vo "{join.pack(expr)}"'), Meaning(P, "join", (expr,)))
        self.assertEqual(analyze(f'va zo "{data}"').args[0].queries, (expr,))
        for tag, payload in (("xa", "kapakakapa"), ("xi", "mofekitapimikamamirakarafa"),
                             ("xe", "kina mofekitapimikamamirakarafa mofekitikamamirakarafa"),
                             ("ze", "kapakasatama"), ("zu", "pani")):
            self.assertIsNotNone(analyze(f'va {tag} "{payload}"').args[0])

    def test_ten_intents(self):
        examples = Path(__file__).with_name("SEMANTIC.md").read_text(encoding="utf8")
        texts = re.findall(r"^\|[^|]+\|`(va [^`]+)`\|", examples, flags=re.M)
        self.assertEqual(len(texts), 10)
        for text, act in zip(texts, "assert request propose assert question assert question thanks question assert".split()):
            self.assertEqual(render(parse(text)), text)
            value = analyze(text)
            self.assertEqual((value.kind, value.op), (U, act))

    def test_composition(self):
        results = set()
        for modifier, head in product(("pani", "kafi", "riso", "tana"), ("kopa", "peko", "kaba")):
            term = analyze(f"va ku {modifier} {head}")
            self.assertEqual(term.args, (analyze("va "+modifier), analyze("va "+head)))
            results.add(term)
        self.assertEqual(len(results), 12)

    def test_critical_turns(self):
        from research.tavi.semantic import receive, seal
        for text in ["va pe gona tu", "va pino gona tu", "va ta no hosi mi ka",
                     'va pa doli tu mi kasu xu "gu" buka']:
            frame = seal(text)
            self.assertEqual(receive(frame), analyze(text))
            for match in re.finditer("[a-z][aiueo]", frame):
                for cv in protected.TALK:
                    if cv != match.group():
                        bad = frame[:match.start()] + cv + frame[match.end():]
                        with self.assertRaises(ValueError):
                            receive(bad)
        with self.assertRaises(ValueError):
            seal('va za "Tokyo"')
