"""Offline bounded independent materialization; never executable or startup-ready.

Each invocation reserves <=8 MiB by default (64 MiB hard cap). The append
journal records a source-bound chain and serializable SHA-256 compression state.
Prior local journal/file state is a trust boundary, not an authenticated proof.
External supervisor mandatory: cooperative deadline cannot bound blocking I/O.
No source or output may be used as a runtime on this basis alone.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import struct
import time

from . import local_information_gpu_resume as r

DEFAULT_BYTES=8*1024**2
MAX_BYTES=64*1024**2
BLOCK=64
MASK=0xffffffff
INITIAL=(0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19)
K=(
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2)
require=r.require


def rotate(x,n):
    return ((x>>n)|(x<<(32-n)))&MASK


def compress(state, data):
    """SHA-256 block update, portable checkpointable implementation."""
    require(len(data)%64==0,"block alignment")
    for offset in range(0,len(data),64):
        w=list(struct.unpack_from(">16I",data,offset))
        for i in range(16,64):
            x,y=w[i-15],w[i-2]
            w.append((w[i-16]+(rotate(x,7)^rotate(x,18)^(x>>3))+w[i-7]+(rotate(y,17)^rotate(y,19)^(y>>10)))&MASK)
        a,b,c,d,e,f,g,h=state
        for i in range(64):
            t1=(h+(rotate(e,6)^rotate(e,11)^rotate(e,25))+((e&f)^((~e)&g))+K[i]+w[i])&MASK
            t2=((rotate(a,2)^rotate(a,13)^rotate(a,22))+((a&b)^(a&c)^(b&c)))&MASK
            a,b,c,d,e,f,g,h=(t1+t2)&MASK,a,b,c,(d+t1)&MASK,e,f,g
        state=tuple((x+y)&MASK for x,y in zip(state,(a,b,c,d,e,f,g,h)))
    return state


def update(state,tail,data,deadline):
    data=tail+data
    n=len(data)//BLOCK*BLOCK
    # check frequently during the CPU-bound portable hash.
    for i in range(0,n,4096):
        r.deadline_check(deadline)
        state=compress(state,data[i:min(i+4096,n)])
    return state,data[n:]


def final_digest(state,tail,length):
    require(len(tail)==length%BLOCK,"tail length")
    padding=b"\x80"+b"\0"*((55-length)%64)+struct.pack(">Q",length*8)
    return struct.pack(">8I",*compress(state,tail+padding)).hex()


def private_stat(path):
    fp=r.fingerprint(Path(path).lstat())
    require(fp["st_mode"]&0o111==0 or os.name=="nt","executable materialization forbidden")
    return fp


def check_directory(path):
    r.reject_symlink_root(path)
    require(path.is_dir(),"directory missing")


def append_data(path,fp,offset,data,deadline):
    r.reject_symlink_root(path)
    flags=os.O_WRONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)|getattr(os,"O_BINARY",0)
    fd=os.open(path,flags)
    try:
        require(r.descriptor_matches(os.fstat(fd),fp) and private_stat(path)==fp,"destination identity")
        require(fp["st_size"]==offset,"append offset")
        os.lseek(fd,offset,os.SEEK_SET)
        view=memoryview(data)
        while view:
            r.deadline_check(deadline)
            written=os.write(fd,view[:1024*1024])
            require(written>0,"write failed")
            view=view[written:]
        os.fsync(fd)
        after=private_stat(path)
        require(r.descriptor_matches(os.fstat(fd),after) and after["st_size"]==offset+len(data)
                and all(after[k]==fp[k] for k in ("st_dev","st_ino","st_nlink","st_mode")),"append identity changed")
        return after
    finally:
        os.close(fd)


def materialize(source,output,*,sha256,size,expected_chain,max_bytes=DEFAULT_BYTES,budget_seconds=60):
    """Append at most one bounded unit. Source SHA256/size are external pins.

    A crash after intent but before commit blocks continuation; preserve that
    directory and use a separately approved new destination, never auto-repair.
    Completion means incremental SHA256/size plus per-chunk readback in a
    trusted local journal, not an independent full hash of the final file.
    Byte budget sums source read, target write and target readback, excluding
    metadata and filesystem internal I/O. External supervisor required.
    """
    require(isinstance(sha256,str) and r.HEX.fullmatch(sha256),"source digest pin")
    require(type(size) is int and 0<size<2**61,"source size pin")
    require(type(max_bytes) is int and 3<=max_bytes<=MAX_BYTES,"byte cap")
    require(isinstance(expected_chain,str) and (expected_chain=="" or r.HEX.fullmatch(expected_chain)),"chain pin")
    require(type(budget_seconds) is int and 1<=budget_seconds<=300,"deadline budget")
    source,output=Path(source),Path(output)
    r.reject_symlink_root(source)
    r.reject_symlink_root(output)
    source=source.resolve(strict=True)
    output=output.resolve()
    require(not source.is_relative_to(output) and not output.is_relative_to(source),"overlap")
    f,srcfp=r.open_regular(source)
    with f:
        require(srcfp["st_size"]==size,"source size mismatch")
        contract={"schema":"E1-MATERIALIZE/2","sha256":sha256,"bytes":size,"source_stat":srcfp,
                  "official_archive_member_provenance":None,"startup_authorized":False}
        journal=output/"journal"
        target=output/"materialized.partial"
        if not output.exists():
            require(expected_chain=="","initial chain must be empty")
            output.mkdir(exist_ok=False)
            r.exclusive(output/"contract.json",contract)
            journal.mkdir(exist_ok=False)
            fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_BINARY",0),0o600)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            r.exclusive(output/"initial.json",{"target_stat":private_stat(target)})
        check_directory(output)
        check_directory(journal)
        require(r.strict_json(r.small(output/"contract.json"))==contract,"contract mismatch")
        require(all(p.name in {"contract.json","initial.json","journal","materialized.partial","complete.json"} for p in output.iterdir()),"unknown output")
        fp=r.strict_json(r.small(output/"initial.json"))["target_stat"]
        require(fp["st_size"]==0,"initial size")
        require((fp["st_dev"],fp["st_ino"])!=(srcfp["st_dev"],srcfp["st_ino"]),"shared inode")
        state,tail,offset=INITIAL,b"",0
        chain=r.digest(r.encoded(contract))
        # Metadata only, never reread earlier payload. Local trusted journal.
        entries=sorted(journal.iterdir())
        require(not any(p.name.endswith("-failure.json") for p in entries),"interrupted failed unit: preserve original")
        require(len(entries)<=2*65536,"journal cap")
        require(len(entries)%2==0,"interrupted unit: preserve original")
        for i in range(len(entries)//2):
            intent=journal/f"{i:06d}-intent.json"
            commit=journal/f"{i:06d}-commit.json"
            require(intent in entries and commit in entries,"journal census")
            a=r.strict_json(r.small(intent))
            b=r.strict_json(r.small(commit))
            require(a=={"index":i,"offset":offset,"bytes":a["bytes"],"previous":chain,"before":fp}
                    and type(a["bytes"]) is int and 0<a["bytes"]<=MAX_BYTES and offset+a["bytes"]<=size,"intent mismatch")
            require(set(b)=={"intent_sha256","chunk_sha256","offset","state","tail","target_stat","previous","io"} and
                    b["intent_sha256"]==r.digest(r.encoded(a)) and b["previous"]==chain and
                    b["offset"]==offset+a["bytes"] and r.HEX.fullmatch(b["chunk_sha256"]),"commit mismatch")
            require(b["io"]=={"source_read_bytes":a["bytes"],"target_write_bytes":a["bytes"],"target_readback_bytes":a["bytes"]},"readback record")
            require(type(b["state"]) is list and len(b["state"])==8 and all(type(x) is int and 0<=x<=MASK for x in b["state"]),"hash state")
            state=tuple(b["state"])
            tail=bytes.fromhex(b["tail"])
            offset=b["offset"]
            require(len(tail)==offset%BLOCK,"hash tail")
            oldfp=fp
            fp=b["target_stat"]
            require(fp["st_size"]==offset and all(fp[k]==oldfp[k] for k in ("st_dev","st_ino","st_mode","st_nlink")),"target continuity")
            chain=r.digest(r.encoded(b))
        require(private_stat(target)==fp,"target modified or partial append")
        require(expected_chain==(chain if entries else ""),"external chain pin mismatch")
        check_directory(output)
        check_directory(journal)
        r.unchanged(source,f,srcfp)
        marker=output/"complete.json"
        def completed():
            actual=final_digest(state,tail,offset)
            require(offset==size and actual==sha256,"final SHA256 mismatch")
            return {"schema":"E1-MATERIALIZED/2","status":"INCREMENTAL-SHA256-READBACK-VERIFIED-NONEXECUTABLE",
                    "sha256":actual,"bytes":offset,"chain_sha256":chain,"target_stat":fp,
                    "official_archive_member_provenance":None,"startup_authorized":False,
                    "full_runtime_identity_verified":False,"independent_final_file_hash_verified":False}
        if marker.exists():
            value=completed()
            require(r.strict_json(r.small(marker))==value,"completion marker mismatch")
            return {**value,"invocation_io":{"source_read_bytes":0,"target_write_bytes":0,"target_readback_bytes":0}}
        if offset==size:
            # Missing marker is fail-closed, not silently reconstructed.
            raise ValueError("completion marker absent; preserve original")
        deadline=time.monotonic()+budget_seconds
        count=min(max_bytes//3,size-offset)
        i=len(entries)//2
        require(i<65536,"journal cap")
        a={"index":i,"offset":offset,"bytes":count,"previous":chain,"before":fp}
        check_directory(output)
        check_directory(journal)
        r.exclusive(journal/f"{i:06d}-intent.json",a)
        stage="source-read"
        try:
            r.deadline_check(deadline)
            f.seek(offset)
            data=f.read(count)
            r.deadline_check(deadline)
            require(len(data)==count,"source short read")
            r.unchanged(source,f,srcfp)
            stage="incremental-hash"
            state,tail=update(state,tail,data,deadline)
            # Verify final SHA before final append. Failure leaves intent only.
            if offset+count==size:
                require(final_digest(state,tail,size)==sha256,"final SHA256 mismatch")
            stage="append"
            fp=append_data(target,fp,offset,data,deadline)
            stage="readback"
            with r.open_regular(target)[0] as back:
                r.unchanged(target,back,fp)
                back.seek(offset)
                r.deadline_check(deadline)
                require(back.read(count)==data,"target readback mismatch")
                r.deadline_check(deadline)
                r.unchanged(target,back,fp)
            r.unchanged(source,f,srcfp)
            check_directory(output)
            check_directory(journal)
            io={"source_read_bytes":count,"target_write_bytes":count,"target_readback_bytes":count}
            offset+=count
            b={"intent_sha256":r.digest(r.encoded(a)),"chunk_sha256":hashlib.sha256(data).hexdigest(),
               "offset":offset,"state":list(state),"tail":tail.hex(),"target_stat":fp,"previous":chain,"io":io}
            stage="commit"
            r.exclusive(journal/f"{i:06d}-commit.json",b)
            chain=r.digest(r.encoded(b))
            if offset==size:
                value=completed()
                r.exclusive(marker,value)
                return {**value,"invocation_io":io}
            return {"status":"PARTIAL","bytes":offset,"total_bytes":size,"chain_sha256":chain,
                    "startup_authorized":False,"official_archive_member_provenance":None,"invocation_io":io}
        except BaseException as exc:
            # Intent and any written bytes remain. No automatic retry.
            check_directory(output)
            check_directory(journal)
            r.exclusive(journal/f"{i:06d}-failure.json",{"stage":stage,"type":type(exc).__name__,"retry_automatic":False})
            raise


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--sha256",required=True)
    ap.add_argument("--size",type=int,required=True)
    ap.add_argument("--expected-chain",required=True)
    ap.add_argument("--max-bytes",type=int,default=DEFAULT_BYTES)
    ap.add_argument("--budget-seconds",type=int,default=60)
    a=ap.parse_args()
    print(r.encoded(materialize(a.source,a.output,sha256=a.sha256,size=a.size,expected_chain=a.expected_chain,max_bytes=a.max_bytes,budget_seconds=a.budget_seconds)).decode(),end="")


if __name__=="__main__":
    main()
