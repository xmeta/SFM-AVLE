from __future__ import annotations

import hashlib
from pathlib import Path

_LIST_KEYS = {
    "required_metrics", "required_text_channels", "required_speech_channels",
    "required_cross_modal_directions", "required_empirical_cross_modal_channels",
}
_SCALAR_KEYS = {
    "profile_id", "calibration_id", "calibration_equivalence_id", "mode",
    "budget_registry_id", "budget_registry_path", "certification_gate_policy_id", "certification_gate_policy_path",
    "ai_certification_benchmark_policy_id", "ai_certification_benchmark_policy_path",
}


def manifest_projection(path: str | Path) -> dict:
    p = Path(path)
    lines = p.read_text(encoding="utf-8").splitlines()
    out: dict[str, object] = {"canonical_manifest": p.as_posix()}
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line or line.startswith(" ") or ":" not in line:
            i += 1; continue
        key, raw = line.split(":", 1)
        raw = raw.strip()
        if key in _SCALAR_KEYS:
            out[key] = raw
        elif key in _LIST_KEYS:
            vals = []
            if raw == "[]":
                out[key] = vals; i += 1; continue
            j = i + 1
            while j < len(lines) and lines[j].startswith("- "):
                vals.append(lines[j][2:].strip())
                j += 1
            out[key] = vals
            i = j; continue
        i += 1
    out["canonical_manifest_sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


CURRENT_CANONICAL_MANIFESTS = {
    "CR-T": "CR-T-5.0.0.yaml",
    "CR-S": "CR-S-5.0.0.yaml",
    "AV-M": "AV-M-4.0.0.yaml",
    "IL-A": "IL-A-4.0.1.yaml",
}


def load_canonical_profiles(repo: str | Path = ".") -> dict[str, dict]:
    root = Path(repo)
    found = {}
    cal_dir = root / "spec/3.8.0/calibration"
    for profile_id, filename in CURRENT_CANONICAL_MANIFESTS.items():
        p = cal_dir / filename
        proj = manifest_projection(p)
        try:
            proj["canonical_manifest"] = p.relative_to(root).as_posix()
        except ValueError:
            proj["canonical_manifest"] = p.as_posix()
        if proj.get("profile_id") != profile_id:
            raise ValueError(f"canonical profile mismatch: {filename}")
        found[profile_id] = proj
    return found
