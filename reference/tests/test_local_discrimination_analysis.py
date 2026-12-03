import unittest
from research.lojban_tavi import local_discrimination_analysis as a

def rows():
    for i in range(9):
        for task, n in (("decode",32),("world",16)):
            yield {"arm":str(i),"task":task,"status":"OBSERVED","correct":n,
                   "structure_correct":8,"format_valid":True,"surface_utf8_bytes":i+10,
                   "rule_utf8_bytes":100,"wire_utf8_bytes":200+i,
                   "server_reported_usage":{"total_tokens":100+i}}

class DiscriminationAnalysisTest(unittest.TestCase):
    def test_front_and_reuse(self):
        result=a.summarize(list(rows()))
        self.assertEqual(result["fidelity_constrained_front"],["0"])
        self.assertEqual(result["descriptive_front"],["0"])
        r=result["rows"][0]
        self.assertEqual(r["planned_rule_reuse_byte_scenario"][1], {"repetitions":10,"repeat_full":4000,"rule_once":2200})
    def test_missing_and_failure(self):
        r=list(rows())
        r[0].update(status="MISSING",correct=None,format_valid=None,server_reported_usage=None,structure_correct=None)
        result=a.summarize(r)
        self.assertIsNone(result["fidelity_constrained_front"])
        self.assertIsNone(result["rows"][0]["fidelity_qualified"])
        self.assertEqual(result["frontier_status"],"INCOMPLETE")
        r=list(rows())
        for row in r:
            if row["task"]=="world": row.update(correct=0,format_valid=False)
        result=a.summarize(r)
        self.assertEqual(result["frontier_status"],"NO-FEASIBLE-ARM")
        self.assertEqual(result["fidelity_constrained_front"],[])
        self.assertEqual(result["descriptive_front"],[])

    def test_structure_world_association(self):
        r=list(rows())
        plan={"decode_cells":[{"item_index":i,"meaning":["m"]} for i in range(8)]}
        for row in r:
            if row["task"]=="decode":
                row["decoded_meanings"]=[["m"]]*4+[["wrong"]]*4
                row["decisions"]=["A"]*32
            else:
                row["pair_results"]=[{"item_index":i,"both_correct":i%2==0} for i in range(8)]
                row["decisions"]=["T"]*16
        report=a.summarize(r,plan)
        self.assertEqual(report["rows"][0]["structure_world_cross"],
                         {"both":2,"decode_only":2,"world_only":2,"neither":2})
        self.assertEqual(report["diagnostics"]["decode"]["distinct_valid_response_strings"],1)
        self.assertEqual(report["diagnostics"]["world"]["valid_batches"],9)
