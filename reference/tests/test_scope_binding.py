import unittest
from itertools import product

from research.tavi.concepts import binding, join, scope


class BindingTests(unittest.TestCase):
    def test_wire_dictionary(self):
        self.assertEqual(" ".join(k + "=" + binding.ROOTS[k]["form"] for k in sorted(binding.ROOTS)),
                         "before=peso causes=meru changes=pare confirms=muko endorses=naku "
                         "exists=teke holds=poki identical=tosu member=turi observes=mofe "
                         "persists=pufu quotes=nuse satisfies=seta source=noro speaker=nefi subset=tafo")
        for form in binding.FORMS:
            self.assertNotIn(form[2:] + form[:2], binding.FORMS)

    def test_examples(self):
        query = join.unpack("mamirani")
        table = [[scope.Cell(None, True, False), scope.Cell(None, False, True)]]
        text = binding.pack("observes", ((2,), (5, 7)), [query], table)
        self.assertEqual(text, "mofekitapimikamamirakarafa")
        decoded = binding.unpack(text)
        self.assertEqual(decoded.arguments[1], (("observer", "entity", 2),
                                                ("fact", "proposition", 7)))
        self.assertEqual(decoded.answers, (False,))
        self.assertEqual(binding.pack("changes", ((2,), (5, 7), (9,)), [query], table),
                         "parekitapiminikamamirakarata")

    def test_substitution_and_transposition(self):
        table = [[scope.Cell(None, True, False)] * 4] * 4
        query = join.unpack("mamirani")
        other = query._replace(left=query.left._replace(field="reported"))
        text = binding.pack("changes", (range(4), range(4, 8), (10,)),
                            [query, other] * 8, table)
        self.assertEqual(len(text), 164)
        self.assertEqual(len(binding.unpack(text).answers), 16)
        for i in range(0, len(text), 2):
            for c, v in product("ktpmnsrf", "aeiou"):
                if c + v != text[i:i+2]:
                    with self.assertRaises(ValueError):
                        binding.unpack(text[:i] + c + v + text[i+2:])
            if i + 4 <= len(text) and text[i:i+2] != text[i+2:i+4]:
                with self.assertRaises(ValueError):
                    binding.unpack(text[:i] + text[i+2:i+4] + text[i:i+2] + text[i+4:])

    def test_invalid(self):
        table = [[scope.Cell(None, True, False)] * 2]
        for key, axes in (("exists", ((1,),)), ("speaker", ((2,), (3, 3))),
                          ("member", ((True,), (1, 2))), ("member", ((16,), (1, 2))),
                          ("changes", ((2,), (3, 4))), ("unknown", ())):
            with self.assertRaises(ValueError):
                binding.pack(key, axes, [join.unpack("mamirani")], table)
        for text in (None, "", "teke" + "ka" * 6, "teke" + "ka" * 81):
            with self.assertRaises(ValueError):
                binding.unpack(text)
