import unittest

from research.tavi.concepts.logical import AXES, World, answers, audit, scope


class LogicalProbes(unittest.TestCase):
    def test_projection_loss(self):
        worlds, loss = audit()
        self.assertEqual(len(worlds), 256)
        self.assertEqual(len(AXES), 8)
        self.assertEqual(len(loss), 8)
        self.assertEqual(set(loss.values()), {128})

    def test_minimal_pairs(self):
        # Same endpoint observations for persistence. Same actual outcome
        # under switch-on for causation. Missing evidence is not a negative.
        base = World(0, 1, 0b0101, 0, 0b101, 0b11, -1, 0)
        self.assertEqual(scope(base.edges), (True, True))
        self.assertEqual(scope(0b1001), (True, False))
        self.assertEqual(scope(0b0001), (False, False))
        self.assertEqual(answers(base), (False,) * 8)
        for i, value in enumerate((1, 0, 0b1001, 2, 7, 2, 0, 2)):
            with self.subTest(axis=AXES[i]):
                pair = base._replace(**{World._fields[i]: value})
                self.assertEqual(answers(pair), tuple(i == j for j in range(8)))
        # Renaming can also change membership and authority together.
        linked = base._replace(group=1, grants=1, alias=0)
        self.assertEqual(answers(linked), (False, True, False, True, False, False, False, True))
