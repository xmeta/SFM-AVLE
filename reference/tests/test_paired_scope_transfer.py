import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest import mock
from collections import Counter
from itertools import product

from sfm_avle_ref import paired_scope_transfer as t


class ScopeTransferTest(unittest.TestCase):
    def test_exhaustive_population_and_independent_truth(self):
        all_groups, eligible = t.population()
        members = [m for g in all_groups for m in g["members"]]
        self.assertEqual(sorted(members),list(range(512)))
        self.assertEqual(Counter(g["stratum"] for g in all_groups),
                         {"both-false":13,"scope-sensitive":10,"both-true":13})
        self.assertEqual({k:len(v) for k,v in eligible.items()},
                         {"both-false":3,"scope-sensitive":6,"both-true":3})
        for mask in range(512):
            # Independent witness formula: one true cell chosen per row,
            # or one column containing all three true cells.
            xy = any(all(mask & (1 << (3*i+j)) for i,j in enumerate(js))
                     for js in product(range(3),repeat=3))
            yx = any(mask & bits == bits for bits in (73,146,292))
            self.assertEqual(t.truth(mask),(xy,yx))
        fresh = {m for gs in eligible.values() for g in gs for m in g["members"]}
        # Explicitly enumerate every expansion of a 2x2 matrix to 3x3
        # using a surjection on each of the two axes.
        maps = [x for x in product(range(2),repeat=3) if set(x)=={0,1}]
        expanded = {sum(((mask >> (2*a[i]+b[j])) & 1) << (3*i+j)
                        for i,j in product(range(3),repeat=2))
                    for mask,a,b in product(range(16),maps,maps)}
        self.assertFalse(fresh & expanded)

    def test_seeded_orbit_sampling_and_balance(self):
        # Public test seeds only, never confirmation seeds.
        _, groups = t.population()
        eligible = {g["orbit_id"]:g for gs in groups.values() for g in gs}
        for i in range(12):
            seed = bytes([i])*32
            value = t.sample(seed)
            self.assertEqual(value,t.sample(seed))
            self.assertEqual(value["n_orbits"],6)
            self.assertEqual(value["n_form_world_cells"],24)
            worlds=value["worlds"]
            self.assertEqual(len({w["orbit_id"] for w in worlds}),6)
            self.assertEqual(Counter(w["stratum"] for w in worlds),
                             {"both-false":2,"scope-sensitive":2,"both-true":2})
            for w in worlds:
                self.assertIn(w["mask"],eligible[w["orbit_id"]]["members"])
                self.assertEqual(w["gold"]["xy"],not w["gold"]["not_xy"])
                self.assertEqual(w["gold"]["yx"],not w["gold"]["not_yx"])
            self.assertEqual(sum(sum(w["gold"].values()) for w in worlds),12)
            self.assertEqual(sum(w["gold"]["xy"]!=w["gold"]["yx"] for w in worlds),2)
        self.assertNotEqual(t.sample(bytes(32))["worlds"],t.sample(bytes([1])*32)["worlds"])

    def test_invalid_inputs(self):
        for seed in (b"",b"x"*31,b"x"*33,"x"*32,bytearray(32)):
            with self.assertRaises(ValueError):
                t.sample(seed)
        for mask in (-1,512,True,1.5):
            with self.assertRaises(ValueError):
                t.matrix(mask)


    def test_cli_sample_output_is_exclusive_and_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_path = root / "seed.bin"
            out_path = root / "selected.json"
            seed_path.write_bytes(bytes([7]) * 32)
            argv = ["paired_scope_transfer", "sample",
                    "--seed-file", str(seed_path), "--output", str(out_path)]
            with mock.patch("sys.argv", argv), mock.patch("builtins.print"):
                t.main()
            self.assertTrue(out_path.is_file())
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(out_path.stat().st_mode), 0o600)
            with mock.patch("sys.argv", argv):
                with self.assertRaises(FileExistsError):
                    t.main()


if __name__=="__main__":
    unittest.main()
