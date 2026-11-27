"""Offline negative checks against temporary copies, never original evidence."""
import argparse
from pathlib import Path
import shutil
import tempfile

import audit_openrouter_20261127 as audit


def reject(action, expected):
    try:
        action()
    except ValueError as exc:
        if expected not in str(exc):
            raise
    else:
        raise RuntimeError("unexpected audit success: " + expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--reference-checkout", type=Path, required=True)
    parser.add_argument("--wrong-reference", type=Path, required=True)
    args = parser.parse_args()
    audit.verify_archive(args.archive)
    audit.verify_reference(args.reference_checkout.resolve())
    reject(lambda: audit.verify_reference(args.wrong_reference.resolve()), "wrong reference revision")
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "archive"
        shutil.copytree(args.archive, target)
        audit.verify_archive(target)
        report = target / "or-pilot-003.results" / "ja-report.json"
        raw = report.read_bytes()
        report.write_bytes(raw + b"\n")
        reject(lambda: audit.verify_archive(target), "archive digest mismatch")
        report.write_bytes(raw)
        index = target / "archive-index.json"
        raw = index.read_bytes()
        index.write_bytes(raw + b"\n")
        reject(lambda: audit.verify_archive(target), "archive index digest mismatch")
        index.write_bytes(raw)
        extra = target / "extra.json"
        extra.write_bytes(b"{}")
        reject(lambda: audit.verify_archive(target), "archive file set mismatch")
        extra.unlink()
        report.unlink()
        reject(lambda: audit.verify_archive(target), "archive file set mismatch")
        report.symlink_to(args.archive.resolve() / report.relative_to(target))
        reject(lambda: audit.verify_archive(target), "archive symlink")
    print("Negative archive audit checks passed")


if __name__ == "__main__":
    main()
