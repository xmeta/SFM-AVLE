"""Bounded re-observation of direct versioned misses; no runtime fallback.

The only additional candidate policy is the observed non-isolated libc
compatibility export for legacy libpthread/libdl/librt requirements. It
does not change the existing direct symbol completeness gate.
"""
import argparse
from pathlib import Path
from . import local_information_gpu_provider_closure as p
from . import local_information_gpu_placement_admission as a
from . import local_information_gpu_flat_stage as stage

r=p.r
LEGACY={'libpthread.so.0','libdl.so.2','librt.so.1'}
MAX_READ=24*1024**2


def classify(graph,row,versions,evidence):
    consumer=row['consumer']; nodes={n['id']:n for n in graph['nodes']}
    edges={}
    for e in graph['edges']:
        if e['consumer']==consumer:
            edges.setdefault(e['needed'],set()).add(e['provider'] if e['status']=='CANDIDATE' else None)
    def chosen(name):
        candidates=edges.get(name,set())
        return next(iter(candidates)) if len(candidates)==1 else None
    exports={n:set(map(tuple,v['versioned_exports'])) for n,v in versions.items()}
    direct=[]; misses=[]; details=[]
    for imp in versions[consumer]['versioned_undefined_imports']:
        name,needed,label,binding=imp; selected=chosen(needed)
        if selected in exports and (name,label) in exports[selected]:
            direct.append(imp);continue
        misses.append(imp)
        if selected not in exports:
            status='PROVIDER-UNOBSERVED-OR-AMBIGUOUS'
        elif (needed in LEGACY and label.startswith('GLIBC_') and selected in nodes and nodes[selected]['filename']==needed
              and evidence[selected]['kind']=='HOST-NONISOLATED'
              and selected in nodes and 'host-libc.so.6' in nodes
              and nodes['host-libc.so.6']['filename']=='libc.so.6'
              and evidence['host-libc.so.6']['kind']=='HOST-NONISOLATED'
              and label in versions[selected]['definitions']
              and (name,label) in exports.get('host-libc.so.6',set())):
            status='LEGACY-HOST-LIBC-COMPATIBILITY-CANDIDATE'
        elif any((name,label) in exports.get(n,set()) for n in nodes if n!=selected):
            status='OTHER-EXPORT-POLICY-UNVERIFIED'
        else: status='NO-EXPORT-IN-OBSERVED-SUBSET'
        details.append({'required_provider':needed,'version':label,'binding':binding,'status':status})
    r.require(len(direct)==row['matched'] and len(misses)==row['unmatched'] and p.loader.sha(direct)==row['matched_sha256'] and p.loader.sha(misses)==row['unmatched_sha256'],'prior import census mismatch')
    counts={}
    for d in details:
        key=d['status']; counts[key]=counts.get(key,0)+1
    return {'root':graph['root_id'],'consumer':consumer,'direct_matched':len(direct),'direct_missing':len(misses),
            'weak_missing':sum(x['binding']=='WEAK' for x in details),'strong_missing':sum(x['binding']!='WEAK' for x in details),
            'classification_counts':counts,'classified_sha256':p.loader.sha(details),'missing_sha256':row['unmatched_sha256']}


def build(config):
    r.require(set(config)=={'inventory','host','provider'},'legacy config')
    inv=a.pinned(config['inventory']);host=a.pinned(config['host']);report=a.pinned(config['provider'])
    r.require(p.layout.historical_inventory_matches(inv['expected']) and report['host_inventory_sha256']==config['host']['sha256'],'inventory binding')
    pair=report['proposed_graph'];a.check_provider(report,inv['expected'],pair,config['inventory']['sha256'])
    evidence=report['provider_evidence'];graphs={g['root_id']:g for g in pair['graphs']}
    rows=[row for row in report['symbol_rows'] if row['unmatched']]
    # Observe only the affected consumers, all of their direct candidates,
    # and the specifically allowed libc compatibility candidate.
    ids={'host-libc.so.6'}
    for row in rows:
        ids.add(row['consumer'])
        ids.update(e['provider'] for e in graphs[row['root']]['edges'] if e['consumer']==row['consumer'] and e['status']=='CANDIDATE')
    versions={};used=0
    for n in sorted(ids):
        r.require(used+p.loader.elf.MAX_READ<=MAX_READ,'metadata budget')
        e=evidence[n];system=e['kind']=='HOST-NONISOLATED'
        if system:
            h=host['candidates'][n];path=Path(h['path']);fp=h['expected_stat']
            r.require(h['system'] is True,'host provider class')
        else:
            candidate=p.layout.candidate(n,inv['expected'][n],inv['candidates'][n]);path=candidate['path'];fp=candidate['stat']
        v=p.inspect_versions(path,fp,system=system)
        used+=v['logical_read_bytes']
        r.require(p.loader.sha(v)==e['version_metadata_sha256'],'version metadata pin')
        versions[n]=v
    result=[classify(graphs[row['root']],row,versions,evidence) for row in rows]
    counts={}
    for row in result:
        for k,v in row['classification_counts'].items(): counts[k]=counts.get(k,0)+v
    r.require(sum(counts.values())==report['versioned_symbol_unmatched'],'missing census')
    return {'schema':'E1-LEGACY-SYMBOL-OBSERVATION/1','provider_record_sha256':config['provider']['sha256'],'inventory_sha256':config['inventory']['sha256'],'host_inventory_sha256':config['host']['sha256'],
            'observed_provider_count':len(versions),'logical_metadata_read_bytes':used,'rows':result,'classification_counts':counts,'direct_symbol_matches':report['versioned_symbol_matches'],'direct_symbol_missing':report['versioned_symbol_unmatched'],
            'weak_missing':sum(x['weak_missing'] for x in result),'strong_missing':sum(x['strong_missing'] for x in result),'direct_symbol_gate_unchanged':True,'actual_loader_verified':False,'relocation_verified':False,'abi_verified':False,'startup_authorized':False,'evaluation_posts':0}


def main():
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--config',type=Path,required=True);cli.add_argument('--config-sha256',required=True);cli.add_argument('--output',type=Path,required=True)
    args=cli.parse_args();r.reject_symlink_root(args.output);config,_=a.old.pinned_record(args.config,args.config_sha256)
    inv=a.pinned(config['inventory']);host=a.pinned(config['host'])
    protected=[x.resolve().parent for x in [args.config]+[Path(v['path']) for v in config.values()]]+stage.protected_dirs(inv)
    protected.extend(Path(h['path']).resolve().parent for h in host['candidates'].values() if h.get('system'))
    r.require(not args.output.exists() and all(not args.output.resolve().is_relative_to(x) for x in protected),'separate exclusive output')
    result=build(config);p.pub.privacy_scan('legacy-symbols.json',r.encoded(result));r.exclusive(args.output,result);return 0


if __name__=='__main__': raise SystemExit(main())
