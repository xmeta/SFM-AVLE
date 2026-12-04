"""Bounded explicit ELF candidate graph; never invokes a loader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
from . import local_information_gpu_fatbin as elf

SYSTEM_PROVIDER=Path("/usr/lib/wsl/lib/libcuda.so.1")
HOST_STANDARD={Path("/usr/lib/x86_64-linux-gnu")/n:
               ({"libstdc++.so.6.0.33":"libstdc++.so.6","libgomp.so.1.0.0":"libgomp.so.1"}.get(n,n))
               for n in ("libc.so.6","libm.so.6","libstdc++.so.6.0.33",
                         "libgcc_s.so.1","libpthread.so.0","libdl.so.2",
                         "librt.so.1","ld-linux-x86-64.so.2","libcrypto.so.3","libssl.so.3","libgomp.so.1.0.0")}
HOST_NAMES=frozenset(HOST_STANDARD.values())|{"libcuda.so.1"}
ORIGIN=("$ORIGIN","${ORIGIN}")
MAX_NODES=128
MAX_TOTAL_READ=8*1024**2
SAFE=re.compile(r"[A-Za-z0-9_.+-]{1,128}")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def sha(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def safe(s):
    return type(s) is str and s not in (".","..") and SAFE.fullmatch(s) is not None


def pin(s):
    return type(s) is str and re.fullmatch("[0-9a-f]{64}",s) is not None


def parse(rd):
    sections=elf.section_table(rd)
    require(".dynamic" in sections and ".dynstr" in sections,"missing dynamic tables")
    d,s=sections[".dynamic"],sections[".dynstr"]
    require(d[1]==6 and s[1]==3 and d[6]==list(sections).index(".dynstr")
            and d[9]==16 and d[5]%16==0,"dynamic layout")
    # The loader uses program headers, not the section names. Require the
    # section-based metadata observation to agree with PT_DYNAMIC and a
    # file-backed PT_LOAD mapping for the dynamic string table.
    header=struct.unpack("<16sHHIQQQIHHHHHH",rd.read(0,64))
    require(header[9]==56 and 0<header[10]<=128,"program header census")
    ph=list(struct.iter_unpack("<IIQQQQQQ",rd.read(header[5],56*header[10])))
    dynamic=[p for p in ph if p[0]==2]
    require(len(dynamic)==1 and dynamic[0][2]==d[4] and dynamic[0][3]==d[3]
            and dynamic[0][5]==d[5] and dynamic[0][6]>=d[5],"PT_DYNAMIC mismatch")
    for section in (d,s):
        require(any(p[0]==1 and p[2]<=section[4] and section[4]+section[5]<=p[2]+p[5]
                    and section[3]-p[3]==section[4]-p[2] for p in ph),"dynamic PT_LOAD mismatch")
    raw=rd.read(d[4],d[5])
    strings=rd.read(s[4],s[5])
    require(strings[:1]==b"\0" and strings[-1:]==b"\0","dynamic string table")
    def string(i):
        require(i<len(strings),"dynamic string offset")
        end=strings.find(b"\0",i)
        require(end>=0 and end-i<=4096,"dynamic string bounds")
        return strings[i:end].decode("ascii","strict")
    needed=[]
    fields={}
    unsupported=[]
    string_table={}
    terminated=False
    for tag,value in struct.iter_unpack("<qQ",raw):
        if tag==0:
            terminated=True
            continue
        require(not terminated,"dynamic entry after terminator")
        if tag==1:
            n=string(value)
            require(safe(n),"unsupported needed filename")
            require(n not in needed and len(needed)<MAX_NODES,"needed census")
            needed.append(n)
        elif tag in (14,15,29):
            require(tag not in fields,"duplicate dynamic tag")
            fields[tag]=string(value)
        elif tag in (5,10):
            require(tag not in string_table,"duplicate string table tag")
            string_table[tag]=value
        elif tag in (0x7ffffffd,0x7fffffff,0x6ffffefb,0x6ffffefc):
            unsupported.append("DYNAMIC-FILTER-OR-AUDIT")
        elif tag==0x6ffffffb and value&0x800:
            unsupported.append("UNSUPPORTED-DEFAULT-SEARCH-FLAG")
    require(terminated,"dynamic terminator")
    require(string_table=={5:s[3],10:s[5]},"DT_STRTAB/DT_STRSZ mismatch")
    soname=fields.get(14)
    require(soname is None or safe(soname),"unsupported SONAME")
    def policy(tag):
        return "ABSENT" if tag not in fields else "ORIGIN" if fields[tag] in ORIGIN else "UNSUPPORTED"
    return {"soname":soname,"needed":needed,"rpath":policy(15),"runpath":policy(29),
            "unsupported_dynamic":sorted(set(unsupported)),
            "dynamic_tables_sha256":hashlib.sha256(raw+strings).hexdigest(),
            "logical_read_bytes":rd.count}


def inspect(path, *, system=False, expected_stat=None):
    """Metadata only. Optional private stat pin is checked before/after read."""
    path=Path(path)
    require(type(system) is bool,"provider class")
    require(path.is_absolute() and path.resolve(strict=True)==path,"canonical file required")
    if system:
        require(path==SYSTEM_PROVIDER or path in HOST_STANDARD,"host allowlist")
    def identity(st):
        require(stat.S_ISREG(st.st_mode) and ((system and path==SYSTEM_PROVIDER) or st.st_nlink==1),"regular candidate")
        return {k:getattr(st,"st_"+k) for k in ("dev","ino","size","mtime_ns","ctime_ns","nlink","mode")}
    before=identity(path.lstat())
    if expected_stat is not None:
        require(type(expected_stat) is dict,"external candidate stat schema")
        expected_stat={k.removeprefix("st_"):v for k,v in expected_stat.items()}
        require(before==expected_stat,"external candidate stat")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb",buffering=0) as f:
        require(identity(os.fstat(f.fileno()))==before==identity(path.lstat()),"candidate changed")
        result=parse(elf.Reader(f,before["size"]))
        require(path.resolve(strict=True)==path and identity(os.fstat(f.fileno()))==before==identity(path.lstat()),"candidate changed")
    if system:
        require(result["soname"]==HOST_STANDARD.get(path,"libcuda.so.1"),"host SONAME")
    result.update(filename=HOST_STANDARD.get(path,path.name) if system else path.name,source_bytes=before["size"],
                  provider_class="WSL-HOST-SYSTEM" if system else "EXPLICIT-LOCAL-CANDIDATE",
                  stat_pin_matched=expected_stat is not None,stat_continuity=True)
    result["metadata_sha256"]=sha(result)
    return result


def resolve(root_id, inventory, expected_pins, *, flat_layout_sha256=None):
    """Inventory maps public IDs to {'group': ID, 'observation': inspect result}.

    Only exact filename in same explicit group via ORIGIN, then fixed host
    policy. Empty LD_LIBRARY_PATH is a model assumption, not observed state.
    No ld.so.cache, default directory search or inherited RPATH simulation.
    """
    require(type(inventory) is dict and 0<len(inventory)<=MAX_NODES and root_id in inventory,"candidate census")
    require(type(expected_pins) is dict and set(expected_pins)==set(inventory),"external pin census")
    require(flat_layout_sha256 is None or pin(flat_layout_sha256),"layout reference")
    observations={}
    fields={"soname","needed","rpath","runpath","unsupported_dynamic","dynamic_tables_sha256",
            "logical_read_bytes","filename","source_bytes","provider_class","stat_pin_matched","stat_continuity","metadata_sha256"}
    for i,row in inventory.items():
        require(safe(i) and type(row) is dict and set(row)=={"group","observation"} and safe(row["group"]),"candidate ID/group")
        o=row["observation"]
        require(type(o) is dict and set(o)==fields,"observation schema")
        require(pin(expected_pins[i]) and o["metadata_sha256"]==expected_pins[i]==sha({k:v for k,v in o.items() if k!="metadata_sha256"}),"candidate evidence pin")
        require(safe(o["filename"]) and (o["soname"] is None or safe(o["soname"])),"candidate names")
        require(type(o["needed"]) is list and len(o["needed"])<=MAX_NODES and all(safe(n) for n in o["needed"]) and len(set(o["needed"]))==len(o["needed"]),"needed schema")
        require(o["rpath"] in ("ABSENT","ORIGIN","UNSUPPORTED") and o["runpath"] in ("ABSENT","ORIGIN","UNSUPPORTED"),"search policy")
        require(type(o["unsupported_dynamic"]) is list and o["unsupported_dynamic"]==sorted(set(o["unsupported_dynamic"]))
                and set(o["unsupported_dynamic"])<={"DYNAMIC-FILTER-OR-AUDIT","UNSUPPORTED-DEFAULT-SEARCH-FLAG"},"dynamic policy")
        require(pin(o["dynamic_tables_sha256"]) and type(o["source_bytes"]) is int and type(o["logical_read_bytes"]) is int and 0<o["logical_read_bytes"]<=elf.MAX_READ and o["source_bytes"]>0,"observation bounds")
        require(o["stat_continuity"] is True and type(o["stat_pin_matched"]) is bool,"stat boundary")
        require(o["provider_class"] in ("EXPLICIT-LOCAL-CANDIDATE","WSL-HOST-SYSTEM"),"provider class")
        if o["provider_class"]=="WSL-HOST-SYSTEM":
            require(o["filename"]==o["soname"] and o["filename"] in HOST_NAMES,"host policy")
        observations[i]=o
    host_names=[o["filename"] for o in observations.values() if o["provider_class"]=="WSL-HOST-SYSTEM"]
    require(len(host_names)==len(set(host_names)),"host census")
    require(sum(o["logical_read_bytes"] for o in observations.values())<=MAX_TOTAL_READ,"aggregate metadata budget")
    edges=[]
    visited=set()
    pending=[(root_id,False)]
    node_issues=[]
    while pending:
        i,inherited=pending.pop(0)
        if (i,inherited) in visited:
            continue
        visited.add((i,inherited))
        o=observations[i]
        if o["unsupported_dynamic"]:
            node_issues.append({"node":i,"reason":"UNSUPPORTED-DYNAMIC-TAG"})
        effective=o["runpath"] if o["runpath"]!="ABSENT" else o["rpath"]
        inherited_next=inherited or (o["runpath"]=="ABSENT" and o["rpath"]!="ABSENT")
        for n in o["needed"]:
            row={"consumer":i,"needed":n,"provider":None,"inherited_rpath":inherited}
            if inherited or effective=="UNSUPPORTED" or o["unsupported_dynamic"]:
                row["status"]="UNSUPPORTED"
            else:
                local=[j for j,p in observations.items() if p["provider_class"]=="EXPLICIT-LOCAL-CANDIDATE"
                       and inventory[j]["group"]==inventory[i]["group"] and p["filename"]==n] if effective=="ORIGIN" else []
                host=[j for j,p in observations.items() if p["provider_class"]=="WSL-HOST-SYSTEM" and p["filename"]==n]
                candidates=local or host
                if len(candidates)>1:
                    row["status"]="AMBIGUOUS"
                elif not candidates:
                    row["status"]="MISSING"
                    row["reason"]="HOST-POLICY-UNCHECKED" if n in HOST_NAMES else "NO-EXPLICIT-CANDIDATE-IN-SEARCH-SCOPE"
                else:
                    j=candidates[0]
                    if observations[j]["soname"] not in (None,n):
                        row["status"]="UNSUPPORTED"
                    else:
                        row.update(status="CANDIDATE",provider=j,search="ORIGIN" if local else "EXPLICIT-HOST")
                        pending.append((j,inherited_next))
            edges.append(row)
    counts={k:sum(e["status"]==k for e in edges) for k in ("MISSING","AMBIGUOUS","UNSUPPORTED")}
    unsupported=counts["UNSUPPORTED"]+len(node_issues)
    unresolved=counts["MISSING"]+counts["AMBIGUOUS"]+unsupported
    return {"schema":"E1-LOADER-CLOSURE/1","root_id":root_id,"status":"INCOMPLETE" if unresolved else "STATIC-CANDIDATE-GRAPH-COMPLETE",
            "resolution_model":"EXPLICIT-FLAT-ORIGIN-THEN-HOST-NO-SEARCH",
            "ld_library_path_assumed_empty":True,"candidate_inventory_sha256":sha(inventory),
            "flat_layout_sha256":flat_layout_sha256,"flat_layout_verified":False,
            "nodes":[{"id":i,"group":inventory[i]["group"],"metadata_sha256":expected_pins[i],
                      "filename":observations[i]["filename"],"source_bytes":observations[i]["source_bytes"],
                      "provider_class":observations[i]["provider_class"],"stat_pin_matched":observations[i]["stat_pin_matched"],
                      "isolated":False if observations[i]["provider_class"]=="WSL-HOST-SYSTEM" else None} for i in sorted({i for i,_ in visited})],
            "edges":edges,"node_issues":node_issues,"unresolved_count":unresolved,
            "missing_count":counts["MISSING"],"ambiguous_count":counts["AMBIGUOUS"],"unsupported_count":unsupported,
            "static_closure_verified":False,"gnu_version_imports_verified":False,
            "actual_loader_verified":False,"relocation_verified":False,"abi_verified":False,
            "startup_authorized":False,"evaluation_posts":0}


def resolve_pair(inventory, expected_pins, *, flat_layout_sha256=None):
    roots=("llama-server","libggml-cuda.so")
    for root in roots:
        require(root in inventory and inventory[root]["observation"]["filename"]==root
                and inventory[root]["observation"]["provider_class"]=="EXPLICIT-LOCAL-CANDIDATE", "root identity")
    graphs=[resolve(root,inventory,expected_pins,flat_layout_sha256=flat_layout_sha256) for root in roots]
    return {"schema":"E1-LOADER-CLOSURE-SET/1","graphs":graphs,"candidate_inventory_sha256":sha(inventory),
            "flat_layout_sha256":flat_layout_sha256,"unresolved_count":sum(g["unresolved_count"] for g in graphs),
            "status":"STATIC-CANDIDATE-GRAPH-COMPLETE" if all(g["unresolved_count"]==0 for g in graphs) else "INCOMPLETE",
            "static_closure_verified":False,"gnu_version_imports_verified":False,"actual_loader_verified":False,
            "relocation_verified":False,"abi_verified":False,"startup_authorized":False,"evaluation_posts":0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inventory",required=True,type=Path)
    p.add_argument("--inventory-sha256",required=True)
    p.add_argument("--root",required=True,help="candidate ID or E1-PAIR")
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    elf.r.reject_symlink_root(a.output)
    require(not a.output.exists(),"exclusive output")
    output=a.output.resolve(strict=False)
    require(a.inventory.resolve(strict=True).parent not in output.parents,"output overlaps evidence directory")
    safe_output=False
    try:
        require(pin(a.inventory_sha256),"inventory pin")
        f,fp=elf.r.open_regular(a.inventory)
        with f:
            require(fp["st_size"]<=262144,"inventory limit")
            raw=f.read(262145)
            elf.r.unchanged(a.inventory,f,fp)
        require(len(raw)==fp["st_size"] and hashlib.sha256(raw).hexdigest()==a.inventory_sha256,"inventory identity")
        spec=elf.r.strict_json(raw)
        require(set(spec)=={"candidates","expected_pins","flat_layout_sha256"} and len(spec["candidates"])<=MAX_NODES,"inventory schema")
        inventory={}
        groups={}
        identities=set()
        logical_used=0
        for row in spec["candidates"].values():
            path=Path(row["path"])
            require(path.is_absolute() and path.resolve(strict=True)==path,"canonical candidate")
            require(path.parent not in output.parents and output!=path,"output overlaps source directory")
        safe_output=True
        for i,row in spec["candidates"].items():
            require(set(row)=={"path","group","system","expected_stat"},"private candidate schema")
            path=Path(row["path"])
            require(path.parent not in output.parents and output!=path,"output overlaps source directory")
            require(row["expected_stat"] is not None,"candidate stat pin required")
            st=path.lstat()
            identity=(st.st_dev,st.st_ino)
            require(identity not in identities,"candidate identity alias")
            identities.add(identity)
            if not row["system"]:
                previous=groups.setdefault(row["group"],path.parent)
                require(previous==path.parent,"flat group directory mismatch")
            require(logical_used+elf.MAX_READ<=MAX_TOTAL_READ,"aggregate metadata budget before read")
            obs=inspect(path,system=row["system"],expected_stat=row["expected_stat"])
            logical_used+=obs["logical_read_bytes"]
            inventory[i]={"group":row["group"],"observation":obs}
        result=(resolve_pair(inventory,spec["expected_pins"],flat_layout_sha256=spec["flat_layout_sha256"])
                if a.root=="E1-PAIR" else resolve(a.root,inventory,spec["expected_pins"],flat_layout_sha256=spec["flat_layout_sha256"]))
        result["private_inventory_sha256"]=a.inventory_sha256
        result["logical_read_bytes"]=logical_used
        require(all(row["observation"]["stat_pin_matched"] for row in inventory.values()),"candidate stat binding")
        from . import local_information_publication as publication
        publication.privacy_scan("closure.json",encoded(result))
    except Exception as exc:
        if not safe_output:
            return 2
        elf.r.exclusive(a.output,{"status":"BLOCKED","failure_type":type(exc).__name__,"static_closure_verified":False,"startup_authorized":False,"evaluation_posts":0})
        return 2
    elf.r.exclusive(a.output,result)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
