"""Bounded, non-extracting tar/gzip prefix observations for E1.

Local member bytes are not official provenance until the entire compressed
archive is independently pinned and the source identity is bound to that proof.
No archive extraction, loader execution, startup or requests. Trusted local
custody and an external deadline remain required.
"""
import argparse
import gzip
import hashlib
from pathlib import Path, PurePosixPath
import re
import tarfile

from . import local_information_gpu_resume as resume

ARCHIVES = {
    "llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz": (220356732, "0b21de91989e04e7cca05a320b1c075046ce427b59256ba51038df61e52bd5fe"),
    "cudart-llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz": (594377009, "b8fd3ce0bf1a3f437bcd2b2df81e635828d58f3c9f0606faddbe813d56589590"),
}
MIB = 1024 * 1024
MAX_COMPRESSED = 16 * MIB
MAX_DECOMPRESSED = 32 * MIB
MAX_MEMBERS = 64


class BudgetStop(Exception):
    pass


class BoundedReader:
    def __init__(self, source, limit):
        self.source = source
        self.limit = limit
        self.count = 0

    def read(self, n=-1):
        if n == 0:
            return b""
        if self.count >= self.limit:
            raise BudgetStop("byte budget")
        remaining = self.limit - self.count
        if n < 0 or n > remaining:
            raise BudgetStop("byte budget before read")
        raw = self.source.read(n)
        self.count += len(raw)
        return raw


def safe_name(name):
    p = PurePosixPath(name)
    return (isinstance(name, str) and 0 < len(name) <= 512 and bool(p.parts) and
            not p.is_absolute() and ".." not in p.parts and
            not any(c in name for c in ("\\", ":")) and
            all(re.fullmatch(r"[A-Za-z0-9_.+\-]+", part) for part in p.parts))


def scan_prefix(path, *, expected_size, expected_sha256,
                compressed_limit=4*MIB, decompressed_limit=8*MIB, member_limit=16):
    resume.require(type(expected_size) is int and expected_size > 0 and
                   isinstance(expected_sha256, str) and resume.HEX.fullmatch(expected_sha256),
                   "archive pin")
    for value, maximum in ((compressed_limit, MAX_COMPRESSED),
                           (decompressed_limit, MAX_DECOMPRESSED), (member_limit, MAX_MEMBERS)):
        resume.require(type(value) is int and 0 < value <= maximum, "scan budget")
    path = Path(path)
    f, fp = resume.open_regular(path)
    result = {"schema": "E1-ARCHIVE-PREFIX/1", "expected_archive_sha256": expected_sha256,
              "expected_archive_bytes": expected_size, "source_stat": fp,
              "compressed_limit": compressed_limit, "decompressed_limit": decompressed_limit,
              "member_limit": member_limit, "members": [], "archive_sha256_verified": False,
              "official_member_provenance": None, "full_inventory_verified": False,
              "startup_authorized": False, "evaluation_posts": 0}
    seen = set()
    with f:
        resume.require(fp["st_size"] == expected_size, "archive size mismatch")
        compressed = BoundedReader(f, compressed_limit)
        with gzip.GzipFile(fileobj=compressed, mode="rb") as gz:
            decompressed = BoundedReader(gz, decompressed_limit)
            try:
                with tarfile.open(fileobj=decompressed, mode="r|", bufsize=4096) as tar:
                    for _ in range(member_limit):
                        member = tar.next()
                        if member is None:
                            result["status"] = "TAR-END-OBSERVED-NOT-FULL-ARCHIVE-PROOF"
                            break
                        resume.require(safe_name(member.name), "unsafe member name")
                        name = PurePosixPath(member.name).as_posix()
                        resume.require(name not in seen, "duplicate member name")
                        seen.add(name)
                        resume.require(type(member.size) is int and member.size >= 0, "member size")
                        row = {"name": name, "bytes": member.size, "sha256": None,
                               "kind": "regular" if member.isfile() else
                                       "directory" if member.isdir() else
                                       "link" if member.issym() or member.islnk() else "other"}
                        result["members"].append(row)
                        if not member.isfile():
                            # No dereferencing or extraction of links.
                            continue
                        if member.size > decompressed_limit - decompressed.count:
                            raise BudgetStop("member does not fit remaining budget")
                        h = hashlib.sha256()
                        remaining = member.size
                        stream = tar.extractfile(member)
                        resume.require(stream is not None, "missing member bytes")
                        with stream:
                            while remaining:
                                b = stream.read(min(remaining, 1024*1024))
                                resume.require(bool(b), "truncated member")
                                h.update(b)
                                remaining -= len(b)
                        row["sha256"] = h.hexdigest()
                    else:
                        result["status"] = "MEMBER-BUDGET-STOP"
            except BudgetStop:
                result["status"] = "BYTE-BUDGET-STOP"
            except (ValueError, OSError, EOFError, tarfile.TarError) as exc:
                result["status"] = "BLOCKED"
                result["failure_type"] = type(exc).__name__
            result["compressed_bytes_read"] = compressed.count
            result["decompressed_bytes_read"] = decompressed.count
        resume.unchanged(path, f, fp)
    return result


