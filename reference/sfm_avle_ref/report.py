from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path

from . import SPEC_VERSION, __version__
from .certification import implementation_source_sha256


def implementation_commit(repo: str | Path | None = None) -> str:
    override = os.environ.get("SFM_AVLE_REFERENCE_COMMIT")
    if override:
        return override
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "UNKNOWN"


def _file_sha256(repo: str | Path | None, relpath: str | None) -> str | None:
    if not relpath:
        return None
    root = Path(repo or ".")
    path = root / relpath
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def _gate_results(policy_id: str = "SFM-AVLE-GATES/1.0.0") -> dict:
    defaults = {
        "G1": "NOT TESTED", "G2": "NOT APPLICABLE", "G3": "NOT APPLICABLE",
        "G4": "NOT APPLICABLE", "G5": "NOT APPLICABLE", "G6": "NOT APPLICABLE",
        "G7": "NOT APPLICABLE", "G8": "NOT TESTED", "G9": "NOT APPLICABLE",
    }
    return {g: {"status": status, "criterion_binding": f"{policy_id}#{g}"} for g, status in defaults.items()}


def minimum_report_template() -> dict:
    policy_id = "SFM-AVLE-GATES/1.0.0"
    return {
        "sfm_avle": {
            "version": SPEC_VERSION, "profile_id": None, "evaluation_date": None,
            "calibration": {
                "mode": None, "calibration_id": None, "calibration_equivalence_id": None,
                "canonical_manifest": None, "canonical_manifest_sha256": None,
                "budget_registry_id": None, "budget_registry_path": None, "budget_registry_sha256": None,
                "certification_gate_policy_id": policy_id, "certification_gate_policy_path": None,
                "certification_gate_policy_sha256": None,
                "ai_certification_benchmark_policy_id": None, "ai_certification_benchmark_policy_path": None,
                "ai_certification_benchmark_policy_sha256": None,
                "base_canonical_calibration_id": None, "deviations": [], "crosswalk_id": None,
            },
            "required_text_channels": [], "required_speech_channels": [],
            "required_cross_modal_directions": [], "required_empirical_cross_modal_channels": [],
        },
        "reference_implementation": {
            "name": "sfm-avle-reference", "version": __version__, "commit": None, "source_sha256": None,
        },
        "comparison_context": {"benchmark_versions": [], "scalar_comparability_status": "NOT-ASSESSED"},
        "ai_benchmark_governance": {
            "policy_id": None, "policy_sha256": None, "applicability": "NOT-APPLICABLE",
            "status": "NOT-APPLICABLE",
            "benchmark_roles": {
                "public_development_ids": [], "public_validation_ids": [],
                "hidden_certification_ids": [], "public_fixed_conformance_ids": [],
            },
            "hidden_certification": {
                "generator_id": None, "generator_version": None, "generator_source_sha256": None,
                "seed_commitment_sha256": None, "split_id": None, "item_content_sha256": None,
                "custodian_id": None, "access_log_sha256": None, "generated_at": None, "evaluated_at": None,
                "public_exact_overlap_count": None, "public_exact_overlap_status": "NOT-ASSESSED",
                "diversity_audit_id": None, "generator_collapse_audit_status": "NOT-ASSESSED",
            },
            "contamination_risk": {
                "training_contamination_observability": "UNKNOWN", "public_precursor_release_date": None,
                "model_training_cutoff_or_provider_disclosure": None, "public_sets_used": [],
                "pre_run_hidden_access_principals": [], "benchmark_derived_prompt_tuning": "UNKNOWN",
                "benchmark_derived_few_shot_selection": "UNKNOWN", "benchmark_derived_retrieval": "UNKNOWN",
                "known_or_suspected_leak": "UNKNOWN", "provider_side_benchmark_optimization": "UNKNOWN",
                "mitigations": [], "residual_risk": "UNKNOWN",
            },
            "release_and_retirement": {"release_mode": None, "lifecycle_status": "NOT-ASSESSED", "retirement_reason": None},
            "exception": {"used": False, "reason": None, "alternative_mitigations": []},
        },
        "certification": {
            "schema": "sfm-avle-certification/v1", "certification_id": None,
            "certification_class": "CANONICAL",
            "identity": {
                "spec_version": SPEC_VERSION, "profile_id": None, "calibration_id": None,
                "calibration_equivalence_id": None, "calibration_manifest_sha256": None,
                "budget_registry_id": None, "budget_registry_sha256": None,
                "gate_policy_id": policy_id, "gate_policy_sha256": None, "claim_policies": [],
                "benchmark_set_id": None, "benchmarks": [],
                "implementation": {
                    "implementation_id": "sfm-avle-reference", "implementation_version": __version__,
                    "source_sha256": None, "source_commit": None, "environment_id": None,
                },
                "coverage": {
                    "text_channels": [], "speech_channels": [], "cross_modal_directions": [],
                    "empirical_cross_modal_channels": [],
                },
                "gate_results_sha256": None, "evaluation_report_sha256": None,
                "base_canonical_calibration_id": None, "deviations": [],
            },
            "status": "NOT CERTIFIED", "gate_results": _gate_results(policy_id),
            "reproducibility_level": "R0",
            "lifecycle": {"supersedes": [], "revocation_reference": None},
        },
        "framework_construct_validation": {"overall_level": "CVL-0", "status": "NOT-ASSESSED", "cvl_by_domain": {}},
        "cmr_gold_quality": {"policy_id": "CMR-GOLD-RELIABILITY/1", "overall_status": "NOT-ASSESSED", "layers": {}, "canonicalizer_audit": {}},
        "leu": {}, "channels": {}, "speech_channels": {},
        "core_metrics": {k: {"q": None} for k in ("F1", "F2", "F3", "F4", "C1", "C2", "C3", "C4", "C5")},
        "verification": {k: {"q": None} for k in ("V1", "V2", "V3")},
        "human": {k: {"q": None} for k in ("H1", "H2", "H3")},
        "speech": {k: {"q": None} for k in ("P1", "P2", "P3")},
        "modality_interoperability": {k: {"q": None} for k in ("X1", "X2", "X3", "X4")},
        "machine": {"M1": {"q": None}}, "discourse": {"D1": {"q": None}}, "equity": {"E1": {"q": None}},
        "diagnostics": {}, "domains": {}, "pareto": {"dominated_by": [], "dominates": []},
        "clqi3": {"point": None, "ci95": [None, None], "lower_confidence_bound": None, "calibration_equivalence_id": None},
        "gates": {
            "G1_benchmark_integrity": "NOT TESTED", "G1_cmr_gold_quality_status": "NOT TESTED",
            "G2_structural_claim": "NOT APPLICABLE", "G3_roundtrip_claim": "NOT APPLICABLE",
            "G4_safety_claim": "NOT APPLICABLE", "G5_independent_implementation": "NOT APPLICABLE",
            "G6_speech_channel_claim": "NOT APPLICABLE", "G7_modality_interoperability_claim": "NOT APPLICABLE",
            "G8_calibration_identity_scalar_claim": "NOT TESTED", "G9_framework_validation_claim": "NOT APPLICABLE",
        },
        "certification_display": {
            "certification_id": None, "certification_class": "CANONICAL", "status": "NOT CERTIFIED",
            "spec_version": SPEC_VERSION, "profile_id": None, "calibration_id": None,
            "calibration_equivalence_id": None, "benchmark_set_id": None,
            "implementation_id": "sfm-avle-reference", "implementation_version": __version__,
            "gate_policy_id": policy_id, "ai_benchmark_policy_id": None,
            "ai_benchmark_governance_status": "NOT-APPLICABLE", "contamination_risk": "UNKNOWN",
            "reproducibility_level": "R0",
            "scalar_comparability_status": "NOT-ASSESSED", "cmr_gold_quality_status": "NOT-ASSESSED",
            "framework_construct_validation_level": "CVL-0",
        },
        "reproducibility": "R0", "manual_or_empirical_requirements": [],
    }


