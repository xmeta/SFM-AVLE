from __future__ import annotations

import json
from pathlib import Path


def load_construct_validation(summary_path: str | Path) -> dict:
    data = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    target_failures = [k for k, v in data.get("target_effects", {}).items() if not isinstance(v, dict)]
    return {
        "overall_level": data.get("evidence_claim", "CVL-0"),
        "status": "PASS" if data.get("overall_pass") else "FAIL",
        "suite_id": data.get("suite_id"),
        "suite_version": None,
        "suite_digest": None,
        "cvl_by_domain": {},
        "target_effect_failures": target_failures,
        "discriminant_validity_failures": [] if data.get("stable_controls_all_equivalent") else ["stable-controls"],
        "cross_metric_leakage_failures": [] if data.get("max_cross_metric_leakage_ratio", 1) <= 0.25 else ["leakage-threshold"],
        "empirical_scope_note": data.get("interpretation", ""),
    }
