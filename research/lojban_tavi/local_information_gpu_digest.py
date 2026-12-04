"""Bounded resumable ordinary SHA-256, Linux x86_64 OpenSSL 3 ABI only.

Trusted local checkpoint evidence, not authentication against an adversary
who can rewrite the entire chain. Only a completed digest is an exact pin.
Each invocation reads at most one chunk of the source. No model execution.
"""
import argparse
import ctypes as C
import ctypes.util
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
from contextlib import contextmanager

MAX_CHUNK = 64 * 1024 * 1024
MAX_CHECKPOINT_BYTES = 8192
MAX_CHECKPOINTS = 4096
VERSION = 'SHA256-CHUNK-CHECKPOINT/1'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Context(C.Structure):
    _fields_ = [('h', C.c_uint32 * 8), ('Nl', C.c_uint32), ('Nh', C.c_uint32),
                ('data', C.c_uint32 * 16), ('num', C.c_uint32), ('md_len', C.c_uint32)]


class Backend:
    def __init__(self):
        require(platform.system() == 'Linux' and platform.machine() == 'x86_64' and C.sizeof(C.c_void_p)==8, 'unsupported Linux x86_64 ABI')
        require(C.sizeof(Context)==112 and C.alignment(Context)==4 and Context.num.offset==104 and Context.md_len.offset==108, 'SHA256_CTX layout')
        name=C.util.find_library('crypto')
        require(name=='libcrypto.so.3','OpenSSL 3 libcrypto required')
        self.lib=C.CDLL(name)
        self.lib.OpenSSL_version_num.restype=C.c_ulong
        self.lib.OpenSSL_version.argtypes=[C.c_int]
        self.lib.OpenSSL_version.restype=C.c_char_p
        version=self.lib.OpenSSL_version_num()
        require(version>>28==3,'OpenSSL major version')
        self.identity={'abi':'linux-x86_64-openssl3-SHA256_CTX-112','version':version,'version_text':self.lib.OpenSSL_version(0).decode(),'library':name}
        for fn,args in [('SHA256_Init',[C.POINTER(Context)]),('SHA256_Update',[C.POINTER(Context),C.c_void_p,C.c_size_t]),('SHA256_Final',[C.c_void_p,C.POINTER(Context)])]:
            f=getattr(self.lib,fn); f.argtypes=args; f.restype=C.c_int
        # Runtime ABI probe: canaries around the context, independent digest,
        # state serialization across non-block-aligned boundaries.
        class Guard(C.Structure):
            _fields_=[('before',C.c_uint64),('ctx',Context),('after',C.c_uint64)]
        guard=Guard(); guard.before=guard.after=0x123456789abcdef0
        require(self.lib.SHA256_Init(C.byref(guard.ctx))==1,'ABI init')
        self.update(guard.ctx,b'x'*73)
        require(guard.before==guard.after==0x123456789abcdef0 and guard.ctx.num==9 and guard.ctx.md_len==32,'ABI guard')
        ctx=self.restore(bytes(guard.ctx).hex(),73)
        self.update(ctx,b'y'*101)
        require(self.final(ctx)==digest(b'x'*73+b'y'*101),'ABI independent fixture')

    def new(self):
        ctx=Context(); require(self.lib.SHA256_Init(C.byref(ctx))==1,'SHA init'); return ctx

    def restore(self, state, offset):
        require(isinstance(state,str) and re.fullmatch(r'[0-9a-f]{224}',state),'state encoding')
        ctx=Context.from_buffer_copy(bytes.fromhex(state))
        require(ctx.md_len==32 and ctx.num==offset%64 and ((ctx.Nh<<32)|ctx.Nl)==(offset*8)%(1<<64),'state counters')
        return ctx

    def update(self, ctx, data):
        require(self.lib.SHA256_Update(C.byref(ctx),data,len(data))==1,'SHA update')

    def final(self, ctx):
        copy=Context.from_buffer_copy(bytes(ctx)); out=(C.c_ubyte*32)()
        require(self.lib.SHA256_Final(out,C.byref(copy))==1,'SHA final'); return bytes(out).hex()


