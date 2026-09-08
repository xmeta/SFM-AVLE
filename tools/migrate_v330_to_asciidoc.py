#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import hashlib
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "SFM-AVLE_3.3.0.md"
ENTRY = ROOT / "SFM-AVLE_3.3.0.adoc"
SECTION_DIR = ROOT / "spec" / "3.3.0"

EXPECTED_SOURCE_SHA256 = "8cbed8ad7c6259bb759c7783d59e26179cb059ff4b167acae9d69b83b465b58e"

SECTION_NAMES = [
    "00-summary.adoc",
    "01-evaluation-philosophy.adoc",
    "02-architecture.adoc",
    "03-leu.adoc",
    "04-cmr.adoc",
    "05-channels.adoc",
    "06-benchmarks.adoc",
    "07-formal-integrity.adoc",
    "08-semantic-communication.adoc",
    "09-verification.adoc",
    "10-human-usability.adoc",
    "11-speech-accessibility.adoc",
    "12-modality-interoperability.adoc",
    "13-machine-resource-efficiency.adoc",
    "14-discourse-coherence.adoc",
    "15-equity.adoc",
    "16-profiles.adoc",
    "17-calibration.adoc",
    "18-aggregation.adoc",
    "19-certification.adoc",
    "20-gaming-resistance.adoc",
    "21-human-study.adoc",
    "22-ai-study.adoc",
    "23-uncertainty-sensitivity.adoc",
    "24-reproducibility.adoc",
    "25-minimum-report.adoc",
    "26-open-world-procedure.adoc",
    "27-lexicalization-interpretation.adoc",
    "28-changes-2x-to-300.adoc",
    "29-changes-300-to-310.adoc",
    "30-changes-310-to-320.adoc",
    "31-changes-320-to-321.adoc",
    "32-changes-321-to-330.adoc",
    "33-interpretation-examples.adoc",
    "34-references.adoc",
    "35-appendix-a-checklist.adoc",
    "36-appendix-b-display-format.adoc",
    "37-appendix-c-research.adoc",
    "38-appendix-d-central-thesis.adoc",
]


def run_pandoc(markdown: str) -> str:
    proc = subprocess.run(
        [
            "pandoc",
            "--from=gfm+tex_math_dollars+raw_html",
            "--to=asciidoc",
            "--wrap=none",
        ],
        input=markdown,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return proc.stdout


def main() -> int:
    source_bytes = SOURCE.read_bytes()
    digest = hashlib.sha256(source_bytes).hexdigest()
    if digest != EXPECTED_SOURCE_SHA256:
        raise SystemExit(
            f"Refusing conversion: source SHA-256 changed: {digest} "
            f"(expected {EXPECTED_SOURCE_SHA256})"
        )

    source_text = source_bytes.decode("utf-8")
    lines = source_text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.startswith("# ")]

    if len(starts) - 1 != len(SECTION_NAMES):
        raise SystemExit(
            f"Unexpected top-level section count: {len(starts) - 1}; "
            f"expected {len(SECTION_NAMES)}"
        )

    # Splitting must be lossless before syntax conversion.
    reconstructed = "".join(lines[: starts[1]])
    for idx, start in enumerate(starts[1:]):
        end = starts[idx + 2] if idx + 2 < len(starts) else len(lines)
        reconstructed += "".join(lines[start:end])
    if reconstructed != source_text:
        raise SystemExit("Internal error: Markdown split changed source content")

    if SECTION_DIR.exists():
        shutil.rmtree(SECTION_DIR)
    SECTION_DIR.mkdir(parents=True, exist_ok=True)

    # Front matter is assembled only from exact source substrings.
    front = lines[: starts[1]]
    h1 = front[0][2:].rstrip("\n")
    h2 = front[1][3:].rstrip("\n")
    h3 = front[2][4:].rstrip("\n")
    metadata = [line.rstrip("\n") for line in front[4:11]]
    quote_line = front[12].rstrip("\n")
    if not quote_line.startswith("> "):
        raise SystemExit("Unexpected front-matter quote layout")
    quote_text = quote_line[2:]

    entry_parts: list[str] = [
        f"= {h1}\n",
        f"\n== {h2}\n",
        f"\n=== {h3}\n\n",
    ]
    for idx, line in enumerate(metadata):
        entry_parts.append(line + (" +\n" if idx < len(metadata) - 1 else "\n"))
    entry_parts += [
        "\n____\n",
        quote_text,
        "\n____\n\n",
        "'''\n\n",
    ]

    for idx, start in enumerate(starts[1:]):
        end = starts[idx + 2] if idx + 2 < len(starts) else len(lines)
        markdown_chunk = "".join(lines[start:end])
        converted = run_pandoc(markdown_chunk)
        target = SECTION_DIR / SECTION_NAMES[idx]
        target.write_text(converted, encoding="utf-8", newline="\n")
        entry_parts.append(f"include::spec/3.3.0/{SECTION_NAMES[idx]}[]\n\n")

    ENTRY.write_text("".join(entry_parts), encoding="utf-8", newline="\n")

    # Verify include closure locally.
    include_targets = []
    for line in ENTRY.read_text(encoding="utf-8").splitlines():
        if line.startswith("include::") and line.endswith("[]"):
            relative = line[len("include::") : -2]
            include_targets.append(ROOT / relative)
    if len(include_targets) != len(SECTION_NAMES):
        raise SystemExit("Unexpected include count")
    missing = [str(path) for path in include_targets if not path.is_file()]
    if missing:
        raise SystemExit(f"Missing include targets: {missing}")

    print(f"source_sha256={digest}")
    print(f"generated_entry={ENTRY.relative_to(ROOT)}")
    print(f"generated_sections={len(SECTION_NAMES)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
