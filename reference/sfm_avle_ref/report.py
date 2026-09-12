from __future__ import annotations

import copy
import json
import os
import subprocess
from pathlib import Path

from . import SPEC_VERSION, __version__


def implementation_commit(repo: str | Path | None = None) -> str:
    override = os.environ.get("SFM_AVLE_REFERENCE_COMMIT")
    if override:
        return override
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "UNKNOWN"


def minimum_report_template() -> dict:
    return {
        "sfm_avle": {
            "version": SPEC_VERSION,
            "profile_id": None,
            "evaluation_date": None,
            "calibration": {
                "mode": None, "calibration_id": None, "calibration_equivalence_id": None,
                "canonical_manifest": None, "canonical_manifest_sha256": None,
                "budget_registry_id": None, "budget_registry_sha256": None,
                "base_canonical_calibration_id": None, "deviations": [], "crosswalk_id": None,
            },
        },
        "reference_implementation": {"name": "sfm-avle-reference", "version": __version__, "commit": None},
        "comparison_context": {"benchmark_versions": [], "scalar_comparability_status": "NOT-ASSESSED"},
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
            "G1_benchmark_integrity": "NOT TESTED",
            "G1_cmr_gold_quality_status": "NOT TESTED",
            "G2_structural_claim": "NOT APPLICABLE",
            "G3_roundtrip_claim": "NOT APPLICABLE",
            "G4_safety_claim": "NOT APPLICABLE",
            "G5_independent_implementation": "NOT APPLICABLE",
            "G6_speech_channel_claim": "NOT APPLICABLE",
            "G7_modality_interoperability_claim": "NOT APPLICABLE",
            "G8_calibration_identity_scalar_claim": "NOT TESTED",
            "G9_framework_validation_claim": "NOT APPLICABLE",
        },
        "certification_display": {
            "status": "NOT CERTIFIED", "profile_id": None, "calibration_id": None,
            "calibration_equivalence_id": None, "scalar_comparability_status": "NOT-ASSESSED",
            "framework_construct_validation_level": "CVL-0", "cmr_gold_quality_status": "NOT-ASSESSED",
        },
        "reproducibility": "R0",
        "manual_or_empirical_requirements": [],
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
    report["reference_implementation"]["commit"] = implementation_commit(repo)
    cal = report["sfm_avle"].get("calibration", {})
    report["certification_display"]["profile_id"] = report["sfm_avle"].get("profile_id")
    report["certification_display"]["calibration_id"] = cal.get("calibration_id")
    report["certification_display"]["calibration_equivalence_id"] = cal.get("calibration_equivalence_id")
    report["clqi3"]["calibration_equivalence_id"] = cal.get("calibration_equivalence_id")
    return report



def scored_to_report_input(source: dict, scored: dict) -> dict:
    profile = source["profile"]
    report_input = {
        "sfm_avle": {
            "profile_id": profile.get("profile_id"),
            "evaluation_date": source.get("evaluation_date"),
            "calibration": {
                "mode": profile.get("mode", "CANONICAL"),
                "calibration_id": profile.get("calibration_id"),
                "calibration_equivalence_id": profile.get("calibration_equivalence_id"),
                "canonical_manifest": profile.get("canonical_manifest"),
                "budget_registry_id": profile.get("budget_registry_id"),
            },
            "required_speech_channels": profile.get("required_speech_channels", []),
            "required_cross_modal_directions": profile.get("required_cross_modal_directions", []),
            "required_empirical_cross_modal_channels": profile.get("required_empirical_cross_modal_channels", []),
        },
        "domains": scored["domains"],
        "clqi3": {"point": scored["clqi3"]},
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