def _deep_merge(dst: dict, src: dict) -> dict:
    for key, val in src.items():
        if isinstance(val, dict) and isinstance(dst.get(key), dict):
            _deep_merge(dst[key], val)
        else:
            dst[key] = copy.deepcopy(val)
    return dst


def generate_minimum_report(results: dict, *, repo: str | Path | None = None) -> dict:
    report = minimum_report_template()
    _deep_merge(report, results)
    root = Path(repo or ".")
    commit = implementation_commit(root)
    source_digest = implementation_source_sha256(root)
    report["reference_implementation"].update({"commit": commit, "source_sha256": source_digest})

    sfm = report["sfm_avle"]
    cal = sfm.get("calibration", {})
    cal["canonical_manifest_sha256"] = cal.get("canonical_manifest_sha256") or _file_sha256(root, cal.get("canonical_manifest"))
    cal["budget_registry_sha256"] = cal.get("budget_registry_sha256") or _file_sha256(root, cal.get("budget_registry_path"))
    cal["certification_gate_policy_sha256"] = cal.get("certification_gate_policy_sha256") or _file_sha256(root, cal.get("certification_gate_policy_path"))
    cal["ai_certification_benchmark_policy_sha256"] = cal.get("ai_certification_benchmark_policy_sha256") or _file_sha256(root, cal.get("ai_certification_benchmark_policy_path"))

    cert = report["certification"]
    cert["certification_class"] = "CUSTOM" if cal.get("mode") == "CUSTOM" else "CANONICAL"
    cert["reproducibility_level"] = report.get("reproducibility", "R0")
    identity = cert["identity"]
    identity.update({
        "spec_version": sfm.get("version"), "profile_id": sfm.get("profile_id"),
        "calibration_id": cal.get("calibration_id"), "calibration_equivalence_id": cal.get("calibration_equivalence_id"),
        "calibration_manifest_sha256": cal.get("canonical_manifest_sha256"),
        "budget_registry_id": cal.get("budget_registry_id"), "budget_registry_sha256": cal.get("budget_registry_sha256"),
        "gate_policy_id": cal.get("certification_gate_policy_id") or identity.get("gate_policy_id"),
        "gate_policy_sha256": cal.get("certification_gate_policy_sha256"),
        "base_canonical_calibration_id": cal.get("base_canonical_calibration_id"),
        "deviations": cal.get("deviations", []),
    })
    ai_policy_id = cal.get("ai_certification_benchmark_policy_id")
    ai_policy_sha = cal.get("ai_certification_benchmark_policy_sha256")
    if ai_policy_id and ai_policy_id != "NOT-APPLICABLE":
        identity["claim_policies"] = [
            p for p in identity.get("claim_policies", [])
            if isinstance(p, dict) and p.get("policy_id") != ai_policy_id
        ]
        identity["claim_policies"].append({"policy_id": ai_policy_id, "content_sha256": ai_policy_sha})
        gov = report["ai_benchmark_governance"]
        gov.update({"policy_id": ai_policy_id, "policy_sha256": ai_policy_sha, "applicability": "REQUIRED"})
        if gov.get("status") == "NOT-APPLICABLE":
            gov["status"] = "NOT-ASSESSED"

    identity["implementation"].update({
        "implementation_id": "sfm-avle-reference", "implementation_version": __version__,
        "source_sha256": source_digest, "source_commit": commit,
    })
    identity["coverage"] = {
        "text_channels": sfm.get("required_text_channels", []),
        "speech_channels": sfm.get("required_speech_channels", []),
        "cross_modal_directions": sfm.get("required_cross_modal_directions", []),
        "empirical_cross_modal_channels": sfm.get("required_empirical_cross_modal_channels", []),
    }
    policy_id = identity.get("gate_policy_id") or "SFM-AVLE-GATES/1.0.0"
    if all(isinstance(v, dict) and v.get("criterion_binding", "").startswith("SFM-AVLE-GATES/") for v in cert.get("gate_results", {}).values()):
        cert["gate_results"] = _gate_results(policy_id)

    display = report["certification_display"]
    display.update({
        "certification_id": cert.get("certification_id"), "certification_class": cert["certification_class"],
        "status": cert.get("status"), "spec_version": sfm.get("version"), "profile_id": sfm.get("profile_id"),
        "calibration_id": cal.get("calibration_id"), "calibration_equivalence_id": cal.get("calibration_equivalence_id"),
        "benchmark_set_id": identity.get("benchmark_set_id"), "implementation_id": identity["implementation"].get("implementation_id"),
        "implementation_version": identity["implementation"].get("implementation_version"),
        "gate_policy_id": identity.get("gate_policy_id"),
        "ai_benchmark_policy_id": report["ai_benchmark_governance"].get("policy_id"),
        "ai_benchmark_governance_status": report["ai_benchmark_governance"].get("status"),
        "contamination_risk": report["ai_benchmark_governance"].get("contamination_risk", {}).get("residual_risk", "UNKNOWN"),
        "reproducibility_level": cert.get("reproducibility_level"),
    })
    report["clqi3"]["calibration_equivalence_id"] = cal.get("calibration_equivalence_id")
    return report


