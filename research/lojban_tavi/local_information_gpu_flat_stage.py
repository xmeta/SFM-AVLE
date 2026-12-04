"""Finite independent flat placement of selected small pinned files.

Fresh root only; no continuation after failure. Full file source and target
SHA-256 for selected files, not physical block independence or full runtime.
Run under an external wall-clock supervisor. No target executable is run.
"""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import time
from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_offline_gate as gate
from . import local_information_gpu_kernel_prefix as prefix
from . import local_information_gpu_digest as d

r=layout.r
UNIT=1048576
CAP=8*UNIT
MAX_FILE=2*UNIT


def selected(inv,names,limit):
    r.require(inv['schema']=='E1-FINAL-LAYOUT/1' and layout.historical_inventory_matches(inv['expected']),'historical inventory')
    r.require(type(names) is list and 0<len(names)<=43 and len(set(names))==len(names),'selection')
    r.require(type(limit) is int and 0<limit<=CAP,'payload cap')
    for name in names:
        r.require(layout.NAME.fullmatch(name) and name in inv['expected'],'historical name')
        layout.pin(inv['expected'][name]);r.require(0<inv['expected'][name]['bytes']<=MAX_FILE,'file cap')
    total=sum(inv['expected'][n]['bytes'] for n in names)
    r.require(total<=limit,'payload budget')
    return total


def file_stat(st):
    return layout.checked_stat({k:getattr(st,k) for k in ('st_dev','st_ino','st_size','st_mode','st_nlink','st_mtime_ns','st_ctime_ns')})


def owned_private(st):
    r.require(st.st_uid==os.geteuid() and st.st_mode&0o077==0,'private ownership/mode')


def census(fd,limit):
    names=set()
    with os.scandir(fd) as entries:
        for entry in entries:
            names.add(entry.name);r.require(len(names)<=limit,'directory census cap')
    return names


def protected_dirs(inv):
    entries=list(inv['candidates'].values())
    if inv.get('model') is not None:entries.append(inv['model'])
    return [q for entry in entries if entry is not None for q in (Path(entry['path']).resolve().parent,Path(entry['evidence']['path']).resolve().parent)]


def hash_fd(fd,n,deadline):
    h=hashlib.sha256();offset=0
    while offset<n:
        deadline();data=os.pread(fd,min(UNIT,n-offset),offset)
        r.require(bool(data),'short read');offset+=len(data);h.update(data)
    return h.hexdigest()


def stage(inventory,inventory_sha256,root,names,*,payload_limit=4*UNIT,budget_seconds=20):
    r.require(type(budget_seconds) is int and 1<=budget_seconds<=20,'deadline cap')
    inv,_=gate.pinned_record(Path(inventory),inventory_sha256)
    names=sorted(names);total=selected(inv,names,payload_limit)
    root=d.reject_ancestor_links(Path(root));r.require(not os.path.lexists(root),'fresh root required')
    protected=[Path(inventory).resolve().parent]+protected_dirs(inv)
    r.require(all(not root.is_relative_to(p) and not p.is_relative_to(root) for p in protected),'separate output root')
    start=time.monotonic()
    def deadline():r.require(time.monotonic()-start<budget_seconds,'cooperative deadline')
    # Same conservative memory reserve as prefix; whole selected allocation plus disk reserve.
    prefix.check_capacity(root.parent,min(total,4*UNIT))
    v=os.statvfs(root.parent);r.require(v.f_bavail*v.f_frsize>=512*UNIT+total,'storage capacity')
    root.mkdir(mode=0o700,exist_ok=False);flat=root/'flat';ev=root/'evidence';flat.mkdir(mode=0o700);ev.mkdir(mode=0o700)
    rows=[];chain=inventory_sha256;seen=set();index=0
    with d.checked_root(root) as (rf,rc),d.checked_root(flat) as (ff,fc),d.checked_root(ev) as (ef,ec):
        for fd in (rf,ff,ef):owned_private(os.fstat(fd))
        def check():rc();fc();ec();deadline()
        try:
            for index,name in enumerate(names):
                check();pin=inv['expected'][name];n=pin['bytes'];candidate=layout.candidate(name,pin,inv['candidates'][name]);src=candidate['path'];fp=candidate['stat']
                r.require(d.reject_ancestor_links(src)==src,'canonical source')
                intent={'name':name,'pin':pin,'source_stat':fp,'index':index,'previous_chain':chain}
                r.exclusive(ev/f'{index:03d}-intent.json',intent)
                with d.open_regular(src) as source:
                    r.require(file_stat(os.fstat(source.fileno()))==fp,'source stat')
                    fd=os.open(name,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_NONBLOCK,0o600,dir_fd=ff)
                    try:
                        owned_private(os.fstat(fd))
                        initial=file_stat(os.fstat(fd));r.require(initial['st_size']==0 and initial['st_mode']&0o111==0 and layout.inode(initial)!=layout.inode(fp) and layout.inode(initial) not in seen,'new inode')
                        offset=0
                        while offset<n:
                            check();count=min(UNIT,n-offset)
                            r.require(os.copy_file_range(source.fileno(),fd,count,offset_src=offset,offset_dst=offset)==count,'short kernel transfer');offset+=count
                        os.fsync(fd);check()
                        r.require(hash_fd(source.fileno(),n,deadline)==pin['sha256'] and hash_fd(fd,n,deadline)==pin['sha256'],'whole-file pin mismatch')
                        after=file_stat(os.fstat(fd));layout.checked_stat(after,nonexec=True)
                        owned_private(os.fstat(fd))
                        r.require(layout.inode(after)==layout.inode(initial) and after['st_size']==n and after==file_stat((flat/name).lstat()) and fp==file_stat(os.fstat(source.fileno()))==file_stat(src.lstat()),'stat continuity')
                    finally:os.close(fd)
                seen.add(layout.inode(after));check()
                row={'name':name,'pin':pin,'source_stat':fp,'target_stat':after,'intent_sha256':r.digest(r.encoded(intent)),'previous_chain':chain,'logical_io_bytes':4*n,'source_and_target_sha256_verified':True}
                row['chain']=d.chain_of(row);r.exclusive(ev/f'{index:03d}-commit.json',row);chain=row['chain'];rows.append(row)
            check();os.fsync(ff);os.fsync(ef);os.fsync(rf)
            report={'schema':'E1-PARTIAL-FLAT-STAGE/1','inventory_sha256':inventory_sha256,'names':names,'payload_limit':payload_limit,'payload_bytes':total,'logical_io_bytes':4*total,'rows':rows,'chain':chain,'full_flat_isolation_verified':False,'physical_block_independence_verified':False,'startup_authorized':False,'evaluation_posts':0}
            r.exclusive(ev/'report.json',report);os.fsync(ef);return report
        except BaseException as exc:
            # Failure is terminal for this root; even a kill leaves an incomplete intent.
            r.exclusive(ev/'failure.json',{'schema':'E1-PARTIAL-FLAT-FAILURE/1','index':index,'error_type':type(exc).__name__,'confirmed_count':len(rows),'chain':chain,'automatic_retry':False,'startup_authorized':False});raise


