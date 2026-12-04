"""Bounded static inspection of one CUDA 12.8 fatbin entry.

The observed entry layout is a restricted parser, not a general fatbin
specification. PTX is not SASS, and neither proves runtime compatibility.
No target code is loaded, compiled or executed. External timeout required.
"""
import argparse
import ctypes as c
import hashlib
from pathlib import Path
import re
import struct
from . import local_information_gpu_resume as r

MAX_READ = 2 * 1024**2
MAX_FRAME = 1024**2
MAX_EXPANDED = 4 * 1024**2


class Reader:
    def __init__(self, f, size):
        self.f, self.size, self.count = f, size, 0

    def read(self, offset, size):
        r.require(0 <= offset <= self.size and 0 <= size <= self.size-offset
                  and self.count+size <= MAX_READ, "bounded ELF read")
        self.f.seek(offset)
        b = self.f.read(size)
        self.count += len(b)
        r.require(len(b)==size, "short ELF read")
        return b


def section_table(rd):
    v = struct.unpack("<16sHHIQQQIHHHHHH",rd.read(0,64))
    r.require(v[0][:7]==b"\x7fELF\x02\x01\x01" and v[2]==62 and
              v[1] in (2,3) and v[11]==64 and 0<v[12]<=256 and
              0<v[13]<v[12],"restricted ELF64 header")
    rows = list(struct.iter_unpack("<IIQQQQIIQQ",rd.read(v[6],64*v[12])))
    s = rows[v[13]]
    r.require(s[1]==3 and s[5]<=65536,"section names")
    names = rd.read(s[4],s[5])
    result={}
    for a in rows:
        r.require(a[0]<len(names),"section name index")
        end=names.find(b"\0",a[0])
        r.require(end>=0,"unterminated section name")
        n=names[a[0]:end].decode("ascii")
        r.require(n not in result,"duplicate section")
        result[n]=a
    return result


def first_sm75(rd, sections):
    a=sections[".nv_fatbin"]
    r.require(a[1]==1 and a[5]>=16,"fatbin section")
    base,size=a[4],a[5]
    magic,version,header,body=struct.unpack("<IHHQ",rd.read(base,16))
    r.require(magic==0xba55ed50 and version==1 and header==16 and
              body<=size-header,"fatbin outer header")
    end=header+body
    pos=header
    for _ in range(32):
        if pos==end:
            break
        r.require(end-pos>=32,"entry header truncated")
        h=rd.read(base+pos,32)
        kind,version,head,pad=struct.unpack_from("<HHIQ",h)
        arch=struct.unpack_from("<I",h,28)[0]
        r.require(version==257 and kind in (1,2) and 32<=head<=256 and
                  0<pad<=end-pos-head,"entry layout")
        if arch==75 and kind==1:
            r.require(pad<=MAX_FRAME,"frame limit")
            return rd.read(base+pos+head,pad),size,arch
        pos+=head+pad
    raise ValueError("no supported sm75 entry in first fatbin")


def decode_frame(buf):
    r.require(buf[:4]==b"\x28\xb5\x2f\xfd" and len(buf)<=MAX_FRAME,"Zstandard frame")
    z=c.CDLL("libzstd.so.1")
    z.ZSTD_findFrameCompressedSize.argtypes=[c.c_void_p,c.c_size_t]
    z.ZSTD_findFrameCompressedSize.restype=c.c_size_t
    z.ZSTD_getFrameContentSize.argtypes=[c.c_void_p,c.c_size_t]
    z.ZSTD_getFrameContentSize.restype=c.c_ulonglong
    z.ZSTD_decompress.argtypes=[c.c_void_p,c.c_size_t,c.c_void_p,c.c_size_t]
    z.ZSTD_decompress.restype=c.c_size_t
    z.ZSTD_isError.argtypes=[c.c_size_t]
    z.ZSTD_isError.restype=c.c_uint
    n=z.ZSTD_findFrameCompressedSize(buf,len(buf))
    r.require(not z.ZSTD_isError(n) and 0<n<=len(buf) and
              len(buf)-n<=7 and not any(buf[n:]),"frame padding")
    size=z.ZSTD_getFrameContentSize(buf,n)
    r.require(0<size<=MAX_EXPANDED,"expanded limit")
    dest=c.create_string_buffer(size)
    actual=z.ZSTD_decompress(dest,size,buf,n)
    r.require(not z.ZSTD_isError(actual) and actual==size,"decompression")
    return dest.raw,n


