#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT / "SFM-AVLE_3.3.0.adoc"] + sorted((ROOT / "spec" / "3.3.0").glob("*.adoc"))

QUOTE_REPLACEMENTS = {
    "``Co-reasoning''": '"`Co-reasoning`"',
    "``interactive co-reasoning language''": '"`interactive co-reasoning language`"',
    "``semantic bit''": '"`semantic bit`"',
    "``matched known-world performance''": '"`matched known-world performance`"',
    "”matched known-world performance”": '"`matched known-world performance`"',
}

def main() -> int:
    if len(FILES) != 40:
        raise SystemExit(f"Expected 40 AsciiDoc files, found {len(FILES)}")

    quote_counts = {k: 0 for k in QUOTE_REPLACEMENTS}
    thematic_count = 0
    changed_files = 0

    for path in FILES:
        original = path.read_text(encoding="utf-8")
        text = original

        # Correct LaTeX/Markdown-style quote remnants to AsciiDoc's documented
        # curved double-quote syntax: "`text`".
        for bad, good in QUOTE_REPLACEMENTS.items():
            n = text.count(bad)
            if n:
                quote_counts[bad] += n
                text = text.replace(bad, good)

        # A valid AsciiDoc thematic break is exactly three single quotation marks.
        lines = text.splitlines(keepends=True)
        out = []
        for line in lines:
            ending = "\n" if line.endswith("\n") else ""
            bare = line[:-1] if ending else line
            if bare == "'''''":
                thematic_count += 1
                out.append("'''" + ending)
            else:
                out.append(line)
        text = "".join(out)

        if text != original:
            changed_files += 1
            path.write_text(text, encoding="utf-8", newline="\n")

    total_quote_fixes = sum(quote_counts.values())

    # The known malformed quote set must have been found, otherwise the script
    # is probably being run against an unexpected source revision.
    if total_quote_fixes != 8:
        raise SystemExit(f"Expected 8 malformed quote occurrences, fixed {total_quote_fixes}")
    if thematic_count == 0:
        raise SystemExit("Expected malformed five-apostrophe thematic breaks, found none")

    # Global post-fix validation.
    problems: list[str] = []
    valid_thematic = 0
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT)

        if "``" in text:
            problems.append(f"{rel}: remaining double-backtick quote opener")

        # Double apostrophes are not used as quote closers in this source.
        # Ignore the valid thematic-break line of exactly three apostrophes.
        for lineno, line in enumerate(text.splitlines(), 1):
            if line == "'''":
                valid_thematic += 1
                continue
            if re.fullmatch(r"'{4,}", line):
                problems.append(f"{rel}:{lineno}: invalid apostrophe-only break: {line!r}")
            if "''" in line:
                problems.append(f"{rel}:{lineno}: remaining double-apostrophe sequence")

        # There should be no isolated curly double quote characters after the
        # known malformed heading is normalized to AsciiDoc quote syntax.
        if "“" in text or "”" in text:
            problems.append(f"{rel}: remaining literal curly double quote")

    if problems:
        raise SystemExit("\n".join(problems[:50]))

    print(f"files_scanned={len(FILES)}")
    print(f"changed_files={changed_files}")
    print(f"quote_fixes={total_quote_fixes}")
    for bad, n in quote_counts.items():
        if n:
            print(f"quote_pattern={bad!r} count={n}")
    print(f"thematic_break_fixes={thematic_count}")
    print(f"valid_thematic_breaks_after={valid_thematic}")
    print("remaining_double_backtick_openers=0")
    print("remaining_double_apostrophe_closers=0")
    print("remaining_invalid_apostrophe_breaks=0")
    print("remaining_literal_curly_double_quotes=0")
    return 0

if __name__ == "__main__":
    sys.exit(main())
