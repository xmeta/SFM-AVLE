"""Proposed flat dependency graph from real pinned candidates; never a loader.

No alias guessed by SONAME. Each local filename is the historical inventory
key, backed by the existing validated exact/reference/materialized evidence.
The virtual filename mapping is not an actual placement. GNU version labels
are checked separately from symbol binding and relocation.
"""
import argparse
import os
from pathlib import Path
import stat
import struct

from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_loader_closure as loader
from . import local_information_gpu_cuda_symbols as symbols
from . import local_information_gpu_offline_gate as gate
from . import local_information_publication as pub

r=layout.r
MAX_READ=24*1024**2


def version_labels(reader):
    sections=loader.elf.section_table(reader)
    names=list(sections)
    s=sections['.dynstr']
    r.require(s[1]==3,'dynamic strings')
    raw=reader.read(s[4],s[5])
    r.require(raw[:1]==b'\0' and raw[-1:]==b'\0','dynamic strings boundary')
    def string(i):
        r.require(0<=i<len(raw),'string offset')
        end=raw.find(b'\0',i)
        r.require(end>=0 and end-i<=4096,'string bounds')
        return raw[i:end].decode('ascii','strict')
    need,defs={},{}
    bindings={}
    for name,kind,is_need in (('.gnu.version_r',0x6ffffffe,True),('.gnu.version_d',0x6ffffffd,False)):
        if name in sections:
            v=sections[name]
            r.require(v[1]==kind and v[6]==names.index('.dynstr'),'version section link')
            records=symbols.version_records(reader.read(v[4],v[5]),v[7],is_need,string)
            if is_need: need=records
            else: defs=records
            bindings.update({0x6ffffffe:v[3],0x6fffffff:v[7]} if is_need else {0x6ffffffc:v[3],0x6ffffffd:v[7]})
    r.require(not set(need)&set(defs),'overlapping version indices')
    sym=sections['.dynsym']
    r.require(sym[1]==11 and sym[6]==names.index('.dynstr') and sym[9]==24 and sym[5]%24==0,'dynamic symbol table')
    bindings.update({6:sym[3],11:24})
    symraw=reader.read(sym[4],sym[5]); vers=None
    selected=[sym]
    for name in ('.gnu.version_r','.gnu.version_d'):
        if name in sections:selected.append(sections[name])
    if '.gnu.version' in sections:
        v=sections['.gnu.version']; selected.append(v)
        r.require(v[1]==0x6fffffff and v[6]==names.index('.dynsym') and v[9]==2 and v[5]==len(symraw)//12,'versym table')
        bindings[0x6ffffff0]=v[3]
        vers=[x[0] for x in struct.iter_unpack('<H',reader.read(v[4],v[5]))]
    r.require(vers is not None or not (need or defs),'missing versym')
    # Bind the section metadata to the loader-visible dynamic tags and file-backed segments.
    header=struct.unpack('<16sHHIQQQIHHHHHH',reader.read(0,64))
    r.require(header[9]==56 and 0<header[10]<=128,'program header census')
    ph=list(struct.iter_unpack('<IIQQQQQQ',reader.read(header[5],56*header[10])))
    for sec in selected:
        r.require(any(p[0]==1 and p[2]<=sec[4] and sec[4]+sec[5]<=p[2]+p[5] and sec[3]-p[3]==sec[4]-p[2] for p in ph),'version/symbol PT_LOAD mismatch')
    dyn=sections['.dynamic']; observed={}
    relevant={6,11,0x6ffffff0,0x6ffffffc,0x6ffffffd,0x6ffffffe,0x6fffffff}
    for tag,value in struct.iter_unpack('<qQ',reader.read(dyn[4],dyn[5])):
        if tag in relevant:
            r.require(tag not in observed,'duplicate version/symbol dynamic tag'); observed[tag]=value
    r.require(observed==bindings,'dynamic version/symbol binding')
    imports=set(); exports=set(); defined_requirements=0; unversioned=0
    for i,(off,info,other,shndx,value,size) in enumerate(struct.iter_unpack('<IBBHQQ',symraw)):
        index=(vers[i]&0x7fff) if vers is not None else 1
        if index<=1:
            if shndx==0 and info>>4 in (1,2) and off: unversioned+=1
            continue
        r.require(index in need or index in defs,'unknown symbol version index')
        if info>>4 not in (1,2,10): continue
        name=string(off)
        if shndx==0:
            r.require(index in need,'undefined version definition')
            file,label=need[index]
            imports.add((name,file,label,'WEAK' if info>>4==2 else 'GLOBAL'))
        elif index in need:
            # Defined symbols referring to a requirement (e.g. copy relocations)
            # are deliberately excluded from this undefined-import census.
            defined_requirements+=1
        elif other&3 in (0,3) and shndx!=0xffff:
            exports.add((name,defs[index]))
    return {'requirements':sorted(set(need.values())),'definitions':sorted(set(defs.values())),
            'versioned_undefined_imports':sorted(imports),'versioned_exports':sorted(exports),
            'unversioned_undefined_count':unversioned,'defined_requirement_count':defined_requirements,'logical_read_bytes':reader.count}


def inspect_versions(path,expected_stat,*,system=False):
    path=Path(path)
    r.require(path.is_absolute() and path.resolve(strict=True)==path,'canonical provider')
    r.require(not system or path==loader.SYSTEM_PROVIDER or path in loader.HOST_STANDARD,'host allowlist')
    def identity(s):
        r.require(stat.S_ISREG(s.st_mode) and (s.st_nlink==1 or (system and path==loader.SYSTEM_PROVIDER)),'provider inode')
        return {k:getattr(s,'st_'+k) for k in ('dev','ino','size','mtime_ns','ctime_ns','mode','nlink')}
    expected={k.removeprefix('st_'):v for k,v in expected_stat.items()}
    before=identity(path.lstat())
    r.require(before==expected,'provider stat pin')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb',buffering=0) as f:
        r.require(identity(os.fstat(f.fileno()))==before,'provider descriptor')
        result=version_labels(loader.elf.Reader(f,before['size']))
        r.require(path.resolve(strict=True)==path and identity(os.fstat(f.fileno()))==before==identity(path.lstat()),'provider changed')
    return result


def compare_versions(graphs,versions):
    out=[]
    for graph in graphs:
        edges={}
        for e in graph['edges']:
            edges.setdefault((e['consumer'],e['needed']),set()).add(e['provider'] if e['status']=='CANDIDATE' else None)
        for node in graph['nodes']:
            consumer=node['id']
            if consumer not in versions:
                out.append({'root':graph['root_id'],'consumer':consumer,'status':'UNOBSERVED-VERSION-TABLE'})
                continue
            for needed,label in versions[consumer]['requirements']:
                providers=edges.get((consumer,needed),set())
                provider=next(iter(providers)) if len(providers)==1 else None
                status=('MATCH' if provider in versions and label in versions[provider]['definitions'] else
                        'VERSION-LABEL-MISSING' if provider in versions else 'PROVIDER-UNVERIFIED')
                out.append({'root':graph['root_id'],'consumer':consumer,'needed':needed,'provider':provider,'version':label,'status':status})
    return out


def compare_symbols(graphs,versions):
    results=[]
    for graph in graphs:
        edges={}
        for e in graph['edges']:
            edges.setdefault((e['consumer'],e['needed']),set()).add(e['provider'] if e['status']=='CANDIDATE' else None)
        exports={i:set(map(tuple,v['versioned_exports'])) for i,v in versions.items()}
        reachable={n['id'] for n in graph['nodes']}
        for node in graph['nodes']:
            i=node['id']; v=versions.get(i)
            if v is None:
                results.append({'root':graph['root_id'],'consumer':i,'status':'UNOBSERVED','matched':0,'unmatched':0,'total':0}); continue
            matched=[]; missing=[]; alternative=0; missing_by_provider={}
            for name,file,label,binding in v['versioned_undefined_imports']:
                providers=edges.get((i,file),set()); p=next(iter(providers)) if len(providers)==1 else None
                if p in exports and (name,label) in exports[p]:
                    matched.append((name,file,label,binding))
                else:
                    missing.append((name,file,label,binding))
                    alt=any((name,label) in exports.get(other,set()) for other in reachable-{p})
                    alternative+=alt
                    counts=missing_by_provider.setdefault(file,{'direct_missing':0,'other_reachable_export_observed':0})
                    counts['direct_missing']+=1; counts['other_reachable_export_observed']+=alt
            results.append({'root':graph['root_id'],'consumer':i,'status':'OBSERVED','matched':len(matched),'unmatched':len(missing),'total':len(matched)+len(missing),
                            'missing_weak':sum(x[3]=='WEAK' for x in missing),'matched_sha256':loader.sha(matched),'unmatched_sha256':loader.sha(missing),
                            'other_reachable_export_observed':alternative,'missing_by_required_provider':missing_by_provider,
                            'unversioned_undefined_count':v['unversioned_undefined_count'],'defined_requirement_count':v['defined_requirement_count']})
    return results


def build(inventory_path,inventory_sha256,host_path,host_sha256):
    inv,_=gate.pinned_record(inventory_path,inventory_sha256)
    host,_=gate.pinned_record(host_path,host_sha256)
    r.require(inv['schema']=='E1-FINAL-LAYOUT/1' and layout.historical_inventory_matches(inv['expected']),'historical census')
    r.require(set(host)=={'candidates','expected_pins','flat_layout_sha256'},'host inventory schema')
    r.require(type(host['candidates']) is dict and type(host['expected_pins']) is dict and len(host['candidates'])<=loader.MAX_NODES and set(host['candidates'])==set(host['expected_pins']),'host census')
    nodes={}; pins={}; versions={}; evidence={}; failures={}; used=0; identities=set()
    def observe(i,path,fp,system,entry=None,expected=None):
        nonlocal used
        r.require(used+2*loader.elf.MAX_READ<=MAX_READ,'aggregate payload budget')
        # Charge worst-case failed observations as well.
        used+=2*loader.elf.MAX_READ
        actual=loader.inspect(path,system=system,expected_stat=fp)
        v=inspect_versions(path,fp,system=system)
        identity=(fp.get('st_dev',fp.get('dev')),fp.get('st_ino',fp.get('ino')))
        r.require(identity not in identities,'shared candidate inode')
        identities.add(identity)
        used-=2*loader.elf.MAX_READ-actual['logical_read_bytes']-v['logical_read_bytes']
        original=actual['metadata_sha256']
        if not system:
            r.require(actual['filename']==i or (entry['kind']=='materialized' and actual['filename']=='materialized.partial'),'explicit filename evidence')
            actual['filename']=i
        actual.pop('metadata_sha256')
        actual['metadata_sha256']=loader.sha(actual)
        nodes[i]={'group':'host' if system else 'proposed-flat','observation':actual}
        pins[i]=actual['metadata_sha256']; versions[i]=v
        evidence[i]={'kind':'HOST-NONISOLATED' if system else entry['kind'],'source_metadata_sha256':original,
                     'proposed_metadata_sha256':pins[i],'content_pin':expected,'stat_continuity_verified':True,
                     'actual_flat_placement_verified':False,'version_metadata_sha256':loader.sha(v)}
    for name,expected in sorted(inv['expected'].items()):
        try:
            entry=inv['candidates'][name]
            validated=layout.candidate(name,expected,entry)
            observe(name,validated['path'],validated['stat'],False,entry,expected)
            r.require(layout.snapshot(validated['path'])==validated['stat'],'candidate changed after metadata')
        except (ValueError,KeyError,TypeError,OSError,ImportError) as exc:
            failures[name]=type(exc).__name__
            nodes.pop(name,None);pins.pop(name,None);versions.pop(name,None);evidence.pop(name,None)
    for i,row in sorted(host['candidates'].items()):
        if not row.get('system'): continue
        try:
            r.require(i not in inv['expected'] and loader.safe(i),'host ID collision')
            observe(i,Path(row['path']),row['expected_stat'],True)
            r.require(evidence[i]['source_metadata_sha256']==host['expected_pins'][i],'host metadata pin')
        except (ValueError,KeyError,TypeError,OSError,ImportError) as exc:
            failures[i]=type(exc).__name__
            nodes.pop(i,None);pins.pop(i,None);versions.pop(i,None);evidence.pop(i,None)
    pair=loader.resolve_pair(nodes,pins,flat_layout_sha256=inventory_sha256)
    rows=compare_versions(pair['graphs'],versions)
    unmatched=sum(x['status']!='MATCH' for x in rows)
    symbol_rows=compare_symbols(pair['graphs'],versions)
    return {'schema':'E1-PROPOSED-PROVIDER-CLOSURE/1','layout_inventory_sha256':inventory_sha256,'host_inventory_sha256':host_sha256,
            'candidate_count':len(nodes),'local_count':sum(x['kind']!='HOST-NONISOLATED' for x in evidence.values()),
            'provider_evidence':evidence,'observation_failures':failures,'logical_read_upper_bound_bytes':used,
            'proposed_graph':pair,'version_label_rows':rows,'version_label_matches':len(rows)-unmatched,'version_label_unmatched':unmatched,
            'version_scope':'VERNEED-VERDEF-LABELS-ONLY-NOT-SYMBOL-RESOLUTION',
            'symbol_scope':'VERSIONED-UNDEFINED-EXPLICIT-PROVIDER-NAME-MATCH-ONLY',
            'symbol_rows':symbol_rows,'versioned_symbol_matches':sum(x['matched'] for x in symbol_rows),'versioned_symbol_unmatched':sum(x['unmatched'] for x in symbol_rows),
            'versioned_symbol_unobserved_nodes':sum(x['status']=='UNOBSERVED' for x in symbol_rows),
            'versioned_symbol_other_reachable_export_observed':sum(x.get('other_reachable_export_observed',0) for x in symbol_rows),
            'proposed_candidate_complete':not failures and pair['unresolved_count']==0,
            'actual_flat_placement_verified':False,'actual_loader_verified':False,'relocation_verified':False,'abi_verified':False,
            'general_gnu_symbol_imports_verified':False,'startup_authorized':False,'evaluation_posts':0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('inventory','host-inventory','output'): p.add_argument('--'+k,type=Path,required=True)
    for k in ('inventory-sha256','host-sha256'): p.add_argument('--'+k,required=True)
    a=p.parse_args()
    r.reject_symlink_root(a.output)
    r.require(not a.output.exists() and all(not a.output.resolve().is_relative_to(x.resolve().parent) for x in (a.inventory,a.host_inventory)),'exclusive separate output')
    inv,_=gate.pinned_record(a.inventory,a.inventory_sha256); host,_=gate.pinned_record(a.host_inventory,a.host_sha256)
    protected=[]
    for row in inv['candidates'].values():
        if row is not None: protected.extend((Path(row['path']).resolve().parent,Path(row['evidence']['path']).resolve().parent))
    for row in host['candidates'].values():
        if row.get('system'): protected.append(Path(row['path']).resolve().parent)
    r.require(all(not a.output.resolve().is_relative_to(x) for x in protected),'output outside provider and evidence directories')
    result=build(a.inventory,a.inventory_sha256,a.host_inventory,a.host_sha256)
    pub.privacy_scan('proposed-closure.json',r.encoded(result))
    r.exclusive(a.output,result)
    return 0 if result['proposed_candidate_complete'] else 2


if __name__=='__main__': raise SystemExit(main())
