#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "SFM-AVLE_3.3.0.adoc"
SPEC_DIR = ROOT / "spec" / "3.3.0"

HEADING_RE = re.compile(r"^(==+)\s+(.+)$")
CUSTOM_ID_RE = re.compile(r"^\[#([A-Za-z0-9][A-Za-z0-9._:-]*)\]$")
NUMBERED_RE = re.compile(r"^(\d+[A-Z]?(?:\.\d+)*)(?:\.)?\s+")
METRIC_RE = re.compile(r"^([FCVHPXMDERG]\d+[a-z]?)\.\s+")
APPENDIX_RE = re.compile(r"^Appendix\s+([A-Z])\.\s+")
CODE_DASH_RE = re.compile(r"^([A-Z][A-Z0-9-]*\d+)\s+[—-]\s+")
GATE_RE = re.compile(r"^Gate\s+(\d+)(?:\.|\s)")
ASCII_WORD_RE = re.compile(r"[A-Za-z0-9]+")

def slug_ascii(text: str) -> str:
    words = ASCII_WORD_RE.findall(text)
    return "-".join(w.lower() for w in words[:8]).strip("-")

def normalized_number(value: str) -> str:
    return value.lower().replace(".", "-")

def choose_id(title: str, parent_id: str | None, sibling_index: int) -> str:
    m = NUMBERED_RE.match(title)
    if m:
        return "sec-" + normalized_number(m.group(1))

    m = METRIC_RE.match(title)
    if m:
        return "metric-" + m.group(1).lower()

    m = APPENDIX_RE.match(title)
    if m:
        return "appendix-" + m.group(1).lower()

    m = CODE_DASH_RE.match(title)
    if m:
        return "item-" + m.group(1).lower()

    m = GATE_RE.match(title)
    if m:
        return "gate-" + m.group(1)

    slug = slug_ascii(title)
    if slug:
        return f"{parent_id}-{slug}" if parent_id else slug
    if parent_id:
        return f"{parent_id}-sub-{sibling_index}"
    return f"section-{sibling_index}"

def strip_added_ids(text: str) -> str:
    lines = text.splitlines(keepends=True)
    return "".join(line for line in lines if not CUSTOM_ID_RE.match(line.rstrip("\n")))

def process_file(path: Path, used: set[str]) -> tuple[int, list[str]]:
    original = path.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    out: list[str] = []
    parent_by_level: dict[int, str] = {}
    sibling_count: dict[tuple[int, str | None], int] = {}
    added: list[str] = []

    for line in lines:
        bare = line.rstrip("\n")
        m = HEADING_RE.match(bare)
        if not m:
            out.append(line)
            continue

        level = len(m.group(1))
        title = m.group(2)

        # Document title (=) is deliberately outside this regex.
        parent_candidates = [k for k in parent_by_level if k < level]
        parent_level = max(parent_candidates) if parent_candidates else None
        parent_id = parent_by_level.get(parent_level) if parent_level is not None else None

        key = (level, parent_id)
        sibling_count[key] = sibling_count.get(key, 0) + 1
        candidate = choose_id(title, parent_id, sibling_count[key])

        base = candidate
        suffix = 2
        while candidate in used:
            candidate = f"{base}-{suffix}"
            suffix += 1

        used.add(candidate)
        added.append(candidate)

        # Remove deeper hierarchy state when moving up.
        for k in list(parent_by_level):
            if k >= level:
                del parent_by_level[k]
        parent_by_level[level] = candidate

        out.append(f"[#{candidate}]\n")
        out.append(line)

    modified = "".join(out)
    if strip_added_ids(modified) != original:
        raise SystemExit(f"Non-ID content changed in {path.relative_to(ROOT)}")

    path.write_text(modified, encoding="utf-8", newline="\n")
    return len(added), added

def main() -> int:
    files = [ENTRY] + sorted(SPEC_DIR.glob("*.adoc"))
    if len(files) != 40:
        raise SystemExit(f"Expected 40 AsciiDoc files, found {len(files)}")

    # Refuse to run twice.
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            if CUSTOM_ID_RE.match(line):
                raise SystemExit(f"Existing custom section ID found in {path.relative_to(ROOT)}")

    used: set[str] = set()
    all_ids: list[str] = []
    heading_count_before = 0
    for path in files:
        heading_count_before += sum(1 for l in path.read_text(encoding="utf-8").splitlines() if HEADING_RE.match(l))

    for path in files:
        count, ids = process_file(path, used)
        all_ids.extend(ids)

    heading_count_after = 0
    id_count = 0
    missing = []
    for path in files:
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if HEADING_RE.match(line):
                heading_count_after += 1
                if i == 0 or not CUSTOM_ID_RE.match(lines[i-1]):
                    missing.append(f"{path.relative_to(ROOT)}:{i+1}")
            if CUSTOM_ID_RE.match(line):
                id_count += 1

    if heading_count_before != heading_count_after:
        raise SystemExit(f"Heading count changed: {heading_count_before} -> {heading_count_after}")
    if id_count != heading_count_after:
        raise SystemExit(f"ID count {id_count} != heading count {heading_count_after}")
    if len(set(all_ids)) != len(all_ids):
        raise SystemExit("Duplicate custom IDs detected")
    if missing:
        raise SystemExit(f"Headings without custom IDs: {missing[:10]}")
    if heading_count_after != 252:
        raise SystemExit(f"Unexpected heading count: {heading_count_after}")

    print(f"files={len(files)}")
    print(f"headings={heading_count_after}")
    print(f"custom_ids={id_count}")
    print("duplicates=0")
    print("non_id_content_preserved=true")
    return 0

if __name__ == "__main__":
    sys.exit(main())
