"""Bounded loader-visible ELF relocation-table checks, without relocation.

Only x86-64 little-endian ELF64 RELA is decoded. This does not resolve a
symbol, apply a relocation, authenticate a loader, or authorize execution.
An external wall-clock supervisor is required; metadata I/O is logical.
"""
from collections import Counter
import hashlib
import struct
from pathlib import Path

from . import local_information_gpu_loader_closure as loader
from . import local_information_gpu_final_layout as layout

r = layout.r
MAX_TOTAL = 8 * 1024**2
MAX_FILE = 2 * 1024**2
MAX_RELOCS = 65536
MAX_SYMBOLS = 32768
INTERPRETER = b"/lib64/ld-linux-x86-64.so.2\0"
WIDTH = {1: 8, 2: 4, 6: 8, 7: 8, 8: 8, 10: 4, 11: 4,
         16: 8, 17: 8, 18: 8, 37: 8}


class Budget:
    def __init__(self, limit=MAX_TOTAL):
        r.require(type(limit) is int and 0 < limit <= MAX_TOTAL, "metadata budget")
        self.limit, self.used = limit, 0

    def charge(self, n):
        r.require(type(n) is int and 0 <= n <= self.limit-self.used, "aggregate metadata cap")
        self.used += n


class Reader(loader.elf.Reader):
    def __init__(self, f, size, budget):
        super().__init__(f, size)
        self.budget = budget

    def read(self, offset, size):
        r.require(0 <= size <= MAX_FILE-self.count, "file metadata cap")
        self.budget.charge(size)
        return super().read(offset, size)


def headers(rd):
    h = struct.unpack("<16sHHIQQQIHHHHHH", rd.read(0, 64))
    r.require(h[0][:7] == b"\x7fELF\x02\x01\x01" and h[1] in (2, 3)
              and h[2:4] == (62, 1) and h[8:10] == (64, 56)
              and 0 < h[10] <= 128, "ELF program header")
    ph = list(struct.iter_unpack("<IIQQQQQQ", rd.read(h[5], 56*h[10])))
    loads = [p for p in ph if p[0] == 1]
    r.require(bool(loads), "missing PT_LOAD")
    for p in loads:
        _, _, off, va, _, filesz, memsz, align = p
        r.require(filesz <= memsz and off+filesz <= rd.size and va+memsz <= 1 << 64
                  and (align in (0, 1) or (align & (align-1) == 0 and off % align == va % align)),
                  "PT_LOAD bounds/alignment")
    dyn = [p for p in ph if p[0] == 2]
    r.require(len(dyn) == 1 and 0 < dyn[0][5] <= dyn[0][6] and dyn[0][5] % 16 == 0,
              "PT_DYNAMIC layout")
    r.require(file_offset(loads, dyn[0][3], dyn[0][5]) == dyn[0][2], "PT_DYNAMIC mapping")
    return h, ph, loads, dyn[0]


def file_offset(loads, address, length):
    r.require(type(length) is int and length > 0 and address+length <= 1 << 64,
              "file-backed span")
    matches = [p[2]+address-p[3] for p in loads
               if p[3] <= address and address+length <= p[3]+p[5]]
    r.require(len(matches) == 1, "unique file-backed PT_LOAD mapping")
    return matches[0]


