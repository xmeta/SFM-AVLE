"""Offline evidence binding for E1 layout. No payload hashing, copying or loading.

The external inventory pin binds explicit filename-to-content and evidence
records. Metadata/stat continuity is not an independent current payload hash.
A candidate scattered over different directories is not a flat isolation.
"""
import argparse
from pathlib import Path
import re
import stat
from . import local_information_gpu_resume as r

MAX_FILES=43
MODEL_BYTES=2104932768
CUDA_LOCAL_PINS={
    "libcudart.so.12":{"bytes":728800,"sha256":"c3a75b33af334a3486d197dbd1584a2985183ba4688d237a2be5f2f679329920"},
    "libcublas.so.12":{"bytes":116388640,"sha256":"18a5df540d156e9aff0363776fefab7884b614f122847b51c3eb1da772048e5c"},
    "libcublasLt.so.12":{"bytes":751775824,"sha256":"974927b9af78cadc0412ea3ab296da791af02c2dd0de5a35b5f0fbb8dc5d0a4d"},
}
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}")
require=r.require


def checked_stat(fp, *, nonexec=False):
    require(type(fp) is dict and set(fp)=={"st_dev","st_ino","st_size","st_mode","st_nlink","st_mtime_ns","st_ctime_ns"},"stat schema")
    require(all(type(v) is int for v in fp.values()) and fp["st_size"]>=0 and fp["st_ino"]>0 and fp["st_nlink"]==1 and stat.S_ISREG(fp["st_mode"]),"single-link regular stat")
    require(not nonexec or fp["st_mode"]&0o111==0,"executable target")
    return fp


def inode(fp):
    return fp["st_dev"],fp["st_ino"]


def historical_inventory_matches(expected):
    # Parent SHA256 pins are fixed by the main CPU contract. CUDA local pins
    # include sizes but do not establish official archive provenance.
    parent=r.parent_pins()
    require(len(parent)==40 and not set(parent)&set(CUDA_LOCAL_PINS),"historical parent census")
    return (set(expected)==set(parent)|set(CUDA_LOCAL_PINS) and
            all(expected[n]["sha256"]==sha for n,sha in parent.items()) and
            all(expected[n]==p for n,p in CUDA_LOCAL_PINS.items()))


def pin(value):
    require(type(value) is dict and set(value)=={"sha256","bytes"},"content pin schema")
    return r.validate_record(value)


def snapshot(path):
    f,fp=r.open_regular(path)
    with f:
        r.unchanged(path,f,fp)
    return fp


def evidence(spec):
    require(type(spec) is dict and set(spec)=={"path","sha256"},"evidence spec")
    require(isinstance(spec["sha256"],str) and r.HEX.fullmatch(spec["sha256"]),"evidence pin")
    path=Path(spec["path"])
    raw=r.small(path)
    require(r.digest(raw)==spec["sha256"],"evidence digest mismatch")
    return r.strict_json(raw)