def scored_to_report_input(source: dict, scored: dict) -> dict:
    profile = source["profile"]
    report_input = {
        "sfm_avle": {
            "profile_id": profile.get("profile_id"), "evaluation_date": source.get("evaluation_date"),
            "calibration": {
                "mode": profile.get("mode", "CANONICAL"), "calibration_id": profile.get("calibration_id"),
                "calibration_equivalence_id": profile.get("calibration_equivalence_id"),
                "canonical_manifest": profile.get("canonical_manifest"),
                "canonical_manifest_sha256": profile.get("canonical_manifest_sha256"),
                "budget_registry_id": profile.get("budget_registry_id"), "budget_registry_path": profile.get("budget_registry_path"),
                "certification_gate_policy_id": profile.get("certification_gate_policy_id"),
                "certification_gate_policy_path": profile.get("certification_gate_policy_path"),
                "ai_certification_benchmark_policy_id": profile.get("ai_certification_benchmark_policy_id"),
                "ai_certification_benchmark_policy_path": profile.get("ai_certification_benchmark_policy_path"),
                "base_canonical_calibration_id": profile.get("base_canonical_calibration_id"),
                "deviations": profile.get("deviations", []),
            },
            "required_text_channels": profile.get("required_text_channels", []),
            "required_speech_channels": profile.get("required_speech_channels", []),
            "required_cross_modal_directions": profile.get("required_cross_modal_directions", []),
            "required_empirical_cross_modal_channels": profile.get("required_empirical_cross_modal_channels", []),
        },
        "domains": scored["domains"], "clqi3": {"point": scored["clqi3"]},
        "manual_or_empirical_requirements": scored["manual_or_empirical_requirements"],
    }
    section = {}
    for m in ("F1", "F2", "F3", "F4", "C1", "C2", "C3", "C4", "C5"): section[m] = "core_metrics"
    for m in ("V1", "V2", "V3"): section[m] = "verification"
    for m in ("H1", "H2", "H3"): section[m] = "human"
    for m in ("P1", "P2", "P3"): section[m] = "speech"
    for m in ("X1", "X2", "X3", "X4"): section[m] = "modality_interoperability"
    section.update({"M1": "machine", "D1": "discourse", "E1": "equity"})
    for metric, q in scored["metric_scores"].items():
        report_input.setdefault(section[metric], {}).setdefault(metric, {})["q"] = q
        detail = scored.get("metric_details", {}).get(metric) or {}
        report_input[section[metric]][metric].update(detail)
    return report_input


def write_report(results: dict, output: str | Path, *, repo: str | Path | None = None) -> dict:
    report = generate_minimum_report(results, repo=repo)
    Path(output).write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return report
