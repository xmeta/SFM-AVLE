import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_placement_admission as a


class PlacementTest(unittest.TestCase):
    def test_storage_point_not_physical(self):
        required=1173735392+2104932768+512*1024**2
        for free,passed in ((required,True),(required-1,False)):
            r=a.storage_plan(1173735392,free,required)
            self.assertEqual(r['logical_capacity_point_pass'],passed)
            self.assertFalse(r['physical_allocation_verified']); self.assertFalse(r['full_placement_authorized'])
        with self.assertRaises(ValueError):a.storage_plan(True,required,required)

    def test_prefix_proof_not_full(self):
        size,pin=a.SOURCES['backend']; chain='1'*64
        spec={'source':'source','target':'target','checkpoint_dir':'cp','source_chain':'2'*64,'expected_chain':chain,'record':{'path':'record','sha256':'3'*64}}
        record={'schema':'E1-KERNEL-PREFIX-VALIDATION/1','source_sha256':pin,'source_bytes':size,'chain':chain,'current_prefix_payload_verified':True,'target_reread_bytes':1048576,'prefix_bytes':1048576,'whole_file_sha256':None,'independent_full_file_verified':False,'startup_authorized':False,'evaluation_posts':0,'remaining_source_bytes':size-1048576,'unconfirmed_target_bytes':0}
        current={**record,'current_prefix_payload_verified':False,'target_reread_bytes':0}
        with patch.object(a,'pinned',return_value=record),patch.object(a.prefix,'validate_prefix',return_value=current):
            result=a.verify_prefix('backend',spec)
            self.assertTrue(result['historical_reread_verified']); self.assertFalse(result['independent_full_file_verified']); self.assertFalse(result['current_payload_reread_performed'])
            record['whole_file_sha256']=pin
            with self.assertRaises(ValueError):a.verify_prefix('backend',spec)

    def test_provider_report_cannot_claim_actual(self):
        pin='1'*64; expected={'liba.so':{'bytes':1,'sha256':pin}}
        pair={'graphs':[{'root_id':'root','nodes':[{'id':'liba.so','metadata_sha256':pin,'provider_class':'EXPLICIT-LOCAL-CANDIDATE'}]}],'unresolved_count':0}
        report={'schema':'E1-PROPOSED-PROVIDER-CLOSURE/1','layout_inventory_sha256':pin,'proposed_graph':pair,'actual_flat_placement_verified':False,'actual_loader_verified':False,'relocation_verified':False,'abi_verified':False,'general_gnu_symbol_imports_verified':False,'startup_authorized':False,'evaluation_posts':0,'provider_evidence':{'liba.so':{'kind':'reference','actual_flat_placement_verified':False,'stat_continuity_verified':True,'proposed_metadata_sha256':pin,'version_metadata_sha256':pin,'content_pin':expected['liba.so']}},'candidate_count':1,'local_count':1,'symbol_rows':[{'root':'root','consumer':'liba.so','status':'OBSERVED','matched':1,'unmatched':1,'total':2,'other_reachable_export_observed':1}],'versioned_symbol_matches':1,'versioned_symbol_unmatched':1,'versioned_symbol_other_reachable_export_observed':1,'version_label_rows':[],'version_label_matches':0,'version_label_unmatched':0,'observation_failures':{},'proposed_candidate_complete':True}
        report['versioned_symbol_unobserved_nodes']=0
        r=a.check_provider(report,expected,pair,pin)
        self.assertTrue(r['proposed_candidate_graph_complete']); self.assertFalse(r['actual_flat_graph_verified']); self.assertEqual(r['versioned_symbol_unmatched'],1)
        report['actual_loader_verified']=True
        with self.assertRaises(ValueError):a.check_provider(report,expected,pair,pin)
        report['actual_loader_verified']=False
        report['symbol_rows'][0].update(status='UNOBSERVED',matched=0,unmatched=0,total=0,other_reachable_export_observed=0)
        report.update(versioned_symbol_matches=0,versioned_symbol_unmatched=0,versioned_symbol_other_reachable_export_observed=0)
        with self.assertRaisesRegex(ValueError,'unobserved node aggregate'):a.check_provider(report,expected,pair,pin)
        report['versioned_symbol_unobserved_nodes']=1
        r=a.check_provider(report,expected,pair,pin)
        self.assertIn('explicit-provider-versioned-symbol-completeness',a.provider_blockers(r))

