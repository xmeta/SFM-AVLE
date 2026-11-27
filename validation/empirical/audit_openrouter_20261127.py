"""Read-only audit of the frozen 2026-11-27 PAIR-REL archive.

Use the original reference in a separate clean checkout. No model requests.
The result is preservation/rejudging evidence, not independent replication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

REFERENCE = "61dda2e021311bf5cdfedf0a2ec69e2aa89b9317"
INDEX_SHA256 = "0db516272ca650c94c60821282ff7e29280a597dade57a89a95eb64cc3482d54"
SOURCE_SHA256 = "aa737eed66acc29b1bce80573e8692d39f295ecf37f21b891a2bfb2b936fe0c3"
PINS = {
    "or-pilot-001": "1250ba5c8a179b8b458e54fda126bf204b35c038b46701c42008df7f44946bba",
    "or-pilot-002": "56dd9962ed39330614cadb1e8ca37e9fce50ba0e2bdf3809cd691fd315a2fc8a",
    "or-pilot-003": "748b2a12c0763be27d42e762768d2de87e21d23edf9037820ab8ea5ab30e1033",
}
EXPECTED = {
    "ja": (45, 20076, 14602, 34678),
    "en": (48, 19776, 15607, 35383),
    "mini": (48, 19032, 20952, 39984),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def verify_archive(root):
    require(root.is_dir() and not root.is_symlink(), "archive directory required")
    index_path = root / "archive-index.json"
    require(not index_path.is_symlink(), "symlink index")
    raw = index_path.read_bytes()
    require(digest(raw) == INDEX_SHA256, "archive index digest mismatch")
    index = json.loads(raw)
    require(index["reference_commit"] == REFERENCE, "reference commit mismatch")
    require(index["study_manifest_sha256"] == PINS, "study pins mismatch")
    require(index["evidence_role"] == "PUBLIC-DEVELOPMENT" and
            index["certification_effect"] == "NONE", "archive scope mismatch")
    expected_files = set(index["files"]) | {"archive-index.json", "README.md"}
    actual_files = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "archive symlink")
        if path.is_file():
            actual_files.add(path.relative_to(root).as_posix())
        else:
            require(path.is_dir(), "unsupported archive entry")
    require(actual_files == expected_files, "archive file set mismatch")
    size = 0
    for name, expected_hash in index["files"].items():
        data = (root / name).read_bytes()
        require(digest(data) == expected_hash, "archive digest mismatch: " + name)
        size += len(data)
    require(len(index["files"]) == 67 and size == 775972, "archive census mismatch")
    return {"indexed_files": 67, "indexed_bytes": size, "index_sha256": INDEX_SHA256}


def clean_environment():
    # Do not inherit the experiment key, Python import paths, or Git overrides.
    return {k: os.environ[k] for k in ("PATH", "HOME", "SYSTEMROOT", "WINDIR",
                                      "TMP", "TEMP", "TMPDIR") if k in os.environ}


def verify_reference(reference):
    env = clean_environment()
    def git(*args):
        return subprocess.check_output(["git", "-C", str(reference), *args],
                                       env=env, text=True).strip()
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == reference,
            "reference must be a checkout root")
    require(git("rev-parse", "HEAD") == REFERENCE, "wrong reference revision")
    require(not git("status", "--porcelain", "--untracked-files=all"),
            "reference checkout must be clean")


# Run original summarize in a separate interpreter, isolated from PYTHONPATH.
# Prevent bytecode creation and pass no OpenRouter key. No prepare/run-arm.
CHILD = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from sfm_avle_ref import openrouter_study as remote
result = remote.summarize(Path(sys.argv[2]), sys.argv[3])
print(json.dumps(result, ensure_ascii=True, allow_nan=False))
"""


def reconstruct(root, reference, name, pin):
    result = subprocess.run([sys.executable, "-I", "-B", "-c", CHILD,
                             str(reference / "reference"), str(root / name), pin],
                            cwd=reference, env=clean_environment(), check=True,
                            capture_output=True, text=True)
    actual = json.loads(result.stdout)
    saved = read_json(root / (name + "-summary.json"))
    require(actual == saved, "summary mismatch: " + name)
    require(saved["study"]["prepared_reference_source_sha256"] == SOURCE_SHA256,
            "reference source digest mismatch")
    return saved


