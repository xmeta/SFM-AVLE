"""Frozen three-arm public-development decoder study; descriptive census only."""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

from . import decoder_trial as trial
from . import local_decoder as local
from . import paired_corpus as corpus

PROTOCOL = "PAIR-REL-STUDY/1.0.0"
# Actual manifest bytes from Actions run 45915291410, artifact 15162086098.
# Original generator commit 2c1a426f93aefd07ec4e3e536c4dbe0e7eab4da6.
GOLDEN_MANIFEST_SHA256 = "eed9dabd4adf19dab64b30bcd4a6408937abbd21c98d654fdfab8c73e3670544"
ARMS = ("ja", "en", "mini")
N = 48
MANIFEST = "study-manifest.json"
POLICY = {"repetitions_per_arm": 1, "max_adapter_launches": 144,
          "item_order": "SORTED-ITEM-ID", "retry": "NONE",
          "infrastructure_failure": "FINISH-CURRENT-ARM-THEN-STOP",
          "comparison": "COMPLETE-THREE-ARM-CENSUS-ONLY"}


def frozen_corpus():
    files = corpus.build()
    if corpus.CORPUS_ID != "PAIR-REL/1.0.0" or trial.digest(files["manifest.json"]) != GOLDEN_MANIFEST_SHA256:
        raise ValueError("PAIR-REL/1.0.0 golden manifest mismatch; use a new corpus version")
    manifest = trial.parse_json(files["manifest.json"])
    if set(files) != set(manifest["files"]) | {"manifest.json"}:
        raise ValueError("golden corpus file set mismatch")
    for name, expected in manifest["files"].items():
        if trial.digest(files[name]) != expected:
            raise ValueError(f"golden corpus file digest mismatch: {name}")
    return files


def validate_order(order):
    if not isinstance(order, (list, tuple)) or len(order) != len(ARMS) or set(order) != set(ARMS):
        raise ValueError("order must be a permutation of ja, en, mini")
    return list(order)


def prepare_files(config_raw, evidence_raw, *, study_id, preregistration_id,
                  execution_kind, timeout_seconds, order):
    order = validate_order(order)
    trial.identifier(study_id, "study_id")
    trial.identifier(preregistration_id, "preregistration_id")
    cfg = local.config_from(config_raw)
    files = frozen_corpus()
    files.update({"config.json": config_raw, "model-evidence": evidence_raw})
    arms = []
    for lang in order:
        p, m = local.make_plan(cfg, config_raw, evidence_raw, files["benchmark.json"],
                               files[f"{lang}-surfaces.json"], files[f"{lang}-specification.txt"],
                               trial_id=f"{study_id}/{lang}", preregistration_id=preregistration_id,
                               execution_kind=execution_kind, timeout_seconds=timeout_seconds)
        files[f"{lang}-plan.json"] = p
        files[f"{lang}-adapter-manifest.json"] = m
        arms.append({"language": lang, "leu_id": corpus.LANGUAGES[lang],
                     "plan_sha256": trial.digest(p), "adapter_manifest_sha256": trial.digest(m)})
    study = {"protocol_id": PROTOCOL, "study_id": study_id, "preregistration_id": preregistration_id,
             "execution_kind": execution_kind, "benchmark_role": "PUBLIC-DEVELOPMENT",
             "corpus_id": corpus.CORPUS_ID, "corpus_manifest_sha256": GOLDEN_MANIFEST_SHA256,
             "arm_order": order, "arms": arms, "timeout_seconds": timeout_seconds,
             "policy": POLICY, "max_requested_completion_tokens": POLICY["max_adapter_launches"] * cfg["max_tokens"],
             "prepared_reference_source_sha256": trial.execution_identity()["reference_source_sha256"],
             "files": {name: trial.digest(raw) for name, raw in sorted(files.items())}}
    files[MANIFEST] = local.json_bytes(study)
    return files


def write_bundle(directory, files):
    directory.mkdir()
    for name, data in files.items():
        with (directory / name).open("xb") as out:
            out.write(data)


