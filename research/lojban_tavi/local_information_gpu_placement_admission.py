"""Bind actual prefix evidence, proposed dependencies and the fixed E1 gate.

This is offline only. Proposed graph completeness does not establish actual
flat placement. No kernel transfer, model execution or HTTP is performed.
"""
import argparse
from pathlib import Path

from . import local_information_gpu_offline_gate as old
from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_kernel_prefix as prefix
from . import local_information_gpu_provider_closure as provider
from . import local_information_publication as pub

r=old.r
BACKEND_SHA='ee5f49ef23f475a6c0cef498fb41b9700b9819eee5144f6e97cfdc05cda06f2c'
SOURCES={'backend':(222477048,BACKEND_SHA),'model':(layout.MODEL_BYTES,r.MODEL_PIN)}


def storage_plan(runtime_bytes, ext4_free, backing_free):
    r.require(all(type(v) is int and v>=0 for v in (runtime_bytes,ext4_free,backing_free)), 'storage integer schema')
    logical=runtime_bytes+layout.MODEL_BYTES
    # Reserve is an engineering lower bound, not a proof of filesystem overhead.
    reserve=512*1024**2
    return {'runtime_logical_bytes':runtime_bytes,'model_logical_bytes':layout.MODEL_BYTES,'fresh_layout_logical_bytes':logical,
            'minimum_additional_reserve_bytes':reserve,'minimum_free_bytes':logical+reserve,
            'ext4_free_bytes':ext4_free,'backing_free_bytes':backing_free,
            'logical_capacity_point_pass':min(ext4_free,backing_free)>=logical+reserve,
            'physical_allocation_verified':False,'sustained_io_verified':False,'full_placement_authorized':False}


def pinned(spec):
    r.require(type(spec) is dict and set(spec)=={'path','sha256'},'record spec')
    return old.pinned_record(Path(spec['path']),spec['sha256'])[0]


def verify_prefix(name,spec):
    r.require(set(spec)=={'source','target','checkpoint_dir','source_chain','expected_chain','record'},'prefix config')
    size,pin=SOURCES[name]
    observed=pinned(spec['record'])
    r.require(observed.get('schema')=='E1-KERNEL-PREFIX-VALIDATION/1' and observed.get('source_sha256')==pin and observed.get('source_bytes')==size and observed.get('chain')==spec['expected_chain'] and observed.get('current_prefix_payload_verified') is True,'prefix reread proof')
    r.require(observed.get('target_reread_bytes')==observed.get('prefix_bytes') and 0<observed['prefix_bytes']<=prefix.MAX_PREFIX and observed.get('whole_file_sha256') is None and observed.get('independent_full_file_verified') is False and observed.get('startup_authorized') is False and observed.get('evaluation_posts')==0,'partial placement only')
    check=prefix.validate_prefix(Path(spec['source']),Path(spec['target']),checkpoint_dir=Path(spec['checkpoint_dir']),source_chain=spec['source_chain'],sha256=pin,size=size,expected_chain=spec['expected_chain'])
    for k in check:
        if k not in ('target_reread_bytes','current_prefix_payload_verified'):
            r.require(observed.get(k)==check[k],'prefix evidence continuity')
    return {'source_bytes':size,'source_sha256':pin,'prefix_bytes':check['prefix_bytes'],'remaining_source_bytes':check['remaining_source_bytes'],
            'unconfirmed_target_bytes':check['unconfirmed_target_bytes'],'chain':check['chain'],'record_sha256':spec['record']['sha256'],
            'historical_reread_verified':True,'current_stat_continuity_verified':True,'current_payload_reread_performed':False,'whole_file_sha256':None,'independent_full_file_verified':False}


