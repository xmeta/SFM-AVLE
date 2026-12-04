"""One-unit, bounded, offline exact copy. No execution or runtime approval.

Budget counts source read + target write + independent full target readback.
Metadata/filesystem internal I/O is excluded. External supervisor mandatory
for total wall-clock bounds; the cooperative deadline cannot bound blocked I/O.
Only a fresh private output directory is accepted; failures are never retried.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import time

from . import local_information_gpu_resume as r

MAX_BYTES=32*1024**2
CHUNK=1024*1024
NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}")
RESERVED={"intent.json","complete.json","failure.json"}
require=r.require


def directory_identity(path):
    r.reject_symlink_root(path)
    require(path.is_dir(),"output directory missing")
    st=path.stat()
    require(os.name=="nt" or st.st_mode&0o077==0,"output directory not private")
    return (st.st_dev,st.st_ino)


def target_stat(path):
    r.reject_symlink_root(path)
    fp=r.fingerprint(path.lstat())
    require(os.name=="nt" or fp["st_mode"]&0o7777==0o600,"target mode not 0600")
    return fp


def exact_copy(source,output,*,target_name,sha256,size,max_bytes=MAX_BYTES,budget_seconds=60):
    """Copy and independently hash one exact-sized file; no overwrite/retry."""
    require(isinstance(target_name,str) and NAME.fullmatch(target_name) and
            target_name.lower() not in RESERVED and not target_name.endswith("."),"target basename")
    require(isinstance(sha256,str) and r.HEX.fullmatch(sha256),"external SHA256 pin")
    require(type(size) is int and size>0,"external size pin")
    require(type(max_bytes) is int and 3<=max_bytes<=MAX_BYTES and size*3<=max_bytes,"logical I/O budget")
    require(type(budget_seconds) is int and 1<=budget_seconds<=300,"deadline budget")
    source,output=Path(source),Path(output)
    r.reject_symlink_root(source)
    r.reject_symlink_root(output)
    require(not output.exists(),"fresh output required")
    source=source.resolve(strict=True)
    output=output.resolve()
    require(not source.is_relative_to(output) and not output.is_relative_to(source),"overlapping paths")
    f,srcfp=r.open_regular(source)
    with f:
        require(srcfp["st_size"]==size,"source size mismatch")
        deadline=time.monotonic()+budget_seconds
        output.mkdir(mode=0o700,exist_ok=False)
        owner=directory_identity(output)
        def check_root():
            require(directory_identity(output)==owner,"output directory changed")
        io={"source_read_bytes":0,"target_write_bytes":0,"target_readback_bytes":0}
        target=output/target_name
        intent={"schema":"E1-EXACT-COPY/1","target_name":target_name,"sha256":sha256,"bytes":size,
                "source_stat":srcfp,"max_bytes":max_bytes,"budget_seconds":budget_seconds,
                "official_archive_member_provenance":None,"startup_authorized":False}
        stage="intent"
        try:
            r.exclusive(output/"intent.json",intent)
            stage="copy"
            r.deadline_check(deadline)
            check_root()
            fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0)|
                       getattr(os,"O_NONBLOCK",0)|getattr(os,"O_BINARY",0),0o600)
            source_hash=hashlib.sha256()
            try:
                if os.name=="posix":
                    os.fchmod(fd,0o600)
                initial=target_stat(target)
                require(r.descriptor_matches(os.fstat(fd),initial) and initial["st_size"]==0,"new target identity")
                require((initial["st_dev"],initial["st_ino"])!=(srcfp["st_dev"],srcfp["st_ino"]),"shared inode")
                while io["source_read_bytes"]<size:
                    r.deadline_check(deadline)
                    data=f.read(min(CHUNK,size-io["source_read_bytes"]))
                    io["source_read_bytes"]+=len(data)
                    require(bool(data),"source short read")
                    source_hash.update(data)
                    view=memoryview(data)
                    while view:
                        r.deadline_check(deadline)
                        n=os.write(fd,view)
                        require(0<n<=len(view),"target write failure")
                        io["target_write_bytes"]+=n
                        view=view[n:]
                os.fsync(fd)
                copied=target_stat(target)
                require(r.descriptor_matches(os.fstat(fd),copied) and copied["st_size"]==size and
                        all(initial[k]==copied[k] for k in ("st_dev","st_ino","st_nlink","st_mode")),"target continuity")
            finally:
                os.close(fd)
            stage="source-pin"
            r.unchanged(source,f,srcfp)
            require(source_hash.hexdigest()==sha256,"source SHA256 mismatch")
            stage="target-readback"
            check_root()
            back,fp=r.open_regular(target)
            target_hash=hashlib.sha256()
            with back:
                require(fp==copied,"target changed before readback")
                while io["target_readback_bytes"]<size:
                    r.deadline_check(deadline)
                    data=back.read(min(CHUNK,size-io["target_readback_bytes"]))
                    io["target_readback_bytes"]+=len(data)
                    require(bool(data),"target short read")
                    target_hash.update(data)
                r.unchanged(target,back,copied)
            require(target_hash.hexdigest()==sha256,"independent target SHA256 mismatch")
            require(all(n==size for n in io.values()),"I/O census")
            r.unchanged(source,f,srcfp)
            require(target_stat(target)==copied,"target changed after readback")
            check_root()
            require({p.name for p in output.iterdir()}=={"intent.json",target_name},"output census")
            r.deadline_check(deadline)
            stage="complete"
            result={"schema":"E1-EXACT-COPY/1","status":"SOURCE-AND-INDEPENDENT-TARGET-SHA256-VERIFIED",
                    "target_name":target_name,"sha256":sha256,"bytes":size,
                    "source_sha256_verified":True,"independent_target_sha256_verified":True,
                    "source_stat":srcfp,"target_stat":copied,"io":io,"max_bytes":max_bytes,
                    "official_archive_member_provenance":None,"full_runtime_identity_verified":False,
                    "startup_authorized":False,"evaluation_posts":0,
                    "limitations":"Point-in-time byte identity only; local output trust required. POSIX mode 0600; Windows ACL semantics not established. External supervisor required."}
            r.exclusive(output/"complete.json",result)
            return result
        except BaseException as exc:
            # Preserve partial bytes and intent. No retry and no private paths.
            check_root()
            r.exclusive(output/"failure.json",{"stage":stage,"type":type(exc).__name__,
                        "io":io,"retry_automatic":False,"startup_authorized":False})
            raise


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--target-name",required=True)
    ap.add_argument("--sha256",required=True)
    ap.add_argument("--size",type=int,required=True)
    ap.add_argument("--max-bytes",type=int,default=MAX_BYTES)
    ap.add_argument("--budget-seconds",type=int,default=60)
    a=ap.parse_args()
    result=exact_copy(a.source,a.output,target_name=a.target_name,sha256=a.sha256,size=a.size,
                      max_bytes=a.max_bytes,budget_seconds=a.budget_seconds)
    print(r.encoded(result).decode(),end="")


if __name__=="__main__":
    main()