def candidate(name,expected,entry):
    require(type(entry) is dict and set(entry)=={"path","kind","evidence","chain_sha256"},"candidate schema")
    path=Path(entry["path"])
    fp=snapshot(path)
    require(fp["st_size"]==expected["bytes"],"candidate bytes")
    ev=evidence(entry["evidence"])
    kind=entry["kind"]
    chain=entry["chain_sha256"]
    if kind=="reference":
        require(chain is None and ev.get("mode")=="reference" and ev.get("name")==name and
                ev.get("record")==expected and ev.get("source_stat")==fp and ev.get("clone_stat") is None and
                ev.get("official_member_provenance") is None and ev.get("official_archive_sha256") is None,"reference evidence")
        require(not (Path(entry["evidence"]["path"]).parent/"failure.json").exists(),"failed reference")
        require(path.name==name,"reference filename")
        independent=False
    elif kind=="digest-reference":
        require(path.name==name,"digest reference filename")
        validate_digest_reference(Path(entry["evidence"]["path"]),ev,entry["evidence"]["sha256"],chain,fp,expected)
        independent=False
    elif kind=="exact-copy":
        checked_stat(fp,nonexec=True)
        checked_stat(ev["source_stat"])
        require(chain is None and ev.get("schema")=="E1-EXACT-COPY/1" and
                ev.get("status")=="SOURCE-AND-INDEPENDENT-TARGET-SHA256-VERIFIED" and
                ev.get("target_name")==name and ev.get("sha256")==expected["sha256"] and ev.get("bytes")==expected["bytes"] and
                ev.get("source_sha256_verified") is True and ev.get("independent_target_sha256_verified") is True and
                ev.get("target_stat")==fp and ev.get("startup_authorized") is False,"exact copy evidence")
        require(ev.get("io")=={"source_read_bytes":expected["bytes"],"target_write_bytes":expected["bytes"],"target_readback_bytes":expected["bytes"]},"copy I/O")
        require((ev["source_stat"]["st_dev"],ev["source_stat"]["st_ino"])!=(fp["st_dev"],fp["st_ino"]),"copy shared inode")
        require(not (Path(entry["evidence"]["path"]).parent/"failure.json").exists(),"failed copy")
        require(path.name==name,"copy filename")
        independent=True
    elif kind=="materialized":
        checked_stat(fp,nonexec=True)
        require(isinstance(chain,str) and r.HEX.fullmatch(chain) and ev.get("schema")=="E1-MATERIALIZED/2" and
                ev.get("status")=="INCREMENTAL-SHA256-READBACK-VERIFIED-NONEXECUTABLE" and
                ev.get("sha256")==expected["sha256"] and ev.get("bytes")==expected["bytes"] and
                ev.get("target_stat")==fp and ev.get("chain_sha256")==chain and
                ev.get("independent_final_file_hash_verified") is False and ev.get("startup_authorized") is False,"materialized evidence")
        journal=Path(entry["evidence"]["path"]).parent/"journal"
        r.reject_symlink_root(journal)
        require(journal.is_dir(),"materialization journal missing")
        # Validate complete chain metadata, never read payload. Bound census.
        validate_materialized_journal(journal.parent,ev,expected)
        require(path.name in (name,"materialized.partial"),"materialized filename")
        independent=False
    else:
        raise ValueError("unknown candidate evidence kind")
    require(ev.get("official_archive_member_provenance") is None,"unsupported provenance claim")
    require(snapshot(path)==fp,"candidate changed")
    return {"kind":kind,"path":path.resolve(),"stat":fp,"independent_target_hash_evidence":independent}


def validate_digest_reference(last,ev,last_pin,chain,fp,expected):
    from . import local_information_gpu_digest as d
    require(isinstance(chain,str) and r.HEX.fullmatch(chain),"digest chain pin")
    root=last.parent
    r.reject_symlink_root(root)
    require(root.is_dir(),"digest checkpoint directory")
    root_stat=root.stat()
    source={k:fp["st_"+k] for k in ("dev","ino","size","mtime_ns","ctime_ns")}
    names=set()
    for p in root.iterdir():
        names.add(p.name)
        require(len(names)<=d.MAX_CHECKPOINTS,"digest checkpoint cap")
    require(bool(names) and names=={f"{i:012d}.json" for i in range(len(names))},"digest checkpoint census")
    require(last.name==f"{len(names)-1:012d}.json","digest last record path")
    previous=None
    offset=0
    backend=None
    for i in range(len(names)):
        raw=r.small(root/f"{i:012d}.json")
        require(len(raw)<=d.MAX_CHECKPOINT_BYTES,"digest checkpoint metadata cap")
        rec=r.strict_json(raw)
        require(set(rec)=={"version","backend","source","index","start","end","previous_chain","chunk_sha256","state","final_sha256","chain"},"digest checkpoint schema")
        require(raw==d.encoded(rec) and rec["chain"]==d.chain_of(rec),"digest checkpoint integrity")
        require(rec["version"]==d.VERSION and rec["source"]==source and rec["index"]==i and rec["start"]==offset and rec["previous_chain"]==previous,"digest checkpoint binding")
        if backend is None:
            backend=d.Backend()
        require(rec["backend"]==backend.identity,"digest backend identity")
        end=rec["end"]
        require(type(end) is int and offset<end<=expected["bytes"] and end-offset<=d.MAX_CHUNK and r.HEX.fullmatch(rec["chunk_sha256"]),"digest checkpoint range")
        ctx=backend.restore(rec["state"],end)
        require(rec["final_sha256"]==(backend.final(ctx) if end==expected["bytes"] else None),"digest final state")
        require(end<expected["bytes"] or i==len(names)-1,"digest records after completion")
        offset=end
        previous=rec["chain"]
    require(rec==ev and r.digest(raw)==last_pin and previous==chain and offset==expected["bytes"] and rec["final_sha256"]==expected["sha256"],"digest completion pin")
    r.reject_symlink_root(root)
    after=root.stat()
    require((after.st_dev,after.st_ino,after.st_mtime_ns,after.st_ctime_ns)==(root_stat.st_dev,root_stat.st_ino,root_stat.st_mtime_ns,root_stat.st_ctime_ns) and {p.name for p in root.iterdir()}==names,"digest directory changed")


