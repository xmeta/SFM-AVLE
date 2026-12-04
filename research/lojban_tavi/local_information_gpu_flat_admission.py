"""Bind actual partial flat members and narrow legacy compatibility observations.

No runtime execution, copying or automatic authorization. A missing local
provider stays missing even if the proposed graph has a candidate elsewhere.
"""
import argparse
from pathlib import Path
from . import local_information_gpu_placement_admission as a
from . import local_information_gpu_flat_stage as stage
from . import local_information_gpu_provider_closure as p
from . import local_information_gpu_legacy_symbols as legacy

r=a.r


def dependency_rows(observations,expected,host_names):
    rows=[]
    for name,ob in sorted(observations.items()):
        for need in ob['needed']:
            if ob['unsupported_dynamic'] or 'UNSUPPORTED' in (ob['rpath'],ob['runpath']):status='SEARCH-POLICY-UNVERIFIED'
            elif need in expected:
                if need not in observations:status='LOCAL-NOT-PLACED'
                elif (ob['runpath']=='ORIGIN' or (ob['runpath']=='ABSENT' and ob['rpath']=='ORIGIN')) and observations[need]['soname'] in (None,need):status='LOCAL-STAGED-CANDIDATE'
                else:status='SEARCH-POLICY-UNVERIFIED'
            elif need in host_names:status='HOST-PROPOSED-NONISOLATED'
            else:status='MISSING-OR-UNVERIFIED'
            rows.append({'consumer':name,'needed':need,'status':status})
    return rows


def check_legacy(record,report,provider_pin,inventory_pin):
    r.require(record['schema']=='E1-LEGACY-SYMBOL-OBSERVATION/1' and record['provider_record_sha256']==provider_pin and record['inventory_sha256']==inventory_pin and record['host_inventory_sha256']==report['host_inventory_sha256'],'legacy binding')
    r.require(record['direct_symbol_gate_unchanged'] is True and all(record[k] is False for k in ('actual_loader_verified','relocation_verified','abi_verified','startup_authorized')) and record['evaluation_posts']==0,'legacy boundary')
    expected={(x['root'],x['consumer']):x for x in report['symbol_rows'] if x['unmatched']}
    rows=record['rows'];r.require(len(rows)==len(expected) and {(x['root'],x['consumer']) for x in rows}==set(expected),'legacy census')
    aggregate={};weak=strong=0
    for row in rows:
        old=expected[row['root'],row['consumer']]
        r.require((row['direct_matched'],row['direct_missing'],row['missing_sha256'],row['weak_missing'])==(old['matched'],old['unmatched'],old['unmatched_sha256'],old['missing_weak']),'legacy direct binding')
        r.require(type(row['strong_missing']) is int and row['strong_missing']>=0 and row['strong_missing']+row['weak_missing']==row['direct_missing'],'legacy binding counts')
        counts=row['classification_counts'];r.require(type(counts) is dict and set(counts)<={'LEGACY-HOST-LIBC-COMPATIBILITY-CANDIDATE','OTHER-EXPORT-POLICY-UNVERIFIED','NO-EXPORT-IN-OBSERVED-SUBSET','PROVIDER-UNOBSERVED-OR-AMBIGUOUS'} and all(type(v) is int and v>=0 for v in counts.values()) and sum(counts.values())==row['direct_missing'],'legacy class counts')
        for k,v in counts.items():aggregate[k]=aggregate.get(k,0)+v
        weak+=row['weak_missing'];strong+=row['strong_missing']
    r.require(aggregate==record['classification_counts'] and weak==record['weak_missing'] and strong==record['strong_missing'] and weak+strong==report['versioned_symbol_unmatched'] and record['direct_symbol_matches']==report['versioned_symbol_matches'] and record['direct_symbol_missing']==report['versioned_symbol_unmatched'],'legacy aggregate')
    return {'classification_counts':aggregate,'weak_missing':weak,'strong_missing':strong,'direct_symbol_gate_unchanged':True}


def evaluate(config):
    r.require(set(config)=={'placement','stage','legacy'},'flat admission config')
    cfg=a.pinned(config['placement']);inv=a.pinned(cfg['inventory']);report=a.pinned(cfg['provider']);legacy_record=a.pinned(config['legacy'])
    prior=a.evaluate(cfg)
    evidence=check_legacy(legacy_record,report,cfg['provider']['sha256'],cfg['inventory']['sha256'])
    spec=config['stage'];r.require(set(spec)=={'root','report_sha256'},'stage spec')
    root=Path(spec['root']);staged=stage.validate_stage(Path(cfg['inventory']['path']),cfg['inventory']['sha256'],root,spec['report_sha256'])
    stage_report,_=a.old.pinned_record(root/'evidence/report.json',spec['report_sha256'])
    obs={};used=0
    for row in stage_report['rows']:
        name=row['name'];path=root/'flat'/name;fp=row['target_stat'];e=report['provider_evidence'][name]
        r.require(used+2*p.loader.elf.MAX_READ<=p.MAX_READ,'flat metadata cap')
        o=p.loader.inspect(path,expected_stat=fp);v=p.inspect_versions(path,fp)
        r.require(o['metadata_sha256']==e['proposed_metadata_sha256'] and p.loader.sha(v)==e['version_metadata_sha256'],'actual staged metadata differs from proposed')
        obs[name]=o;used+=o['logical_read_bytes']+v['logical_read_bytes']
    host_names={n['filename'] for g in report['proposed_graph']['graphs'] for n in g['nodes'] if n['provider_class']=='WSL-HOST-SYSTEM'}
    rows=dependency_rows(obs,inv['expected'],host_names);counts={}
    for row in rows:counts[row['status']]=counts.get(row['status'],0)+1
    result={**prior,'schema':'E1-PARTIAL-FLAT-ADMISSION/1','partial_flat':staged,'actual_flat_metadata_matches':len(obs),'actual_flat_metadata_bytes':used,'actual_flat_direct_dependency_rows':rows,'actual_flat_direct_dependency_counts':counts,'legacy_symbol_observation':evidence,'legacy_record_sha256':config['legacy']['sha256'],'partial_flat_only':True}
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--config',type=Path,required=True);cli.add_argument('--config-sha256',required=True);cli.add_argument('--output',type=Path,required=True);args=cli.parse_args()
    r.reject_symlink_root(args.output);config,_=a.old.pinned_record(args.config,args.config_sha256);cfg=a.pinned(config['placement'])
    protected=[args.config.resolve().parent,Path(config['stage']['root']).resolve(),Path(config['placement']['path']).resolve().parent,Path(config['legacy']['path']).resolve().parent]
    for key in ('inventory','provider','pair','observation'):protected.append(Path(cfg[key]['path']).resolve().parent)
    protected.extend(stage.protected_dirs(a.pinned(cfg['inventory'])))
    for s in cfg['prefixes'].values():protected.extend((Path(s['source']).resolve().parent,Path(s['target']).resolve(),Path(s['checkpoint_dir']).resolve(),Path(s['record']['path']).resolve().parent))
    r.require(not args.output.exists() and all(not args.output.resolve().is_relative_to(x) for x in protected),'exclusive separate output')
    result=evaluate(config);p.pub.privacy_scan('flat-admission.json',r.encoded(result));r.exclusive(args.output,result);return 2


if __name__=='__main__':raise SystemExit(main())
