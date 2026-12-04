import unittest
from research.lojban_tavi.local_information_gpu_critical_path import evaluate, _levels, _decode


class CriticalPathTests(unittest.TestCase):
    def test_fixed(self):
        r = evaluate()
        self.assertEqual(r['object_count'], 44)
        self.assertEqual(r['base_chunks'], 3147)
        self.assertEqual(r['base_logical_bytes'], 19672008960)
        self.assertEqual(r['rela_unique'], 22)
        self.assertEqual(r['root_rela_count'], 25)
        self.assertIsNone(r['total_upper_bound_bytes'])
        self.assertFalse(r['startup_authorized'])
        self.assertTrue(all(not n['satisfied'] for n in r['nodes'].values()))
        levels = {k: i for i, layer in enumerate(r['dependency_layers']) for k in layer}
        for k, node in r['nodes'].items():
            self.assertTrue(all(levels[d] < levels[k] for d in node['requires']))

    def test_invalid_graph(self):
        for nodes in ({'a': {'requires': ['b']}},
                      {'a': {'requires': ['a']}}):
            with self.assertRaises(ValueError):
                _levels(nodes)

    def test_bad_pin(self):
        with self.assertRaises(ValueError):
            _decode(b'{}', 'restart_observation_v12')
