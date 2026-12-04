import unittest
from research.lojban_tavi.local_information_gpu_resolution_obligations import evaluate, _layers


class ResolutionObligationsTests(unittest.TestCase):
    def test_cycle_and_dependency_first(self):
        self.assertEqual(_layers({'a', 'b', 'c'}, [('a', 'b'), ('b', 'a'), ('b', 'c')]),
                         [[['c']], [['a', 'b']]])

    def test_unknown_endpoint(self):
        with self.assertRaises(ValueError):
            _layers({'a'}, [('a', 'b')])

    def test_fixed_records(self):
        r = evaluate()
        self.assertEqual(len(r['placement_plan']), 44)
        edges = [e for root in r['roots'] for e in root['edges']]
        self.assertEqual(len(edges), 114)
        self.assertEqual(sum(e['version_labels'] for e in edges), 413)
        self.assertEqual(sum(e['direct_missing'] for e in edges), 173)
        self.assertEqual(len(r['missing_exact_names']), 6)
        self.assertEqual(len(r['rela']), 22)
        self.assertFalse(r['startup_authorized'])
        self.assertTrue(all(e['selected_provider'] is None for e in edges))
