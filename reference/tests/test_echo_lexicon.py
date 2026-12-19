from itertools import product
import unittest

from research.tavi import defined_concept as gold, echo_lexicon as lex, echo_logic as logic


class LexiconTest(unittest.TestCase):
    def test_contract(self):
        pop = gold.contract()[0]["population"]
        contexts = tuple(product(pop["quantifiers"], pop["connectives"]))
        concepts = tuple(product(pop["quantifiers"], pop["connectives"],
                                 pop["orientations"], pop["negations"]))
        self.assertEqual((concepts, contexts), (lex.CONCEPTS, lex.CONTEXTS))
        for concept in concepts:
            definition = ("define", concept)
            requests = tuple((("use", (0,) + ctx),) for ctx in contexts)
            reuse = ((definition,),) + requests
            direct = tuple((("inline", concept + ctx),) for ctx in contexts)
            for frames, cost in ((reuse, 16), (direct, 13)):
                text = logic.encode(frames)
                self.assertEqual(len(text), cost * 2)
                self.assertEqual(logic.decode(text), frames)
                resolved = lex.resolve(frames)
                for frame, (q, op) in zip(frames[-4:], contexts):
                    self.assertEqual(resolved[frame[0]],
                                     ("q", q, (op, ("s", 0), gold.expected_ast(concept))))
                for mask in range(256):
                    self.assertEqual(logic.interpret(text, None, None, None, concept_mask=mask),
                                     tuple(("assert", gold.gold_request(concept, ctx, mask))
                                           for ctx in contexts))
            for mask, x in product(range(256), range(2)):
                self.assertEqual(gold.evaluate(lex.concept(concept), mask, (x,)),
                                 gold.gold(concept, mask, x))

    def test_shared_argument(self):
        # On world 63 one definition holds only at 0, the other only at 1.
        a, b = lex.CONCEPTS[:2]
        frames = ((("define", a),), (("define", b),),
                  (("join", ("and", 0, 1)),), (("join", ("or", 0, 1)),))
        calls = [(("use", (i, "any", "and")),) for i in range(4)]
        text = logic.encode(frames + tuple(calls) + (("not", *calls[2]),))
        self.assertEqual(logic.interpret(text, None, None, None, concept_mask=63),
                         tuple(("assert", t) for t in (True, True, False, True, True)))

    def test_isolation(self):
        define = ("define", lex.CONCEPTS[0])
        use = ("use", (0, "all", "and"))
        logic.decode(logic.encode([(define,), (use,)]))
        for frames in [[(use,)], [(use,), (define,)], [("not", define)],
                       [(define,)] * 5, [(("join", ("and", 0, 0)),)],
                       [(define,), (("use", (False, "all", "and")),)]]:
            with self.assertRaises(ValueError):
                logic.encode(frames)
        body = lex.FORMS[use]
        with self.assertRaises(ValueError):
            logic.decode(body + logic.ALPHABET[logic.mul2(logic._residue(body))])

    def test_disjoint(self):
        self.assertEqual(len(lex.WORDS), 194)
        for word in lex.WORDS:
            self.assertNotIn(word, logic.WORDS)
            with self.assertRaises(ValueError):
                logic.echo.decode(word[:4])
            with self.assertRaises(ValueError):
                logic.echo_stream.decode(word)