def read_rela(rd, loads, address, size, symbols, versions, *, limit, table):
    r.require(size % 24 == 0 and size//24 <= limit, "relocation count cap")
    if not size:
        return [], b""
    raw = rd.read(file_offset(loads, address, size), size)
    rows = []
    for offset, info, _ in struct.iter_unpack("<QQq", raw):
        sym, kind = info >> 32, info & 0xffffffff
        r.require(sym < len(symbols), "relocation symbol index")
        if kind in (8, 37):
            r.require(sym == 0, "relative relocation symbol")
        if kind == 7:
            r.require(sym != 0, "jump slot symbol")
        symbol = symbols[sym]
        width = WIDTH.get(kind, 1)
        # COPY, IFUNC and other unsupported semantics receive no application credit.
        if kind != 0:
            r.require(any(p[3] <= offset and offset+width <= p[3]+p[6] for p in loads),
                      "relocation target span")
        undefined = kind != 0 and sym != 0 and symbol[3] == 0
        rows.append((kind, sym, undefined, versions[sym] & 0x7fff,
                     symbol[1] >> 4, table))
    return rows, raw


def parse(rd):
    h, ph, loads, dyn = headers(rd)
    interps = [p for p in ph if p[0] == 3]
    r.require(len(interps) <= 1, "PT_INTERP census")
    interp = "ABSENT"
    if interps:
        p = interps[0]
        r.require(1 < p[5] <= 256 and p[5] <= p[6]
                  and file_offset(loads, p[3], p[5]) == p[2], "PT_INTERP bounds")
        value = rd.read(p[2], p[5])
        r.require(value[-1:] == b"\0" and b"\0" not in value[:-1], "PT_INTERP termination")
        interp = "FIXED-X86-64-ALIAS" if value == INTERPRETER else "OTHER-UNVERIFIED"
    executable_entry = h[4] != 0 and any(p[1] & 1 and p[3] <= h[4] < p[3]+p[5] for p in loads)
    if interps:
        r.require(executable_entry, "interpreter entry outside executable segment")
    raw = rd.read(dyn[2], dyn[5])
    tags = {}
    terminated = False
    unique = {2, 6, 7, 8, 9, 11, 17, 18, 19, 20, 22, 23, 30, 35, 36, 37,
              0x6ffffff0, 0x6ffffff9, 0x6ffffffa, 0x6ffffffb}
    for tag, value in struct.iter_unpack("<qQ", raw):
        if tag == 0:
            terminated = True
            continue
        r.require(not terminated, "dynamic terminator")
        if tag in unique:
            r.require(tag not in tags, "duplicate relocation/dynamic tag")
            tags[tag] = value
    r.require(terminated, "missing dynamic terminator")
    sections = loader.elf.section_table(rd)
    sym = sections[".dynsym"]
    r.require(sym[1] == 11 and sym[9] == 24 and sym[5] % 24 == 0
              and 0 < sym[5]//24 <= MAX_SYMBOLS and tags.get(6) == sym[3]
              and tags.get(11) == 24 and file_offset(loads, sym[3], sym[5]) == sym[4],
              "dynamic symbol extent binding")
    symbols = list(struct.iter_unpack("<IBBHQQ", rd.read(sym[4], sym[5])))
    r.require(symbols[0] == (0, 0, 0, 0, 0, 0), "symbol zero")
    versions = [1] * len(symbols)
    if ".gnu.version" in sections:
        v = sections[".gnu.version"]
        r.require(v[1] == 0x6fffffff and v[5] == 2*len(symbols)
                  and v[9] == 2 and tags.get(0x6ffffff0) == v[3]
                  and file_offset(loads, v[3], v[5]) == v[4], "version extent binding")
        versions = [x[0] for x in struct.iter_unpack("<H", rd.read(v[4], v[5]))]
    else:
        r.require(0x6ffffff0 not in tags, "missing version section")
    unsupported = []
    spans = []
    tables = []
    for address, size, ent, width, name in ((7, 8, 9, 24, "RELA"),
                                             (17, 18, 19, 16, "REL"),
                                             (36, 35, 37, 8, "RELR")):
        if address in tags or size in tags:
            r.require(address in tags and size in tags and tags.get(ent) == width
                      and tags[size] % width == 0, "relocation table shape")
            if tags[size]:
                off = file_offset(loads, tags[address], tags[size])
                spans.append((off, off+tags[size]))
            if name == "RELA":
                tables.append((name, tags[address], tags[size]))
            else:
                unsupported.append(name)
    if any(k in tags for k in (2, 20, 23)):
        r.require(all(k in tags for k in (2, 20, 23)), "PLT relocation table shape")
        if tags[2]:
            off = file_offset(loads, tags[23], tags[2])
            spans.append((off, off+tags[2]))
        if tags[20] == 7:
            r.require(tags.get(9) == 24 and tags[2] % 24 == 0, "PLT RELA shape")
            tables.append(("PLT-RELA", tags[23], tags[2]))
        else:
            unsupported.append("PLT-NON-RELA")
    spans.sort()
    r.require(all(a[1] <= b[0] for a,b in zip(spans,spans[1:])), "overlapping relocation tables")
    rows, digests = [], {}
    for name, address, size in tables:
        values, payload = read_rela(rd, loads, address, size, symbols, versions,
                                    limit=MAX_RELOCS-len(rows), table=name)
        if name == "RELA" and 0x6ffffff9 in tags:
            n = tags[0x6ffffff9]
            r.require(n <= len(values) and all(x[0] == 8 for x in values[:n]), "RELACOUNT prefix")
        rows.extend(values)
        digests[name] = hashlib.sha256(payload).hexdigest()
    r.require(0x6ffffff9 not in tags or any(t[0] == "RELA" for t in tables), "orphan RELACOUNT")
    if 0x6ffffffa in tags:
        unsupported.append("RELCOUNT")
    if 22 in tags or tags.get(30, 0) & 4:
        unsupported.append("TEXTREL")
    kinds = Counter(str(x[0]) for x in rows)
    undefined = {x[1]: (x[3], x[4]) for x in rows if x[2]}
    unsupported_kinds = sorted({x[0] for x in rows if x[0] not in WIDTH and x[0] != 0})
    return {"elf_type": h[1], "load_segments": len(loads), "interpreter": interp,
            "entry_in_executable_file_segment": executable_entry,
            "dynamic_symbol_section_count": len(symbols),
            "rela_count": len(rows), "relocation_types": dict(kinds), "table_sha256": digests,
            "undefined_referenced_symbols": len(undefined),
            "versioned_undefined_referenced_symbols": sum(v[0] > 1 for v in undefined.values()),
            "unversioned_undefined_referenced_symbols": sum(v[0] <= 1 for v in undefined.values()),
            "weak_undefined_referenced_symbols": sum(v[1] == 2 for v in undefined.values()),
            "unsupported_encodings": sorted(unsupported), "unsupported_relocation_types": unsupported_kinds,
            "logical_read_bytes": rd.count,
            "relocation_applied": False, "symbol_resolution_verified": False}


def inspect(path, expected_stat, budget):
    path = Path(path)
    layout.checked_stat(expected_stat, nonexec=True)
    f, before = r.open_regular(path)
    with f:
        r.require(before == expected_stat, "staged inode/stat pin")
        result = parse(Reader(f, before["st_size"], budget))
        r.unchanged(path, f, before)
    return result


def observe(stage_root, report, expected, *, budget_limit=MAX_TOTAL):
    """Caller must first verify the pinned stage report and its journal."""
    budget = Budget(budget_limit)
    rows = []
    names = report["names"]
    r.require(type(names) is list and 0 < len(names) <= 43
              and names == sorted(set(names)) and len(report["rows"]) == len(names), "stage census")
    for name, row in zip(names, report["rows"]):
        r.require(loader.safe(name) and name in expected and row["name"] == name
                  and row["pin"] == expected[name] and row["source_and_target_sha256_verified"] is True,
                  "stage content evidence")
        result = inspect(Path(stage_root)/"flat"/name, row["target_stat"], budget)
        rows.append({"name": name, "content_sha256": row["pin"]["sha256"], **result})
    return {"schema": "E1-RELOCATION-SURFACE/1", "rows": rows,
            "observed_file_count": len(rows), "distinct_content_count": len({x["content_sha256"] for x in rows}),
            "logical_read_bytes": budget.used, "logical_read_cap": budget.limit,
            "relocation_applied": False, "symbol_resolution_verified": False,
            "actual_loader_verified": False, "abi_verified": False,
            "startup_authorized": False, "evaluation_posts": 0}
