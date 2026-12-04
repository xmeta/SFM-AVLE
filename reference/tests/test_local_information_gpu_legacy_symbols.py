import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
from research.lojban_tavi import local_information_gpu_legacy_symbols as s


class LegacyTest(unittest.TestCase):
    def test_output_protects_actual_provider_parents(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);inputs=root/'inputs';inputs.mkdir();source=root/'source';source.mkdir()
            cfg={n:{'path':str(inputs/n),'sha256':'1'*64} for n in ('inventory','host','provider')}
            inv={'candidates':{'a':{'path':str(source/'a.so'),'evidence':{'path':str(inputs/'ev')}}},'model':None}
            host={'candidates':{}}
            with patch.object(s.a.old,'pinned_record',return_value=(cfg,b'')),patch.object(s.a,'pinned',side_effect=[inv,host]),patch.object(s,'build',side_effect=AssertionError('must not build')),patch('sys.argv',['legacy','--config',str(inputs/'cfg'),'--config-sha256','1'*64,'--output',str(source/'result.json')]):
                with self.assertRaisesRegex(ValueError,'separate exclusive output'):s.main()
            self.assertFalse((source/'result.json').exists())
    def test_narrow_policy_does_not_credit_direct(self):
        imp=('f','libpthread.so.0','GLIBC_2.2.5','WEAK')
        g={'root_id':'r','nodes':[{'id':'r','filename':'r'},{'id':'host-p','filename':'libpthread.so.0'},{'id':'host-libc.so.6','filename':'libc.so.6'}],'edges':[{'consumer':'r','needed':'libpthread.so.0','provider':'host-p','status':'CANDIDATE'}]}
        row={'consumer':'r','matched':0,'unmatched':1,'matched_sha256':s.p.loader.sha([]),'unmatched_sha256':s.p.loader.sha([imp])}
        versions={'r':{'versioned_undefined_imports':[imp],'versioned_exports':[]},'host-p':{'versioned_exports':[],'definitions':['GLIBC_2.2.5']},'host-libc.so.6':{'versioned_exports':[('f','GLIBC_2.2.5')]}}
        evidence={'host-p':{'kind':'HOST-NONISOLATED'},'host-libc.so.6':{'kind':'HOST-NONISOLATED'}}
        v=s.classify(g,row,versions,evidence);self.assertEqual(v['direct_missing'],1);self.assertEqual(v['weak_missing'],1);self.assertEqual(v['classification_counts'],{'LEGACY-HOST-LIBC-COMPATIBILITY-CANDIDATE':1})
        evidence['host-libc.so.6']['kind']='reference'
        self.assertEqual(s.classify(g,row,versions,evidence)['classification_counts'],{'OTHER-EXPORT-POLICY-UNVERIFIED':1})
        versions['host-libc.so.6']['versioned_exports']=[]
        self.assertEqual(s.classify(g,row,versions,evidence)['classification_counts'],{'NO-EXPORT-IN-OBSERVED-SUBSET':1})
        row['unmatched_sha256']='0'*64
        with self.assertRaises(ValueError):s.classify(g,row,versions,evidence)