def check_results(root, summaries):
    result = {}
    for name, summary in summaries.items():
        base = root / (name + ".results")
        if name != "or-pilot-003":
            report = read_json(base / "ja-report.json")
            rows = report["rows"]
            require(summary["status"] == "NOT-ASSESSABLE" and
                    summary["paired_comparisons"] is None and
                    summary["started_arms"] == ["ja"] and
                    summary["not_started_arms"] == ["en", "mini"] and
                    summary["attempted_items"] == {"ja": 1, "en": None, "mini": None} and
                    summary["arm_rates"] == {"ja": None, "en": None, "mini": None} and
                    len(rows) == 1 and rows[0]["status"] == "ADAPTER-ERROR" and
                    rows[0]["adapter_diagnostic"] == {"reason": "HTTP-STATUS",
                      "http_status": 429, "finish_reason": None, "usage": None},
                    "failed study mismatch: " + name)
            result[name] = {"status": "NOT-ASSESSABLE", "rows": 1, "http_status": 429}
            continue
        require(summary["status"] == "COMPUTED" and summary["started_arms"] ==
                ["ja", "en", "mini"] and not summary["not_started_arms"] and
                summary["attempted_items"] == dict.fromkeys(EXPECTED, 48), "complete study mismatch")
        arms = {}
        for lang, (exact, prompt, completion, total) in EXPECTED.items():
            report = read_json(base / (lang + "-report.json"))
            rows = report["rows"]
            counts = report["counts"]
            require(report["status"] == "COMPUTED" and len(rows) == 48 and
                    counts == {"EXACT-MATCH": exact, "NONMATCH": 48-exact, "ABSTAIN": 0,
                               "ADAPTER-ERROR": 0, "INVALID-RESPONSE": 0, "TIMEOUT": 0} and
                    summary["arm_rates"][lang] == exact / 48, "arm outcome mismatch: " + lang)
            u = [row["adapter_diagnostic"]["usage"] for row in rows]
            require(all(row["adapter_diagnostic"]["http_status"] == 200 for row in rows) and
                    all(x["cost"] == 0 for x in u), "usage/HTTP mismatch: " + lang)
            sums = tuple(sum(x[k] for x in u) for k in
                         ("prompt_tokens", "completion_tokens", "total_tokens"))
            require(sums == (prompt, completion, total), "token totals mismatch: " + lang)
            arms[lang] = {"exact": exact, "rows": 48, "prompt_tokens": prompt,
                          "completion_tokens": completion, "total_tokens": total,
                          "api_reported_cost": 0}
        pairs = summary["paired_comparisons"]
        expected_pairs = [("ja", "en", 45, 0, 3, 0, -.0625),
                          ("ja", "mini", 45, 0, 3, 0, -.0625),
                          ("en", "mini", 48, 0, 0, 0, 0)]
        require(len(pairs) == len(expected_pairs), "paired count mismatch")
        for p, (a, b, both, ao, bo, neither, delta) in zip(pairs, expected_pairs):
            require((p["a"], p["b"], p["n"], p["counts"],
                     p["exact_recovery_difference_a_minus_b"]) ==
                    (a, b, 48, {"both_match": both, "a_only": ao, "b_only": bo,
                                 "neither_match": neither}, delta), "paired result mismatch")
        result[name] = {"status": "COMPUTED", "rows": 144, "arms": arms}
    return result


def audit(root, reference):
    # Resolve after checking direct symlinks; do not place evidence inside the
    # original checkout (the reference itself must remain clean).
    require(not root.is_symlink() and not reference.is_symlink(), "symlink root")
    root, reference = root.resolve(), reference.resolve()
    require(not root.is_relative_to(reference) and not reference.is_relative_to(root),
            "archive and reference must be separate")
    census = verify_archive(root)
    verify_reference(reference)
    summaries = {name: reconstruct(root, reference, name, pin)
                 for name, pin in PINS.items()}
    studies = check_results(root, summaries)
    # Verify no accidental writes during rejudging.
    verify_reference(reference)
    require(verify_archive(root) == census, "archive changed during audit")
    return {"status": "PASS", "reference_commit": REFERENCE, **census,
            "studies": studies, "evidence_role": "PUBLIC-DEVELOPMENT",
            "certification_effect": "NONE",
            "scope": "Saved observations rejudged with original reference; no model calls or independent replication."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--reference-checkout", required=True, type=Path)
    args = p.parse_args()
    try:
        result = audit(args.archive, args.reference_checkout)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print("ARCHIVE AUDIT FAILED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