def verify_bundle(directory, expected_sha256):
    raw = (directory / MANIFEST).read_bytes()
    if trial.digest(raw) != expected_sha256:
        raise ValueError("study manifest does not match externally retained digest")
    study = trial.parse_json(raw)
    if not isinstance(study, dict) or study.get("protocol_id") != PROTOCOL:
        raise ValueError("invalid study protocol")
    # Reconstruct the complete expected file set from frozen corpus and condition.
    # No manifest-supplied filesystem paths or executable arguments.
    expected = prepare_files((directory / "config.json").read_bytes(),
                             (directory / "model-evidence").read_bytes(),
                             study_id=study["study_id"], preregistration_id=study["preregistration_id"],
                             execution_kind=study["execution_kind"], timeout_seconds=study["timeout_seconds"],
                             order=study["arm_order"])
    if raw != expected[MANIFEST]:
        raise ValueError("study plan, reference source, policy or manifest mismatch; reprepare")
    if {p.name for p in directory.iterdir()} != set(expected):
        raise ValueError("study bundle file set mismatch")
    for name, value in expected.items():
        if (directory / name).read_bytes() != value:
            raise ValueError(f"study bundle bytes mismatch: {name}")
    return study, expected


def validate_report(report, lang, files):
    plan_raw = files[f"{lang}-plan.json"]
    plan, golds, surfaces, spec = trial.prepare(plan_raw, files["benchmark.json"],
                                               files[f"{lang}-surfaces.json"],
                                               files[f"{lang}-specification.txt"],
                                               files[f"{lang}-adapter-manifest.json"])
    if (report.get("plan_sha256") != trial.digest(plan_raw) or report.get("plan") != plan
            or report.get("reference_source_sha256") != plan["prepared_reference_source_sha256"]
            or report.get("evidence_role") != "PUBLIC-DEVELOPMENT" or report.get("certification_effect") != "NONE"
            or report.get("n_planned") != N):
        raise ValueError("arm report provenance mismatch")
    rows = report["rows"]
    if len(rows) != N or [r["item_id"] for r in rows] != sorted(golds):
        raise ValueError("arm report item coverage mismatch")
    statuses = ("EXACT-MATCH", "NONMATCH", "ABSTAIN", "INVALID-RESPONSE", "TIMEOUT", "ADAPTER-ERROR")
    counts = dict.fromkeys(statuses, 0)
    for row in rows:
        ident = row["item_id"]
        request = (local.canonical_json(trial.request_for(surfaces[ident], spec)) + "\n").encode("utf-8")
        if (row["surface"] != surfaces[ident] or row["gold"] != golds[ident]
                or row["request_sha256"] != trial.digest(request) or row["status"] not in counts):
            raise ValueError("arm observation mismatch")
        counts[row["status"]] += 1
    complete = counts["TIMEOUT"] == counts["ADAPTER-ERROR"] == 0
    if (report["counts"] != counts or report["status"] != ("COMPUTED" if complete else "NOT-ASSESSABLE")
            or report["exact_recovery_rate"] != (counts["EXACT-MATCH"] / N if complete else None)):
        raise ValueError("arm report outcome mismatch")
    return complete


def comparisons(reports):
    # Called only after all three validated arms completed without infrastructure failure.
    if set(reports) != set(ARMS) or any(r["status"] != "COMPUTED" for r in reports.values()):
        raise ValueError("comparisons require every completed arm")
    outcomes = {lang: {r["item_id"]: r["status"] == "EXACT-MATCH" for r in report["rows"]}
                for lang, report in reports.items()}
    result = []
    for a, b in itertools.combinations(ARMS, 2):
        if set(outcomes[a]) != set(outcomes[b]) or len(outcomes[a]) != N:
            raise ValueError("paired item coverage mismatch")
        table = {"both_match": 0, "a_only": 0, "b_only": 0, "neither_match": 0}
        rows = []
        for ident in sorted(outcomes[a]):
            x, y = outcomes[a][ident], outcomes[b][ident]
            key = "both_match" if x and y else "a_only" if x else "b_only" if y else "neither_match"
            table[key] += 1
            rows.append({"item_id": ident, "a_match": x, "b_match": y})
        result.append({"a": a, "b": b, "n": N, "counts": table,
                       "exact_recovery_difference_a_minus_b": (table["a_only"] - table["b_only"]) / N,
                       "paired_rows": rows})
    return result


