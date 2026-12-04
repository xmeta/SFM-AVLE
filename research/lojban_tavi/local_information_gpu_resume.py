"""Bounded, offline E1 staging-checkpoint continuation.

Independent of the unmerged runtime module. No startup, loader execution,
network, hardlinks, or implicit copy fallback. Each invocation handles a
bounded number of units. A content digest is not archive provenance.
The deadline covers unit processing only, not catalog/metadata validation.
An external supervisor is mandatory for a wall-clock invocation limit;
even nonblocking regular-file opens cannot bound all filesystem I/O.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time

# Historical E1 pins, not a new runtime identity.
MODEL_PIN="626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
CPU_SERVER_PIN="17b3abe5f9c5ef08cda41734faa7edf5a2d806bd91cd24ccfd1f99e07a87302a"
CPU_DIAGNOSTIC_PIN="a2011060b0f6c9efff2d3bd6e55f135fba8e0fc7fedefab1d76976d83e3207d4"
CUDA_NAMES=frozenset(("libcudart.so.12","libcublas.so.12","libcublasLt.so.12"))
FICLONE=0x40049409
CHUNK=1024*1024
HEX=re.compile(r"[0-9a-f]{64}")
NAME=re.compile(r"(?:llama-server|lib[A-Za-z0-9_.+-]+)")
MAX_METADATA=1024*1024
MAX_BYTES=1024**3
MAX_EXPECTED=43


def require(ok,message):
    if not ok:
        raise ValueError(message)


def encoded(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(raw):
    def pairs(seq):
        out={}
        for k,v in seq:
            require(k not in out,"duplicate key")
            out[k]=v
        return out
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def fingerprint(st):
    require(stat.S_ISREG(st.st_mode),"not regular")
    require(st.st_nlink==1,"hardlinked file forbidden")
    return {k:getattr(st,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")}


def descriptor_matches(st,fp):
    actual=fingerprint(st)
    # Windows CRT fstat and Python lstat expose different ctime semantics.
    # Path-to-path ctime continuity remains mandatory; deployment is Linux.
    if os.name=="nt":
        return all(actual[k]==fp[k] for k in fp if k!="st_ctime_ns")
    return actual==fp


def open_regular(path):
    path=Path(path)
    reject_symlink_root(path)
    before=fingerprint(path.lstat())
    flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0)
    if os.name=="posix":
        flags|=os.O_NONBLOCK
    fd=os.open(path,flags)
    try:
        reject_symlink_root(path)
        require(descriptor_matches(os.fstat(fd),before) and fingerprint(path.lstat())==before,"open identity changed")
        return os.fdopen(fd,"rb"),before
    except BaseException:
        os.close(fd)
        raise


def unchanged(path,f,fp):
    reject_symlink_root(path)
    require(descriptor_matches(os.fstat(f.fileno()),fp) and fingerprint(Path(path).lstat())==fp,"TOCTOU identity changed")


def small(path):
    f,fp=open_regular(path)
    with f:
        require(fp["st_size"]<=MAX_METADATA,"metadata size")
        raw=f.read(MAX_METADATA+1)
        unchanged(path,f,fp)
        require(len(raw)==fp["st_size"],"metadata length")
        return raw


def exclusive(path,obj):
    with Path(path).open("xb") as f:
        f.write(encoded(obj))
        f.flush()
        os.fsync(f.fileno())


def validate_record(r):
    require(type(r) is dict and set(r)=={"sha256","bytes"} and isinstance(r["sha256"],str)
            and HEX.fullmatch(r["sha256"]) and type(r["bytes"]) is int and r["bytes"]>0,"staged digest record")
    return r


def staged_directories(root):
    root=Path(root)
    private=root/"private-static"
    runtime=root/"runtime"
    for p in (root,private,runtime):
        reject_symlink_root(p)
        require(p.is_dir(),"staged directory missing")
    return private,runtime


def catalog(source_root,expected_pins):
    """Read only small staged records; no content hash or copy."""
    root=Path(source_root)
    private,runtime=staged_directories(root)
    require(isinstance(expected_pins,dict) and expected_pins.get("llama-server")==CPU_SERVER_PIN,"CPU server pin")
    require(all(NAME.fullmatch(n) and isinstance(h,str) and HEX.fullmatch(h) for n,h in expected_pins.items()),"expected pins")
    wanted=set(expected_pins)|CUDA_NAMES
    require(len(wanted)<=MAX_EXPECTED,"expected inventory limit")
    items={}
    checkpoints=[]
    for p in private.glob("*.staged.json"):
        checkpoints.append(p)
        require(len(checkpoints)<=MAX_EXPECTED,"checkpoint inventory limit")
    for p in sorted(checkpoints):
        name=p.name.removesuffix(".staged.json")
        require(name in wanted and NAME.fullmatch(name),"unknown checkpoint name")
        raw=small(p)
        r=validate_record(strict_json(raw))
        if name in expected_pins:
            require(r["sha256"]==expected_pins[name],"historical digest differs")
        f,fp=open_regular(runtime/name)
        with f:
            require(fp["st_size"]==r["bytes"],"staged size mismatch")
            unchanged(runtime/name,f,fp)
        items[name]={"record":r,"checkpoint_sha256":digest(raw),"source_stat":fp,
                     "official_archive_sha256":None,"official_member_provenance":None}
    staged_directories(root)
    return {"schema":"E1-STAGED-CHECKPOINT/1","model_expected_sha256":MODEL_PIN,
            "cpu_diagnostic_summary_sha256":CPU_DIAGNOSTIC_PIN,
            "expected_names":sorted(wanted),"items":items,
            "missing_names":sorted(wanted-set(items)),
            "content_verified_this_catalog":False,"startup_authorized":False}


def verify_catalog(source,cat):
    private,runtime=staged_directories(source)
    require(cat.get("schema")=="E1-STAGED-CHECKPOINT/1" and cat.get("model_expected_sha256")==MODEL_PIN
            and cat.get("cpu_diagnostic_summary_sha256")==CPU_DIAGNOSTIC_PIN,"catalog identity")
    require(type(cat["items"]) is dict and type(cat["expected_names"]) is list,"catalog census")
    require(len(cat["expected_names"])<=MAX_EXPECTED and len(cat["items"])<=MAX_EXPECTED,"catalog inventory limit")
    require(all(isinstance(n,str) and NAME.fullmatch(n) for n in cat["expected_names"]),"unsafe expected name")
    require(len(set(cat["expected_names"]))==len(cat["expected_names"]) and
            set(cat["items"])<=set(cat["expected_names"]) and
            cat["missing_names"]==sorted(set(cat["expected_names"])-set(cat["items"])),"catalog census")
    for name,item in cat["items"].items():
        require(NAME.fullmatch(name),"unsafe name")
        raw=small(private/(name+".staged.json"))
        require(digest(raw)==item["checkpoint_sha256"] and strict_json(raw)==validate_record(item["record"]),"checkpoint changed")
        f,fp=open_regular(runtime/name)
        with f:
            require(fp==item["source_stat"],"source stat changed since catalog")
            unchanged(runtime/name,f,fp)
    staged_directories(source)


def deadline_check(deadline):
    if time.monotonic()>=deadline:
        raise TimeoutError("unit deadline")


def hash_unit(path,fp,deadline):
    f,before=open_regular(path)
    with f:
        require(before==fp,"source identity")
        h=hashlib.sha256()
        n=0
        while True:
            deadline_check(deadline)
            data=f.read(CHUNK)
            deadline_check(deadline)
            if not data:
                break
            h.update(data)
            n+=len(data)
        unchanged(path,f,fp)
        require(n==fp["st_size"],"size mismatch")
        return {"sha256":h.hexdigest(),"bytes":n}


def clone_unit(src,dst,fp,deadline):
    """Linux FICLONE only; failed/partial destination remains as evidence."""
    import fcntl
    f,before=open_regular(src)
    with f:
        require(before==fp,"source identity")
        deadline_check(deadline)
        fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
        try:
            require(os.fstat(fd).st_dev==fp["st_dev"],"cross-device clone forbidden")
            fcntl.ioctl(fd,FICLONE,f.fileno())
            deadline_check(deadline)
            os.fsync(fd)
            cloned=fingerprint(os.fstat(fd))
            require(cloned["st_ino"]!=fp["st_ino"] and cloned["st_size"]==fp["st_size"],"clone identity")
            unchanged(src,f,fp)
        finally:
            os.close(fd)
    require(fingerprint(dst.lstat())==cloned,"clone changed")
    return cloned


def reject_symlink_root(path):
    # Check before resolve, including intermediate directory components.
    p=Path(path).absolute()
    require(not any(q.is_symlink() or getattr(q,"is_junction",lambda:False)() for q in (p,*p.parents)),"symlink root or ancestor")


def resume(source_root,destination,*,checkpoint,checkpoint_pin,budget_seconds=60,mode="reference",max_units=1,units=None,max_bytes=MAX_BYTES):
    """Resume only unverified units. A failed unit is never silently retried.

    Source checkpoint is externally pinned. Destination contains immutable
    per-unit result/intent files; stat reuse is provisional and never a full
    identity or proof against a privileged writer. Reference mode creates no
    library copy. Reflink mode never falls back to copy or hardlink.
    The deadline is a cooperative unit-processing budget only. An external
    supervisor is required to enforce a total invocation time limit.
    """
    require(mode in ("reference","reflink"),"mode")
    require(type(budget_seconds) is int and 1<=budget_seconds<=300 and type(max_units) is int and 1<=max_units<=64,"budget")
    require(type(max_bytes) is int and 1<=max_bytes<=MAX_BYTES,"byte budget")
    reject_symlink_root(source_root)
    reject_symlink_root(destination)
    reject_symlink_root(checkpoint)
    source=Path(source_root).resolve(strict=True)
    dest=Path(destination).resolve()
    require(not dest.is_relative_to(source) and not source.is_relative_to(dest),"overlapping roots")
    raw=small(Path(checkpoint))
    require(HEX.fullmatch(checkpoint_pin) and digest(raw)==checkpoint_pin,"catalog pin")
    cat=strict_json(raw)
    verify_catalog(source,cat)
    selected=set(cat["items"]) if units is None else set(units)
    require(units is None or (isinstance(units,(list,tuple)) and len(units)==len(selected) and bool(selected) and selected<=set(cat["items"])),"unit selection")
    deadline=time.monotonic()+budget_seconds
    contract={"schema":"E1-RESUME/1","checkpoint_sha256":checkpoint_pin,"mode":mode,
              "source_identity":{"device":source.stat().st_dev,"inode":source.stat().st_ino}}
    if not dest.exists():
        dest.mkdir(exist_ok=False)
        exclusive(dest/"contract.json",contract)
    require(dest.is_dir() and not dest.is_symlink() and strict_json(small(dest/"contract.json"))==contract,"resume contract mismatch")
    unit_dir=dest/"units"
    if not unit_dir.exists():
        unit_dir.mkdir(exist_ok=False)
    require(unit_dir.is_dir() and not unit_dir.is_symlink(),"units directory")
    require(all(p.name in cat["items"] and p.is_dir() and not p.is_symlink() for p in unit_dir.iterdir()),"unexpected unit entry")
    done={}
    blocked=[]
    attempts=0
    attempted_bytes=0
    reused=[]
    byte_deferred=[]
    for name,item in sorted(cat["items"].items()):
        unit=unit_dir/name
        result=unit/"verified.json"
        intent={"name":name,"record":item["record"],"source_stat":item["source_stat"]}
        if unit.exists():
            require(unit.is_dir() and not unit.is_symlink(),"unit directory")
            require(strict_json(small(unit/"intent.json"))==intent,"prior intent mismatch")
            permitted={"intent.json","verified.json","failure.json"}|({"clone"} if mode=="reflink" else set())
            require(all(p.name in permitted and p.is_file() and not p.is_symlink() for p in unit.iterdir()),"unexpected unit artifact")
            if not result.is_file():
                blocked.append(name)
                continue
            require(not (unit/"failure.json").exists(),"conflicting prior result and failure")
            value=strict_json(small(result))
            require(value["name"]==name and value["record"]==item["record"] and value["source_stat"]==item["source_stat"] and
                    value["checkpoint_sha256"]==item["checkpoint_sha256"] and value["mode"]==mode,"prior result mismatch")
            require(set(value)=={"name","record","source_stat","clone_stat","mode","checkpoint_sha256","official_archive_sha256","official_member_provenance"} and value["official_archive_sha256"] is None and value["official_member_provenance"] is None,"prior result schema")
            if mode=="reflink":
                require(fingerprint((unit/"clone").lstat())==value["clone_stat"],"clone stat changed")
            else:
                require(value["clone_stat"] is None,"unexpected clone identity")
            done[name]=value
            reused.append(name)
            continue
        if name not in selected or attempts>=max_units or time.monotonic()>=deadline:
            continue
        if attempted_bytes+item["record"]["bytes"]>max_bytes:
            byte_deferred.append(name)
            continue
        attempts+=1
        attempted_bytes+=item["record"]["bytes"]
        unit.mkdir(exist_ok=False)
        exclusive(unit/"intent.json",intent)
        try:
            src=source/"runtime"/name
            fp=item["source_stat"]
            clone_stat=None
            if mode=="reference":
                got=hash_unit(src,fp,deadline)
            else:
                clone_stat=clone_unit(src,unit/"clone",fp,deadline)
                got=hash_unit(unit/"clone",clone_stat,deadline)
                require(fingerprint(src.lstat())==fp,"source changed after clone")
            require(got==item["record"],"digest mismatch")
            value={"name":name,"record":got,"source_stat":fp,"clone_stat":clone_stat,
                   "mode":mode,"checkpoint_sha256":item["checkpoint_sha256"],
                   "official_archive_sha256":None,"official_member_provenance":None}
            exclusive(result,value)
            done[name]=value
        except BaseException as exc:
            exclusive(unit/"failure.json",{"type":type(exc).__name__,"errno":getattr(exc,"errno",None),"retry_automatic":False})
            blocked.append(name)
            if not isinstance(exc,Exception):
                raise
            break
    verify_catalog(source,cat)
    pending=sorted(set(cat["items"])-set(done)-set(blocked))
    return {"status":"PARTIAL-CHECKPOINT-VERIFIED" if done else "BLOCKED-OR-PENDING",
            "verified_names":sorted(done),"blocked_names":sorted(blocked),"pending_names":pending,
            "missing_names":cat["missing_names"],"new_units_attempted":attempts,
            "selected_names":sorted(selected),"new_unit_bytes_reserved":attempted_bytes,"max_bytes":max_bytes,
            "byte_budget_deferred_names":byte_deferred,"reused_local_result_names":reused,
            "prior_result_trust":"LOCAL-OUTPUT-TRUST-REQUIRED; intent/record/stat checked, not authenticated proof of past hashing",
            "staged_census_verified":set(done)==set(cat["expected_names"]),
            "full_runtime_identity_verified":False,"model_verified":False,
            "official_archive_member_provenance":None,"loader_closure_verified":False,
            "startup_authorized":False,"evaluation_posts":0,
            "limitations":"Stat continuity is provisional, not cryptographic revalidation against privileged modification. Reference is mutable; FICLONE needs same filesystem support. No automatic retries or full identity claim."}


def parent_pins():
    # Import only the already-existing E1/CPU contract, not #151 runtime.
    from . import local_information_gpu_environment as env
    require(env.MODEL_PIN==MODEL_PIN and env.CPU_SERVER_PIN==CPU_SERVER_PIN and
            env.CPU_DIAGNOSTIC_SUMMARY_PIN==CPU_DIAGNOSTIC_PIN,"E1 pins changed")
    _,m=env.pilot.parents()
    return {**m["runtime_dependencies"],"llama-server":CPU_SERVER_PIN}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest="command",required=True)
    c=sub.add_parser("catalog")
    c.add_argument("--source",type=Path,required=True)
    c.add_argument("--output",type=Path,required=True)
    r=sub.add_parser("resume")
    r.add_argument("--source",type=Path,required=True)
    r.add_argument("--output",type=Path,required=True)
    r.add_argument("--checkpoint",type=Path,required=True)
    r.add_argument("--checkpoint-pin",required=True)
    r.add_argument("--budget-seconds",type=int,default=60)
    r.add_argument("--max-units",type=int,default=1)
    r.add_argument("--unit",action="append")
    r.add_argument("--max-bytes",type=int,default=MAX_BYTES)
    r.add_argument("--mode",choices=("reference","reflink"),default="reference")
    a=ap.parse_args()
    if a.command=="catalog":
        reject_symlink_root(a.source)
        reject_symlink_root(a.output)
        require(not a.output.resolve().is_relative_to(a.source.resolve()),"catalog must be outside source")
        value=catalog(a.source,parent_pins())
        exclusive(a.output,value)
        print(json.dumps({"checkpoint_sha256":digest(small(a.output)),"items":len(value["items"]),"missing":len(value["missing_names"])}))
    else:
        value=resume(a.source,a.output,checkpoint=a.checkpoint,checkpoint_pin=a.checkpoint_pin,
                     budget_seconds=a.budget_seconds,mode=a.mode,max_units=a.max_units,units=a.unit,max_bytes=a.max_bytes)
        print(json.dumps(value,sort_keys=True))


if __name__=="__main__":
    main()
