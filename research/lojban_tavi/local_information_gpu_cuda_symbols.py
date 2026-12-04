"""Bounded static CUDA dynamic-symbol name census, not loader/ABI validation."""
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
import re
import struct
from . import local_information_gpu_fatbin as elf


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n").encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def cuda_name(name):
    return re.fullmatch(r"(?:cuda[A-Z]|cublas[A-Z]|cu[A-Z]|__cuda)[A-Za-z0-9_]*",name) is not None


def version_records(blob, count, need, string):
    """Walk exact linked-record counts, allowing shared verdef auxiliary tails.

    GNU verdef headers need not be interleaved with their auxiliary records:
    multiple headers can point to the same Verdaux. Reject header/aux overlap
    and partial aux overlap, but allow exact sharing of definition auxiliaries.
    """
    require(type(count) is int and 0<count<=32767,"version record count")
    result={}
    pos=0
    head_fmt="<HHIII" if need else "<HHHHIII"
    aux_fmt="<IHHII" if need else "<II"
    hs,az=struct.calcsize(head_fmt),struct.calcsize(aux_fmt)
    headers=[]
    for i in range(count):
        require(pos+hs<=len(blob),"version header bounds")
        fields=struct.unpack_from(head_fmt,blob,pos)
        if need:
            ver,n,file,aux,nxt=fields
            filename=string(file)
            require(re.fullmatch(r"[A-Za-z0-9_.+-]+",filename),"required library name")
        else:
            ver,flags,index,n,hashval,aux,nxt=fields
            require(index>0 and index<32768,"definition index")
        require(ver==1 and 0<n<=32767 and aux>=hs and aux%4==0,"version header")
        require((nxt==0)==(i==count-1),"version next census")
        end=pos+nxt if nxt else len(blob)
        require(pos+hs<=end<=len(blob) and (not nxt or nxt%4==0),"version next bounds")
        headers.append((pos,fields,end))
        pos=end
    occupied={p for start,_,_ in headers for p in range(start,start+hs,4)}
    aux_starts=set()
    visits=0
    for pos,fields,end in headers:
        if need:
            ver,n,file,aux,nxt=fields
            filename=string(file)
        else:
            ver,flags,index,n,hashval,aux,nxt=fields
        at=pos+aux
        for j in range(n):
            visits+=1
            require(visits<=elf.MAX_READ//4,"version aux census limit")
            require(at%4==0 and at+az<=(end if need else len(blob)),"version aux bounds")
            if at in aux_starts:
                require(not need,"shared requirement aux")
            else:
                slots=set(range(at,at+az,4))
                require(not slots&occupied,"version record overlap")
                occupied.update(slots)
                aux_starts.add(at)
            a=struct.unpack_from(aux_fmt,blob,at)
            if need:
                _,flags,index,name,step=a
                require(1<index<32768,"requirement index")
            else:
                name,step=a
            value=string(name)
            require(re.fullmatch(r"[A-Za-z0-9_.+-]+",value),"version name")
            if need or j==0:
                require(index not in result,"duplicate version index")
                result[index]=(filename,value) if need else value
            require((step==0)==(j==n-1),"version aux census")
            require(not step or step>=az and step%4==0,"version aux step")
            at+=step
    return result


def parse(rd):
    sections=elf.section_table(rd)
    require(".dynsym" in sections and ".dynstr" in sections,"dynamic tables missing")
    sym,strings=sections[".dynsym"],sections[".dynstr"]
    names=list(sections)
    require(sym[1]==11 and strings[1]==3 and sym[6]==names.index(".dynstr")
            and sym[9]==24 and sym[5]%24==0,"dynamic table layout")
    raw=rd.read(sym[4],sym[5])
    st=rd.read(strings[4],strings[5])
    require(st[:1]==b"\0" and st[-1:]==b"\0","dynamic strings")
    def string(off):
        require(0<=off<len(st),"string offset")
        end=st.find(b"\0",off)
        require(end>=0 and end-off<=4096,"symbol string bound")
        return st[off:end].decode("ascii","strict")
    version_sections={}
    versions,needs,defs=None,{},{}
    for name,kind in ((".gnu.version",0x6fffffff),(".gnu.version_r",0x6ffffffe),(".gnu.version_d",0x6ffffffd)):
        if name not in sections:
            continue
        s=sections[name]
        require(s[1]==kind and s[6]==names.index(".dynsym" if name==".gnu.version" else ".dynstr"),"version section link")
        if name==".gnu.version":
            require(s[5]==2*(len(raw)//24) and s[9]==2,"version index census")
        blob=rd.read(s[4],s[5])
        version_sections[name]={"bytes":len(blob),"sha256":hashlib.sha256(blob).hexdigest()}
        if name==".gnu.version":
            versions=[x[0] for x in struct.iter_unpack("<H",blob)]
        elif name==".gnu.version_r":
            needs=version_records(blob,s[7],True,string)
        else:
            defs=version_records(blob,s[7],False,string)
    require(not(set(needs)&set(defs)),"conflicting version indices")
    require(versions is not None or not(needs or defs),"missing versym")
    soname=None
    if ".dynamic" in sections:
        d=sections[".dynamic"]
        require(d[1]==6 and d[6]==names.index(".dynstr") and d[9]==16 and d[5]%16==0,"dynamic layout")
        terminated=False
        for tag,value in struct.iter_unpack("<qQ",rd.read(d[4],d[5])):
            if tag==0:
                terminated=True
            elif terminated:
                raise ValueError("dynamic entry after terminator")
            elif tag==14:
                require(soname is None,"duplicate SONAME")
                soname=string(value)
                require(re.fullmatch(r"[A-Za-z0-9_.+-]+",soname),"SONAME")
        require(terminated,"dynamic terminator")
    imports, exports=set(),set()
    qualified_imports,qualified_exports=set(),set()
    for i,(off,info,other,shndx,value,size) in enumerate(struct.iter_unpack("<IBBHQQ",raw)):
        name=string(off)
        vi=versions[i] if versions is not None else 1
        index=vi&0x7fff
        hidden=bool(vi&0x8000)
        require(index>1 or not hidden,"reserved hidden version")
        if index>1:
            require(index in (needs if shndx==0 else defs),"unresolved version index")
        if not cuda_name(name) or info>>4 not in (1,2):
            continue
        require(index!=0,"global symbol local version")
        if shndx==0:
            binding="GLOBAL" if info>>4==1 else "WEAK"
            imports.add((name,binding))
            file,version=needs[index] if index>1 else ("","")
            qualified_imports.add((name,binding,file,version,hidden))
        elif other&3 in (0,3) and shndx!=0xffff:
            exports.add(name)
            qualified_exports.add((name,defs[index] if index>1 else "",hidden))
    return {"imports":sorted(imports),"exports":sorted(exports),
            "soname":soname,"qualified_imports":sorted(qualified_imports),
            "qualified_exports":sorted(qualified_exports),
            "version_sections":version_sections,"logical_read_bytes":rd.count}


def inspect(path):
    path=Path(path)
    f,fp=elf.r.open_regular(path)
    with f:
        result=parse(elf.Reader(f,fp["st_size"]))
        elf.r.unchanged(path,f,fp)
    return result


SYSTEM_PROVIDER = Path("/usr/lib/wsl/lib/libcuda.so.1")


def inspect_system_provider(path):
    """Only the canonical WSL host driver; hardlinks allowed, no isolation claim."""
    path=Path(path)
    require(path==SYSTEM_PROVIDER and path.resolve(strict=True)==SYSTEM_PROVIDER,
            "system provider allowlist")
    def identity(st):
        require(stat.S_ISREG(st.st_mode),"system provider regular file")
        return tuple(getattr(st,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_nlink"))
    before=identity(path.lstat())
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb",buffering=0) as f:
        require(identity(os.fstat(f.fileno()))==before==identity(path.lstat()),"system provider changed during open")
        result=parse(elf.Reader(f,before[2]))
        require(path.resolve(strict=True)==SYSTEM_PROVIDER and
                identity(os.fstat(f.fileno()))==before==identity(path.lstat()),"system provider changed during read")
    result.update(provider_class="WSL-HOST-SYSTEM",isolated=False,source_full_sha256_verified=False)
    return result


def compare(consumer,providers):
    require(0<len(providers)<=16,"provider census")
    exports=set().union(*(set(p["exports"]) for p in providers))
    missing=[{"name":n,"binding":b} for n,b in consumer["imports"] if n not in exports]
    qualified_missing=[]
    qualified=consumer["qualified_imports"]
    for n,b,file,version,hidden in qualified:
        # An explicit version reference can resolve a non-default export.
        # An unversioned reference must not be credited with hidden-only exports.
        found=any((not file or p["soname"]==file) and any(
            en==n and (ev==version if version else not eh)
            for en,ev,eh in p["qualified_exports"]) for p in providers)
        if not found:
            qualified_missing.append({"name":n,"binding":b,"required_file":file or None,
                                      "version":version or None,"hidden_reference":hidden})
    return {"schema":"E1-CUDA-SYMBOL-NAMES/1","comparison":"NAME-ONLY",
            "consumer_import_count":len(consumer["imports"]),
            "consumer_import_sha256":digest(consumer["imports"]),
            "consumer_version_sections":consumer["version_sections"],
            "consumer_logical_read_bytes":consumer["logical_read_bytes"],
            "providers":[{"export_count":len(p["exports"]),"export_sha256":digest(p["exports"]),
                          "version_sections":p["version_sections"],"logical_read_bytes":p["logical_read_bytes"]} for p in providers],
            "matched_name_count":len(consumer["imports"])-len(missing),
            "missing_names":missing,"missing_global_count":sum(x["binding"]=="GLOBAL" for x in missing),
            "missing_weak_count":sum(x["binding"]=="WEAK" for x in missing),
            "version_comparison":"STATIC-NAME-VERSION-SONAME",
            "qualified_import_count":len(qualified),"qualified_import_sha256":digest(qualified),
            "qualified_matched_count":len(qualified)-len(qualified_missing),
            "qualified_missing":qualified_missing,
            "qualified_providers":[{"soname":p["soname"],"export_count":len(p["qualified_exports"]),
                                    "provider_class":p.get("provider_class","EXPLICIT-LOCAL-CANDIDATE"),
                                    "isolated":None if "provider_class" not in p else False,
                                    "export_sha256":digest(p["qualified_exports"])} for p in providers],
            "symbol_versions_verified":not qualified_missing,"actual_loader_verified":False,"abi_verified":False,
            "startup_authorized":False,"evaluation_posts":0,
            "limits":"Static version/SONAME candidate matching only; not loader order, relocations, transitive closure or ABI compatibility."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--consumer",required=True,type=Path)
    p.add_argument("--provider",default=[],action="append",type=Path)
    p.add_argument("--system-provider",action="store_true",help="include canonical WSL host libcuda only")
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    elf.r.reject_symlink_root(a.output)
    require(not a.output.exists(),"exclusive output")
    try:
        require(0<len(a.provider)+int(a.system_provider)<=16,"provider census")
        providers=[inspect(p) for p in a.provider]
        if a.system_provider:
            providers.append(inspect_system_provider(SYSTEM_PROVIDER))
        result=compare(inspect(a.consumer),providers)
    except Exception as exc:
        elf.r.exclusive(a.output,{"status":"BLOCKED","failure_type":type(exc).__name__,
                                  "startup_authorized":False,"evaluation_posts":0})
        return 2
    elf.r.exclusive(a.output,result)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