def validate_stage(inventory,inventory_sha256,root,expected_report_sha256):
    inv,_=gate.pinned_record(Path(inventory),inventory_sha256)
    root=d.reject_ancestor_links(Path(root));flat=root/'flat';ev=root/'evidence'
    report,_=gate.pinned_record(ev/'report.json',expected_report_sha256)
    r.require(report['schema']=='E1-PARTIAL-FLAT-STAGE/1' and report['inventory_sha256']==inventory_sha256 and report['full_flat_isolation_verified'] is False and report['physical_block_independence_verified'] is False and report['startup_authorized'] is False and report['evaluation_posts']==0,'report boundary')
    names=report['names'];total=selected(inv,names,report['payload_limit']);r.require(names==sorted(names) and total==report['payload_bytes'] and report['logical_io_bytes']==4*total,'report totals')
    r.require(len(report['rows'])==len(names),'row census')
    chain=inventory_sha256;seen=set()
    with d.checked_root(root) as (rf,rc),d.checked_root(flat) as (ff,fc),d.checked_root(ev) as (ef,ec):
        for fd in (rf,ff,ef):owned_private(os.fstat(fd))
        r.require(census(rf,2)=={'flat','evidence'} and census(ff,len(names))==set(names),'flat census')
        r.require(census(ef,2*len(names)+1)=={'report.json'}|{f'{i:03d}-{kind}.json' for i in range(len(names)) for kind in ('intent','commit')},'evidence census')
        for i,name in enumerate(names):
            rc();fc();ec();pin=inv['expected'][name];row=report['rows'][i]
            intent,_=gate.pinned_record(ev/f'{i:03d}-intent.json',row['intent_sha256'])
            commit,_=gate.pinned_record(ev/f'{i:03d}-commit.json',r.digest(r.encoded(row)))
            candidate=layout.candidate(name,pin,inv['candidates'][name]);fp=candidate['stat'];target=layout.snapshot(flat/name);layout.checked_stat(target,nonexec=True)
            owned_private((flat/name).lstat());r.require(layout.snapshot(flat/name)==target,'target ownership continuity')
            r.require(intent=={'name':name,'pin':pin,'source_stat':fp,'index':i,'previous_chain':chain} and commit==row,'intent/commit binding')
            r.require(row=={'name':name,'pin':pin,'source_stat':fp,'target_stat':target,'intent_sha256':r.digest(r.encoded(intent)),'previous_chain':chain,'logical_io_bytes':4*pin['bytes'],'source_and_target_sha256_verified':True,'chain':d.chain_of(row)},'commit continuity')
            r.require(layout.inode(target)!=layout.inode(fp) and layout.inode(target) not in seen and target['st_size']==pin['bytes'],'independent inode');seen.add(layout.inode(target));chain=row['chain']
        r.require(chain==report['chain'],'final chain');rc();fc();ec()
    return {'schema':'E1-PARTIAL-FLAT-VALIDATION/1','inventory_sha256':inventory_sha256,'report_sha256':expected_report_sha256,'verified_names':names,'verified_count':len(names),'verified_bytes':total,'remaining_runtime_bytes':sum(v['bytes'] for v in inv['expected'].values())-total,'chain':chain,'historical_whole_file_target_sha256_verified':True,'current_stat_continuity_verified':True,'private_owner_mode_verified':True,'current_payload_rehashed':False,'full_flat_isolation_verified':False,'physical_block_independence_verified':False,'startup_authorized':False,'evaluation_posts':0}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inventory',type=Path,required=True);p.add_argument('--inventory-sha256',required=True);p.add_argument('--root',type=Path,required=True);p.add_argument('--name',action='append');p.add_argument('--payload-limit',type=int,default=4*UNIT);p.add_argument('--verify-report-sha256');a=p.parse_args()
    if a.verify_report_sha256:
        result=validate_stage(a.inventory,a.inventory_sha256,a.root,a.verify_report_sha256)
    else:
        report=stage(a.inventory,a.inventory_sha256,a.root,a.name,payload_limit=a.payload_limit);result=validate_stage(a.inventory,a.inventory_sha256,a.root,r.digest(r.encoded(report)))
    from . import local_information_publication as pub
    pub.privacy_scan('partial-flat.json',r.encoded(result));print(r.encoded(result).decode(),end='');return 0


if __name__=='__main__':raise SystemExit(main())