def inspect(source):
    source=Path(source)
    f,fp=r.open_regular(source)
    with f:
        rd=Reader(f,fp["st_size"])
        sections=section_table(rd)
        buf,size,arch=first_sm75(rd,sections)
        data,n=decode_frame(buf)
        # Require actual decoded PTX directives and an entry/function body,
        # not a raw substring in an arbitrary binary.
        text=data.rstrip(b"\0").decode("utf-8","strict")
        r.require(re.search(r"(?m)^\s*\.version\s+\d+\.\d+\s*$",text) and
                  re.search(r"(?m)^\s*\.target\s+sm_75(?:\s*,[^\r\n]+)?\s*$",text) and
                  re.search(r"\.(?:entry|func)\b",text) and "{" in text and "}" in text,
                  "PTX directives/body")
        r.unchanged(source,f,fp)
    return {"schema":"E1-STATIC-PTX/1","source_bytes":fp["st_size"],
            "fatbin_bytes":size,"observed_arch_field":arch,"compressed_bytes":n,
            "expanded_bytes":len(data),"expanded_sha256":hashlib.sha256(data).hexdigest(),
            "logical_read_bytes":rd.count,"ptx_target_sm75_observed":True,
            "source_full_sha256_verified":False,"native_sass_verified":False,
            "all_kernels_verified":False,"actual_sm75_compatibility_verified":False,
            "startup_authorized":False,"evaluation_posts":0}


def inspect_pinned(source, checkpoints, *, expected_chain, expected_sha256, size):
    """Bind the small static probe to an existing completed digest, without a payload rehash."""
    from . import local_information_gpu_digest as d
    source, checkpoints = Path(source), Path(checkpoints)
    r.require(type(size) is int and size > 0 and r.HEX.fullmatch(expected_chain)
              and r.HEX.fullmatch(expected_sha256), "completed digest pins")
    r.reject_symlink_root(checkpoints)
    entries = sorted(checkpoints.iterdir())
    r.require(0 < len(entries) <= d.MAX_CHECKPOINTS, "checkpoint census")
    last = r.strict_json(r.small(entries[-1]))
    r.require(last["chain"] == expected_chain and d.chain_of(last) == expected_chain
              and last["end"] == size and last["final_sha256"] == expected_sha256,
              "completed checkpoint required")
    f, fp = r.open_regular(source)
    with f:
        r.require(fp["st_size"] == size and d.identity(source.lstat()) == last["source"],
                  "source binding")
        actual = d.advance(source, checkpoints, expected_chain=expected_chain,
                           chunk_bytes=1, expected_sha256=expected_sha256)
        r.require(actual == last, "completed chain validation")
        value = inspect(source)
        r.unchanged(source, f, fp)
        r.require(d.identity(source.lstat()) == last["source"], "source changed")
    value.update(source_full_sha256_verified=True, source_sha256=expected_sha256,
                 completed_chain=expected_chain, source_full_rehash_performed=False)
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--checkpoints",type=Path)
    p.add_argument("--expected-chain")
    p.add_argument("--expected-sha256")
    p.add_argument("--size",type=int)
    a=p.parse_args()
    r.reject_symlink_root(a.output)
    r.require(not a.output.exists(),"exclusive output")
    r.require(a.checkpoints is None or not a.output.resolve().is_relative_to(a.checkpoints.resolve()),
              "output outside checkpoint directory")
    try:
        pins=(a.checkpoints,a.expected_chain,a.expected_sha256,a.size)
        r.require(all(x is None for x in pins) or all(x is not None for x in pins),
                  "all completed digest parameters required")
        value=inspect(a.source) if a.checkpoints is None else inspect_pinned(
            a.source,a.checkpoints,expected_chain=a.expected_chain,
            expected_sha256=a.expected_sha256,size=a.size)
    except Exception as exc:
        r.exclusive(a.output,{"status":"BLOCKED","failure_type":type(exc).__name__,
                              "startup_authorized":False,"evaluation_posts":0})
        return 2
    r.exclusive(a.output,value)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
