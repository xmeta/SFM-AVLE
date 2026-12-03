import unittest

from research.lojban_tavi.local_axis_analysis import summarize


def fixture():
    plan={'decode_cells':[{'item_id':str(i),'meaning':[], 'options':[['x','y']]*4,'gold':g} for i,g in enumerate(('BAAB','ABBA'))],
          'world_cells':[{'id':str(i),'item_id':'0','world':str(i),'gold':g} for i,g in enumerate('TFFT')],
          'world_pairs':[{'axis':'scope','kind':'flip','indices':[0,1]}], 'permutation':[3,0,1,2]}
    rows=[]
    for arm in range(9):
        for constraint in ('free','grammar'):
            for task,mode,indices,axes in [('decode','batch',[0,1],[0,1,2,3]),('decode','batch-permuted',[1,0],[0,1,2,3]),('decode','single',[0],[2]),('decode','single',[1],[2]),('world','batch',[0,1,2,3],[]),('world','batch-permuted',[3,0,1,2],[]),('world','single',[0],[]),('world','single',[1],[])]:
                gold=''.join(plan['decode_cells'][i]['gold'][a] for i in indices for a in axes) if axes else ''.join(plan['world_cells'][i]['gold'] for i in indices)
                rows.append(dict(sequence=len(rows),arm=str(arm),task=task,mode=mode,constraint=constraint,cell_indices=indices,axis_indices=axes,status='OBSERVED',format_valid=True,decisions=list(gold),correct=len(gold),decision_denominator=len(gold),server_reported_usage={'total_tokens':10+arm},surface_utf8_bytes=10+arm,rule_utf8_bytes=5,wire_utf8_bytes=30+arm))
    return rows,plan


class AxisAnalysisTest(unittest.TestCase):
    def test_full(self):
        rows,plan=fixture(); r=summarize(rows,plan)
        self.assertEqual(r['frontier_status'],'COMPUTED')
        self.assertEqual(r['fidelity_constrained_front'],['0'])
        self.assertEqual(len(r['controls']),126)
        self.assertEqual(len(r['conditions']),108)
        self.assertEqual(r['primary'][0]['structure_correct'],2)
        self.assertEqual(r['primary'][0]['planned_reuse'][1]['rule_once_per_task'],510)
        p=next(c for c in r['controls'] if c['task']=='decode' and c['mode']=='batch-permuted')
        self.assertEqual(p['matched_original_order']['cell_agreement'],8)
        self.assertFalse(p['matched_original_order']['same_raw_position_string'])
        s=next(c for c in r['controls'] if c['task']=='decode' and c['mode']=='single')
        self.assertEqual(s['coverage'],'PARTIAL')
        self.assertEqual(s['matched_free_batch']['both_valid_decisions'],1)
        self.assertEqual(s['matched_free_batch']['matched_denominator'],1)
        self.assertEqual(s['matched_free_batch']['matched_correct'],1)

    def test_missing_and_invalid(self):
        rows,plan=fixture(); rows[0].update(status='MISSING',format_valid=None,decisions=None,correct=None,server_reported_usage=None)
        rows[4].update(format_valid=False,decisions=None,correct=0)
        r=summarize(rows,plan)
        self.assertEqual(r['frontier_status'],'INCOMPLETE')
        self.assertIsNone(r['fidelity_constrained_front'])
        self.assertIsNone(r['primary'][0]['decode_correct'])
        self.assertEqual(r['primary'][0]['world_correct'],0)
        self.assertIsNone(r['primary'][0]['world_pairs'][0]['relation_correct'])

    def test_reject_wrong_score(self):
        rows,plan=fixture(); rows[0]['correct']=0
        with self.assertRaises(ValueError): summarize(rows,plan)

    def test_invalid_usage_suppresses_front(self):
        rows,plan=fixture(); rows[0]['server_reported_usage']={'total_tokens':-1}
        self.assertEqual(summarize(rows,plan)['frontier_status'],'INCOMPLETE')

    def test_all_invalid_is_observed_not_missing(self):
        rows,plan=fixture()
        for r in rows:
            r.update(format_valid=False,decisions=None,correct=0)
        result=summarize(rows,plan)
        self.assertEqual(result['frontier_status'],'NO-FEASIBLE-ARM')
        self.assertEqual(result['fidelity_constrained_front'],[])
        self.assertEqual(result['descriptive_front'],[])


if __name__=='__main__': unittest.main()
