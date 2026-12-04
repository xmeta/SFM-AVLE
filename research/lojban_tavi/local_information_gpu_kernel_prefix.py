"""Bounded contiguous prefix evidence; trusted local metadata, no GPU startup.

At most four 1 MiB units per call and 16 MiB lifetime prefix. External
supervisor is mandatory: cooperative deadlines cannot interrupt blocked I/O.
No fallback, retry, or recovery of incomplete intent. No physical isolation claim.
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import time

from .local_information_gpu_kernel_copy import completed_source
from . import local_information_gpu_digest as d

UNIT=1048576
MAX_PREFIX=16*UNIT
SCHEMA='E1-KERNEL-PREFIX/1'
require=d.require


def capacity_gate(free, available, planned):
    require(all(type(v) is int and v>=0 for v in (free,available,planned)) and planned<=4*UNIT,'capacity schema')
    require(free>=512*UNIT+planned and available>=2048*UNIT,'limited I/O resources')


def check_capacity(path,planned):
    v=os.statvfs(path)
    with Path('/proc/meminfo').open() as f:
        line=next(x for x in f if x.startswith('MemAvailable:'))
    capacity_gate(v.f_bavail*v.f_frsize,int(line.split()[1])*1024,planned)


def read_record(path):
    with d.open_regular(path) as f:
        st=d.identity(os.fstat(f.fileno())); raw=f.read(d.MAX_CHECKPOINT_BYTES+1)
        require(len(raw)==st['size']<=d.MAX_CHECKPOINT_BYTES and d.identity(os.fstat(f.fileno()))==st==d.identity(path.lstat()),'record identity')
    r=json.loads(raw); require(d.encoded(r)==raw,'canonical record'); return r


def journal(root,fd,check,initial,binding,size,expected_chain):
    names=set()
    with os.scandir(fd) as it:
        for e in it:
            names.add(e.name); require(len(names)<=35,'journal census cap')
    offset=0; chain=''; idx=0; last=None; commits=[]
    fields={'intent_sha256','end','range_sha256','target_after','io_bytes','independent_full_file_verified','target_full_sha256','startup_authorized','chain'}
    stat_keys={'dev','ino','size','mtime_ns','ctime_ns'}
    while f'{idx:03d}-commit.json' in names:
        require(idx<16,'chain cap')
        intent=read_record(root/f'{idx:03d}-intent.json'); rec=read_record(root/f'{idx:03d}-commit.json')
        n=min(UNIT,size-offset,MAX_PREFIX-offset)
        before=intent['target_before']; after=rec['target_after']
        require(all(type(s) is dict and set(s)==stat_keys and all(type(v) is int for v in s.values()) and s['ino']>0 for s in (before,after)), 'journal stat schema')
        require(n>0 and intent=={**binding,'index':idx,'offset':offset,'length':n,'previous_chain':chain,'target_before':before},'intent binding')
        require(before['size']==offset and (last is None or before==last['target_after']),'target chain')
        require(set(rec)==fields and rec['intent_sha256']==d.digest(d.encoded(intent)) and rec['chain']==d.chain_of(rec) and type(rec['end']) is int and rec['end']==offset+n and type(rec['io_bytes']) is int and rec['io_bytes']==4*n and after['size']==offset+n and re.fullmatch('[0-9a-f]{64}',rec['range_sha256']),'commit binding')
        require(rec['independent_full_file_verified'] is False and rec['target_full_sha256'] is None and rec['startup_authorized'] is False,'commit claim boundary')
        require(all(after[k]==before[k]==initial[k] for k in ('dev','ino')) and (before['dev'],before['ino'])!=(binding['source_stat']['dev'],binding['source_stat']['ino']),'target inode continuity')
        names-={f'{idx:03d}-intent.json',f'{idx:03d}-commit.json'}
        commits.append((offset,n,rec['range_sha256'])); offset+=n; chain=rec['chain']; last=rec; idx+=1
    check()
    require(names=={'prefix.bin'} and chain==expected_chain and initial['size']==offset and (last is None or initial==last['target_after']),'incomplete intent/failure or chain/stat mismatch')
    return offset,chain,idx,last,commits


def validate_prefix(source,output,*,checkpoint_dir,source_chain,sha256,size,expected_chain,readback=False,budget_seconds=20):
    """Read-only chain validation; optional bounded independent target reread.

    No retry or repair of a failed/torn chain. A metadata-only pass is not a
    current payload digest. Even an entire small file is not claimed as a
    whole-file digest by this prefix protocol.
    """
    require(type(readback) is bool and type(budget_seconds) is int and 1<=budget_seconds<=20,'validation budget')
    require(type(size) is int and size>0 and all(isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) for x in (source_chain,sha256,expected_chain)),'validation pins')
    source=d.reject_ancestor_links(Path(source)); output=d.reject_ancestor_links(Path(output)); cp=d.reject_ancestor_links(Path(checkpoint_dir))
    require(source.parent not in output.parents and all(p!=output and p not in output.parents and output not in p.parents for p in (source,cp)),'overlap')
    start=time.monotonic()
    src=completed_source(source,cp,source_chain,sha256,size)
    binding={'schema':SCHEMA,'source_stat':src,'source_chain':source_chain,'source_sha256':sha256,'max_prefix':MAX_PREFIX}
    with d.checked_root(output) as (fd,check), d.open_regular(output/'prefix.bin') as target:
        st=os.fstat(target.fileno()); initial=d.identity(st)
        require(st.st_mode&0o111==0 and initial==d.identity((output/'prefix.bin').lstat()),'target mode/stat')
        offset,chain,idx,last,commits=journal(output,fd,check,initial,binding,size,expected_chain)
        require(idx>0,'empty prefix')
        reread=0
        if readback:
            check_capacity(output,0)
            for at,n,pin in commits:
                require(time.monotonic()-start<budget_seconds,'readback deadline')
                data=os.pread(target.fileno(),n,at); reread+=len(data)
                require(len(data)==n and d.digest(data)==pin,'prefix reread mismatch')
        check(); current=os.fstat(target.fileno())
        require(time.monotonic()-start<budget_seconds and current.st_mode&0o111==0 and d.identity(current)==initial==d.identity((output/'prefix.bin').lstat()) and d.identity(source.lstat())==src,'validation continuity')
        return {'schema':'E1-KERNEL-PREFIX-VALIDATION/1','source_sha256':sha256,'source_chain':source_chain,'source_bytes':size,'chain':chain,'last_commit_sha256':d.digest(d.encoded(last)),
                'prefix_bytes':offset,'target_bytes':initial['size'],'unconfirmed_target_bytes':initial['size']-offset,'remaining_source_bytes':size-offset,'units_committed':idx,'logical_io_lifetime_bytes':4*offset,
                'target_reread_bytes':reread,'current_prefix_payload_verified':readback,'historical_chain_verified':True,'distinct_inode_verified':True,'nonexecutable_single_link_verified':True,
                'whole_file_sha256':None,'independent_full_file_verified':False,'physical_block_independence_verified':False,'startup_authorized':False,'evaluation_posts':0}


def advance(source,output,*,checkpoint_dir,source_chain,sha256,size,expected_chain,units=4,budget_seconds=20):
    require(type(units) is int and 1<=units<=4 and type(budget_seconds) is int and 1<=budget_seconds<=20,'invocation budget')
    require(type(size) is int and size>0 and all(isinstance(x,str) and re.fullmatch('[0-9a-f]{64}',x) for x in (source_chain,sha256)),'source pins')
    require(isinstance(expected_chain,str) and (not expected_chain or re.fullmatch('[0-9a-f]{64}',expected_chain)),'prefix chain pin')
    source=d.reject_ancestor_links(Path(source)); output=d.reject_ancestor_links(Path(output)); cp=d.reject_ancestor_links(Path(checkpoint_dir))
    require(source.parent not in output.parents and all(p!=output and p not in output.parents and output not in p.parents for p in (source,cp)),'overlap')
    start=time.monotonic()
    def deadline(): require(time.monotonic()-start<budget_seconds,'deadline')
    src=completed_source(source,cp,source_chain,sha256,size); deadline()
    check_capacity(output.parent,units*UNIT)
    fresh=not os.path.lexists(output)
    if fresh:
        require(expected_chain=='','initial pin'); output.mkdir(mode=0o700,exist_ok=False)
    else: require(bool(expected_chain),'resume requires chain pin')
    with d.checked_root(output) as (rootfd,check), d.open_regular(source) as a:
        def check_source():
            check(); d.reject_ancestor_links(source); require(d.identity(os.fstat(a.fileno()))==src==d.identity(source.lstat()),'source changed')
        binding={'schema':SCHEMA,'source_stat':src,'source_chain':source_chain,'source_sha256':sha256,'max_prefix':MAX_PREFIX}
        flags=os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK
        fd=os.open('prefix.bin',flags|(os.O_CREAT|os.O_EXCL if fresh else 0),0o600,dir_fd=rootfd)
        try:
            def target():
                check(); st=os.fstat(fd); fp=d.identity(st)
                require(fp==d.identity((output/'prefix.bin').lstat()) and st.st_mode&0o111==0 and (output/'prefix.bin').lstat().st_mode&0o111==0 and (fp['dev'],fp['ino'])!=(src['dev'],src['ino']),'target identity/mode'); return fp
            initial=target()
            offset,chain,idx,last,_=journal(output,rootfd,check,initial,binding,size,expected_chain)
            check_source(); require(offset<min(size,MAX_PREFIX),'prefix cap reached')
            for _ in range(units):
                n=min(UNIT,size-offset,MAX_PREFIX-offset)
                if n<=0: break
                deadline(); check_source(); check_capacity(output,n); before=target()
                require(before['size']==offset and (last is None or before==last['target_after']),'target changed before unit')
                intent={**binding,'index':idx,'offset':offset,'length':n,'previous_chain':chain,'target_before':before}
                d.exclusive_record(rootfd,f'{idx:03d}-intent.json',intent)
                stage='copy'; io=0
                try:
                    deadline(); check_source(); require(target()==before,'target changed after intent')
                    copied=os.copy_file_range(a.fileno(),fd,n,offset_src=offset,offset_dst=offset); io=2*copied
                    require(copied==n,'short copy; no fallback'); os.fsync(fd); after=target()
                    require(after['size']==offset+n and all(after[k]==before[k] for k in ('dev','ino')),'target continuity')
                    stage='readback'; deadline(); x=os.pread(a.fileno(),n,offset); io+=len(x); y=os.pread(fd,n,offset); io+=len(y)
                    require(len(x)==len(y)==n and d.digest(x)==d.digest(y) and x==y,'readback mismatch')
                    deadline(); check_source(); require(target()==after,'target changed before commit')
                    r={'intent_sha256':d.digest(d.encoded(intent)),'end':offset+n,'range_sha256':d.digest(y),'target_after':after,'io_bytes':io,'independent_full_file_verified':False,'target_full_sha256':None,'startup_authorized':False}
                    r['chain']=d.chain_of(r); d.exclusive_record(rootfd,f'{idx:03d}-commit.json',r)
                except BaseException as e:
                    d.exclusive_record(rootfd,f'{idx:03d}-failure.json',{'stage':stage,'error_type':type(e).__name__,'errno':getattr(e,'errno',None),'io_bytes':io,'automatic_retry':False}); raise
                last=r; chain=r['chain']; offset+=n; idx+=1
            return {**last,'prefix_bytes':offset,'units_committed':idx,'logical_io_lifetime_bytes':offset*4,'external_supervisor_required':True}
        finally: os.close(fd)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('source','output','checkpoint-dir'): p.add_argument('--'+k,type=Path,required=True)
    for k in ('source-chain','sha256','expected-chain'): p.add_argument('--'+k,required=True)
    p.add_argument('--size',type=int,required=True); p.add_argument('--units',type=int,default=4); p.add_argument('--budget-seconds',type=int,default=20)
    p.add_argument('--verify-only',action='store_true'); p.add_argument('--readback',action='store_true')
    a=vars(p.parse_args()); verify=a.pop('verify_only'); readback=a.pop('readback')
    if verify:
        a.pop('units'); result=validate_prefix(**a,readback=readback)
    else:
        require(not readback,'readback flag requires verify-only'); result=advance(**a)
        result={k:v for k,v in result.items() if k!='target_after'}
    print(d.encoded(result).decode(),end='')


if __name__=='__main__': main()
