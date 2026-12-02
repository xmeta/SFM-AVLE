import copy
import json
from pathlib import Path
import unittest

from research.target_use import target_use as t


class TargetUseTest(unittest.TestCase):
    def setUp(self):
        self.example = json.loads((Path(__file__).parent/"example.json").read_bytes())

    def calc(self, data=None):
        return t.calculate(json.dumps(self.example if data is None else data).encode())

    def test_ranking_reversal_and_missing_stratum(self):
        result = self.calc()
        self.assertEqual(result["benchmark_mean"],{"A":"23/25","B":"9/10"})
        self.assertEqual(result["target"]["design_frequency_tv"],"7/10")
        self.assertEqual(result["target"]["candidates"]["A"]["conditional_range"],["9/25","9/25"])
        self.assertEqual(result["target"]["contrasts"][0]["conditional_direction"],"B")
        self.assertEqual(result["target"]["candidates"]["A"]["unmeasured_strata"],["repair"])
        alt = result["alternatives"]["with_repair"]
        self.assertEqual(alt["candidates"]["A"]["conditional_range"],["3/10","3/5"])
        self.assertEqual(alt["candidates"]["B"]["conditional_range"],["63/100","93/100"])
        self.assertEqual(alt["contrasts"][0]["a_minus_b"],["-63/100","-3/100"])
        self.assertEqual(result["alternatives"]["benchmark_mix"]["contrasts"][0]["conditional_direction"],"A")
        self.assertEqual(result["applied_use_claim"],"NOT-ASSESSED")

    def test_unknown_and_no_trials(self):
        self.example["target_weights"] = None
        result = self.calc()
        self.assertIsNone(result["target"])
        self.assertEqual(result["target_status"],"UNKNOWN-TARGET-DISTRIBUTION")
        for row in self.example["strata"]:
            row["benchmark_n"]=0
            row["successes"]={"A":None,"B":None}
        result = self.calc()
        self.assertEqual(result["benchmark_mean"],{"A":None,"B":None})
        alt=result["alternatives"]["with_repair"]
        self.assertIsNone(alt["design_frequency_tv"])
        self.assertEqual(alt["candidates"]["A"]["conditional_range"],["0","1"])
        self.assertEqual(alt["contrasts"][0]["conditional_direction"],"UNRESOLVED")

    def test_partial_candidate_not_renormalized(self):
        self.example["strata"][1]["successes"]["A"]=None
        result=self.calc()
        self.assertIsNone(result["benchmark_mean"]["A"])
        self.assertEqual(result["benchmark_mean"]["B"],"9/10")
        self.assertEqual(result["target"]["candidates"]["A"]["conditional_range"],["1/5","1"])
        self.assertEqual(result["target"]["contrasts"][0]["conditional_direction"],"UNRESOLVED")

    def test_malformed(self):
        for change in (
            lambda d:d["target_weights"].update(simple=True),
            lambda d:d["target_weights"].update(scope=799999),
            lambda d:d["target_weights"].update(extra=0),
            lambda d:d["strata"][0]["successes"].update(A=91),
            lambda d:d["strata"][0]["successes"].update(A=False),
            lambda d:d["strata"][2]["successes"].update(A=0),
            lambda d:d["strata"].append(copy.deepcopy(d["strata"][0])),
            lambda d:d["candidates"].append("A"),
            lambda d:d["scope"].pop("population"),
        ):
            bad=copy.deepcopy(self.example)
            change(bad)
            with self.assertRaises(ValueError):
                self.calc(bad)
        for raw in (b'{"x":1,"x":2}',b'{"x":1e999}',b'{"x":NaN}',b'{"x":1.0}'):
            with self.assertRaises(ValueError):
                t.calculate(raw)


    def test_three_candidates_and_reversed_order(self):
        data = copy.deepcopy(self.example)
        data["candidates"] = ["tavi", "lojban", "baseline"]
        data["strata"][0]["successes"] = {"tavi": 81, "lojban": 90, "baseline": 72}
        data["strata"][1]["successes"] = {"tavi": 9, "lojban": 2, "baseline": 5}
        data["strata"][2]["successes"] = {"tavi": None, "lojban": None, "baseline": None}
        result = self.calc(data)
        contrasts = {(c["a"], c["b"]): c for c in result["target"]["contrasts"]}
        self.assertEqual(len(contrasts), 3)
        self.assertEqual(contrasts[("tavi", "lojban")]["conditional_direction"], "A")
        self.assertEqual(contrasts[("tavi", "lojban")]["higher_candidate"], "tavi")
        self.assertEqual(contrasts[("tavi", "lojban")]["a_minus_b"], ["27/50", "27/50"])
        self.assertEqual(contrasts[("lojban", "baseline")]["conditional_direction"], "B")
        self.assertEqual(contrasts[("lojban", "baseline")]["higher_candidate"], "baseline")
        # Reversed candidate order flips slot direction A/B while preserving higher_candidate.
        rev = copy.deepcopy(data)
        rev["candidates"] = ["baseline", "lojban", "tavi"]
        rev_contrasts = {(c["a"], c["b"]): c for c in self.calc(rev)["target"]["contrasts"]}
        self.assertEqual(rev_contrasts[("lojban", "tavi")]["conditional_direction"], "B")
        self.assertEqual(rev_contrasts[("lojban", "tavi")]["higher_candidate"], "tavi")
        self.assertEqual(rev_contrasts[("lojban", "tavi")]["a_minus_b"], ["-27/50", "-27/50"])

    def test_observed_scope_structure_coverage(self):
        raw=(Path(__file__).parent/"scope_structure_observed.json").read_bytes()
        result=t.calculate(raw)
        self.assertEqual(result["benchmark_n"],16)
        self.assertEqual(result["benchmark_mean"],{"ja":"1","en":"1","mini":"1"})
        self.assertEqual(result["target_status"],"UNKNOWN-TARGET-DISTRIBUTION")
        self.assertIsNone(result["target"])
        self.assertEqual(result["alternatives"],{})
        self.assertEqual(result["applied_use_claim"],"NOT-ASSESSED")
        self.assertEqual(result["certification_effect"],"NONE")
        missing=[r for r in result["strata"] if r["benchmark_n"]==0]
        self.assertEqual(len(missing),5)
        self.assertTrue(all(all(v is None for v in r["rates"].values()) for r in missing))
        # Arithmetic illustration only: not a registered or estimated target distribution.
        data=json.loads(raw)
        data["target_weights"]={r["id"]:0 for r in data["strata"]}
        data["target_weights"].update({"structure-base":100000,"world-reasoning":900000})
        alt=self.calc(data)["target"]
        self.assertEqual(alt["design_frequency_tv"],"9/10")
        for v in alt["candidates"].values():
            self.assertEqual(v["conditional_range"],["1/10","1"])
            self.assertEqual(v["status"],"INCOMPLETE-COVERAGE")
        self.assertTrue(all(v["a_minus_b"]==["-9/10","9/10"] for v in alt["contrasts"]))


if __name__=="__main__":
    unittest.main()
