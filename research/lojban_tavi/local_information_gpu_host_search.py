"""Read-only observations of modern glibc cache and fixed host aliases.

No loader invocation or search precedence inference. Cache flags and hwcaps
are opaque observations, not proof of eligibility.
"""
import hashlib
import os
from pathlib import Path
import stat
import struct
from . import local_information_gpu_loader_closure as loader
from . import local_information_gpu_resume as r

CACHE=Path("/etc/ld.so.cache")
MAX_CACHE=4*1024**2
MAX_ENTRIES=32768
MAX_ELF_READ=8*1024**2
MAGIC=b"glibc-ld.so.cache1.1"


def parse_cache(raw):
    r.require(type(raw) is bytes and 48<=len(raw)<=MAX_CACHE,"cache size")
    r.require(raw.startswith(MAGIC),"unsupported cache format")
    count,length=struct.unpack_from("<II",raw,20)
    r.require(count<=MAX_ENTRIES,"cache census")
    start=48+24*count
    end=start+length
    r.require(start<=end<=len(raw),"cache string bounds")
    # Only native little endian modern caches (zero = legacy unspecified).
    r.require(raw[28] in (0,2),"cache endian/flags")
    def string(offset):
        r.require(start<=offset<end,"cache string offset")
        stop=raw.find(b"\0",offset,min(end,offset+4097))
        r.require(stop>=0,"cache string termination")
        return raw[offset:stop].decode("ascii","strict")
    rows=[]
    for flags,key,value,osversion,hwcap in struct.iter_unpack("<iIIIQ",raw[48:start]):
        name,path=string(key),string(value)
        if name in loader.HOST_NAMES:
            rows.append((name,path,flags,osversion,hwcap))
    return rows


def snapshot(path):
    s=path.lstat()
    return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_mode","st_size","st_nlink","st_mtime_ns","st_ctime_ns"))


def stat_matches(path, expected_stat):
    keys=("dev","ino","mode","size","nlink","mtime_ns","ctime_ns")
    expected={k.removeprefix("st_"):v for k,v in expected_stat.items()}
    return dict(zip(keys,snapshot(path)))==expected and path.resolve(strict=True)==path


def alias_observation(alias, canonical, expected_stat):
    """Only exact fixed spelling or canonical target; no arbitrary cache path."""
    alias,canonical=Path(alias),Path(canonical)
    name=loader.HOST_STANDARD.get(canonical,"libcuda.so.1")
    allowed={canonical,canonical.parent/name}
    if canonical in loader.HOST_STANDARD:
        allowed.add(Path("/lib/x86_64-linux-gnu")/name)
        if name=="ld-linux-x86-64.so.2":
            allowed.add(Path("/lib64")/name)
    r.require(canonical==loader.SYSTEM_PROVIDER or canonical in loader.HOST_STANDARD,"host target allowlist")
    if alias not in allowed:
        return "OUTSIDE-FIXED-ALIAS-POLICY"
    try:
        before=snapshot(alias)
        if alias.resolve(strict=True)!=canonical:
            return "ALIAS-TARGET-MISMATCH"
        r.require(stat_matches(canonical,expected_stat),"canonical stat pin")
        r.require(snapshot(alias)==before and alias.resolve(strict=True)==canonical
                  and stat_matches(canonical,expected_stat),"alias continuity")
        return "PINNED-CANONICAL-ALIAS"
    except (OSError,ValueError):
        return "UNVERIFIED-ALIAS"


def observe(inventory_path, *, inventory_sha256):
    """Bind cache observations to an externally pinned existing private inventory."""
    raw=r.small(Path(inventory_path))
    r.require(r.digest(raw)==inventory_sha256,"inventory pin")
    spec=r.strict_json(raw)
    candidates=spec["candidates"]
    r.require(type(candidates) is dict and len(candidates)<=loader.MAX_NODES,"inventory census")
    r.require(set(spec["expected_pins"])==set(candidates),"inventory pin census")
    hosts={}
    total=0
    for i,row in candidates.items():
        if row["system"] is not True:
            continue
        p=Path(row["path"])
        r.require(loader.safe(i) and (p==loader.SYSTEM_PROVIDER or p in loader.HOST_STANDARD),"host inventory")
        name=loader.HOST_STANDARD.get(p,"libcuda.so.1")
        r.require(name not in hosts and row["expected_stat"] is not None,"host census/stat")
        r.require(total+loader.elf.MAX_READ<=MAX_ELF_READ,"aggregate ELF budget")
        o=loader.inspect(p,system=True,expected_stat=row["expected_stat"])
        total+=o["logical_read_bytes"]
        r.require(o["metadata_sha256"]==spec["expected_pins"][i],"host metadata pin")
        hosts[name]=(i,p,row["expected_stat"])
    r.require(set(hosts)==loader.HOST_NAMES,"exact host census")
    f,fp=r.open_regular(CACHE)
    with f:
        r.require(fp["st_size"]<=MAX_CACHE,"cache cap")
        cache=f.read(MAX_CACHE+1)
        r.unchanged(CACHE,f,fp)
        r.require(len(cache)==fp["st_size"],"cache continuity")
    rows=parse_cache(cache)
    result=[]
    for name,(i,p,expected) in sorted(hosts.items()):
        entries=[row for row in rows if row[0]==name]
        # Do not repeatedly parse ELF for an unbounded cache census.
        r.require(len(entries)<=16,"per-name cache cap")
        records=[]
        for _,alias,flags,osversion,hwcap in entries:
            records.append({"alias_status":alias_observation(alias,p,expected),
                            "flags":flags,"osversion":osversion,"hwcap":hwcap})
        result.append({"name":name,"provider_id":i,"cache_entry_count":len(entries),
                       "entries":records,"ambiguity":"MULTIPLE-CACHE-ENTRIES" if len(entries)>1 else "NO-MULTIPLE-ENTRIES-OBSERVED",
                       "hwcaps_policy":"UNKNOWN","precedence":"UNKNOWN"})
    i,p,expected=hosts["ld-linux-x86-64.so.2"]
    interpreter=alias_observation(Path("/lib64/ld-linux-x86-64.so.2"),p,expected)
    r.require(all(stat_matches(p,expected) for _,p,expected in hosts.values()),"host changed after observation")
    r.require(r.fingerprint(CACHE.lstat())==fp,"cache changed after observation")
    return {"schema":"E1-HOST-SEARCH-OBSERVATION/1","inventory_sha256":inventory_sha256,
            "cache_sha256":hashlib.sha256(cache).hexdigest(),"cache_bytes":len(cache),
            "elf_logical_read_bytes":total,"elf_read_cap":MAX_ELF_READ,
            "interpreter":{"provider_id":i,"alias_status":interpreter,"canonical_stat_matched":True},
            "providers":result,"actual_loader_verified":False,"search_precedence_verified":False,
            "fallback_credit":False,"abi_verified":False,"startup_authorized":False,"evaluation_posts":0}
