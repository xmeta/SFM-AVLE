import unittest
import json
from pathlib import Path

from research.lojban_tavi.local_information_gpu_placement_dependency_gate import evaluate, _decode, _join


class PlacementDependencyGateTests(unittest.TestCase):
    def test_public_evidence(self):
        report = evaluate()
        self.assertEqual(len(report['files']), 44)
        self.assertEqual(sum(f['absent_required_name_edges'] for f in report['files']), 9)
        self.assertEqual(report['direct_symbol_missing'], 173)
        self.assertEqual(report['rela_obligation_count'], 22)
        self.assertFalse(report['startup_authorized'])
        self.assertTrue(all(f['selected_provider'] is None and f['placement_credit_bytes'] == 0
                            for f in report['files']))

    def test_invalid_pin_rejected(self):
        for version in (9, 10):
            with self.assertRaises(ValueError):
                _decode(b'{}', version)

    def test_provider_conflict_and_missing_version_rejected(self):
        root=Path(__file__).resolve().parents[2]/"research"/"lojban_tavi"
        a,b=[_decode((root/f"local_information_gpu_e1_progress_v{v}.json").read_bytes(),v) for v in (9,10)]
        edges=b["admission"]["dependencies"]["edge_rows"]
        e=next(x for x in edges if x["conditional_policy"]=="EXACT-LOCAL-ABSENT-NO-FALLBACK")
        provider=e["provider"]
        e["provider"]="host-unapproved"
        with self.assertRaises(ValueError):
            _join(a,b)
        e["provider"]=provider
        # Keep total label count unchanged: contradict the exact observed version match.
        e=next(x for x in edges if x["version_label_matches"]>0)
        e["version_label_matches"]-=1
        e["version_label_missing"]+=1
        with self.assertRaises(ValueError):
            _join(a,b)
