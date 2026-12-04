"""Private bounded kernel copy probe. External wall-clock supervisor required.

One copy_file_range call, no fallback, no retry. A partial output is a range
artifact, not an independently placed complete file. Trusted local evidence.
"""
import argparse
import os
from pathlib import Path
import re
import stat
import time

from . import local_information_gpu_digest as d

MAX_RANGE=1024*1024
MAX_IO=4*MAX_RANGE
SCHEMA='E1-KERNEL-COPY/1'
require=d.require


def completed_source(source,checkpoint_dir,chain,sha256,size):
    # Do not call advance on an incomplete chain: it would read source data.
    root=d.reject_ancestor_links(Path(checkpoint_dir))
    with d.checked_root(root) as (fd,check):
        names=sorted(os.listdir(fd))
        require(0<len(names)<=d.MAX_CHECKPOINTS and names==[f'{i:012d}.json' for i in range(len(names))],'completed chain inventory')
        with d.open_regular(root/names[-1]) as f:
            raw=f.read(d.MAX_CHECKPOINT_BYTES+1)
        import json
        require(len(raw)<=d.MAX_CHECKPOINT_BYTES,'checkpoint metadata limit')
        last=json.loads(raw)
        require(raw==d.encoded(last) and last['chain']==chain==d.chain_of(last) and last['end']==size and last['final_sha256']==sha256,'completed source pin')
        require(last['source']==d.identity(source.lstat()),'source stat pin')
        check()
        # Existing validator returns immediately on a completed final record.
        result=d.advance(source,root,expected_chain=chain,expected_sha256=sha256)
        require(result==last,'completion changed')
        check()
        return result['source']


def kernel_copy(source,output,*,checkpoint_dir,expected_chain,sha256,size,offset=0,length=MAX_RANGE,max_bytes=MAX_IO,budget_seconds=10):
    require(hasattr(os,'copy_file_range'),'kernel copy unsupported')
    require(isinstance(sha256,str) and re.fullmatch(r'[0-9a-f]{64}',sha256),'external digest pin')
    require(isinstance(expected_chain,str) and re.fullmatch(r'[0-9a-f]{64}',expected_chain),'external chain pin')
    require(type(size) is int and size>0 and type(offset) is int and 0<=offset<size,'source size/offset')
    require(type(length) is int and 0<length<=MAX_RANGE and offset+length<=size,'range bound')
    # Kernel transfer charged as one source read and one target write; two
    # independent userspace reads. No claims about physical device I/O.
    require(type(max_bytes) is int and 4*length<=max_bytes<=MAX_IO,'logical I/O cap')
    require(type(budget_seconds) is int and 1<=budget_seconds<=10,'cooperative deadline')
    source=d.reject_ancestor_links(Path(source)); output=d.reject_ancestor_links(Path(output)); checkpoint_dir=d.reject_ancestor_links(Path(checkpoint_dir))
    require(not os.path.lexists(output),'fresh output required; no retry')
    for p in (source,checkpoint_dir):
        require(p!=output and p not in output.parents and output not in p.parents,'overlapping paths')
    require(source.parent not in output.parents,'output inside source directory')
    start=time.monotonic()
    def deadline(): require(time.monotonic()-start<=budget_seconds,'cooperative deadline exceeded')
    src=completed_source(source,checkpoint_dir,expected_chain,sha256,size)
    deadline()
    with d.open_regular(source) as a:
        def source_check():
            d.reject_ancestor_links(source)
            require(d.identity(os.fstat(a.fileno()))==src==d.identity(source.lstat()),'source identity changed')
        source_check(); output.mkdir(mode=0o700,exist_ok=False)
        with d.checked_root(output) as (rootfd,check):
            io={'kernel_source_bytes':0,'kernel_target_bytes':0,'source_readback_bytes':0,'target_readback_bytes':0}
            intent={'schema':SCHEMA,'source_stat':src,'source_sha256':sha256,'source_chain':expected_chain,'offset':offset,'length':length,'max_bytes':max_bytes,'budget_seconds':budget_seconds,'external_supervisor_required':True}
            intent_sha256=d.digest(d.encoded(intent))
            d.exclusive_record(rootfd,'intent.json',intent)
            stage='create-target'
            try:
                deadline(); check(); source_check()
                fd=os.open('range.bin',os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_NONBLOCK,0o600,dir_fd=rootfd)
                try:
                    initial_stat=os.fstat(fd)
                    initial=d.identity(initial_stat); require(initial['size']==0 and (initial['dev'],initial['ino'])!=(src['dev'],src['ino']) and initial_stat.st_mode&0o111==0,'target inode or mode')
                    stage='kernel-copy'; deadline()
                    n=os.copy_file_range(a.fileno(),fd,length,offset_src=offset,offset_dst=0)
                    io['kernel_source_bytes']=io['kernel_target_bytes']=n
                    require(n==length,'short kernel copy; no fallback')
                    os.fsync(fd); copied=d.identity(os.fstat(fd))
                    require(copied['size']==length and (copied['dev'],copied['ino'])==(initial['dev'],initial['ino']) and os.fstat(fd).st_mode&0o111==0,'target continuity')
                finally: os.close(fd)
                stage='readback'; deadline(); check(); source_check()
                data=os.pread(a.fileno(),length,offset); io['source_readback_bytes']=len(data)
                with d.open_regular(output/'range.bin') as b:
                    require(d.identity(os.fstat(b.fileno()))==copied,'target identity before readback')
                    got=b.read(length); io['target_readback_bytes']=len(got)
                    require(d.identity(os.fstat(b.fileno()))==copied==d.identity((output/'range.bin').lstat()),'target changed')
                require(len(data)==len(got)==length and data==got,'independent range readback mismatch')
                range_sha=d.digest(data); require(d.digest(got)==range_sha,'range digest mismatch')
                full=offset==0 and length==size
                require(not full or range_sha==sha256,'full digest mismatch')
                deadline(); check(); source_check()
                final_stat=(output/'range.bin').lstat()
                require(d.identity(final_stat)==copied and stat.S_ISREG(final_stat.st_mode) and final_stat.st_mode&0o111==0,'target changed before commit')
                result={**intent,'intent_sha256':intent_sha256,'status':'RANGE-VERIFIED','range_sha256':range_sha,'target_stat':copied,'io':io,'independent_full_file_verified':full,'target_full_sha256':range_sha if full else None,'startup_authorized':False,'elapsed_seconds':time.monotonic()-start}
                result['chain']=d.chain_of(result)
                d.exclusive_record(rootfd,'commit.json',result)
                return result
            except BaseException as exc:
                d.exclusive_record(rootfd,'failure.json',{'schema':SCHEMA,'intent_sha256':intent_sha256,'stage':stage,'error_type':type(exc).__name__,'errno':getattr(exc,'errno',None),'io':io,'automatic_retry':False,'startup_authorized':False})
                raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('source','output','checkpoint-dir'): p.add_argument('--'+key,type=Path,required=True)
    for key in ('expected-chain','sha256'): p.add_argument('--'+key,required=True)
    p.add_argument('--size',type=int,required=True); p.add_argument('--offset',type=int,default=0); p.add_argument('--length',type=int,default=MAX_RANGE)
    p.add_argument('--max-bytes',type=int,default=MAX_IO); p.add_argument('--budget-seconds',type=int,default=10)
    a=p.parse_args(); print(d.encoded(kernel_copy(**vars(a))).decode(),end='')


if __name__=='__main__': main()
