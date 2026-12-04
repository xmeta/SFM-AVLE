"""Re-authenticate a failed native materialization's four committed units.

Not an automatic retry. The old failed directory is read-only and its fifth
uncommitted unit is never adopted. Each invocation handles <=4 MiB payload
(<=16 MiB logical source/old reads, new write and new readback combined).
External supervisor required. Local journal/stat and external chain pins are
trust boundaries, not an independent whole-file verification.
"""
import argparse
import hashlib
import os
from pathlib import Path
import time
from . import local_information_gpu_materialize as m
from . import local_information_gpu_resume as r

MAX_BYTES=4*1024**2
OLD_UNITS=4
KEYS=("st_dev","st_ino","st_mode","st_nlink")
require=r.require


def same_inode(a,b):
    return all(a[k]==b[k] for k in KEYS)


def distinct_inode(a,b):
    return (a["st_dev"],a["st_ino"])!=(b["st_dev"],b["st_ino"])


def read_json(path):
    return r.strict_json(r.small(path))


def validate_old(failed,source_stat,sha256,size,committed_chain):
    """Check exact old census, records and chain; no old payload read here."""
    m.check_directory(failed)
    journal=failed/"journal"
    m.check_directory(journal)
    require({p.name for p in failed.iterdir()}=={"contract.json","initial.json","journal","materialized.partial"},"old root census")
    names={f"{i:06d}-{kind}.json" for i in range(OLD_UNITS) for kind in ("intent","commit")}
    names|={f"{OLD_UNITS:06d}-intent.json",f"{OLD_UNITS:06d}-failure.json"}
    require({p.name for p in journal.iterdir()}==names,"old journal census")
    contract={"schema":"E1-MATERIALIZE/2","sha256":sha256,"bytes":size,"source_stat":source_stat,
              "official_archive_member_provenance":None,"startup_authorized":False}
    require(read_json(failed/"contract.json")==contract,"old source contract")
    initial=read_json(failed/"initial.json")
    require(set(initial)=={"target_stat"},"old initial schema")
    fp=initial["target_stat"]
    require(fp["st_size"]==0 and fp["st_nlink"]==1 and distinct_inode(fp,source_stat),"old initial identity")
    chain=r.digest(r.encoded(contract))
    offset=0
    segments=[]
    state,tail=m.INITIAL,b""
    for i in range(OLD_UNITS+1):
        a=read_json(journal/f"{i:06d}-intent.json")
        count=a["bytes"]
        require(type(count) is int and 0<count<=m.MAX_BYTES//3 and offset+count<=size,"old intent size")
        require(a=={"index":i,"offset":offset,"bytes":count,"previous":chain,"before":fp},"old intent mismatch")
        if i==OLD_UNITS:
            failure=read_json(journal/f"{i:06d}-failure.json")
            require(set(failure)=={"stage","type","retry_automatic"} and failure["retry_automatic"] is False and
                    failure["stage"] in ("source-read","incremental-hash","append","readback","commit") and
                    isinstance(failure["type"],str) and failure["type"].isidentifier(),"old failure record")
            break
        b=read_json(journal/f"{i:06d}-commit.json")
        require(set(b)=={"intent_sha256","chunk_sha256","offset","state","tail","target_stat","previous","io"} and
                b["intent_sha256"]==r.digest(r.encoded(a)) and b["previous"]==chain and
                b["offset"]==offset+count and r.HEX.fullmatch(b["chunk_sha256"]),"old commit mismatch")
        require(b["io"]=={"source_read_bytes":count,"target_write_bytes":count,"target_readback_bytes":count},"old I/O")
        require(type(b["state"]) is list and len(b["state"])==8 and all(type(x) is int and 0<=x<=m.MASK for x in b["state"]),"old hash state")
        state,tail=tuple(b["state"]),bytes.fromhex(b["tail"])
        require(len(tail)==b["offset"]%64,"old tail")
        after=b["target_stat"]
        require(same_inode(after,fp) and after["st_size"]==b["offset"],"old inode continuity")
        segments.append({"start":offset,"end":b["offset"],"sha256":b["chunk_sha256"],"state":list(state),"tail":tail.hex()})
        fp,offset=after,b["offset"]
        chain=r.digest(r.encoded(b))
    require(chain==committed_chain,"old committed chain pin")
    oldpath=failed/"materialized.partial"
    current=m.private_stat(oldpath)
    require(same_inode(current,fp) and offset<=current["st_size"]<=offset+count,"old current target continuity")
    # Before append, the fifth failure must not have changed the committed target.
    if failure["stage"] in ("source-read","incremental-hash"):
        require(current==fp,"old target changed before append")
    return {"contract":contract,"prefix_bytes":offset,"old_target_stat":current,"segments":segments,
            "failed_intent":a,"failure":failure,"old_chain":chain}


def recover(source,failed,output,*,sha256,size,committed_chain,expected_chain,max_bytes=MAX_BYTES,budget_seconds=60,backend="portable"):
    """One bounded independent recovery unit; new journal is native-compatible."""
    require(isinstance(sha256,str) and r.HEX.fullmatch(sha256) and isinstance(committed_chain,str) and r.HEX.fullmatch(committed_chain),"digest pins")
    require(type(size) is int and 0<size<2**61,"size")
    require(isinstance(expected_chain,str) and (expected_chain=="" or r.HEX.fullmatch(expected_chain)),"new chain pin")
    require(type(max_bytes) is int and 1<=max_bytes<=MAX_BYTES,"payload cap")
    require(type(budget_seconds) is int and 1<=budget_seconds<=300,"budget")
    require(backend in ("portable","native"),"backend")
    if backend=="native":
        # Explicitly selected; no fallback on unavailable ABI/self-test.
        from .local_information_gpu_native_materialize import OpenSSLBackend
        update=OpenSSLBackend().update
    else:
        update=m.update
    source,failed,output=map(Path,(source,failed,output))
    for path in (source,failed,output):
        r.reject_symlink_root(path)
    source=source.resolve(strict=True)
    failed=failed.resolve(strict=True)
    output=output.resolve()
    require(not any(a.is_relative_to(b) or b.is_relative_to(a) for a,b in ((source,failed),(source,output),(failed,output))),"overlap")
    sf,srcfp=r.open_regular(source)
    with sf:
        require(srcfp["st_size"]==size,"source size")
        old=validate_old(failed,srcfp,sha256,size,committed_chain)
        oldpath=failed/"materialized.partial"
        of,ofp=r.open_regular(oldpath)
        with of:
            require(ofp==old["old_target_stat"],"old target changed")
            return _recover(sf,source,srcfp,of,oldpath,ofp,failed,output,old,expected_chain,max_bytes,budget_seconds,update)


def _recover(sf,source,srcfp,of,oldpath,ofp,failed,output,old,expected_chain,max_bytes,budget_seconds,block_update):
    contract=old["contract"]
    prefix=old["prefix_bytes"]
    journal=output/"journal"
    target=output/"materialized.partial"
    if not output.exists():
        require(expected_chain=="","initial chain")
        output.mkdir(mode=0o700,exist_ok=False)
        r.exclusive(output/"contract.json",contract)
        journal.mkdir(exist_ok=False)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_BINARY",0),0o600)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        r.exclusive(output/"initial.json",{"target_stat":m.private_stat(target)})
    m.check_directory(output)
    m.check_directory(journal)
    require({p.name for p in output.iterdir()}=={"contract.json","initial.json","journal","materialized.partial"},"new root census")
    require(read_json(output/"contract.json")==contract,"new contract")
    fp=read_json(output/"initial.json")["target_stat"]
    require(fp["st_size"]==0 and distinct_inode(fp,srcfp) and distinct_inode(fp,ofp),"new independent inode")
    offset=0
    state,tail=m.INITIAL,b""
    chain=r.digest(r.encoded(contract))
    entries={p.name for p in journal.iterdir()}
    require(len(entries)<=2*65536 and len(entries)%2==0 and not any(n.endswith("-failure.json") for n in entries),"new journal interrupted")
    for i in range(len(entries)//2):
        intent=f"{i:06d}-intent.json"
        commit=f"{i:06d}-commit.json"
        require(intent in entries and commit in entries,"new journal census")
        a,b=read_json(journal/intent),read_json(journal/commit)
        count=a["bytes"]
        require(type(count) is int and 0<count<=MAX_BYTES and offset+count<=prefix,"new intent size")
        require(a=={"index":i,"offset":offset,"bytes":count,"previous":chain,"before":fp},"new intent")
        require(set(b)=={"intent_sha256","chunk_sha256","offset","state","tail","target_stat","previous","io"} and
                b["intent_sha256"]==r.digest(r.encoded(a)) and b["previous"]==chain and b["offset"]==offset+count and
                r.HEX.fullmatch(b["chunk_sha256"]),"new commit")
        require(b["io"]=={"source_read_bytes":count,"target_write_bytes":count,"target_readback_bytes":count},"new I/O")
        require(type(b["state"]) is list and len(b["state"])==8 and all(type(x) is int and 0<=x<=m.MASK for x in b["state"]),"new state")
        state,tail=tuple(b["state"]),bytes.fromhex(b["tail"])
        offset=b["offset"]
        require(len(tail)==offset%64,"new tail")
        after=b["target_stat"]
        require(same_inode(after,fp) and after["st_size"]==offset,"new target continuity")
        fp=after
        chain=r.digest(r.encoded(b))
    require(expected_chain==(chain if entries else ""),"new external chain pin")
    require(m.private_stat(target)==fp,"new target modified")
    def report(io):
        return {"status":"RECOVERED-COMMITTED-PREFIX" if offset==prefix else "RECOVERY-PARTIAL",
                "bytes":offset,"committed_prefix_bytes":prefix,"old_committed_chain":old["old_chain"],
                "chain_sha256":chain,"prefix_sha256":m.final_digest(state,tail,offset),
                "invocation_io":io,"uncommitted_fifth_adopted":False,
                "full_runtime_identity_verified":False,"independent_final_file_hash_verified":False,
                "official_archive_member_provenance":None,"startup_authorized":False}
    if offset==prefix:
        require(list(state)==old["segments"][-1]["state"] and tail.hex()==old["segments"][-1]["tail"],"recovered terminal state mismatch")
        return report({"source_read_bytes":0,"old_read_bytes":0,"target_write_bytes":0,"target_readback_bytes":0})
    # Do not cross an old commit boundary. At each boundary compare the
    # recomputed state and tail to the externally pinned old checkpoint.
    segment=next(s for s in old["segments"] if s["start"]<=offset<s["end"])
    count=min(max_bytes,segment["end"]-offset)
    deadline=time.monotonic()+budget_seconds
    i=len(entries)//2
    require(i<65536,"new journal cap")
    a={"index":i,"offset":offset,"bytes":count,"previous":chain,"before":fp}
    m.check_directory(output)
    m.check_directory(journal)
    r.exclusive(journal/f"{i:06d}-intent.json",a)
    stage="compare"
    try:
        r.deadline_check(deadline)
        sf.seek(offset)
        of.seek(offset)
        data=sf.read(count)
        old_data=of.read(count)
        r.deadline_check(deadline)
        require(len(data)==count and data==old_data,"old committed bytes differ from source")
        r.unchanged(source,sf,srcfp)
        r.unchanged(oldpath,of,ofp)
        stage="hash"
        state,tail=block_update(state,tail,data,deadline)
        require(len(state)==8 and all(type(x) is int and 0<=x<=m.MASK for x in state) and len(tail)==(offset+count)%64,"new hash state")
        if offset+count==segment["end"]:
            require(list(state)==segment["state"] and tail.hex()==segment["tail"],"old checkpoint state mismatch")
        stage="append"
        fp=m.append_data(target,fp,offset,data,deadline)
        stage="readback"
        back,bfp=r.open_regular(target)
        with back:
            require(bfp==fp,"new target identity")
            back.seek(offset)
            require(back.read(count)==data,"new readback mismatch")
            r.deadline_check(deadline)
            r.unchanged(target,back,fp)
        r.unchanged(source,sf,srcfp)
        r.unchanged(oldpath,of,ofp)
        require(validate_old(failed,srcfp,contract["sha256"],contract["bytes"],old["old_chain"])==old,"old evidence changed")
        m.check_directory(output)
        m.check_directory(journal)
        offset+=count
        io={"source_read_bytes":count,"target_write_bytes":count,"target_readback_bytes":count}
        b={"intent_sha256":r.digest(r.encoded(a)),"chunk_sha256":hashlib.sha256(data).hexdigest(),
           "offset":offset,"state":list(state),"tail":tail.hex(),"target_stat":fp,"previous":chain,"io":io}
        stage="commit"
        r.exclusive(journal/f"{i:06d}-commit.json",b)
        chain=r.digest(r.encoded(b))
        return report({**io,"old_read_bytes":count})
    except BaseException as exc:
        m.check_directory(output)
        m.check_directory(journal)
        r.exclusive(journal/f"{i:06d}-failure.json",{"stage":stage,"type":type(exc).__name__,"retry_automatic":False})
        raise


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ("source","failed","output"):
        ap.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","committed-chain","expected-chain"):
        ap.add_argument("--"+name,required=True)
    ap.add_argument("--size",type=int,required=True)
    ap.add_argument("--max-bytes",type=int,default=MAX_BYTES)
    ap.add_argument("--budget-seconds",type=int,default=60)
    ap.add_argument("--backend",choices=("portable","native"),default="portable")
    a=ap.parse_args()
    print(r.encoded(recover(a.source,a.failed,a.output,sha256=a.sha256,size=a.size,
                            committed_chain=a.committed_chain,expected_chain=a.expected_chain,
                            max_bytes=a.max_bytes,budget_seconds=a.budget_seconds,backend=a.backend)).decode(),end="")


if __name__=="__main__":
    main()
