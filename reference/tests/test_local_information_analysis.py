import copy
import unittest

from research.lojban_tavi import local_axis_analysis as old
from research.lojban_tavi.local_information_analysis import summarize


def fixture():
    gold='TFFTFFTTTFFTFFTT'
    plan={'decode_cells':[{'item_id':str(i),'meaning':[], 'options':[['x','y']]*4,'gold':g} for i,g in enumerate(('BAAB','ABBA'))],
          'world_cells':[{'id':str(i),'item_id':'0','world':str(i),'gold':g} for i,g in enumerate(gold)],
          'world_pairs':[{'axis':a,'kind':k,'indices':ij} for a,k,ij in [('predicate','flip',[10,8]),('predicate','nonflip',[12,2]),('direction','flip',[13,14]),('direction','nonflip',[7,0]),('scope','flip',[5,11]),('scope','flip',[12,0]),('scope','nonflip',[1,4]),('negation','flip',[9,6]),('negation','world-change-nonflip',[3,15]),('world','world-change-flip',[4,11])]],
          'permutation':[9,6,11,4,3,7,1,5,10,0,8,2,14,15,12,13]}
    rows=[]
    for arm in range(9):
        for constraint in ('free','grammar'):
            for task,mode,indices,axes in [('decode','batch',[0,1],[0,1,2,3]),('decode','batch-permuted',[1,0],[0,1,2,3]),('decode','single',[0],[2]),('decode','single',[1],[2]),('world','batch',list(range(16)),[]),('world','batch-permuted',plan['permutation'],[]),('world','single',[5],[]),('world','single',[11],[])]:
                g=''.join(plan['decode_cells'][i]['gold'][a] for i in indices for a in axes) if axes else ''.join(gold[i] for i in indices)
                rows.append(dict(sequence=len(rows),arm=str(arm),task=task,mode=mode,constraint=constraint,cell_indices=indices,axis_indices=axes,status='OBSERVED',format_valid=True,decisions=list(g),correct=len(g),decision_denominator=len(g),server_reported_usage={'total_tokens':10+arm},surface_utf8_bytes=10+arm,rule_utf8_bytes=5,wire_utf8_bytes=30+arm))
    for r in list(rows):
        if r['mode']=='batch':
            n=r['decision_denominator']; rows.append({**r,'sequence':len(rows),'information':'withheld','scoring_role':'latent-label-agreement','matched_sequence':r['sequence'],'decisions':[('A' if r['task']=='decode' else 'T')]*n,'correct':n//2})
    return rows,plan


class InformationAnalysisTest(unittest.TestCase):
    def test_full_old_exact_and_strong(self):
        rows,plan=fixture(); baseline=old.summarize(rows[:144],plan); r=summarize(rows,plan)
        self.assertEqual({k:r[k] for k in baseline},baseline)
        self.assertEqual(len(r['masked_controls']),36)
        self.assertEqual(len(r['information_diagnostics']),36)
        self.assertTrue(all(x['strong_development_evidence'] is True for x in r['strong_development_evidence']))
        self.assertTrue(all(x['semantic_accuracy'] is None for x in r['masked_controls']))

    def test_missing_mask_does_not_change_front(self):
        rows,plan=fixture(); rows[144].update(status='MISSING',format_valid=None,decisions=None,correct=None,server_reported_usage=None)
        r=summarize(rows,plan); d=next(x for x in r['information_diagnostics'] if x['masked_sequence']==144)
        self.assertIsNone(d['information_delta']); self.assertIsNone(d['information_excess'])
        self.assertIsNone(r['strong_development_evidence'][0]['strong_development_evidence'])
        self.assertEqual(r['frontier_status'],'COMPUTED')

    def test_equal_latent_is_not_evidence(self):
        rows,plan=fixture(); rows[144].update(decisions=list('BAABABBA'),correct=8)
        r=summarize(rows,plan); d=next(x for x in r['information_diagnostics'] if x['masked_sequence']==144)
        self.assertEqual(d['information_status'],'NON-IDENTIFIED'); self.assertFalse(d['information_excess'])
        self.assertFalse(r['strong_development_evidence'][0]['strong_development_evidence'])

    def test_invalid_mask_and_reject_score(self):
        rows,plan=fixture(); rows[144].update(format_valid=False,decisions=[None]*rows[144]['decision_denominator'],correct=0)
        r=summarize(rows,plan); d=next(x for x in r['information_diagnostics'] if x['masked_sequence']==144)
        self.assertIsNone(d['information_excess']); self.assertEqual(d['masked_latent_label_matches'],0)
        rows[144]['decisions']=None
        with self.assertRaises(ValueError): summarize(rows,plan)
        rows[144]['decisions']=[None]*rows[144]['decision_denominator']
        rows[144]['correct']=1
        with self.assertRaises(ValueError): summarize(rows,plan)

    def test_all_missing(self):
        rows,plan=fixture()
        for r in rows: r.update(status='MISSING',format_valid=None,decisions=None,correct=None,server_reported_usage=None)
        x=summarize(rows,plan)
        self.assertEqual(x['frontier_status'],'INCOMPLETE')
        self.assertTrue(all(d['strong_development_evidence'] is None for d in x['strong_development_evidence']))

    def test_role_and_match_rejected(self):
        for key,value in [('scoring_role','semantic'),('matched_sequence',False),('matched_sequence',1)]:
            rows,plan=fixture(); rows[144][key]=value
            with self.assertRaises(ValueError): summarize(rows,plan)

    def test_false_precedes_missing(self):
        rows,plan=fixture(); rows[144].update(decisions=list('BAABABBA'),correct=8)
        rows[145].update(status='MISSING',format_valid=None,decisions=None,correct=None,server_reported_usage=None)
        result=summarize(rows,plan); x=result['strong_development_evidence'][0]
        self.assertIs(x['strong_development_evidence'],False)
        self.assertGreater(x['failed_checks'],0); self.assertGreater(x['missing_checks'],0)
        self.assertEqual(x['missing_requests'],[145])


if __name__=='__main__': unittest.main()
