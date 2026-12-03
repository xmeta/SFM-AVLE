"""Verify the 3.9 draft's mirrors, includes, explicit anchors and rendered links."""
import argparse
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
    print("draft specification checks passed")


if __name__ == "__main__":
    main()
