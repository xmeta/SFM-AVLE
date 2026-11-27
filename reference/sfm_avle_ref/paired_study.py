"""Frozen three-arm public-development decoder study; descriptive census only."""
from __future__ import annotations

import argparse
import itertools
import re
from pathlib import Path

from . import decoder_trial as trial
from . import local_decoder as local
from . import paired_corpus as corpus
from . import paired_composition as composition

PROTOCOL = "PAIR-REL-STUDY/1.0.0"
# Actual manifest bytes from Actions run 45915291410, artifact 15162086098.
# Original generator commit 2c1a426f93aefd07ec4e3e536c4dbe0e7eab4da6.
GOLDEN_MANIFEST_SHA256 = "eed9dabd4adf19dab64b30bcd4a6408937abbd21c98d654fdfab8c73e3670544"
ARMS = ("ja", "en", "mini")
N = 48
MANIFEST = "study-manifest.json"
COMP_PROTOCOL = "PAIR-COMP-LOCAL-STUDY/1.0.0"
COMP_PIN = "6243cde572a67dc36f5a86e9a31e9d88b43916a6509b449bc2fe59d5b34b0a13"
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


def frozen_composition():
    corpus_id, pin, n, languages = composition.CORPUS_ID, COMP_PIN, composition.N, composition.LANGUAGES
    files = composition.build()
    raw = files["manifest.json"]
    manifest = trial.parse_json(raw)
    if (trial.digest(raw) != pin or manifest["corpus_id"] != corpus_id
            or set(files) != set(manifest["files"]) | {"manifest.json"}):
        raise ValueError("PAIR-COMP golden manifest mismatch")
    for name, expected in manifest["files"].items():
        if trial.digest(files[name]) != expected:
            raise ValueError("golden corpus file mismatch")
    # Preserve the separately reviewed original bytes in Git as well as the pin.
    archive = Path(__file__).resolve().parents[2] / "validation/empirical/corpora/pair-comp-1.0.0"
    if (archive.is_symlink() or set(p.name for p in archive.iterdir()) != set(files)):
        raise ValueError("PAIR-COMP original corpus file set mismatch")
    for name, raw in files.items():
        path = archive / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != raw:
            raise ValueError("PAIR-COMP original corpus bytes mismatch")
    for lang, leu in languages.items():
        doc = trial.parse_json(files[f"{lang}-surfaces.json"])
        if doc["leu_id"] != leu or len(doc["items"]) != n:
            raise ValueError("PAIR-COMP arm contract mismatch")
    return files



def corpus_contract(corpus_id):
    if corpus_id == corpus.CORPUS_ID:
        return PROTOCOL, GOLDEN_MANIFEST_SHA256, N, corpus.LANGUAGES, frozen_corpus
    if corpus_id == composition.CORPUS_ID:
        return COMP_PROTOCOL, COMP_PIN, composition.N, composition.LANGUAGES, frozen_composition
    raise ValueError("unsupported frozen corpus")


def validate_order(order):
    if not isinstance(order, (list, tuple)) or len(order) != len(ARMS) or set(order) != set(ARMS):
        raise ValueError("order must be a permutation of ja, en, mini")
    return list(order)


