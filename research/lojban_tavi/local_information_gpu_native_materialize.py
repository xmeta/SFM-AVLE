"""Optional Linux OpenSSL 3 SHA256 checkpoint accelerator.

Uses the public SHA256_CTX layout from OpenSSL 3 headers and SHA256_Update
on complete blocks, retaining the existing journal's state/tail convention.
No fallback if ABI or self-test fails. This is not CUDA or model execution.
"""
import argparse
import ctypes as c
import hashlib
import os
import platform
import time
from pathlib import Path
from . import local_information_gpu_materialize as m
r=m.r

MAX_BYTES=48*1024**2
DEFAULT_BYTES=MAX_BYTES
require=m.require


class Context(c.Structure):
    _fields_=[("h",c.c_uint32*8),("Nl",c.c_uint32),("Nh",c.c_uint32),
              ("data",c.c_uint32*16),("num",c.c_uint),("md_len",c.c_uint)]


class OpenSSLBackend:
    def __init__(self):
        require(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86_64 required")
        require(c.sizeof(Context)==112 and Context.num.offset==104 and Context.md_len.offset==108,"SHA256_CTX layout")
        lib=c.CDLL("libcrypto.so.3")
        lib.OpenSSL_version_num.argtypes=[]
        lib.OpenSSL_version_num.restype=c.c_ulong
        require(lib.OpenSSL_version_num()>>28==3,"OpenSSL major version")
        lib.SHA256_Init.argtypes=[c.POINTER(Context)]
        lib.SHA256_Init.restype=c.c_int
        lib.SHA256_Update.argtypes=[c.POINTER(Context),c.c_void_p,c.c_size_t]
        lib.SHA256_Update.restype=c.c_int
        self.lib=lib
        self.self_test()

    def update(self,state,tail,data,deadline):
        require(len(state)==8 and all(type(x) is int and 0<=x<=m.MASK for x in state),"state")
        require(len(tail)<64,"tail")
        data=tail+data
        n=len(data)//64*64
        ctx=Context()
        require(self.lib.SHA256_Init(c.byref(ctx))==1,"native init failed")
        require(tuple(ctx.h)==m.INITIAL and ctx.num==0 and ctx.md_len==32,"native ABI init mismatch")
        ctx.h[:]=state
        # Only full blocks: counters are local to this invocation and not
        # used for final padding. Original total length is in the journal.
        for i in range(0,n,1024*1024):
            m.r.deadline_check(deadline)
            block=data[i:min(i+1024*1024,n)]
            require(self.lib.SHA256_Update(c.byref(ctx),block,len(block))==1,"native update failed")
            require(ctx.num==0 and ctx.md_len==32 and ctx.Nl==(min(i+len(block),n)*8)&0xffffffff and ctx.Nh==0,"native ABI update mismatch")
            m.r.deadline_check(deadline)
        return tuple(ctx.h),data[n:]

    def self_test(self):
        deadline=time.monotonic()+10
        data=bytes(range(251))*5
        for n in (0,1,55,56,63,64,65,127,128,129,1025):
            state,tail=m.INITIAL,b""
            for i in range(0,n,17):
                expected=m.update(state,tail,data[i:min(i+17,n)],deadline)
                state,tail=self.update(state,tail,data[i:min(i+17,n)],deadline)
                require((state,tail)==expected,"native state mismatch")
            require(m.final_digest(state,tail,n)==hashlib.sha256(data[:n]).hexdigest(),"native digest mismatch")


def _materialize(source,output,*,sha256,size,expected_chain,max_bytes,budget_seconds,block_update):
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
    require(type(max_bytes) is int and 3<=max_bytes<=m.MAX_BYTES,"byte cap")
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
            r.exclusive(output/"initial.json",{"target_stat":m.private_stat(target)})
        m.check_directory(output)
        m.check_directory(journal)
        require(r.strict_json(r.small(output/"contract.json"))==contract,"contract mismatch")
        require(all(p.name in {"contract.json","initial.json","journal","materialized.partial","complete.json"} for p in output.iterdir()),"unknown output")
        fp=r.strict_json(r.small(output/"initial.json"))["target_stat"]
        require(fp["st_size"]==0,"initial size")
        require((fp["st_dev"],fp["st_ino"])!=(srcfp["st_dev"],srcfp["st_ino"]),"shared inode")
        state,tail,offset=m.INITIAL,b"",0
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
                    and type(a["bytes"]) is int and 0<a["bytes"]<=m.MAX_BYTES and offset+a["bytes"]<=size,"intent mismatch")
            require(set(b)=={"intent_sha256","chunk_sha256","offset","state","tail","target_stat","previous","io"} and
                    b["intent_sha256"]==r.digest(r.encoded(a)) and b["previous"]==chain and
                    b["offset"]==offset+a["bytes"] and r.HEX.fullmatch(b["chunk_sha256"]),"commit mismatch")
            require(b["io"]=={"source_read_bytes":a["bytes"],"target_write_bytes":a["bytes"],"target_readback_bytes":a["bytes"]},"readback record")
            require(type(b["state"]) is list and len(b["state"])==8 and all(type(x) is int and 0<=x<=m.MASK for x in b["state"]),"hash state")
            state=tuple(b["state"])
            tail=bytes.fromhex(b["tail"])
            offset=b["offset"]
            require(len(tail)==offset%m.BLOCK,"hash tail")
            oldfp=fp
            fp=b["target_stat"]
            require(fp["st_size"]==offset and all(fp[k]==oldfp[k] for k in ("st_dev","st_ino","st_mode","st_nlink")),"target continuity")
            chain=r.digest(r.encoded(b))
        require(m.private_stat(target)==fp,"target modified or partial append")
        require(expected_chain==(chain if entries else ""),"external chain pin mismatch")
        m.check_directory(output)
        m.check_directory(journal)
        r.unchanged(source,f,srcfp)
        marker=output/"complete.json"
        def completed():
            actual=m.final_digest(state,tail,offset)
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
        m.check_directory(output)
        m.check_directory(journal)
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
            state,tail=block_update(state,tail,data,deadline)
            # Verify final SHA before final append. Failure leaves intent only.
            if offset+count==size:
                require(m.final_digest(state,tail,size)==sha256,"final SHA256 mismatch")
            stage="append"
            fp=m.append_data(target,fp,offset,data,deadline)
            stage="readback"
            with r.open_regular(target)[0] as back:
                r.unchanged(target,back,fp)
                back.seek(offset)
                r.deadline_check(deadline)
                require(back.read(count)==data,"target readback mismatch")
                r.deadline_check(deadline)
                r.unchanged(target,back,fp)
            r.unchanged(source,f,srcfp)
            m.check_directory(output)
            m.check_directory(journal)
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
            m.check_directory(output)
            m.check_directory(journal)
            r.exclusive(journal/f"{i:06d}-failure.json",{"stage":stage,"type":type(exc).__name__,"retry_automatic":False})
            raise


def materialize(source,output,*,sha256,size,expected_chain,max_bytes=DEFAULT_BYTES,budget_seconds=60):
    require(type(max_bytes) is int and 3<=max_bytes<=MAX_BYTES,"native logical byte cap")
    backend=OpenSSLBackend()
    return _materialize(source,output,sha256=sha256,size=size,expected_chain=expected_chain,
                         max_bytes=max_bytes,budget_seconds=budget_seconds,block_update=backend.update)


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
    print(m.r.encoded(materialize(a.source,a.output,sha256=a.sha256,size=a.size,
        expected_chain=a.expected_chain,max_bytes=a.max_bytes,budget_seconds=a.budget_seconds)).decode(),end="")


if __name__=="__main__":
    main()
