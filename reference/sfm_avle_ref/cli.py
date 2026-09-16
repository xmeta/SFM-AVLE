from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from .benchmarks import FAMILIES, audit_hidden_benchmark, generate, generate_hidden, make_seed_package, seed_commitment
from .certification import finalize_certificate, validate_ai_governance_report, validate_final_certificate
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
    hs = sub.add_parser("make-seed-package")
    hs.add_argument("--seed", type=int)
    hs.add_argument("--output", required=True)
    cs = sub.add_parser("commit-seed")
    cs.add_argument("path")
    gh = sub.add_parser("generate-hidden")
    gh.add_argument("--family", required=True, choices=FAMILIES)
    gh.add_argument("--seed-package", required=True)
    gh.add_argument("--count", type=int, default=8)
    gh.add_argument("--split-id", default="hidden-certification")
    gh.add_argument("--output")
    ah = sub.add_parser("audit-hidden")
    ah.add_argument("hidden")
    ah.add_argument("--public", action="append", default=[])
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
    vc.add_argument("--evaluation-report")
    args = parser.parse_args(argv)
    if args.cmd == "generate":
        _dump(generate(args.family, seed=args.seed, count=args.count), args.output); return 0
    if args.cmd == "make-seed-package":
        _dump(make_seed_package(seed=args.seed), args.output); return 0
    if args.cmd == "commit-seed":
        _dump({"seed_commitment_sha256": seed_commitment(_load(args.path))}, None); return 0
    if args.cmd == "generate-hidden":
        _dump(generate_hidden(args.family, seed_package=_load(args.seed_package), count=args.count, split_id=args.split_id), args.output); return 0
    if args.cmd == "audit-hidden":
        public_sets = [_load(path) for path in args.public]
        audit = audit_hidden_benchmark(_load(args.hidden), public_sets)
        _dump(audit, None); return 0 if audit.get("overall_status") == "PASS" else 2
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
        report = source if isinstance(source.get("certification"), dict) else None
        if args.evaluation_report:
            report_path = Path(args.evaluation_report)
            report = _load(args.evaluation_report)
            draft["identity"]["evaluation_report_sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()
        elif report is not None:
            draft["identity"]["evaluation_report_sha256"] = hashlib.sha256(Path(args.path).read_bytes()).hexdigest()
        if report is not None:
            governance_errors = validate_ai_governance_report(draft, report, repo=Path.cwd())
            if governance_errors:
                raise ValueError("invalid AI benchmark governance: " + "; ".join(governance_errors))
        _dump(finalize_certificate(draft, repo=Path.cwd()), args.output); return 0
    if args.cmd == "validate-certificate":
        cert = _load(args.path)
        errors = validate_final_certificate(cert, repo=Path.cwd())
        if args.evaluation_report:
            report_path = Path(args.evaluation_report)
            report = _load(args.evaluation_report)
            if cert.get("identity", {}).get("evaluation_report_sha256") != hashlib.sha256(report_path.read_bytes()).hexdigest():
                errors.append("evaluation_report_sha256 does not match supplied report artifact")
            errors.extend(validate_ai_governance_report(cert, report, repo=Path.cwd()))
        _dump({"valid": not errors, "errors": errors}, None); return 0 if not errors else 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