def identity(st):
    require(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'single-link regular file required')
    return {k:getattr(st,'st_'+k) for k in ('dev','ino','size','mtime_ns','ctime_ns')}


def open_regular(path):
    before=identity(path.lstat())
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        require(identity(os.fstat(fd))==before==identity(path.lstat()),'file changed during open')
        return os.fdopen(fd,'rb',buffering=0)
    except BaseException:
        os.close(fd)
        raise


def chain_of(record):
    return digest(encoded({k:v for k,v in record.items() if k!='chain'}))


def reject_ancestor_links(path):
    path=path.absolute()
    require('..' not in path.parts,'parent traversal rejected')
    for p in reversed(path.parents):
        require(stat.S_ISDIR(p.lstat().st_mode),'non-directory or symlink ancestor')
    if os.path.lexists(path):
        require(not stat.S_ISLNK(path.lstat().st_mode),'symlink rejected')
    return path


def directory_identity(st):
    require(stat.S_ISDIR(st.st_mode),'checkpoint directory required')
    return st.st_dev,st.st_ino


@contextmanager
def checked_root(root):
    before=directory_identity(root.lstat())
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        require(directory_identity(os.fstat(fd))==before,'root changed during open')
        def check():
            reject_ancestor_links(root)
            require(directory_identity(root.lstat())==before==directory_identity(os.fstat(fd)),'root identity changed')
        check()
        yield fd,check
        check()
    finally:
        os.close(fd)


def exclusive_record(fd,name,record):
    raw=encoded(record)
    require(len(raw)<=MAX_CHECKPOINT_BYTES,'checkpoint metadata limit')
    with os.fdopen(os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_NONBLOCK,0o600,dir_fd=fd),'wb') as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    os.fsync(fd)


