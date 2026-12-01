import json
import unittest
from pathlib import Path

import compact
import evaluate
import language


class TaviTests(unittest.TestCase):
    def test_published_comparison(self):
        path = Path(__file__).with_name("results.json")
        result = json.loads(json.dumps(evaluate.run()))
        self.assertEqual(result, json.loads(path.read_text(encoding="utf-8")))

    def test_scope_and_reference(self):
        obj = {"duku": (True, False, False, False, False, False, False, False)}
        self.assertEqual(language.interpret("da duku no me ka ta", obj), ("assert", True))
        self.assertEqual(language.interpret("ke duku me no ka ta", obj), ("ask", False))
        for malformed in ("da dutu ka", "ke duku me ka", "da duku ka ka", "da duku kaki", "da duku taka"):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                language.interpret(malformed, obj)

    def test_compact_domain(self):
        self.assertEqual(compact.encode((1, 1, 0, 0, 0, 0, 0, 0)), "ti")
        for invalid in ("", "k", "xx", "fifififi", "kakakakaka"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                compact.decode(invalid)
        with self.assertRaises(ValueError):
            compact.encode((0,) * 8)
