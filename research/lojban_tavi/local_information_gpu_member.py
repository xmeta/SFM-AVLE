"""Bounded first regular gzip/tar member proof against a completed archive pin.

No extraction to disk, target execution or startup. Trusted local checkpoint
custody and external wall-clock supervisor required. This proves at most one
member, not the remaining archive inventory or loader identity.
"""
import argparse
import gzip
import hashlib
from pathlib import Path, PurePosixPath
import tarfile

from . import local_information_gpu_digest as d
from . import local_information_gpu_resume as r

MIB = 1024 * 1024
MAX_COMPRESSED = 128 * MIB
MAX_DECOMPRESSED = 128 * MIB
CHUNK = MIB


class BudgetStop(Exception):
    pass


class LimitedReader:
    def __init__(self, stream, cap):
        self.stream, self.cap, self.count = stream, cap, 0

    def read(self, n=-1):
        if n < 0 or n > self.cap - self.count:
            raise BudgetStop("logical byte limit")
        b = self.stream.read(n)
        self.count += len(b)
        return b


def first_member(archive, checkpoints, *, archive_bytes, archive_sha256, final_chain,
                 final_index, member_name, member_bytes, member_sha256,
                 compressed_limit=MAX_COMPRESSED, decompressed_limit=MAX_DECOMPRESSED):
    for value, cap in ((compressed_limit, MAX_COMPRESSED), (decompressed_limit, MAX_DECOMPRESSED)):
        r.require(type(value) is int and 0 < value <= cap, "scan cap")
    for pin in (archive_sha256, member_sha256, final_chain):
        r.require(isinstance(pin, str) and r.HEX.fullmatch(pin), "external pin")
    r.require(type(final_index) is int and 0 <= final_index < d.MAX_CHECKPOINTS, "checkpoint index")
    r.require(type(archive_bytes) is int and archive_bytes > 0 and
              type(member_bytes) is int and 0 < member_bytes <= decompressed_limit, "size pin")
    name = PurePosixPath(member_name)
    r.require(len(name.parts) == 2 and all(r.NAME.fullmatch(x) or
              (i == 0 and x.startswith("cudart-llama-") and
               all(c.isalnum() or c in "-._" for c in x))
              for i, x in enumerate(name.parts)) and str(name) == member_name, "member name")
    archive, checkpoints = Path(archive), Path(checkpoints)
    last = r.strict_json(r.small(checkpoints / f"{final_index:012d}.json"))
    r.require(last["index"] == final_index and last["chain"] == final_chain and
              d.chain_of(last) == final_chain and last["end"] == archive_bytes and
              last["final_sha256"] == archive_sha256, "complete archive chain required")
    f, fp = r.open_regular(archive)
    with f:
        r.require(fp["st_size"] == archive_bytes, "archive size")
        got = d.advance(archive, checkpoints, expected_chain=final_chain,
                        chunk_bytes=1, expected_sha256=archive_sha256)
        r.require(got == last and d.identity(archive.lstat()) == last["source"], "archive binding")
        r.unchanged(archive, f, fp)
        compressed = LimitedReader(f, compressed_limit)
        count = 0
        result = {"schema": "E1-FIRST-ARCHIVE-MEMBER/1", "archive_sha256": archive_sha256,
                  "archive_bytes": archive_bytes, "archive_final_chain": final_chain,
                  "member_name": member_name, "member_expected_bytes": member_bytes,
                  "member_expected_sha256": member_sha256, "member_actual_sha256": None,
                  "compressed_limit": compressed_limit, "decompressed_limit": decompressed_limit,
                  "archive_sha256_verified": True, "member_provenance_verified": False,
                  "full_inventory_verified": False, "startup_authorized": False, "evaluation_posts": 0}
        with gzip.GzipFile(fileobj=compressed, mode="rb") as gz:
            raw = LimitedReader(gz, decompressed_limit)
            try:
                with tarfile.open(fileobj=raw, mode="r|", bufsize=4096) as tar:
                    first = tar.next()
                    if first is not None and first.isdir():
                        r.require(first.name.rstrip("/") == name.parts[0], "unexpected directory")
                        first = tar.next()
                    r.require(first is not None and first.isfile() and
                              first.name == member_name and first.size == member_bytes, "unexpected first member")
                    h = hashlib.sha256()
                    stream = tar.extractfile(first)
                    r.require(stream is not None, "member stream")
                    with stream:
                        while count < member_bytes:
                            data = stream.read(min(CHUNK, member_bytes-count))
                            r.require(bool(data), "short member")
                            count += len(data)
                            h.update(data)
                    actual = h.hexdigest()
                    result["member_actual_sha256"] = actual
                    r.require(actual == member_sha256, "member pin mismatch")
                    result.update(status="PINNED-FIRST-MEMBER-VERIFIED", member_provenance_verified=True)
            except (BudgetStop, ValueError, OSError, EOFError, tarfile.TarError) as exc:
                result.update(status="BLOCKED", failure_type=type(exc).__name__)
            result.update(compressed_bytes_read=compressed.count, decompressed_bytes_read=raw.count,
                          member_bytes_hashed=count)
        r.unchanged(archive, f, fp)
        r.require(d.identity(archive.lstat()) == last["source"], "archive changed")
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--checkpoints", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    for key in ("archive-bytes", "final-index", "member-bytes", "compressed-limit", "decompressed-limit"):
        p.add_argument("--"+key, type=int, required=True)
    for key in ("archive-sha256", "final-chain", "member-name", "member-sha256"):
        p.add_argument("--"+key, required=True)
    a = p.parse_args()
    args = vars(a)
    output = args.pop("output")
    r.reject_symlink_root(output)
    r.require(not output.exists() and not output.resolve().is_relative_to(a.checkpoints.resolve()),
              "exclusive evidence outside checkpoint directory")
    result = first_member(**args)
    r.exclusive(output, result)
    print(r.encoded(result).decode(), end="")
    return 0 if result["member_provenance_verified"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