def advance(source, checkpoint_dir, *, expected_chain, chunk_bytes=MAX_CHUNK, expected_sha256=None):
    """Process one bounded chunk; immutable numbered checkpoints, no overwrite.

    expected_chain pins the last trusted checkpoint (empty string
    means no checkpoint yet). A torn checkpoint is rejected, not skipped.
    """
    require(type(chunk_bytes) is int and 0<chunk_bytes<=MAX_CHUNK,'chunk bound')
    require(isinstance(expected_chain,str) and (expected_chain=='' or re.fullmatch(r'[0-9a-f]{64}',expected_chain)),'required chain pin')
    require(expected_sha256 is None or isinstance(expected_sha256,str) and re.fullmatch(r'[0-9a-f]{64}',expected_sha256),'expected SHA256 pin')
    source=reject_ancestor_links(Path(source)); root=reject_ancestor_links(Path(checkpoint_dir))
    source_abs=source.resolve(); root_abs=root.resolve()
    require(source_abs!=root_abs and root_abs not in source_abs.parents and source_abs not in root_abs.parents,'source/checkpoint overlap')
    identity(source.lstat())
    root.mkdir(exist_ok=True)
    require(root.is_dir() and not root.is_symlink(),'checkpoint directory')
    backend=Backend()
    with checked_root(root) as (root_fd,check_root), open_regular(source) as f:
        src=identity(os.fstat(f.fileno()))
        require(identity(source.lstat())==src,'source path identity')
        def check_source():
            check_root(); reject_ancestor_links(source)
            require(identity(os.fstat(f.fileno()))==src==identity(source.lstat()),'source identity changed')
        def check_final(value):
            if value is not None and expected_sha256 is not None and value!=expected_sha256:
                check_source()
                exclusive_record(root_fd,'failure.json',{'version':VERSION,'status':'FINAL-SHA256-PIN-MISMATCH','expected_chain':expected_chain,'expected_sha256':expected_sha256,'computed_sha256':value,'source':src})
                raise ValueError('final SHA256 pin mismatch; terminal failure recorded')
        previous=None; offset=0; index=0
        entries=[]
        for name in os.listdir(root_fd):
            require(name!='failure.json','terminal failure recorded; automatic retry prohibited')
            require(len(entries)<MAX_CHECKPOINTS,'checkpoint count limit')
            entries.append(root/name)
        for p in sorted(entries):
            require(p.name==f'{index:012d}.json' and p.is_file() and not p.is_symlink(),'checkpoint inventory')
            with open_regular(p) as checkpoint:
                meta=identity(os.fstat(checkpoint.fileno()))
                require(meta['size']<=MAX_CHECKPOINT_BYTES,'checkpoint metadata limit')
                raw=checkpoint.read(MAX_CHECKPOINT_BYTES+1)
                require(len(raw)==meta['size'] and identity(os.fstat(checkpoint.fileno()))==meta==identity(p.lstat()),'checkpoint changed during read')
            r=json.loads(raw)
            require(raw==encoded(r) and r['chain']==chain_of(r),'checkpoint integrity')
            require(r['version']==VERSION and r['backend']==backend.identity and r['source']==src and r['index']==index,'checkpoint binding')
            require(r['previous_chain']==(previous['chain'] if previous else None) and r['start']==offset,'checkpoint chain')
            require(previous is None or previous['final_sha256'] is None,'checkpoint after completion')
            require(type(r['end']) is int and offset<=r['end']<=src['size'] and r['end']-offset<=MAX_CHUNK and (r['end']>offset or src['size']==0),'checkpoint range')
            require(isinstance(r['chunk_sha256'],str) and re.fullmatch(r'[0-9a-f]{64}',r['chunk_sha256']),'chunk digest')
            ctx=backend.restore(r['state'],r['end'])
            require(r['final_sha256']==(backend.final(ctx) if r['end']==src['size'] else None),'checkpoint final digest')
            previous=r; offset=r['end']; index+=1
        require(expected_chain==(previous['chain'] if previous else ''),'external chain pin mismatch')
        check_source()
        if previous is not None and previous['final_sha256'] is not None:
            check_final(previous['final_sha256'])
            return previous
        require(index<MAX_CHECKPOINTS,'checkpoint count limit')
        ctx=backend.restore(previous['state'],offset) if previous else backend.new()
        f.seek(offset); count=min(chunk_bytes,src['size']-offset); data=f.read(count)
        require(len(data)==count,'short source read')
        backend.update(ctx,data); end=offset+count
        require(identity(os.fstat(f.fileno()))==src and identity(source.lstat())==src,'source changed during chunk')
        record={'version':VERSION,'backend':backend.identity,'source':src,'index':index,'start':offset,'end':end,
                'previous_chain':previous['chain'] if previous else None,'chunk_sha256':digest(data),'state':bytes(ctx).hex(),
                'final_sha256':backend.final(ctx) if end==src['size'] else None}
        record['chain']=chain_of(record)
        check_final(record['final_sha256'])
        require(len(encoded(record))<=MAX_CHECKPOINT_BYTES,'checkpoint metadata limit')
        # Exclusive creation rejects concurrent writers. A crash/torn file is
        # detectable on resume; never repair or silently roll back evidence.
        check_source()
        exclusive_record(root_fd,f'{index:012d}.json',record)
        check_source()
        return record


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path); p.add_argument('checkpoint_dir',type=Path)
    p.add_argument('--chunk-bytes',type=int,default=MAX_CHUNK); p.add_argument('--expected-chain',required=True)
    p.add_argument('--expected-sha256')
    a=p.parse_args(); r=advance(a.source,a.checkpoint_dir,chunk_bytes=a.chunk_bytes,expected_chain=a.expected_chain,expected_sha256=a.expected_sha256)
    print(encoded({k:v for k,v in r.items() if k!='state'}).decode(),end='')


if __name__=='__main__': main()
