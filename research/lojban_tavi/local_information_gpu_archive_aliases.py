"""Bounded official archive symlink-header evidence, not payload verification."""
import argparse
import gzip
from pathlib import Path, PurePosixPath
import tarfile

from . import local_information_gpu_archive as archive
from . import local_information_gpu_member as member
from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_kernel_copy as kernel
from . import local_information_gpu_resume as r


def scan_stream(stream, expected, *, limit=32*1024**2, member_limit=64):
    r.require(type(limit) is int and 0<limit<=32*1024**2 and type(member_limit) is int and 0<member_limit<=64,'alias budget')
    for n,p in expected.items():
        r.require(layout.NAME.fullmatch(n),'pin name'); layout.pin(p)
    bounded=member.LimitedReader(stream,limit)
    seen=set(); expected_names=set(); rows=[]; status='MEMBER-BUDGET-STOP'
    try:
        with tarfile.open(fileobj=bounded,mode='r|',bufsize=4096) as tf:
            for _ in range(member_limit):
                info=tf.next()
                if info is None: status='TAR-END-OBSERVED'; break
                r.require(archive.safe_name(info.name) and info.name not in seen and info.size>=0,'header identity')
                seen.add(info.name); n=PurePosixPath(info.name).name
                if n in expected:
                    r.require(n not in expected_names,'ambiguous historical basename'); expected_names.add(n)
                if info.issym() and n in expected:
                    target=info.linkname
                    safe=info.size==0 and layout.NAME.fullmatch(target) is not None and target!=n and target in expected
                    equal=bool(safe and expected[target]==expected[n])
                    rows.append({'alias':n,'target':target if safe else None,'status':'HEADER-PIN-CONSISTENT' if equal else 'UNVERIFIED-ALIAS','payload_verified':False})
                elif not info.isfile(): r.require(info.size==0,'nonregular payload')
                if info.size>limit-bounded.count:
                    status='BYTE-BUDGET-STOP'; break
    except member.BudgetStop: status='BYTE-BUDGET-STOP'
    except (ValueError,OSError,EOFError,tarfile.TarError): status='BLOCKED'
    return {'status':status,'members_seen':len(seen),'alias_headers':rows,'consistent_alias_count':0 if status=='BLOCKED' else sum(x['status']=='HEADER-PIN-CONSISTENT' for x in rows),'decompressed_bytes_read':bounded.count,'member_payload_hashes_computed':0,'full_inventory_verified':False}


def scan(path,checkpoints,*,final_chain,inventory,inventory_sha256,compressed_limit=16*1024**2,decompressed_limit=32*1024**2):
    path=Path(path); r.require(path.name in archive.ARCHIVES,'official archive')
    size,pin=archive.ARCHIVES[path.name]
    r.require(type(compressed_limit) is int and 0<compressed_limit<=16*1024**2,'compressed cap')
    raw=r.small(Path(inventory)); r.require(r.digest(raw)==inventory_sha256,'historical inventory pin')
    inv=r.strict_json(raw); r.require(inv['schema']=='E1-FINAL-LAYOUT/1' and layout.historical_inventory_matches(inv['expected']),'historical census')
    src=kernel.completed_source(path,Path(checkpoints),final_chain,pin,size)
    f,fp=r.open_regular(path)
    with f:
        r.require(kernel.d.identity(path.lstat())==src,'completed source stat')
        compressed=member.LimitedReader(f,compressed_limit)
        with gzip.GzipFile(fileobj=compressed,mode='rb') as stream:
            report=scan_stream(stream,inv['expected'],limit=decompressed_limit)
        r.unchanged(path,f,fp)
    return {**report,'schema':'E1-ARCHIVE-ALIAS-HEADERS/1','archive_sha256':pin,'archive_chain':final_chain,'inventory_sha256':inventory_sha256,'compressed_bytes_read':compressed.count,'compressed_limit':compressed_limit,'decompressed_limit':decompressed_limit,'archive_full_rehash_performed':False,'physical_isolation_verified':False,'startup_authorized':False,'evaluation_posts':0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','checkpoints','inventory','output'): p.add_argument('--'+k,type=Path,required=True)
    for k in ('final-chain','inventory-sha256'): p.add_argument('--'+k,required=True)
    a=p.parse_args(); r.reject_symlink_root(a.output)
    r.require(not a.output.exists() and all(not a.output.resolve().is_relative_to(s.resolve()) for s in (a.archive.parent,a.checkpoints,a.inventory.parent)),'exclusive separate output')
    result=scan(a.archive,a.checkpoints,final_chain=a.final_chain,inventory=a.inventory,inventory_sha256=a.inventory_sha256)
    from . import local_information_publication as pub
    pub.privacy_scan('aliases.json',r.encoded(result)); r.exclusive(a.output,result)
    return 2 if result['status']=='BLOCKED' else 0


if __name__=='__main__': raise SystemExit(main())
