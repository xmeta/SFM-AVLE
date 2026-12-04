"""Bounded static symbol candidates, not ELF loader resolution.

Use a finite external supervisor; a cooperative 20-second observer limit
does not interrupt blocked filesystem I/O. No payload hash or execution.
The caller authenticates the stage report, historical inventory and provider
report; the host inventory is pinned here. No inferred search-order credit.
"""
import struct
import time
from pathlib import Path
from . import local_information_gpu_provider_closure as p
from . import local_information_gpu_missing_dependencies as m
from . import local_information_gpu_relocation_surface as surface

UNIT=1048576
require=p.r.require


def symbols(rd):
    secs=p.loader.elf.section_table(rd)
    s=secs['.dynstr']; sym=secs['.dynsym']; names=list(secs)
    require(s[1]==3 and sym[1]==11 and sym[6]==names.index('.dynstr') and sym[9]==24 and sym[5]%24==0,'symbol layout')
    strings=rd.read(s[4],s[5]); raw=rd.read(sym[4],sym[5])
    require(strings[:1]==b'\0' and strings[-1:]==b'\0','string boundary')
    def string(i):
        require(0<=i<len(strings),'name offset')
        end=strings.find(b'\0',i); require(end>=0 and end-i<=4096,'name boundary')
        return strings[i:end].decode('ascii','strict')
    need={}; defs={}
    for name,kind,required in (('.gnu.version_r',0x6ffffffe,True),('.gnu.version_d',0x6ffffffd,False)):
        if name in secs:
            v=secs[name]; require(v[1]==kind and v[6]==names.index('.dynstr'),'version link')
            records=p.symbols.version_records(rd.read(v[4],v[5]),v[7],required,string)
            if required: need=records
            else: defs=records
    require(not set(need)&set(defs),'version overlap')
    vers=[1]*(len(raw)//24)
    if '.gnu.version' in secs:
        v=secs['.gnu.version']; require(v[1]==0x6fffffff and v[6]==names.index('.dynsym') and v[9]==2 and v[5]==2*len(vers),'versym layout')
        vers=[x[0] for x in struct.iter_unpack('<H',rd.read(v[4],v[5]))]
    else: require(not (need or defs),'missing versym')
    imports=[]; exports=[]
    indices=[]
    for index,((off,info,other,shndx,_,_),v) in enumerate(zip(struct.iter_unpack('<IBBHQQ',raw),vers)):
        bind=info>>4; vis=other&3; idx=v&0x7fff
        if not off or bind not in (1,2,10): continue
        require(idx<=1 or idx in need or idx in defs,'unknown version')
        if shndx==0:
            require(idx<=1 or idx in need,'undefined version')
            provider,version=need[idx] if idx in need else (None,None)
            imports.append((string(off),version,provider,bind,vis,bool(v&0x8000)))
            indices.append(index)
        elif idx != 0 and idx not in need and shndx!=0xffff:
            exports.append((string(off),defs.get(idx),bind,vis,bool(v&0x8000)))
    return imports,exports,indices


def referenced_indices(rd, prior):
    """Read only the previously pinned loader-visible RELA tables.

    Reuse the restricted header/segment parser; do not execute relocations.
    Exact table bytes must match the prior actual-stage observation.
    """
    _,_,loads,dyn=surface.headers(rd)
    tags={}
    for tag,value in struct.iter_unpack('<qQ',rd.read(dyn[2],dyn[5])):
        if tag==0: break
        if tag in (2,7,8,9,20,23,17,18,35,36):
            require(tag not in tags,'duplicate relocation tag')
            tags[tag]=value
    require(not any(k in tags for k in (17,18,35,36)),'unsupported relocation encoding')
    tables=[]
    if 7 in tags or 8 in tags:
        require(7 in tags and 8 in tags and tags.get(9)==24,'RELA shape')
        tables.append(('RELA',tags[7],tags[8]))
    if any(k in tags for k in (2,20,23)):
        require(all(k in tags for k in (2,20,23)) and tags[20]==7 and tags.get(9)==24,'PLT RELA shape')
        tables.append(('PLT-RELA',tags[23],tags[2]))
    import hashlib
    indices=set(); count=0; digests={}
    for name,address,size in tables:
        require(size%24==0 and count+size//24<=surface.MAX_RELOCS,'RELA bound')
        raw=rd.read(surface.file_offset(loads,address,size),size) if size else b''
        digests[name]=hashlib.sha256(raw).hexdigest()
        for _,info,_ in struct.iter_unpack('<QQq',raw):
            index,kind=info>>32,info&0xffffffff
            require(index<prior['dynamic_symbol_section_count'],'relocation symbol index')
            if kind and index: indices.add(index)
        count+=size//24
    require(digests==prior['table_sha256'] and count==prior['rela_count'],'prior RELA pin')
    return indices


def eligible(imp,exp):
    name,version,_,_,vis,_=imp
    ename,eversion,bind,evis,hidden=exp
    return name==ename and vis==0 and bind in (1,2,10) and evis in (0,3) and (
        eversion==version if version is not None else not hidden)


def classify(imp,providers,host_ids):
    require(set(host_ids)<=set(providers),'host class census')
    hits=sorted({name for name,rows in providers.items() if any(eligible(imp,e) for e in rows)})
    return ('AMBIGUOUS-SEARCH-UNVERIFIED' if len(hits)>1 else
            'STATIC-HOST-NONISOLATED' if hits and hits[0] in host_ids else
            'STATIC-LOCAL-CANDIDATE' if hits else 'NO-EXPORT-IN-OBSERVED-SUBSET'),hits


def observe(stage_root,stage_report,expected,host_inventory_path,host_pin,provider_report,prior_surface):
    deadline=time.monotonic()+20
    host,_=p.gate.pinned_record(Path(host_inventory_path),host_pin)
    require(stage_report['schema']=='E1-PARTIAL-FLAT-STAGE/1' and stage_report['full_flat_isolation_verified'] is False,'stage report')
    require(provider_report['host_inventory_sha256']==host_pin and provider_report['layout_inventory_sha256']==stage_report['inventory_sha256'],'provider binding')
    total=0; used=0; observations={}; imports={}; exports={}; skipped=[]; seen=set(); host_ids=set(); referenced={}
    surfaces={x['name']:x for x in prior_surface['rows']}
    require(set(surfaces)==set(stage_report['names']) and len(surfaces)==len(prior_surface['rows']),'prior relocation census')
    def charge(n):
        nonlocal total,used
        require(time.monotonic()<deadline,'symbol observation deadline')
        require(type(n) is int and n>=0 and used+n<=2*UNIT and total+n<=8*UNIT,'metadata cap')
        used+=n; total+=n
    def inspect(name,path,fp,system=False):
        nonlocal used
        used=0; path=Path(path)
        fp={'st_'+k.removeprefix('st_'):v for k,v in fp.items()}
        # Host hardlink exception is limited to the canonical WSL CUDA provider.
        import os,stat
        require(path.is_absolute() and path.resolve(strict=True)==path,'canonical path')
        if system: require(path in p.loader.HOST_STANDARD or path==p.loader.SYSTEM_PROVIDER,'host allowlist')
        def snap(s):
            require(stat.S_ISREG(s.st_mode) and (s.st_nlink==1 or (system and path==p.loader.SYSTEM_PROVIDER)),'regular inode')
            return {k:getattr(s,k) for k in ('st_dev','st_ino','st_size','st_mode','st_nlink','st_mtime_ns','st_ctime_ns')}
        require(snap(path.lstat())==fp,'stat pin')
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb',buffering=0) as f:
            require(snap(os.fstat(f.fileno()))==fp,'descriptor pin')
            rd=m.CappedReader(f,fp['st_size'],charge); ob=p.loader.parse(rd)
            ob.update(filename=p.loader.HOST_STANDARD.get(path,path.name) if system else path.name,source_bytes=fp['st_size'],provider_class='WSL-HOST-SYSTEM' if system else 'EXPLICIT-LOCAL-CANDIDATE',stat_pin_matched=True,stat_continuity=True)
            pin=p.loader.sha(ob)
            ev=provider_report['provider_evidence'][name]
            require(pin==ev['proposed_metadata_sha256'],'metadata pin')
            if system:
                require(ev['kind']=='HOST-NONISOLATED' and pin==ev['source_metadata_sha256']==host['expected_pins'][name] and ob['soname']==ob['filename'],'host identity pin')
            else:
                require(ev['content_pin']==expected[name] and ob['soname'] in (None,name) or
                        ev['content_pin']==expected[name] and ob['soname'] in expected and expected[ob['soname']]==expected[name],'local SONAME identity')
            rd.count=0; ver=p.version_labels(rd)
            require(p.loader.sha(ver)==ev['version_metadata_sha256'],'version metadata pin')
            rd.count=0; im,ex,indices=symbols(rd)
            if not system:
                require(surfaces[name]['content_sha256']==expected[name]['sha256'],'RELA content pin')
                rd.count=0; refs=referenced_indices(rd,surfaces[name])
                referenced[name]=[imp for index,imp in zip(indices,im) if index in refs and imp[1] is None]
                require(len(referenced[name])==surfaces[name]['unversioned_undefined_referenced_symbols'],'unversioned RELA census')
            require(snap(os.fstat(f.fileno()))==fp==snap(path.lstat()) and path.resolve(strict=True)==path,'stat continuity')
        observations[name]={'metadata_bytes':used,'symbol_metadata_sha256':p.loader.sha([im,ex]),'version_metadata_sha256':p.loader.sha(ver),'imports':len(im),'exports':len(ex)}
        imports[name]=im; exports[name]=ex
    rows=stage_report['rows']; require(len(rows)==len(stage_report['names'])<=43,'stage census')
    for row in rows:
        n=row['name']; pin=row['pin']; require(expected[n]==pin and row['source_and_target_sha256_verified'] is True,'stage pin')
        if pin['sha256'] in seen: continue
        seen.add(pin['sha256']); inspect(n,Path(stage_root)/'flat'/n,row['target_stat'])
    local=list(observations)
    for n,row in sorted(host['candidates'].items()):
        if not row.get('system'): continue
        # Conservative reservation avoids starting an observation that cannot fit.
        if total+2*UNIT>8*UNIT: skipped.append(n); continue
        inspect(n,row['path'],row['expected_stat'],True)
        host_ids.add(n)
    result_rows=[]
    for n in local:
        for imp in referenced[n]:
            require(time.monotonic()<deadline,'symbol observation deadline')
            status,hits=classify(imp,exports,host_ids)
            result_rows.append({'consumer':n,'symbol_sha256':p.loader.sha(imp),'binding':imp[3],'visibility':imp[4],'hidden':imp[5],'status':status,'candidate_names':hits})
    counts={}
    for row in result_rows: counts[row['status']]=counts.get(row['status'],0)+1
    result={'schema':'E1-STATIC-SYMBOL-SCOPE/1','observations':observations,'local_distinct_content':len(local),'skipped_host_names':skipped,'logical_read_bytes':total,'unversioned_obligations':len(result_rows),'counts':counts,'rows':result_rows,'missing_local_names':['libllama-server-impl.so'] if 'libllama-server-impl.so' not in stage_report['names'] else [],'search_order_verified':False,'direct_symbol_credit_added':0,'actual_loader_verified':False,'abi_verified':False,'startup_authorized':False,'evaluation_posts':0}
    result.update(import_scope='PINNED-RELA-REFERENCED-UNVERSIONED-UNDEFINED',
                  unversioned_dynsym_import_count=sum(imp[1] is None for n in local for imp in imports[n]),
                  rela_referenced_obligations_verified=True,
                  rela_referenced_obligation_count=len(result_rows),
                  provider_pool_scope='OBSERVED-CONTENT-REPRESENTATIVES-NOT-ACTUAL-LOOKUP-SCOPE',
                  observed_host_ids=sorted(host_ids))
    p.pub.privacy_scan('symbol-scope.json',p.r.encoded(result)); return result