def run_study(bundle, expected_sha256, output):
    study, files = verify_bundle(bundle, expected_sha256)
    if output.resolve().is_relative_to(bundle.resolve()):
        raise ValueError("output must be outside immutable bundle")
    output.mkdir()
    for name in ("study-report.json", *(f"{lang}-report.json" for lang in ARMS)):
        trial.preflight_report(output / name)
    reports, saved = {}, {}
    failure = None
    started = []
    for lang in study["arm_order"]:
        try:
            # Revalidate every original byte before each arm; local runner also
            # checks the actual config/evidence and frozen reference at launch.
            verify_bundle(bundle, expected_sha256)
            started.append(lang)
            report = local.run_local(files[f"{lang}-plan.json"], files["benchmark.json"],
                                     files[f"{lang}-surfaces.json"], files[f"{lang}-specification.txt"],
                                     files[f"{lang}-adapter-manifest.json"], bundle / "config.json",
                                     bundle / "model-evidence")
            complete = validate_report(report, lang, files)
            path = output / f"{lang}-report.json"
            trial.publish_report(path, report)
            saved[lang] = trial.digest(path.read_bytes())
            reports[lang] = report
            if not complete:
                failure = {"arm": lang, "reason": "ARM-NOT-ASSESSABLE"}
                break
        except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
            failure = {"arm": lang, "reason": "ARM-EXECUTION-OR-EVIDENCE-ERROR"}
            break
    complete = failure is None and set(reports) == set(ARMS)
    summary = {"protocol_id": PROTOCOL, "study_manifest_sha256": expected_sha256,
               "study": study, "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
               "status": "COMPUTED" if complete else "NOT-ASSESSABLE",
               "started_arms": started, "not_started_arms": [lang for lang in study["arm_order"] if lang not in started],
               "failure": failure, "arm_report_sha256": saved,
               "arm_rates": {lang: reports[lang]["exact_recovery_rate"] if lang in reports else None for lang in ARMS},
               "paired_comparisons": comparisons(reports) if complete else None,
               "limitations": ["Descriptive finite census only; no statistical inference or causal language effect",
                               "One ordered pass; no repeated sampling, order effects or prior model knowledge control",
                               "Model identity/configuration compliance not independently verified",
                               "No actual token usage, C3, full C1, CVL promotion or certification"]}
    trial.publish_report(output / "study-report.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--config", type=Path, required=True)
    prepare.add_argument("--model-evidence", type=Path, required=True)
    prepare.add_argument("--study-id", required=True)
    prepare.add_argument("--preregistration-id", required=True)
    prepare.add_argument("--execution-kind", choices=("MODEL-ATTESTED", "SYNTHETIC-CONFORMANCE"), required=True)
    prepare.add_argument("--timeout-seconds", type=float, required=True)
    prepare.add_argument("--order", nargs=3, choices=ARMS, required=True)
    prepare.add_argument("--bundle", type=Path, required=True)
    for name in ("verify", "run"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--bundle", type=Path, required=True)
        cmd.add_argument("--study-sha256", required=True)
        if name == "run":
            cmd.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            files = prepare_files(args.config.read_bytes(), args.model_evidence.read_bytes(),
                                  study_id=args.study_id, preregistration_id=args.preregistration_id,
                                  execution_kind=args.execution_kind, timeout_seconds=args.timeout_seconds, order=args.order)
            write_bundle(args.bundle, files)
            print(trial.digest(files[MANIFEST]))
        elif args.command == "verify":
            verify_bundle(args.bundle, args.study_sha256)
            print("study bundle verified")
        else:
            result = run_study(args.bundle, args.study_sha256, args.output_directory)
            print(result["status"])
            return 0 if result["status"] == "COMPUTED" else 2
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
