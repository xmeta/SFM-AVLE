"""Bounded, read-only examination of missing exact server dependency names.

No payload hashing, copying, loading, or approval. Caller must use an external
20-second supervisor. Metadata budget counts ELF read requests, including
failed requests already admitted; pinned JSON evidence is separate.
"""
import argparse
import os
from pathlib import Path

from . import local_information_gpu_provider_closure as p
from . import local_information_gpu_offline_gate as gate

UNIT=1048576
FILE_CAP=2*UNIT
TOTAL_CAP=8*UNIT
SELECTION_CAP=4*UNIT
ROOT='llama-server'
require=p.r.require


class CappedReader(p.loader.elf.Reader):
    def __init__(self,f,size,charge):
        super().__init__(f,size)
        self.charge=charge

    def read(self,offset,size):
        self.charge(size)
        return super().read(offset,size)


def inspect_candidate(path,fp,charge):
    """Both parses use one descriptor and a shared local request budget."""
    path=Path(path)
    require(path.is_absolute() and path.resolve(strict=True)==path,'canonical candidate')
    f,before=p.r.open_regular(path)
    with f:
        require(before==fp,'candidate stat pin')
        p.r.unchanged(path,f,fp)
        rd=CappedReader(f,fp['st_size'],charge)
        actual=p.loader.parse(rd)
        require(actual['logical_read_bytes']==rd.count,'dynamic read census')
        actual.update(filename=path.name,source_bytes=fp['st_size'],
                      provider_class='EXPLICIT-LOCAL-CANDIDATE',
                      stat_pin_matched=True,stat_continuity=True)
        actual['metadata_sha256']=p.loader.sha(actual)
        p.r.unchanged(path,f,fp)
        rd.count=0
        versions=p.version_labels(rd)
        require(versions['logical_read_bytes']==rd.count,'version read census')
        p.r.unchanged(path,f,fp)
        require(path.resolve(strict=True)==path,'candidate changed')
    return actual,versions


def missing_graph(inv,report,inventory_sha256,staged_names):
    require(inv['schema']=='E1-FINAL-LAYOUT/1' and p.layout.historical_inventory_matches(inv['expected']),'historical inventory')
    require(report['schema']=='E1-PROPOSED-PROVIDER-CLOSURE/1' and report['layout_inventory_sha256']==inventory_sha256,'provider binding')
    require(type(staged_names) is list and len(staged_names)<=43 and all(p.loader.safe(n) and n in inv['expected'] for n in staged_names) and len(set(staged_names))==len(staged_names),'staged census')
    pair=report['proposed_graph']; require(pair['flat_layout_sha256']==inventory_sha256,'graph pin')
    graphs=[g for g in pair['graphs'] if g['root_id']==ROOT]; require(len(graphs)==1,'server graph census')
    graph=graphs[0]; require(graph['flat_layout_sha256']==inventory_sha256 and graph['unresolved_count']==0,'server graph unresolved')
    nodes=graph['nodes']; require(type(nodes) is list and 0<len(nodes)<=128,'node census')
    by_id={n['id']:n for n in nodes}; require(len(by_id)==len(nodes) and ROOT in by_id,'node identity')
    edges=graph['edges']; require(type(edges) is list and len(edges)<=16384,'edge census')
    adj={i:[] for i in by_id}; seen_edges=set()
    for e in edges:
        a,b=e['consumer'],e['provider']; need=e['needed']
        require(a in by_id and b in by_id and e['status']=='CANDIDATE' and p.loader.safe(need) and by_id[b]['filename']==need,'missing or unknown provider')
        local_edge=by_id[b]['provider_class']=='EXPLICIT-LOCAL-CANDIDATE'
        require(e['inherited_rpath'] is False and e['search']==('ORIGIN' if local_edge else 'EXPLICIT-HOST'),'edge search policy')
        require(not local_edge or by_id[a]['provider_class']=='EXPLICIT-LOCAL-CANDIDATE','local edge consumer')
        require((a,need) not in seen_edges,'ambiguous provider edge'); seen_edges.add((a,need)); adj[a].append(e)
    todo=[ROOT]; visited=set()
    while todo:
        i=todo.pop()
        if i in visited: continue
        visited.add(i); todo.extend(e['provider'] for e in adj[i])
    require(visited==set(by_id),'disconnected graph')
    local=set(); host=set(); evidence=report['provider_evidence']
    for i in visited:
        n=by_id[i]; name=n['filename']; require(p.loader.safe(name) and i in evidence,'unknown node evidence')
        ev=evidence[i]; require(n['metadata_sha256']==ev['proposed_metadata_sha256'] and n['stat_pin_matched'] is True and ev['stat_continuity_verified'] is True,'node evidence binding')
        if n['provider_class']=='EXPLICIT-LOCAL-CANDIDATE':
            require(i==name and name in inv['expected'] and name in inv['candidates'] and name not in local,'local exact filename/alias')
            require(ev['content_pin']==inv['expected'][name] and n['source_bytes']==inv['expected'][name]['bytes'],'local content pin')
            require(type(inv['candidates'][name]) is dict and ev['kind']==inv['candidates'][name]['kind'] and ev['kind'] in ('reference','digest-reference','exact-copy','materialized') and ev['actual_flat_placement_verified'] is False,'local evidence class')
            local.add(name)
        else:
            require(n['provider_class']=='WSL-HOST-SYSTEM' and name in p.loader.HOST_NAMES and name not in host,'unknown host provider')
            require(ev['kind']=='HOST-NONISOLATED' and ev['content_pin'] is None and ev['actual_flat_placement_verified'] is False,'host evidence class')
            host.add(name)
    require(ROOT in local and not local&host,'root/alias identity')
    return sorted(local-set(staged_names)),local,host,adj