def bind_prefix(path, scan_record, *, scan_pin, digest_root, final_chain,
                final_index, expected_size, expected_sha256):
    """Bind observed complete members to a verified compressed archive.

    Requires separately retained pins and trusted local custody of both
    observations. Validates the completed digest chain without source reads;
    never advances an incomplete digest. Not a full member inventory.
    """
    from . import local_information_gpu_digest as digest

    resume.require(type(final_index) is int and 0 <= final_index < digest.MAX_CHECKPOINTS,
                   "final index")
    resume.require(isinstance(scan_pin, str) and resume.HEX.fullmatch(scan_pin) and
                   isinstance(final_chain, str) and resume.HEX.fullmatch(final_chain), "evidence pins")
    raw = resume.small(Path(scan_record))
    resume.require(resume.digest(raw) == scan_pin, "scan record pin")
    scan = resume.strict_json(raw)
    resume.require(scan["schema"] == "E1-ARCHIVE-PREFIX/1" and
                   scan["expected_archive_bytes"] == expected_size and
                   scan["expected_archive_sha256"] == expected_sha256 and
                   scan["status"] in ("BYTE-BUDGET-STOP", "MEMBER-BUDGET-STOP",
                                      "TAR-END-OBSERVED-NOT-FULL-ARCHIVE-PROOF"), "scan binding")
    last = resume.strict_json(resume.small(Path(digest_root).joinpath(f"{final_index:012d}.json")))
    resume.require(last["index"] == final_index and last["chain"] == final_chain and
                   digest.chain_of(last) == final_chain and last["end"] == expected_size and
                   last["final_sha256"] == expected_sha256, "completed digest required")
    f, fp = resume.open_regular(Path(path))
    with f:
        resume.require(fp == scan["source_stat"] and fp["st_size"] == expected_size,
                       "archive changed since scan")
        # A validated final checkpoint with the external chain pin is required
        # above. advance returns it without reading another source chunk.
        got = digest.advance(path, digest_root, expected_chain=final_chain,
                             chunk_bytes=1, expected_sha256=expected_sha256)
        resume.require(got == last and got["final_sha256"] == expected_sha256,
                       "completed chain mismatch")
        resume.unchanged(Path(path), f, fp)
    members = []
    names = set()
    resume.require(type(scan["members"]) is list and len(scan["members"]) <= MAX_MEMBERS,
                   "member census")
    for row in scan["members"]:
        resume.require(safe_name(row["name"]) and row["name"] not in names,
                       "member identity")
        names.add(row["name"])
        if row["kind"] == "regular" and row["sha256"] is not None:
            resume.require(type(row["bytes"]) is int and row["bytes"] >= 0 and
                           resume.HEX.fullmatch(row["sha256"]), "member digest")
            members.append(row)
    return {"schema": "E1-ARCHIVE-PREFIX-BINDING/1", "archive_sha256": expected_sha256,
            "archive_bytes": expected_size, "scan_record_sha256": scan_pin,
            "final_chain": final_chain, "verified_members": members,
            "archive_sha256_verified": True, "official_member_provenance": "PINNED-ARCHIVE-PREFIX-TRUSTED-LOCAL",
            "full_inventory_verified": False, "physical_isolation_verified": False,
            "startup_authorized": False, "evaluation_posts": 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--compressed-limit", type=int, default=4*MIB)
    p.add_argument("--decompressed-limit", type=int, default=8*MIB)
    p.add_argument("--member-limit", type=int, default=16)
    p.add_argument("--bind-scan", type=Path)
    p.add_argument("--scan-pin")
    p.add_argument("--digest-root", type=Path)
    p.add_argument("--final-chain")
    p.add_argument("--final-index", type=int)
    a = p.parse_args()
    resume.require(a.archive.name in ARCHIVES, "unknown official archive")
    resume.reject_symlink_root(a.output)
    resume.require(not a.output.exists() and a.output.resolve() != a.archive.resolve(),
                   "exclusive evidence output")
    size, pin = ARCHIVES[a.archive.name]
    if a.bind_scan is not None:
        result = bind_prefix(a.archive, a.bind_scan, scan_pin=a.scan_pin,
                             digest_root=a.digest_root, final_chain=a.final_chain,
                             final_index=a.final_index, expected_size=size, expected_sha256=pin)
    else:
        resume.require(all(v is None for v in (a.scan_pin, a.digest_root, a.final_chain, a.final_index)),
                       "incomplete binding arguments")
        result = scan_prefix(a.archive, expected_size=size, expected_sha256=pin,
                             compressed_limit=a.compressed_limit,
                             decompressed_limit=a.decompressed_limit, member_limit=a.member_limit)
    resume.exclusive(a.output, result)
    print(resume.encoded({k: v for k, v in result.items() if k != "source_stat"}).decode(), end="")
    return 2 if result.get("status") == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
