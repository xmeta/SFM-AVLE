"""Bounded E1 static ELF metadata inspection, not loader resolution.

Only trusted host readelf is invoked; inspected files are never executed,
loaded or passed to ldd. System names are policy labels, not verified binaries.
External supervisor required for total time and blocked filesystem I/O.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import selectors
import subprocess
import time
from . import local_information_gpu_resume as r

MAX_FILES=43
MAX_SYSTEM=128
MAX_OUTPUT=256*1024
MAX_FILE_BYTES=1024**3
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}")
LABEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}")
require=r.require


def basename(name):
    require(isinstance(name,str) and NAME.fullmatch(name),"unsafe ELF name")
    return name


def parse_readelf(raw):
    require(isinstance(raw,bytes) and 0<len(raw)<=MAX_OUTPUT,"metadata size")
    text=raw.decode("utf-8","strict")
    require(text.count("ELF Header:")==1,"ELF header census")
    def field(name):
        matches=re.findall(r"(?m)^\s*"+name+r":\s*(.*?)\s*$",text)
        require(len(matches)==1,"ELF header field")
        return matches[0]
    cls,machine,typ,endian=field("Class"),field("Machine"),field("Type").split()[0],field("Data")
    require(cls=="ELF64" and machine=="Advanced Micro Devices X86-64" and
            "little endian" in endian and typ in ("DYN","EXEC"),"ELF architecture/type")
    headers=re.findall(r"(?m)^Dynamic section at offset .* contains (\d+) entries:\s*$",text)
    require(len(headers)==1,"dynamic section census")
    rows=re.findall(r"(?m)^[ \t]*0x[0-9a-fA-F]+[ \t]+\(([A-Z0-9_]+)\)[ \t]*(.*?)[ \t]*$",text)
    require(len(rows)==int(headers[0]) and 0<len(rows)<=4096 and rows[-1][0]=="NULL","dynamic table census")
    needed=[]
    result={"elf_class":cls,"machine":machine,"type":typ,"endianness":"little",
            "needed":needed,"soname":None,"runpath":None,"rpath":None}
    for tag,value in rows:
        if tag in ("NEEDED","SONAME","RUNPATH","RPATH"):
            prefix={"NEEDED":"Shared library","SONAME":"Library soname","RUNPATH":"Library runpath","RPATH":"Library rpath"}[tag]
            match=re.fullmatch(re.escape(prefix)+r": \[([^\]\r\n]*)\]",value)
            require(match is not None,"malformed dynamic string")
            value=match[1]
            if tag=="NEEDED":
                name=basename(value)
                require(name not in needed,"duplicate NEEDED")
                needed.append(name)
            elif tag=="SONAME":
                require(result["soname"] is None,"duplicate SONAME")
                result["soname"]=basename(value)
            else:
                key=tag.lower()
                require(result[key] is None,"duplicate search path")
                require(value in ("$ORIGIN","$"+"{ORIGIN}"),"unapproved search path")
                result[key]=value
        elif tag in ("FILTER","AUXILIARY","AUDIT","DEPAUDIT"):
            raise ValueError("unsupported dependency mechanism")
    require(not (result["runpath"] is not None and result["rpath"] is not None),"ambiguous search path")
    return result


def bounded_readelf(path,f,readelf,deadline):
    """Linux descriptor input, bounded pipes, owned-child timeout."""
    require(os.name=="posix" and Path("/proc/self/fd").is_dir(),"Linux procfs required")
    tool=Path(readelf)
    require(tool==Path("/usr/bin/readelf"),"trusted readelf path required")
    require(deadline>time.monotonic(),"inspection deadline")
    p=subprocess.Popen([str(tool),"--wide","--file-header","--dynamic",f"/proc/self/fd/{f.fileno()}"],
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        pass_fds=(f.fileno(),),env={"PATH":"/usr/bin:/bin","LC_ALL":"C","LANG":"C"})
    data={"stdout":bytearray(),"stderr":bytearray()}
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ,"stdout")
            sel.register(p.stderr,selectors.EVENT_READ,"stderr")
            while sel.get_map():
                left=deadline-time.monotonic()
                if left<=0:
                    raise TimeoutError("readelf deadline")
                events=sel.select(left)
                if not events:
                    raise TimeoutError("readelf deadline")
                for key,_ in events:
                    chunk=os.read(key.fileobj.fileno(),8192)
                    if not chunk:
                        sel.unregister(key.fileobj)
                    else:
                        data[key.data].extend(chunk)
                        require(sum(map(len,data.values()))<=MAX_OUTPUT,"readelf output cap")
            left=deadline-time.monotonic()
            if left<=0:
                raise TimeoutError("readelf deadline")
            require(p.wait(timeout=left)==0 and not data["stderr"],"readelf failed or warned")
            return bytes(data["stdout"])
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=2)
        p.stdout.close()
        p.stderr.close()


def inspect_elfs(root,*,roots,system,readelf=Path("/usr/bin/readelf"),timeout_seconds=10):
    """Exact flat allowlist; system maps NEEDED names to policy classifications."""
    require(type(roots) in (list,tuple) and 1<=len(roots)<=MAX_FILES,"local inventory cap")
    require(all(basename(n) for n in roots) and len(set(roots))==len(roots),"local name census")
    require(type(system) is dict and len(system)<=MAX_SYSTEM,"system policy cap")
    for n,label in system.items():
        basename(n)
        require(isinstance(label,str) and LABEL.fullmatch(label),"system class")
    require(not set(roots)&set(system),"local/system policy overlap")
    require(type(timeout_seconds) is int and 1<=timeout_seconds<=30,"timeout")
    root=Path(root)
    r.reject_symlink_root(root)
    require(root.is_dir(),"root directory")
    root=root.resolve(strict=True)
    root_stat=root.stat()
    def check_root():
        r.reject_symlink_root(root)
        st=root.stat()
        require((st.st_dev,st.st_ino)==(root_stat.st_dev,root_stat.st_ino),"root identity changed")
        actual=set()
        for entry in root.iterdir():
            actual.add(entry.name)
            require(len(actual)<=MAX_FILES,"directory inventory cap")
        require(actual==set(roots),"unexpected or missing local file")
    check_root()
    metadata={}
    snapshots={}
    for name in sorted(roots):
        check_root()
        path=root/name
        f,fp=r.open_regular(path)
        with f:
            require(0<fp["st_size"]<=MAX_FILE_BYTES,"ELF size cap")
            require(f.read(4)==b"\x7fELF","ELF magic")
            raw=bounded_readelf(path,f,readelf,time.monotonic()+timeout_seconds)
            r.unchanged(path,f,fp)
        metadata[name]={**parse_readelf(raw),"bytes":fp["st_size"],"readelf_metadata_sha256":hashlib.sha256(raw).hexdigest()}
        snapshots[name]=fp
    check_root()
    for n,fp in snapshots.items():
        f,actual=r.open_regular(root/n)
        with f:
            require(actual==fp,"ELF changed after inspection")
            r.unchanged(root/n,f,fp)
    aliases={}
    for name,m in metadata.items():
        for alias in {name,m["soname"]}-{None}:
            require(alias not in system,"SONAME/system overlap")
            require(alias not in aliases or aliases[alias]==name,"ambiguous local name/SONAME")
            aliases[alias]=name
    edges=[]
    for name,m in metadata.items():
        for dependency in m["needed"]:
            if dependency in metadata:
                target=metadata[dependency]
                require(target["soname"] in (None,dependency),"local SONAME mismatch")
                edges.append({"from":name,"needed":dependency,"classification":"LOCAL-FILENAME-CANDIDATE","target":dependency})
            elif dependency in aliases:
                raise ValueError("SONAME without exact local filename")
            elif dependency in system:
                edges.append({"from":name,"needed":dependency,"classification":"SYSTEM-POLICY-ONLY","system_class":system[dependency]})
            else:
                raise ValueError("unknown NEEDED dependency")
    return {"status":"STATIC-DECLARED-DEPENDENCIES-CLASSIFIED","files":metadata,"edges":edges,
            "local_file_count":len(metadata),"system_policy":dict(sorted(system.items())),
            "loader_closure_verified":False,"system_binary_identity_verified":False,
            "file_content_sha256_verified":False,"runtime_identity_verified":False,
            "archive_member_provenance":None,"startup_authorized":False,"evaluation_posts":0,
            "limitations":"Declared DT_NEEDED graph only. No loader search, symbol/version resolution, dynamic loading, system binary inspection, GPU readiness or full file hash. Local files are candidates, not proven loader selections. External supervisor required."}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",required=True,type=Path)
    ap.add_argument("--policy",required=True,type=Path,help="JSON object: roots list and system name/class mapping")
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--timeout-seconds",type=int,default=10)
    a=ap.parse_args()
    r.reject_symlink_root(a.output)
    require(not a.output.resolve().is_relative_to(a.root.resolve()),"output outside inspected root required")
    require(not a.output.exists(),"exclusive output required")
    policy=r.strict_json(r.small(a.policy))
    require(set(policy)=={"roots","system"},"policy schema")
    try:
        result=inspect_elfs(a.root,**policy,timeout_seconds=a.timeout_seconds)
    except Exception as exc:
        r.exclusive(a.output,{"status":"BLOCKED","error_type":type(exc).__name__,"startup_authorized":False,"evaluation_posts":0})
        return 2
    r.exclusive(a.output,result)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
