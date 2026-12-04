import unittest
from research.lojban_tavi import local_information_gpu_provider_closure as c


def version(imports=(),exports=(),requirements=(),definitions=()):
    return {'versioned_undefined_imports':list(imports),'versioned_exports':list(exports),'requirements':list(requirements),'definitions':list(definitions),'unversioned_undefined_count':0,'defined_requirement_count':0}


class ProviderTest(unittest.TestCase):
    def test_provider_specific_versions_and_symbol_names(self):
        graph={'root_id':'root','nodes':[{'id':i} for i in ('root','chosen','other')],
               'edges':[{'consumer':'root','needed':'liba.so','provider':'chosen','status':'CANDIDATE'}]}
        versions={'root':version(imports=[('f','liba.so','V1','GLOBAL'),('g','liba.so','V1','WEAK')],requirements=[('liba.so','V1')]),
                  'chosen':version(exports=[('f','V1')],definitions=['V1']),
                  'other':version(exports=[('g','V1')],definitions=['V1'])}
        self.assertEqual(c.compare_versions([graph],versions)[0]['status'],'MATCH')
        row=c.compare_symbols([graph],versions)[0]
        self.assertEqual((row['matched'],row['unmatched'],row['missing_weak'],row['other_reachable_export_observed']),(1,1,1,1))
        self.assertEqual(row['missing_by_required_provider']['liba.so']['direct_missing'],1)
        # An alternative export is never credited as a direct match.
        graph['nodes'].pop()
        self.assertEqual(c.compare_symbols([graph],versions)[0]['other_reachable_export_observed'],0)

    def test_missing_or_ambiguous_provider(self):
        graph={'root_id':'root','nodes':[{'id':i} for i in ('root','a','b')],
               'edges':[{'consumer':'root','needed':'liba.so','provider':i,'status':'CANDIDATE'} for i in ('a','b')]}
        versions={'root':version(imports=[('f','liba.so','V1','GLOBAL')],requirements=[('liba.so','V1')]),'a':version(exports=[('f','V1')],definitions=['V1'])}
        rows=c.compare_versions([graph],versions)
        self.assertEqual(rows[0]['status'],'PROVIDER-UNVERIFIED')
        self.assertEqual(c.compare_symbols([graph],versions)[0]['unmatched'],1)
        self.assertEqual(c.compare_symbols([graph],versions)[2]['status'],'UNOBSERVED')

