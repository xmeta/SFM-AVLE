from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from .benchmarks import FAMILIES, generate
from .certification import finalize_certificate, validate_final_certificate
from .contracts import validate_benchmark
from .engine import score_evaluation
from .report import generate_minimum_report, scored_to_report_input


def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _dump(value: object, path: str | None) -> None:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sfm-avle-ref")
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--family", required=True, choices=FAMILIES)
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--count", type=int, default=8)
    g.add_argument("--output")
    v = sub.add_parser("validate-benchmark")
    v.add_argument("path")
    s = sub.add_parser("score")
    s.add_argument("path")
    s.add_argument("--output")
    r = sub.add_parser("report")
    r.add_argument("path")
    r.add_argument("--output")
    c = sub.add_parser("certify")
    c.add_argument("path", help="draft certificate or report containing a certification block")
    c.add_argument("--evaluation-report", help="exact report artifact whose SHA-256 is bound into the certificate")
    c.add_argument("--output")
    vc = sub.add_parser("validate-certificate")
    vc.add_argument("path")
    args = parser.parse_args(argv)
    if args.cmd == "generate":
        _dump(generate(args.family, seed=args.seed, count=args.count), args.output); return 0
    if args.cmd == "validate-benchmark":
        errors = validate_benchmark(_load(args.path))
        _dump({"valid": not errors, "errors": errors}, None); return 0 if not errors else 2
    if args.cmd == "score":
        _dump(score_evaluation(_load(args.path)), args.output); return 0
    if args.cmd == "report":
        source = _load(args.path)
        scored = source.get("scored") or score_evaluation(source)
        report_input = scored_to_report_input(source, scored)
        _dump(generate_minimum_report(report_input, repo=Path.cwd()), args.output); return 0
    if args.cmd == "certify":
        source = _load(args.path)
        draft = source.get("certification") if isinstance(source.get("certification"), dict) else source
        if args.evaluation_report:
            report_path = Path(args.evaluation_report)
            draft["identity"]["evaluation_report_sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()
        elif isinstance(source.get("certification"), dict):
            draft["identity"]["evaluation_report_sha256"] = hashlib.sha256(Path(args.path).read_bytes()).hexdigest()
        _dump(finalize_certificate(draft, repo=Path.cwd()), args.output); return 0
    if args.cmd == "validate-certificate":
        errors = validate_final_certificate(_load(args.path), repo=Path.cwd())
        _dump({"valid": not errors, "errors": errors}, None); return 0 if not errors else 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