def check_provider(report,expected,pair,inventory_sha):
    r.require(report.get('schema')=='E1-PROPOSED-PROVIDER-CLOSURE/1' and report.get('layout_inventory_sha256')==inventory_sha and report.get('proposed_graph')==pair,'provider report binding')
    r.require(all(report.get(k) is False for k in ('actual_flat_placement_verified','actual_loader_verified','relocation_verified','abi_verified','general_gnu_symbol_imports_verified','startup_authorized')) and report.get('evaluation_posts')==0,'provider claims')
    evidence=report['provider_evidence']; r.require(type(evidence) is dict and len(evidence)<=128 and report['candidate_count']==len(evidence),'provider census')
    local={n:v for n,v in evidence.items() if v['kind']!='HOST-NONISOLATED'}
    r.require(set(local)<=set(expected) and report['local_count']==len(local),'local provider census')
    for name,row in evidence.items():
        r.require(row['actual_flat_placement_verified'] is False and row['stat_continuity_verified'] is True and r.HEX.fullmatch(row['proposed_metadata_sha256']) and r.HEX.fullmatch(row['version_metadata_sha256']),'provider metadata')
        r.require(row['content_pin']==(expected[name] if name in local else None),'provider content pin')
    for graph in pair['graphs']:
        for n in graph['nodes']:
            e=evidence[n['id']]; r.require(n['metadata_sha256']==e['proposed_metadata_sha256'] and (n['provider_class']=='WSL-HOST-SYSTEM')==(e['kind']=='HOST-NONISOLATED'),'graph provider binding')
    rows=report['symbol_rows']; keys={(g['root_id'],n['id']) for g in pair['graphs'] for n in g['nodes']}
    r.require(type(rows) is list and len(rows)==len(keys) and {(x['root'],x['consumer']) for x in rows}==keys,'symbol row census')
    for row in rows:
        r.require(row['status'] in ('OBSERVED','UNOBSERVED') and all(type(row[k]) is int and row[k]>=0 for k in ('matched','unmatched','total')) and row['matched']+row['unmatched']==row['total'],'symbol row counts')
        r.require(type(row.get('other_reachable_export_observed',0)) is int and 0<=row.get('other_reachable_export_observed',0)<=row['unmatched'],'alternate evidence counts')
        r.require(row['status']!='UNOBSERVED' or row['total']==0,'unobserved row cannot count symbols')
    matched=sum(x['matched'] for x in rows); missing=sum(x['unmatched'] for x in rows); alternate=sum(x.get('other_reachable_export_observed',0) for x in rows)
    unobserved=sum(x['status']=='UNOBSERVED' for x in rows)
    r.require((matched,missing,alternate)==(report['versioned_symbol_matches'],report['versioned_symbol_unmatched'],report['versioned_symbol_other_reachable_export_observed']),'symbol aggregate')
    r.require(type(report['versioned_symbol_unobserved_nodes']) is int and report['versioned_symbol_unobserved_nodes']==unobserved,'unobserved node aggregate')
    vr=report['version_label_rows']; r.require(type(vr) is list and all((v['root'],v['consumer']) in keys and v['status'] in ('MATCH','PROVIDER-UNVERIFIED','VERSION-LABEL-MISSING','UNOBSERVED-VERSION-TABLE') for v in vr),'version rows')
    labels=sum(v['status']=='MATCH' for v in vr); r.require(labels==report['version_label_matches'] and len(vr)-labels==report['version_label_unmatched'],'version aggregate')
    complete=set(local)==set(expected) and not report['observation_failures'] and pair['unresolved_count']==0
    r.require(report['proposed_candidate_complete'] is complete,'proposed completeness')
    return {'proposed_candidate_graph_complete':complete,'proposed_unresolved_edges':pair['unresolved_count'],'version_label_matches':labels,'version_label_unmatched':len(vr)-labels,'versioned_symbol_matches':matched,'versioned_symbol_unmatched':missing,'versioned_symbol_unobserved_nodes':unobserved,'other_reachable_export_observed':alternate,'actual_flat_graph_verified':False,'full_static_closure_verified':False}


def provider_blockers(proposed):
    reasons=['actual-flat-provider-identity']
    if proposed['version_label_unmatched']!=0: reasons.append('version-label-completeness')
    if proposed['versioned_symbol_unmatched']!=0 or proposed['versioned_symbol_unobserved_nodes']!=0: reasons.append('explicit-provider-versioned-symbol-completeness')
    return reasons


def evaluate(config):
    r.require(set(config)=={'inventory','provider','pair','observation','prefixes','storage'} and set(config['prefixes'])==set(SOURCES),'admission config')
    inv=pinned(config['inventory']); report=pinned(config['provider']); pair=pinned(config['pair']); point=pinned(config['observation'])
    r.require(layout.historical_inventory_matches(inv['expected']),'historical inventory')
    prior=old.evaluate(inventory=Path(config['inventory']['path']),inventory_sha256=config['inventory']['sha256'],closure_record=Path(config['pair']['path']),closure_sha256=config['pair']['sha256'],observation=point)
    proposed=check_provider(report,inv['expected'],pair,config['inventory']['sha256'])
    prefixes={n:verify_prefix(n,s) for n,s in config['prefixes'].items()}
    storage=storage_plan(sum(p['bytes'] for p in inv['expected'].values()),**config['storage'])
    reasons=list(prior['offline_blockers'])+provider_blockers(proposed)
    if not storage['logical_capacity_point_pass']: reasons.append('logical-storage-point')
    return {'schema':'E1-PLACEMENT-ADMISSION/1','status':'BLOCKED','binding_sha256':prior['binding_sha256'],'layout_inventory_sha256':config['inventory']['sha256'],'provider_record_sha256':config['provider']['sha256'],'resource_record_sha256':config['observation']['sha256'],
            'prefixes':prefixes,'provider':proposed,'storage':storage,'resources':prior['resources'],'offline_blockers':reasons,
            'historical_file_count':prior['historical_file_count'],'independent_candidate_count':prior['independent_candidate_count'],
            'physical_isolation_verified':False,'model_independent_placement_verified':False,'fixed_gguf_contract_bound':True,'actual_target_gguf_metadata_verified':False,
            'single_point_only':True,'actual_loader_verified':False,'actual_cuda_abi_verified':False,'actual_runtime_identity_verified':False,'actual_stability_verified':False,'actual_server_context_equivalence':None,'readiness_verified':False,
            'startup_authorized':False,'gpu_startup_count':0,'evaluation_posts_authorized':False,'evaluation_posts':0,'actual_observed_cost':None,'frontier_status':'INCOMPLETE','fidelity_constrained_front':None,'descriptive_front':None}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True);p.add_argument('--config-sha256',required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();r.reject_symlink_root(a.output)
    config,_=old.pinned_record(a.config,a.config_sha256)
    protected=[a.config.resolve().parent]
    for n in ('inventory','provider','pair','observation'):protected.append(Path(config[n]['path']).resolve().parent)
    for s in config['prefixes'].values():protected.extend((Path(s['source']).resolve().parent,Path(s['target']).resolve(),Path(s['checkpoint_dir']).resolve(),Path(s['record']['path']).resolve().parent))
    r.require(not a.output.exists() and all(not a.output.resolve().is_relative_to(x) for x in protected),'exclusive separate output')
    result=evaluate(config); pub.privacy_scan('placement-admission.json',r.encoded(result));r.exclusive(a.output,result);return 2


if __name__=='__main__':raise SystemExit(main())