def observe(inventory_path,inventory_sha256,provider_path,provider_sha256,staged_names,*,budget_limit=TOTAL_CAP):
    require(type(budget_limit) is int and 0<budget_limit<=TOTAL_CAP,'aggregate budget')
    inv,_=gate.pinned_record(Path(inventory_path),inventory_sha256)
    report,_=gate.pinned_record(Path(provider_path),provider_sha256)
    missing,local,host,adj=missing_graph(inv,report,inventory_sha256,staged_names)
    total=0; used=0; rows=[]; identities=set()
    def charge(n):
        nonlocal used,total
        require(type(n) is int and n>=0 and used+n<=FILE_CAP and total+n<=budget_limit,'metadata read budget')
        used+=n; total+=n
    for name in missing:
        used=0; pin=inv['expected'][name]; entry=inv['candidates'][name]
        c=p.layout.candidate(name,pin,entry); fp=c['stat']; ident=p.layout.inode(fp)
        require(ident not in identities,'shared candidate inode'); identities.add(ident)
        actual,versions=inspect_candidate(c['path'],fp,charge)
        require(p.layout.snapshot(c['path'])==fp,'candidate changed')
        ev=report['provider_evidence'][name]
        require(actual['filename']==name or (entry['kind']=='materialized' and actual['filename']=='materialized.partial'),'candidate filename')
        raw=actual.pop('metadata_sha256'); actual['filename']=name; normalized=p.loader.sha(actual)
        require(raw==ev['source_metadata_sha256'] and normalized==ev['proposed_metadata_sha256'] and p.loader.sha(versions)==ev['version_metadata_sha256'] and ev['content_pin']==pin,'metadata pin mismatch')
        require(actual['soname'] in (None,name) and set(actual['needed'])=={e['needed'] for e in adj[name]},'alias or dependency mismatch')
        require(used==actual['logical_read_bytes']+versions['logical_read_bytes'],'read census')
        rows.append({'name':name,'pin':pin,'kind':entry['kind'],'soname':actual['soname'],'needed':actual['needed'],'runpath':actual['runpath'],'rpath':actual['rpath'],'dynamic_tables_sha256':actual['dynamic_tables_sha256'],'metadata_sha256':normalized,'version_metadata_sha256':p.loader.sha(versions),'metadata_bytes':used,'versioned_imports':len(versions['versioned_undefined_imports']),'versioned_exports':len(versions['versioned_exports']),'pin_match':True})
    missing_bytes=sum(inv['expected'][n]['bytes'] for n in missing)
    staged_bytes=sum(inv['expected'][n]['bytes'] for n in staged_names)
    result={'schema':'E1-MISSING-DEPENDENCIES/1','inventory_sha256':inventory_sha256,'provider_sha256':provider_sha256,'staged_names':sorted(staged_names),'staged_names_independently_validated':False,'required_local_names':sorted(local),'required_host_names':sorted(host),'missing_names':missing,'rows':rows,'total_elf_metadata_bytes':total,'metadata_per_file_cap':FILE_CAP,'metadata_total_cap':budget_limit,'alias_inode_conflicts':0,'missing_required_bytes':missing_bytes,'minimum_individual_file_cap':max((inv['expected'][n]['bytes'] for n in missing),default=0),'minimum_missing_selection_cap':missing_bytes,'minimum_combined_selection_cap':staged_bytes+missing_bytes,'existing_selection_cap':SELECTION_CAP,'existing_file_cap':FILE_CAP,'missing_over_file_cap':[n for n in missing if inv['expected'][n]['bytes']>FILE_CAP],'missing_over_selection_cap':[n for n in missing if inv['expected'][n]['bytes']>SELECTION_CAP],'full_payload_rehash':False,'actual_flat_placement_verified':False,'direct_closure_verified':False,'actual_loader_verified':False,'abi_verified':False,'startup_authorized':False,'evaluation_posts':0}
    p.pub.privacy_scan('missing-dependencies.json',p.r.encoded(result))
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('inventory','provider'): cli.add_argument('--'+k,type=Path,required=True)
    for k in ('inventory-sha256','provider-sha256'): cli.add_argument('--'+k,required=True)
    cli.add_argument('--staged-name',action='append',default=[])
    cli.add_argument('--budget-limit',type=int,default=TOTAL_CAP)
    a=cli.parse_args()
    result=observe(a.inventory,a.inventory_sha256,a.provider,a.provider_sha256,a.staged_name,budget_limit=a.budget_limit)
    print(p.r.encoded(result).decode(),end='')


if __name__=='__main__': main()