def validate_materialized_journal(root,ev,expected):
    from . import local_information_gpu_materialize as m
    contract=r.strict_json(r.small(root/"contract.json"))
    require(contract.get("schema")=="E1-MATERIALIZE/2" and contract.get("sha256")==expected["sha256"] and
            contract.get("bytes")==expected["bytes"] and contract.get("startup_authorized") is False,"materialization contract")
    source=checked_stat(contract["source_stat"])
    require(source["st_size"]==expected["bytes"],"source size")
    fp=checked_stat(r.strict_json(r.small(root/"initial.json"))["target_stat"],nonexec=True)
    require(fp["st_size"]==0 and inode(fp)!=inode(source),"initial independent target inode")
    chain=r.digest(r.encoded(contract))
    offset=0
    journal=root/"journal"
    names=set()
    for p in journal.iterdir():
        names.add(p.name)
        require(len(names)<=8192,"journal cap")
    require(bool(names) and len(names)%2==0,"journal census")
    for i in range(len(names)//2):
        a_name=f"{i:06d}-intent.json"
        b_name=f"{i:06d}-commit.json"
        require(a_name in names and b_name in names,"journal census")
        a=r.strict_json(r.small(journal/a_name))
        b=r.strict_json(r.small(journal/b_name))
        n=a["bytes"]
        require(type(n) is int and 0<n<=m.MAX_BYTES//3 and offset+n<=expected["bytes"] and
                a=={"index":i,"offset":offset,"bytes":n,"previous":chain,"before":fp},"journal intent")
        require(set(b)=={"intent_sha256","chunk_sha256","offset","state","tail","target_stat","previous","io"} and
                b["intent_sha256"]==r.digest(r.encoded(a)) and b["previous"]==chain and
                b["offset"]==offset+n and r.HEX.fullmatch(b["chunk_sha256"]),"journal commit")
        require(b["io"]=={"source_read_bytes":n,"target_write_bytes":n,"target_readback_bytes":n},"journal I/O")
        state=b["state"]
        require(type(state) is list and len(state)==8 and all(type(x) is int and 0<=x<=m.MASK for x in state),"journal state")
        tail=bytes.fromhex(b["tail"])
        offset+=n
        require(len(tail)==offset%64,"journal tail")
        after=checked_stat(b["target_stat"],nonexec=True)
        require(after["st_size"]==offset and all(after[k]==fp[k] for k in ("st_dev","st_ino","st_mode","st_nlink")),"journal inode")
        fp=after
        chain=r.digest(r.encoded(b))
    require(offset==expected["bytes"] and fp==ev["target_stat"] and chain==ev["chain_sha256"] and
            m.final_digest(tuple(state),tail,offset)==expected["sha256"],"journal final identity")


def validate_layout(inventory,*,expected_inventory_sha256,flat_root=None):
    """Inventory is a JSON path, pinned by exact raw SHA256. All paths explicit.

    Missing candidates are null. Actual flat layout must be separately supplied;
    all candidate paths must already be its exact members, with distinct inodes.
    No operation creates/moves/copies runtime files.
    """
    result={"status":"BLOCKED","expected_count":0,"verified_count":0,"reference_count":0,
            "independent_placement_count":0,"independent_target_hash_evidence_count":0,
            "model_completion_verified":False,"model_independent_placement_verified":False,
            "historical_inventory_verified":False,"flat_candidate_layout_verified":False,
            "flat_layout_verified":False,"physical_isolation":False,"missing_names":[],
            "blocked_names":[],"blockers":[],"runtime_identity_verified":False,
            "loader_closure_verified":False,"current_payload_sha256_verified":False,
            "archive_member_provenance":None,"startup_authorized":False,"evaluation_posts":0,
            "limitations":"Metadata and pinned historical evidence only; no current payload hash, loader, GPU or archive provenance verification."}
    try:
        raw=r.small(Path(inventory))
        require(isinstance(expected_inventory_sha256,str) and r.HEX.fullmatch(expected_inventory_sha256) and
                r.digest(raw)==expected_inventory_sha256,"inventory pin")
        inv=r.strict_json(raw)
        require(set(inv)=={"schema","expected","candidates","model"} and inv["schema"]=="E1-FINAL-LAYOUT/1","inventory schema")
        expected=inv["expected"]
        candidates=inv["candidates"]
        require(type(expected) is dict and 1<=len(expected)<=MAX_FILES and type(candidates) is dict and
                set(candidates)<=set(expected),"inventory census")
        require(all(NAME.fullmatch(n) for n in expected),"filename allowlist")
        for n,p in expected.items():
            pin(p)
        result["expected_count"]=len(expected)
        if len(expected)==MAX_FILES:
            try:
                result["historical_inventory_verified"]=historical_inventory_matches(expected)
            except (ValueError,KeyError,TypeError,OSError,ImportError):
                pass
        if not result["historical_inventory_verified"]:
            result["blockers"].append({"name":"historical-inventory","type":"HistoricalPinsUnproved"})
        verified={}
        identities=set()
        for name,p in sorted(expected.items()):
            entry=candidates.get(name)
            if entry is None:
                result["missing_names"].append(name)
                continue
            try:
                v=candidate(name,p,entry)
                inode=(v["stat"]["st_dev"],v["stat"]["st_ino"])
                require(inode not in identities,"duplicate inode")
                identities.add(inode)
                verified[name]=v
            except (ValueError,KeyError,TypeError,OSError) as exc:
                result["blocked_names"].append(name)
                result["blockers"].append({"name":name,"type":type(exc).__name__})
        result["verified_count"]=len(verified)
        result["reference_count"]=sum(v["kind"] in ("reference","digest-reference") for v in verified.values())
        result["independent_placement_count"]=len(verified)-result["reference_count"]
        result["independent_target_hash_evidence_count"]=sum(v["independent_target_hash_evidence"] for v in verified.values())
        model=inv["model"]
        if model is not None:
            try:
                require(model["kind"]=="materialized","model completion required")
                v=candidate("model",{"sha256":r.MODEL_PIN,"bytes":MODEL_BYTES},model)
                require((v["stat"]["st_dev"],v["stat"]["st_ino"]) not in identities,"model shared inode")
                result["model_completion_verified"]=True
                result["model_independent_placement_verified"]=True
            except (ValueError,KeyError,TypeError,OSError) as exc:
                result["blockers"].append({"name":"model","type":type(exc).__name__})
        else:
            result["blockers"].append({"name":"model","type":"Missing"})
        if flat_root is not None:
            root=Path(flat_root)
            r.reject_symlink_root(root)
            require(root.is_dir(),"flat root missing")
            root=root.resolve(strict=True)
            names=set()
            for p in root.iterdir():
                names.add(p.name)
                require(len(names)<=MAX_FILES,"flat census cap")
            require(names==set(expected),"flat census mismatch")
            require(len(verified)==len(expected),"flat evidence incomplete")
            for name,v in verified.items():
                require(v["path"]==root/name and snapshot(root/name)==v["stat"],"flat path/stat mismatch")
            result["flat_candidate_layout_verified"]=True
            result["flat_layout_verified"]=result["historical_inventory_verified"]
            result["physical_isolation"]=result["historical_inventory_verified"] and result["reference_count"]==0
            if result["reference_count"]:
                result["blockers"].append({"name":"flat-layout","type":"ReferenceIsolationUnproved"})
        else:
            result["blockers"].append({"name":"flat-layout","type":"NotProvided"})
        if len(verified)==len(expected) and result["physical_isolation"] and result["model_independent_placement_verified"]:
            result["status"]="LAYOUT-EVIDENCE-BOUND-NOT-RUNTIME-VERIFIED"
    except (ValueError,KeyError,TypeError,OSError) as exc:
        result["blockers"].append({"name":"inventory-or-layout","type":type(exc).__name__})
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inventory",type=Path,required=True)
    ap.add_argument("--inventory-sha256",required=True)
    ap.add_argument("--flat-root",type=Path)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    r.reject_symlink_root(a.output)
    if a.flat_root is not None:
        require(not a.output.resolve().is_relative_to(a.flat_root.resolve()),"output outside layout")
    result=validate_layout(a.inventory,expected_inventory_sha256=a.inventory_sha256,flat_root=a.flat_root)
    r.exclusive(a.output,result)
    return 2 if result["status"]=="BLOCKED" else 0


if __name__=="__main__":
    raise SystemExit(main())
