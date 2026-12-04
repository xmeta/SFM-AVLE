"""Selective bounded archive-member verification after an existing full pin.

Sequential gzip traversal is required even when a previously verified member
is skipped. No extraction, full archive rehash, retry or runtime execution.
Run under an external wall-clock supervisor.
"""
import argparse
import gzip
import hashlib
from pathlib import Path, PurePosixPath
import tarfile

from . import local_information_gpu_archive as archive
from . import local_information_gpu_digest as digest
from . import local_information_gpu_final_layout as layout
from . import local_information_gpu_member as member
from . import local_information_gpu_resume as r


def scan_stream(stream, expected, skip, *, decompressed_limit, member_limit):
    """Read and hash only new matching regular members within hard byte caps."""
    r.require(type(expected) is dict and len(expected) <= 43 and type(skip) is set and skip <= set(expected), "member policy")
    for name, spec in expected.items():
        r.require(layout.NAME.fullmatch(name), "member policy name")
        layout.pin(spec)
    r.require(type(decompressed_limit) is int and 0 < decompressed_limit <= member.MAX_DECOMPRESSED
              and type(member_limit) is int and 0 < member_limit <= 64, "scan budgets")
    bounded = member.LimitedReader(stream, decompressed_limit)
    rows = []
    seen = set()
    expected_names = {}
    status = "MEMBER-BUDGET-STOP"
    try:
        with tarfile.open(fileobj=bounded, mode="r|", bufsize=4096) as tar:
            for _ in range(member_limit):
                info = tar.next()
                if info is None:
                    status = "TAR-END-OBSERVED"
                    break
                r.require(archive.safe_name(info.name) and type(info.size) is int and info.size >= 0, "archive header")
                if info.name in seen:
                    for prior in rows:
                        if prior["member_name"] == info.name:
                            prior["status"] = "AMBIGUOUS-MEMBER-NAME"
                    status = "BLOCKED"
                    break
                seen.add(info.name)
                name = PurePosixPath(info.name).name
                row = {"member_name": info.name, "bytes": info.size, "sha256": None, "status": "NONREGULAR-NOT-VERIFIED"}
                rows.append(row)
                if name in expected:
                    if name in expected_names:
                        expected_names[name]["status"] = "AMBIGUOUS-MEMBER-NAME"
                        row["status"] = "AMBIGUOUS-MEMBER-NAME"
                        status = "BLOCKED"
                        break
                    expected_names[name] = row
                if not info.isfile():
                    r.require(info.size == 0, "nonregular payload unsupported")
                    continue
                if info.size > decompressed_limit - bounded.count:
                    row["status"] = "PAYLOAD-EXCEEDS-REMAINING-BUDGET"
                    status = "BYTE-BUDGET-STOP"
                    break
                if name not in expected or name in skip:
                    row["status"] = "SKIPPED-NOT-REHASHED"
                    continue
                if info.size != expected[name]["bytes"]:
                    row["status"] = "SIZE-MISMATCH"
                    continue
                h = hashlib.sha256()
                remaining = info.size
                source = tar.extractfile(info)
                r.require(source is not None, "member payload missing")
                with source:
                    while remaining:
                        block = source.read(min(remaining, member.CHUNK))
                        r.require(bool(block), "member payload truncated")
                        h.update(block)
                        remaining -= len(block)
                row["sha256"] = h.hexdigest()
                row["status"] = "PIN-MATCH" if row["sha256"] == expected[name]["sha256"] else "HASH-MISMATCH"
    except member.BudgetStop:
        status = "BYTE-BUDGET-STOP"
    except (ValueError, OSError, EOFError, tarfile.TarError):
        status = "BLOCKED"
    return {"status": status, "members": rows, "decompressed_bytes_read": bounded.count,
            "new_pin_matches": 0 if status == "BLOCKED" else sum(x["status"] == "PIN-MATCH" for x in rows)}


def scan(path, checkpoints, *, final_chain, final_index, inventory, inventory_sha256,
         skip=(), compressed_limit=16*archive.MIB, decompressed_limit=32*archive.MIB, member_limit=64):
    path, checkpoints = Path(path), Path(checkpoints)
    r.require(path.name in archive.ARCHIVES, "official archive name")
    size, pin = archive.ARCHIVES[path.name]
    r.require(type(compressed_limit) is int and 0 < compressed_limit <= member.MAX_COMPRESSED, "compressed budget")
    r.require(type(final_index) is int and 0 <= final_index < digest.MAX_CHECKPOINTS and r.HEX.fullmatch(final_chain), "completion pin")
    invraw = r.small(Path(inventory))
    r.require(r.HEX.fullmatch(inventory_sha256) and r.digest(invraw) == inventory_sha256, "inventory digest")
    inv = r.strict_json(invraw)
    r.require(inv["schema"] == "E1-FINAL-LAYOUT/1" and layout.historical_inventory_matches(inv["expected"]), "historical inventory")
    expected = inv["expected"]
    lastpath = checkpoints / f"{final_index:012d}.json"
    last = r.strict_json(r.small(lastpath))
    r.require(last["index"] == final_index and last["chain"] == final_chain and digest.chain_of(last) == final_chain
              and last["end"] == size and last["final_sha256"] == pin, "completed archive chain required")
    f, fp = r.open_regular(path)
    with f:
        r.require(fp["st_size"] == size and digest.identity(path.lstat()) == last["source"], "archive source identity")
        got = digest.advance(path, checkpoints, expected_chain=final_chain, chunk_bytes=1, expected_sha256=pin)
        r.require(got == last, "archive completion mismatch")
        r.unchanged(path, f, fp)
        compressed = member.LimitedReader(f, compressed_limit)
        with gzip.GzipFile(fileobj=compressed, mode="rb") as stream:
            result = scan_stream(stream, expected, set(skip), decompressed_limit=decompressed_limit, member_limit=member_limit)
        r.unchanged(path, f, fp)
    return {**result, "schema": "E1-SELECTED-ARCHIVE-MEMBERS/1", "archive_name": path.name, "archive_bytes": size,
            "archive_sha256": pin, "completed_chain": final_chain, "inventory_sha256": inventory_sha256,
            "archive_full_rehash_performed": False, "archive_pin_bound": True,
            "compressed_bytes_read": compressed.count, "compressed_limit": compressed_limit, "decompressed_limit": decompressed_limit,
            "full_inventory_verified": False, "physical_isolation_verified": False,
            "startup_authorized": False, "evaluation_posts": 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "checkpoints", "inventory", "output"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("final-chain", "inventory-sha256"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--final-index", required=True, type=int)
    p.add_argument("--skip", action="append", default=[])
    p.add_argument("--compressed-limit", type=int, default=16*archive.MIB)
    p.add_argument("--decompressed-limit", type=int, default=32*archive.MIB)
    a = p.parse_args()
    r.reject_symlink_root(a.output)
    r.require(not a.output.exists(), "exclusive output")
    for source in (a.archive.parent, a.inventory.parent, a.checkpoints):
        r.require(not a.output.resolve().is_relative_to(source.resolve()), "output outside source and evidence roots")
    result = scan(a.archive, a.checkpoints, final_chain=a.final_chain, final_index=a.final_index,
                  inventory=a.inventory, inventory_sha256=a.inventory_sha256, skip=a.skip,
                  compressed_limit=a.compressed_limit, decompressed_limit=a.decompressed_limit)
    r.exclusive(a.output, result)
    return 2 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
