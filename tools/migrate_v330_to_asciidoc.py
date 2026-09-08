#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "SFM-AVLE_3.3.0.md"
ENTRY = ROOT / "SFM-AVLE_3.3.0.adoc"
SECTION_DIR = ROOT / "spec" / "3.3.0"

EXPECTED_SOURCE_SHA256 = "8cbed8ad7c6259bb759c7783d59e26179cb059ff4b167acae9d69b83b465b58e"

SECTION_NAMES = [
    "00-summary.adoc","01-evaluation-philosophy.adoc","02-architecture.adoc","03-leu.adoc","04-cmr.adoc",
    "05-channels.adoc","06-benchmarks.adoc","07-formal-integrity.adoc","08-semantic-communication.adoc",
    "09-verification.adoc","10-human-usability.adoc","11-speech-accessibility.adoc","12-modality-interoperability.adoc",
    "13-machine-resource-efficiency.adoc","14-discourse-coherence.adoc","15-equity.adoc","16-profiles.adoc",
    "17-calibration.adoc","18-aggregation.adoc","19-certification.adoc","20-gaming-resistance.adoc",
    "21-human-study.adoc","22-ai-study.adoc","23-uncertainty-sensitivity.adoc","24-reproducibility.adoc",
    "25-minimum-report.adoc","26-open-world-procedure.adoc","27-lexicalization-interpretation.adoc",
    "28-changes-2x-to-300.adoc","29-changes-300-to-310.adoc","30-changes-310-to-320.adoc",
    "31-changes-320-to-321.adoc","32-changes-321-to-330.adoc","33-interpretation-examples.adoc","34-references.adoc",
    "35-appendix-a-checklist.adoc","36-appendix-b-display-format.adoc","37-appendix-c-research.adoc",
    "38-appendix-d-central-thesis.adoc"
]

MATH_RE = re.compile(r"\\\[(.*?)\\\]|\\\((.*?)\\\)", re.S)

def protect_math(text: str):
    items = []
    def repl(m):
        kind = "display" if m.group(1) is not None else "inline"
        content = m.group(1) if m.group(1) is not None else m.group(2)
        token = f"SFMAVLEMATHPLACEHOLDER{len(items):04d}TOKEN"
        items.append((token, kind, content))
        return token
    return MATH_RE.sub(repl, text), items

def restore_math(text: str, items):
    for token, kind, content in items:
        count = text.count(token)
        if count != 1:
            raise SystemExit(f"Math placeholder {token} count is {count}, expected 1")
        if kind == "display":
            repl = "[latexmath]\n++++\n" + content.strip("\n") + "\n++++"
        else:
            safe = content.replace("]", r"\]")
            repl = "latexmath:[" + safe + "]"
        text = text.replace(token, repl)
    return text

def run_pandoc(markdown: str) -> str:
    protected, math_items = protect_math(markdown)
    proc = subprocess.run(
        ["pandoc","--from=markdown","--to=asciidoc","--wrap=none"],
        input=protected,text=True,encoding="utf-8",
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,
    )
    return restore_math(proc.stdout, math_items)

def extract_code_blocks_markdown(text: str):
    return [m.group(2).rstrip("\n") for m in re.finditer(r"^\x60\x60\x60[^\n]*\n(.*?)^\x60\x60\x60\s*$", text, re.M|re.S)]

def extract_code_blocks_adoc(text: str):
    return [m.group(1) for m in re.finditer(r"^\[source(?:,[^\]]+)?\]\n----\n(.*?)\n----$", text, re.M|re.S)]

def main() -> int:
    source_bytes = SOURCE.read_bytes()
    digest = hashlib.sha256(source_bytes).hexdigest()
    if digest != EXPECTED_SOURCE_SHA256:
        raise SystemExit(f"Refusing conversion: source SHA-256 changed: {digest}")

    source_text = source_bytes.decode("utf-8")
    lines = source_text.splitlines(keepends=True)
    starts = [i for i,l in enumerate(lines) if l.startswith("# ")]
    if len(starts)-1 != len(SECTION_NAMES):
        raise SystemExit(f"Unexpected top-level section count: {len(starts)-1}")

    reconstructed = "".join(lines[:starts[1]])
    for idx,start in enumerate(starts[1:]):
        end = starts[idx+2] if idx+2 < len(starts) else len(lines)
        reconstructed += "".join(lines[start:end])
    if reconstructed != source_text:
        raise SystemExit("Markdown split changed source content")

    if SECTION_DIR.exists():
        shutil.rmtree(SECTION_DIR)
    SECTION_DIR.mkdir(parents=True, exist_ok=True)

    front = lines[:starts[1]]
    h1=front[0][2:].rstrip("\n")
    h2=front[1][3:].rstrip("\n")
    h3=front[2][4:].rstrip("\n")
    metadata=[line.rstrip("\n") for line in front[4:11]]
    quote_line=front[12].rstrip("\n")
    if not quote_line.startswith("> "):
        raise SystemExit("Unexpected front-matter quote layout")

    entry=[f"= {h1}\n",f"\n== {h2}\n",f"\n=== {h3}\n\n"]
    for i,line in enumerate(metadata):
        entry.append(line + (" +\n" if i < len(metadata)-1 else "\n"))
    entry += ["\n____\n",quote_line[2:],"\n____\n\n","'''\n\n"]

    combined_chunks=[]
    for idx,start in enumerate(starts[1:]):
        end = starts[idx+2] if idx+2 < len(starts) else len(lines)
        chunk = "".join(lines[start:end])
        converted = run_pandoc(chunk)
        target=SECTION_DIR/SECTION_NAMES[idx]
        target.write_text(converted,encoding="utf-8",newline="\n")
        combined_chunks.append(converted)
        entry.append(f"include::spec/3.3.0/{SECTION_NAMES[idx]}[]\n\n")

    ENTRY.write_text("".join(entry),encoding="utf-8",newline="\n")

    includes=[ROOT/line[len("include::"):-2] for line in ENTRY.read_text(encoding="utf-8").splitlines()
              if line.startswith("include::") and line.endswith("[]")]
    if len(includes)!=len(SECTION_NAMES) or any(not p.is_file() for p in includes):
        raise SystemExit("Include graph invalid")

    final_text = ENTRY.read_text(encoding="utf-8") + "\n" + "\n".join(combined_chunks)

    # Structural preservation checks.
    source_headings = len(re.findall(r"^#{1,6} ", source_text, re.M))
    adoc_headings = len(re.findall(r"^={1,6} ", final_text, re.M))
    if source_headings != adoc_headings:
        raise SystemExit(f"Heading count changed: {source_headings} -> {adoc_headings}")

    source_codes=extract_code_blocks_markdown(source_text)
    adoc_codes=extract_code_blocks_adoc(final_text)
    if source_codes != adoc_codes:
        raise SystemExit("Code block content changed")

    source_math=[(m.group(1) if m.group(1) is not None else m.group(2)) for m in MATH_RE.finditer(source_text)]
    if len(source_math) != 306:
        raise SystemExit(f"Unexpected source math count: {len(source_math)}")

    if final_text.count("[latexmath]") + final_text.count("latexmath:[") != 306:
        raise SystemExit("Generated math count changed")

    print(f"source_sha256={digest}")
    print(f"generated_entry={ENTRY.relative_to(ROOT)}")
    print(f"generated_sections={len(SECTION_NAMES)}")
    print(f"headings_preserved={source_headings}")
    print(f"code_blocks_preserved={len(source_codes)}")
    print(f"math_expressions_preserved={len(source_math)}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
