import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_flat_admission as f


class FlatAdmissionTest(unittest.TestCase):
    def test_output_protects_actual_provider_parents(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);inputs=root/'inputs';inputs.mkdir();source=root/'source';source.mkdir()
            cfg={n:{'path':str(inputs/n),'sha256':'1'*64} for n in ('inventory','provider','pair','observation')};cfg['prefixes']={}
            inv={'candidates':{'a':{'path':str(source/'a.so'),'evidence':{'path':str(inputs/'ev')}}},'model':None}
            outer={'placement':{'path':str(inputs/'placement')},'legacy':{'path':str(inputs/'legacy')},'stage':{'root':str(root/'stage')}}
            with patch.object(f.a.old,'pinned_record',return_value=(outer,b'')),patch.object(f.a,'pinned',side_effect=[cfg,inv]),patch.object(f,'evaluate',side_effect=AssertionError('must not evaluate')),patch('sys.argv',['admission','--config',str(inputs/'cfg'),'--config-sha256','1'*64,'--output',str(source/'result.json')]):
                with self.assertRaisesRegex(ValueError,'exclusive separate output'):f.main()
            self.assertFalse((source/'result.json').exists())
    def test_actual_local_missing_not_proposed(self):
        obs={'server':{'needed':['a.so','b.so','libc.so.6','unknown.so'],'rpath':'ABSENT','runpath':'ORIGIN','unsupported_dynamic':[]},'a.so':{'needed':[],'soname':'a.so'}}
        rows=f.dependency_rows(obs,{'a.so':{},'b.so':{}},{'libc.so.6'})
        self.assertEqual([r['status'] for r in rows],['LOCAL-STAGED-CANDIDATE','LOCAL-NOT-PLACED','HOST-PROPOSED-NONISOLATED','MISSING-OR-UNVERIFIED'])
        obs['server']['runpath']='UNSUPPORTED';self.assertTrue(all(r['status']=='SEARCH-POLICY-UNVERIFIED' for r in f.dependency_rows(obs,{'a.so':{},'b.so':{}},{'libc.so.6'})))

    def test_legacy_no_relaxation(self):
        pin='1'*64;old={'root':'r','consumer':'c','matched':2,'unmatched':1,'unmatched_sha256':pin,'missing_weak':0}
        report={'host_inventory_sha256':pin,'symbol_rows':[old],'versioned_symbol_matches':2,'versioned_symbol_unmatched':1}
        row={'root':'r','consumer':'c','direct_matched':2,'direct_missing':1,'missing_sha256':pin,'weak_missing':0,'strong_missing':1,'classification_counts':{'LEGACY-HOST-LIBC-COMPATIBILITY-CANDIDATE':1}}
        record={'schema':'E1-LEGACY-SYMBOL-OBSERVATION/1','provider_record_sha256':pin,'inventory_sha256':pin,'host_inventory_sha256':pin,'direct_symbol_gate_unchanged':True,'actual_loader_verified':False,'relocation_verified':False,'abi_verified':False,'startup_authorized':False,'evaluation_posts':0,'rows':[row],'classification_counts':row['classification_counts'],'weak_missing':0,'strong_missing':1,'direct_symbol_matches':2,'direct_symbol_missing':1}
        self.assertTrue(f.check_legacy(record,report,pin,pin)['direct_symbol_gate_unchanged'])
        record['direct_symbol_missing']=0
        with self.assertRaises(ValueError):f.check_legacy(record,report,pin,pin)
