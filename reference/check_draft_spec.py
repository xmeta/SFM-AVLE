"""Verify the 3.9 and 3.10 drafts’ mirrors, includes, explicit anchors and rendered links."""
import argparse
import subprocess
import tempfile
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "spec/3.8.0"
NEW = ROOT / "spec/3.9.0"
CHANGED = {"00-summary.adoc", "02-architecture.adoc", "23-uncertainty-sensitivity.adoc",
           "35-appendix-a-checklist.adoc", "23b-comparison-diagnostics.adoc", "45-changes-380-to-390.adoc",
           "23c-identifiability.adoc", "23d-bounded-optimality.adoc", "23e-lexical-generativity.adoc",
           "25-minimum-report.adoc", "25a-target-use-report.adoc", "27-lexicalization-interpretation.adoc",
           "12a-cross-modal-evidence.adoc", "36-appendix-b-display-format.adoc"}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href", "").startswith("#"):
            self.refs.append(unquote(attrs["href"][1:]))


def check_daily(render):
    entry = (ROOT / "SFM-AVLE_3.10.0.adoc").read_text(encoding="utf-8")
    paths = re.findall(r"^include::([^\[]+)\[\]$", entry, re.M)
    assert len(paths) == len(set(paths))
    assert {Path(p).name for p in paths} == {p.name for p in NEW.glob("*.adoc")} | {
        "23f-daily.adoc", "25b-daily-report.adoc", "46-changes.adoc", "daily-items.adoc"}
    joined = entry + "\n" + "\n".join((ROOT / p).read_text(encoding="utf-8") for p in paths)
    ids = re.findall(r"^\[#([a-zA-Z0-9_-]+)\]$", joined, re.M)
    assert len(ids) == len(set(ids)), "duplicate daily draft ID"
    lines = joined.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^==+ ", line):
            assert re.fullmatch(r"\[#[a-zA-Z0-9_-]+\]", lines[i-1]), line
    assert set(re.findall(r"xref:([a-zA-Z0-9_-]+)\[", joined)) <= set(ids)
    if render:
        with tempfile.TemporaryDirectory() as tmp:
            html = Path(tmp) / "daily.html"
            subprocess.run(["asciidoctor", "--failure-level", "WARN", "-o", str(html),
                            "SFM-AVLE_3.10.0.adoc"], cwd=ROOT, check=True)
            links = Links()
            links.feed(html.read_text(encoding="utf-8"))
            assert set(ids) <= links.ids, set(ids) - links.ids
            assert set(links.refs) - {""} <= links.ids
    print("3.10 daily draft checked", len(paths), "includes", len(ids), "anchors")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    old = {p.relative_to(OLD).as_posix() for p in OLD.rglob("*") if p.is_file()}
    new = {p.relative_to(NEW).as_posix() for p in NEW.rglob("*") if p.is_file()}
    assert new == old | CHANGED, f"unexpected draft path differences: {new ^ (old | CHANGED)}"
    for name in old - CHANGED:
        assert (OLD / name).read_bytes() == (NEW / name).read_bytes(), f"mirror drift: {name}"
    entry = (ROOT / "SFM-AVLE_3.9.0.adoc").read_text(encoding="utf-8")
    includes = re.findall(r"^include::spec/3\.9\.0/([^\[]+)\[\]$", entry, re.M)
    assert len(includes) == len(set(includes))
    assert set(includes) == {name for name in new if name.endswith(".adoc")}
    joined = entry + "\n" + "\n".join((NEW / name).read_text(encoding="utf-8") for name in includes)
    anchors = re.findall(r"^\[#([a-zA-Z0-9_-]+)\]$", joined, re.M)
    assert len(anchors) == len(set(anchors)), "duplicate explicit section ID"
    for target in re.findall(r"xref:([a-zA-Z0-9_-]+)\[", joined):
        assert target in anchors, f"unresolved local xref: {target}"
    if args.html:
        links = Links()
        links.feed(args.html.read_text(encoding="utf-8"))
        assert set(anchors) <= links.ids, f"missing rendered anchors: {set(anchors) - links.ids}"
        assert set(links.refs) - {""} <= links.ids, f"unresolved rendered links: {set(links.refs) - links.ids}"
    check_daily(bool(args.html))
    print("draft specification checks passed")


if __name__ == "__main__":
    main()