def prepare_files(config_raw, evidence_raw, *, study_id, preregistration_id,
                  execution_kind, timeout_seconds, order, corpus_id=corpus.CORPUS_ID):
    protocol, pin, n, languages, loader = corpus_contract(corpus_id)
    policy = dict(POLICY, max_adapter_launches=3*n)
    order = validate_order(order)
    trial.identifier(study_id, "study_id")
    trial.identifier(preregistration_id, "preregistration_id")
    cfg = local.config_from(config_raw)
    files = loader()
    files.update({"config.json": config_raw, "model-evidence": evidence_raw})
    arms = []
    for lang in order:
        p, m = local.make_plan(cfg, config_raw, evidence_raw, files["benchmark.json"],
                               files[f"{lang}-surfaces.json"], files[f"{lang}-specification.txt"],
                               trial_id=f"{study_id}/{lang}", preregistration_id=preregistration_id,
                               execution_kind=execution_kind, timeout_seconds=timeout_seconds)
        files[f"{lang}-plan.json"] = p
        files[f"{lang}-adapter-manifest.json"] = m
        arms.append({"language": lang, "leu_id": languages[lang],
                     "plan_sha256": trial.digest(p), "adapter_manifest_sha256": trial.digest(m)})
    study = {"protocol_id": protocol, "study_id": study_id, "preregistration_id": preregistration_id,
             "execution_kind": execution_kind, "benchmark_role": "PUBLIC-DEVELOPMENT",
             "corpus_id": corpus_id, "corpus_manifest_sha256": pin,
             "arm_order": order, "arms": arms, "timeout_seconds": timeout_seconds,
             "policy": policy, "max_requested_completion_tokens": policy["max_adapter_launches"] * cfg["max_tokens"],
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
    if not isinstance(study, dict):
        raise ValueError("invalid study protocol")
    protocol, _, _, _, _ = corpus_contract(study["corpus_id"])
    if study.get("protocol_id") != protocol:
        raise ValueError("invalid study protocol")
    # Reconstruct the complete expected file set from frozen corpus and condition.
    # No manifest-supplied filesystem paths or executable arguments.
    expected = prepare_files((directory / "config.json").read_bytes(),
                             (directory / "model-evidence").read_bytes(),
                             study_id=study["study_id"], preregistration_id=study["preregistration_id"],
                             execution_kind=study["execution_kind"], timeout_seconds=study["timeout_seconds"],
                             order=study["arm_order"], corpus_id=study["corpus_id"])
    if raw != expected[MANIFEST]:
        raise ValueError("study plan, reference source, policy or manifest mismatch; reprepare")
    if {p.name for p in directory.iterdir()} != set(expected):
        raise ValueError("study bundle file set mismatch")
    for name, value in expected.items():
        if (directory / name).read_bytes() != value:
            raise ValueError(f"study bundle bytes mismatch: {name}")
    return study, expected


def same_json(a, b):
    return local.canonical_json(a) == local.canonical_json(b)


def check_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def verify_observation(row, gold):
    """Rejudge retained scoring bytes; oversized bodies remain unverifiable originals."""
    length, sha, encoded = row["stdout_bytes"], row["stdout_sha256"], row["stdout_hex"]
    raw = None
    if length is None:
        if sha is not None or encoded is not None:
            raise ValueError("absent stdout has inconsistent metadata")
        retention = "NO-STDOUT"
    else:
        if type(length) is not int or length < 0 or not check_digest(sha):
            raise ValueError("invalid stdout length or digest")
        if length > trial.MAX_RESPONSE_BYTES:
            if encoded is not None:
                raise ValueError("oversized stdout must not be retained")
            retention = "OVERSIZED-ORIGINAL-NOT-RETAINED"
        else:
            if not isinstance(encoded, str) or len(encoded) != 2 * length or re.fullmatch(r"[0-9a-f]*", encoded) is None:
                raise ValueError("invalid retained stdout hex")
            raw = bytes.fromhex(encoded)
            if len(raw) != length or trial.digest(raw) != sha:
                raise ValueError("stdout digest or length mismatch")
            retention = "RETAINED-BYTES-VERIFIED"
    stderr_len, stderr_sha = row["stderr_bytes"], row["stderr_sha256"]
    if stderr_len is None:
        if stderr_sha is not None:
            raise ValueError("absent stderr has digest")
    elif type(stderr_len) is not int or stderr_len < 0 or not check_digest(stderr_sha):
        raise ValueError("invalid stderr metadata")
    status, rc, cmr = row["status"], row["returncode"], row["decoded_cmr"]
    if rc is not None and type(rc) is not int:
        raise ValueError("invalid returncode")
    if status == "TIMEOUT":
        if rc is not None or cmr is not None:
            raise ValueError("timeout observation contradiction")
    elif status == "ADAPTER-ERROR":
        if rc == 0 or cmr is not None or (rc is None and length is not None) or (rc is not None and length is None):
            raise ValueError("adapter error observation contradiction")
    else:
        if rc != 0 or length is None:
            raise ValueError("scored observation requires successful adapter and stdout")
        expected, decoded = trial.judge(raw, gold) if raw is not None else ("INVALID-RESPONSE", None)
        if status != expected or not same_json(cmr, decoded):
            raise ValueError("observation does not match rejudged stdout")
    return retention


def validate_report(report, lang, files, *, remote_evidence=None, allow_stopped=False, expected_n=N):
    plan_raw = files[f"{lang}-plan.json"]
    plan, golds, surfaces, spec = trial.prepare(plan_raw, files["benchmark.json"],
                                               files[f"{lang}-surfaces.json"],
                                               files[f"{lang}-specification.txt"],
                                               files[f"{lang}-adapter-manifest.json"])
    if type(expected_n) is not int or expected_n <= 0 or len(golds) != expected_n:
        raise ValueError("unexpected benchmark population")
    manifest_raw = files[f"{lang}-adapter-manifest.json"]
    expected_inputs = {"plan": trial.digest(plan_raw), "benchmark": trial.digest(files["benchmark.json"]),
                       "surfaces": trial.digest(files[f"{lang}-surfaces.json"]),
                       "specification": trial.digest(files[f"{lang}-specification.txt"]),
                       "adapter_manifest": trial.digest(manifest_raw)}
    expected_evidence = {"status": "LOCAL-FILE-DIGESTS-MATCHED",
                         "scope": "adapter module/config/model-evidence file bytes checked; server identity and weights not verified",
                         "config_sha256": trial.digest(files["config.json"]),
                         "model_evidence_sha256": trial.digest(files["model-evidence"]),
                         "prompt_sha256": trial.digest(local.SYSTEM.encode("utf-8")),
                         "endpoint_policy": "NUMERIC-LOOPBACK-ONLY-NO-REDIRECT",
                         "server_model_echo_required": True,
                         "prepared_reference_source_sha256": plan["prepared_reference_source_sha256"]}
    evidence_key = "local_adapter_evidence"
    if remote_evidence is not None:
        expected_evidence = remote_evidence
        evidence_key = "openrouter_adapter_evidence"
    if (report.get("protocol_id") != trial.PROTOCOL
            or report.get("plan_sha256") != trial.digest(plan_raw) or not same_json(report.get("plan"), plan)
            or not same_json(report.get("input_sha256"), expected_inputs)
            or report.get("adapter_manifest_sha256") != trial.digest(manifest_raw)
            or not same_json(report.get("adapter_manifest"), trial.parse_json(manifest_raw))
            or not same_json(report.get(evidence_key), expected_evidence)
            or report.get("execution_environment", {}).get("reference_source_sha256") != plan["prepared_reference_source_sha256"]
            or report.get("reference_source_sha256") != plan["prepared_reference_source_sha256"]
            or report.get("evidence_role") != "PUBLIC-DEVELOPMENT" or report.get("certification_effect") != "NONE"
            or report.get("n_planned") != expected_n):
        raise ValueError("arm report provenance mismatch")
    rows = report["rows"]
    if (not rows or len(rows) > expected_n or (len(rows) != expected_n and not allow_stopped)
            or [r["item_id"] for r in rows] != sorted(golds)[:len(rows)]):
        raise ValueError("arm report item coverage mismatch")
    statuses = ("EXACT-MATCH", "NONMATCH", "ABSTAIN", "INVALID-RESPONSE", "TIMEOUT", "ADAPTER-ERROR")
    counts = dict.fromkeys(statuses, 0)
    retention_counts = dict.fromkeys(("NO-STDOUT", "OVERSIZED-ORIGINAL-NOT-RETAINED", "RETAINED-BYTES-VERIFIED"), 0)
    for row in rows:
        ident = row["item_id"]
        request = (local.canonical_json(trial.request_for(surfaces[ident], spec)) + "\n").encode("utf-8")
        if (row["surface"] != surfaces[ident] or not same_json(row["gold"], golds[ident])
                or row["request_sha256"] != trial.digest(request) or row["status"] not in counts):
            raise ValueError("arm observation mismatch")
        retention_counts[verify_observation(row, golds[ident])] += 1
        counts[row["status"]] += 1
    if allow_stopped:
        errors = [i for i, row in enumerate(rows) if row["status"] in ("TIMEOUT", "ADAPTER-ERROR")]
        if errors not in ([], [len(rows)-1]) or (len(rows) != expected_n and not errors):
            raise ValueError("invalid stopped arm coverage")
    complete = len(rows) == expected_n and counts["TIMEOUT"] == counts["ADAPTER-ERROR"] == 0
    if (not same_json(report["counts"], counts) or report["status"] != ("COMPUTED" if complete else "NOT-ASSESSABLE")
            or not same_json(report["exact_recovery_rate"], counts["EXACT-MATCH"] / expected_n if complete else None)):
        raise ValueError("arm report outcome mismatch")
    if remote_evidence is None:
        if "server_reported_usage" not in report or not same_json(report["server_reported_usage"], local.summarize_usage(rows, expected_n)):
            raise ValueError("server-reported usage summary mismatch")
    return complete, retention_counts


def comparisons(reports, *, expected_n=N):
    # Called only after all three validated arms completed without infrastructure failure.
    if set(reports) != set(ARMS) or any(r["status"] != "COMPUTED" for r in reports.values()):
        raise ValueError("comparisons require every completed arm")
    outcomes = {lang: {r["item_id"]: r["status"] == "EXACT-MATCH" for r in report["rows"]}
                for lang, report in reports.items()}
    result = []
    for a, b in itertools.combinations(ARMS, 2):
        if set(outcomes[a]) != set(outcomes[b]) or len(outcomes[a]) != expected_n:
            raise ValueError("paired item coverage mismatch")
        table = {"both_match": 0, "a_only": 0, "b_only": 0, "neither_match": 0}
        rows = []
        for ident in sorted(outcomes[a]):
            x, y = outcomes[a][ident], outcomes[b][ident]
            key = "both_match" if x and y else "a_only" if x else "b_only" if y else "neither_match"
            table[key] += 1
            rows.append({"item_id": ident, "a_match": x, "b_match": y})
        result.append({"a": a, "b": b, "n": expected_n, "counts": table,
                       "exact_recovery_difference_a_minus_b": (table["a_only"] - table["b_only"]) / expected_n,
                       "paired_rows": rows})
    return result


def run_study(bundle, expected_sha256, output):
    study, files = verify_bundle(bundle, expected_sha256)
    protocol, _, n, _, _ = corpus_contract(study["corpus_id"])
    if output.resolve().is_relative_to(bundle.resolve()):
        raise ValueError("output must be outside immutable bundle")
    output.mkdir()
    for name in ("study-report.json", *(f"{lang}-report.json" for lang in ARMS)):
        trial.preflight_report(output / name)
    reports, saved, checks, unverified = {}, {}, {}, {}
    failure = None
    started = []
    for lang in study["arm_order"]:
        report = None
        try:
            # Revalidate every original byte before each arm; local runner also
            # checks the actual config/evidence and frozen reference at launch.
            verify_bundle(bundle, expected_sha256)
            started.append(lang)
            report = local.run_local(files[f"{lang}-plan.json"], files["benchmark.json"],
                                     files[f"{lang}-surfaces.json"], files[f"{lang}-specification.txt"],
                                     files[f"{lang}-adapter-manifest.json"], bundle / "config.json",
                                     bundle / "model-evidence")
            complete, retention_counts = validate_report(report, lang, files, expected_n=n)
            checks[lang] = retention_counts
            path = output / f"{lang}-report.json"
            trial.publish_report(path, report)
            saved[lang] = trial.digest(path.read_bytes())
            reports[lang] = report
            if not complete:
                failure = {"arm": lang, "reason": "ARM-NOT-ASSESSABLE"}
                break
        except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
            if report is not None and lang not in saved:
                try:
                    path = output / f"{lang}-unverified-report.json"
                    trial.publish_report(path, report)
                    unverified[lang] = trial.digest(path.read_bytes())
                except (OSError, ValueError, TypeError, RecursionError, OverflowError):
                    pass
            failure = {"arm": lang, "reason": "ARM-EXECUTION-OR-EVIDENCE-ERROR"}
            break
    complete = failure is None and set(reports) == set(ARMS)
    summary = {"protocol_id": protocol, "study_manifest_sha256": expected_sha256,
               "study": study, "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
               "status": "COMPUTED" if complete else "NOT-ASSESSABLE",
               "started_arms": started, "not_started_arms": [lang for lang in study["arm_order"] if lang not in started],
               "failure": failure, "arm_report_sha256": saved,
               "observation_retention_counts": checks, "unverified_arm_report_sha256": unverified,
               "arm_rates": {lang: reports[lang]["exact_recovery_rate"] if lang in reports else None for lang in ARMS},
               "paired_comparisons": comparisons(reports, expected_n=n) if complete else None,
               "server_reported_usage": {lang: local.summarize_usage(reports[lang]["rows"], n)
                                         if lang in reports else None for lang in ARMS},
               "limitations": ["Descriptive finite census only; no statistical inference or causal language effect",
                               "One ordered pass; no repeated sampling, order effects or prior model knowledge control",
                               "Model identity/configuration compliance not independently verified",
                               "Optional server-reported token usage is not independently verified; no C3, full C1, CVL promotion or certification"]}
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
    prepare.add_argument("--corpus-id", choices=(corpus.CORPUS_ID, composition.CORPUS_ID), default=corpus.CORPUS_ID)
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
                                  execution_kind=args.execution_kind, timeout_seconds=args.timeout_seconds, order=args.order,
                                  corpus_id=args.corpus_id)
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
