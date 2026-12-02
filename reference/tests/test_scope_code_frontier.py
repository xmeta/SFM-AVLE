import unittest

from research.tavi import scope_code as code, scope_code_audit as audit


class ScopeCodeFrontierTest(unittest.TestCase):
    def test_clean_semantics_and_all_substitutions(self):
        report = audit.run()
        self.assertEqual((report["n_meanings"],report["n_worlds"]),(32,8))
        baseline = report["explicit_tavi"]
        self.assertEqual((baseline["clean_structure_matches"],baseline["clean_world_matches"]),(32,256))
        self.assertEqual((baseline["symbols_total"],baseline["ascii_bytes_total"]),(336,976))
        for length in (2,3,4):
            candidate = report["candidates"][f"scope-{length}"]
            self.assertEqual(candidate["minimum_distance"],length-1)
            self.assertEqual(candidate["fixed_length_lower_bound"],length)
            self.assertEqual(candidate["clean_structure_matches"],32)
            self.assertEqual(candidate["clean_world_matches"],256)
            self.assertEqual(candidate["symbols_total"],32*length)
            self.assertEqual(candidate["ascii_bytes_total"],64*length)
            self.assertEqual(candidate["fault_count"],480*length)
        expected = [(0,448,512),(0,1440,0),(1920,0,0)]
        for length, counts in zip((2,3,4),expected,strict=True):
            outcomes=report["candidates"][f"scope-{length}"]["fault_outcomes"]
            self.assertEqual(tuple(outcomes[k] for k in (
                "EXACT-RECOVERY","REJECTED","SILENT-SEMANTIC-CHANGE")),counts)

    def test_independent_mapping_witnesses(self):
        meaning=("ask","help","yx","xy",True)
        # x=13, y=1; x XOR y=12, x XOR 2y=15.
        self.assertEqual(code.encode("scope-4",*meaning),"rikirafi")
        self.assertEqual(code.decode("scope-4","rikirafi"),meaning)
        self.assertEqual(code.decode("scope-4","kakirafi"),meaning)
        self.assertEqual(code.encode("scope-2","assert","see","xy","xy",False),"kaka")
        self.assertEqual([code.mul2(x) for x in range(16)],
                         [0,2,4,6,8,10,12,14,3,1,7,5,11,9,15,13])

    def test_out_of_register_controls(self):
        for register,message in (
            ("scope-2",""),("scope-2","kakaka"),("scope-2","kata"),
            ("scope-3","kakaki"),("scope-4","kakakaZZ"),
            ("unknown","kaka"),
        ):
            with self.subTest(register=register,message=message),self.assertRaises(ValueError):
                code.decode(register,message)
        self.assertEqual(code.decode("scope-4","kakikaka"),("assert","see","xy","xy",False))
        with self.assertRaises(ValueError):
            code.encode("scope-2","assert","see","xy","xy",1)
        with self.assertRaises(ValueError):
            code.encode("scope-2","assert","see","xx","xy",False)


if __name__=="__main__":
    unittest.main()
