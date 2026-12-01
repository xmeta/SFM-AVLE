from __future__ import annotations

import copy
import hashlib
import json
import unicodedata
from pathlib import Path


# Exact released identifiers; admitting a new release requires an explicit review.
ISSUABLE_SPEC_VERSIONS = ("3.8.0",)
VERIFIABLE_SPEC_VERSIONS = ("3.7.0", *ISSUABLE_SPEC_VERSIONS)


def _nfc(value: object) -> object:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [_nfc(x) for x in value]
    if isinstance(value, dict):
        return {_nfc(str(k)): _nfc(v) for k, v in value.items()}
    return value


def _canonical_bytes(value: object) -> bytes:
    normalized = _nfc(value)
    return json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256_object(value: object) -> str:
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _sort_identity_arrays(identity: dict) -> dict:
    out = copy.deepcopy(identity)
    if isinstance(out.get("benchmarks"), list):
        out["benchmarks"] = sorted(
            out["benchmarks"],
            key=lambda x: (str(x.get("benchmark_id", "")), str(x.get("benchmark_version", "")), str(x.get("split_id", "")), str(x.get("content_sha256", ""))),
        )
    cov = out.get("coverage")
    if isinstance(cov, dict):
        for key in ("text_channels", "speech_channels", "cross_modal_directions", "empirical_cross_modal_channels"):
            if isinstance(cov.get(key), list):
                cov[key] = sorted(str(x) for x in cov[key])
    if isinstance(out.get("deviations"), list):
        out["deviations"] = sorted(str(x) for x in out["deviations"])
    if isinstance(out.get("claim_policies"), list):
        out["claim_policies"] = sorted(
            out["claim_policies"],
            key=lambda x: (str(x.get("policy_id", "")), str(x.get("content_sha256", ""))) if isinstance(x, dict) else (str(x), ""),
        )
    return out


def certification_identity_payload(certificate: dict) -> dict:
    return {
        "schema": certificate.get("schema"),
        "certification_class": certificate.get("certification_class"),
        "identity": _sort_identity_arrays(certificate.get("identity", {})),
        "status": certificate.get("status"),
        "reproducibility_level": certificate.get("reproducibility_level"),
    }


def derive_certification_id(certificate: dict) -> str:
    return "SFM-AVLE-CERT/" + sha256_object(certification_identity_payload(certificate))


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _validate_current_artifact_binding(certificate: dict, repo: str | Path) -> list[str]:
    from . import SPEC_VERSION
    from .profiles import load_canonical_profiles

    identity = certificate.get("identity", {})
    if identity.get("spec_version") != SPEC_VERSION:
        return []
    root = Path(repo)
    errors: list[str] = []

    # Any certificate that names current SFM-AVLE normative artifacts must bind their exact bytes.
    current_policy_id = "SFM-AVLE-GATES/1.0.0"
    if identity.get("gate_policy_id") == current_policy_id:
        policy_path = root / "spec/3.8.0/certification/gate-policy-1.0.0.yaml"
        if not policy_path.exists() or identity.get("gate_policy_sha256") != hashlib.sha256(policy_path.read_bytes()).hexdigest():
            errors.append("current artifact mismatch: gate_policy_sha256")
    current_budget_id = "SFM-AVLE-BUDGETS/1.0.4"
    if identity.get("budget_registry_id") == current_budget_id:
        budget_path = root / "spec/3.8.0/calibration/budget-sets-1.0.4.yaml"
        if not budget_path.exists() or identity.get("budget_registry_sha256") != hashlib.sha256(budget_path.read_bytes()).hexdigest():
            errors.append("current artifact mismatch: budget_registry_sha256")

    ai_policy_path = root / "spec/3.8.0/certification/ai-benchmark-policy-1.0.0.yaml"
    expected_ai_policy_sha = hashlib.sha256(ai_policy_path.read_bytes()).hexdigest() if ai_policy_path.exists() else None
    for binding in identity.get("claim_policies", []):
        if isinstance(binding, dict) and binding.get("policy_id") == "AI-CERT-BENCH/1.0.0":
            if binding.get("content_sha256") != expected_ai_policy_sha:
                errors.append("current artifact mismatch: AI certification benchmark policy digest")

    if certificate.get("certification_class") != "CANONICAL":
        return errors
    profile_id = identity.get("profile_id")
    profile = load_canonical_profiles(root).get(profile_id)
    if profile is None:
        return errors + [f"unknown current canonical profile_id: {profile_id}"]
    for key in ("calibration_id", "calibration_equivalence_id", "budget_registry_id"):
        if identity.get(key) != profile.get(key):
            errors.append(f"canonical identity mismatch: {key}")
    if identity.get("calibration_manifest_sha256") != profile.get("canonical_manifest_sha256"):
        errors.append("canonical identity mismatch: calibration_manifest_sha256")
    budget_path = root / str(profile.get("budget_registry_path"))
    if not budget_path.exists() or identity.get("budget_registry_sha256") != hashlib.sha256(budget_path.read_bytes()).hexdigest():
        errors.append("canonical identity mismatch: budget_registry_sha256")
    if identity.get("gate_policy_id") != profile.get("certification_gate_policy_id"):
        errors.append("canonical identity mismatch: gate_policy_id")
    policy_path = root / str(profile.get("certification_gate_policy_path"))
    if not policy_path.exists() or identity.get("gate_policy_sha256") != hashlib.sha256(policy_path.read_bytes()).hexdigest():
        errors.append("canonical identity mismatch: gate_policy_sha256")
    coverage = identity.get("coverage", {})
    expected_coverage = {
        "text_channels": profile.get("required_text_channels", []),
        "speech_channels": profile.get("required_speech_channels", []),
        "cross_modal_directions": profile.get("required_cross_modal_directions", []),
        "empirical_cross_modal_channels": profile.get("required_empirical_cross_modal_channels", []),
    }
    for key, expected in expected_coverage.items():
        actual = coverage.get(key, []) if isinstance(coverage, dict) else []
        if sorted(actual) != sorted(expected):
            errors.append(f"canonical identity mismatch: coverage.{key}")

    ai_policy_id = profile.get("ai_certification_benchmark_policy_id")
    if ai_policy_id and ai_policy_id != "NOT-APPLICABLE":
        ai_policy_path = root / str(profile.get("ai_certification_benchmark_policy_path"))
        expected_ai_sha = hashlib.sha256(ai_policy_path.read_bytes()).hexdigest() if ai_policy_path.exists() else None
        bindings = {
            p.get("policy_id"): p.get("content_sha256")
            for p in identity.get("claim_policies", [])
            if isinstance(p, dict)
        }
        if bindings.get(ai_policy_id) != expected_ai_sha:
            errors.append("canonical identity mismatch: AI certification benchmark policy binding")
    return errors

def validate_final_certificate(certificate: object, repo: str | Path | None = None) -> list[str]:
    if not isinstance(certificate, dict):
        return ["certificate must be an object"]
    errors: list[str] = []
    if certificate.get("schema") != "sfm-avle-certification/v1":
        errors.append("unsupported certification schema")
    if certificate.get("certification_class") not in {"CANONICAL", "CUSTOM"}:
        errors.append("invalid certification_class")
    if certificate.get("status") not in {"PASS", "CONDITIONAL PASS", "FAIL", "NOT CERTIFIED", "NOT APPLICABLE"}:
        errors.append("invalid certification status")
    if certificate.get("reproducibility_level") not in {f"R{i}" for i in range(6)}:
        errors.append("invalid reproducibility_level")
    identity = certificate.get("identity")
    if not isinstance(identity, dict):
        return errors + ["identity must be an object"]
    if identity.get("spec_version") not in VERIFIABLE_SPEC_VERSIONS:
        return errors + ["unsupported spec_version for certificate verification"]
    required = [
        "spec_version", "profile_id", "calibration_id", "calibration_equivalence_id",
        "calibration_manifest_sha256", "budget_registry_id", "budget_registry_sha256",
        "gate_policy_id", "gate_policy_sha256", "benchmark_set_id", "benchmarks",
        "implementation", "coverage", "gate_results_sha256", "evaluation_report_sha256",
    ]
    for key in required:
        if identity.get(key) in (None, "", []):
            errors.append(f"identity missing {key}")
    for key in ("calibration_manifest_sha256", "budget_registry_sha256", "gate_policy_sha256", "gate_results_sha256", "evaluation_report_sha256"):
        if key in identity and not _is_sha256(identity.get(key)):
            errors.append(f"invalid sha256: {key}")
    benches = identity.get("benchmarks")
    if isinstance(benches, list):
        for i, b in enumerate(benches):
            if not isinstance(b, dict):
                errors.append(f"benchmark {i} must be an object"); continue
            for key in ("benchmark_id", "benchmark_version", "content_sha256", "split_id"):
                if b.get(key) in (None, ""):
                    errors.append(f"benchmark {i} missing {key}")
            if b.get("content_sha256") is not None and not _is_sha256(b.get("content_sha256")):
                errors.append(f"benchmark {i} invalid content_sha256")
            if b.get("seed_commitment_sha256") is not None and not _is_sha256(b.get("seed_commitment_sha256")):
                errors.append(f"benchmark {i} invalid seed_commitment_sha256")
    impl = identity.get("implementation")
    if not isinstance(impl, dict):
        errors.append("implementation must be an object")
    else:
        for key in ("implementation_id", "implementation_version", "source_sha256"):
            if impl.get(key) in (None, ""):
                errors.append(f"implementation missing {key}")
        if impl.get("source_sha256") is not None and not _is_sha256(impl.get("source_sha256")):
            errors.append("implementation invalid source_sha256")
        commit = impl.get("source_commit")
        if commit is not None and (not isinstance(commit, str) or len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit)):
            errors.append("implementation invalid source_commit")
    cov = identity.get("coverage")
    if not isinstance(cov, dict):
        errors.append("coverage must be an object")
    else:
        for key in ("text_channels", "speech_channels", "cross_modal_directions", "empirical_cross_modal_channels"):
            if not isinstance(cov.get(key), list):
                errors.append(f"coverage {key} must be an array")
    claim_policies = identity.get("claim_policies")
    allowed_policy_ids = {identity.get("gate_policy_id")}
    if not isinstance(claim_policies, list):
        errors.append("claim_policies must be an array")
    else:
        for i, item in enumerate(claim_policies):
            if not isinstance(item, dict):
                errors.append(f"claim policy {i} must be an object")
                continue
            policy_id = item.get("policy_id")
            if not policy_id:
                errors.append(f"claim policy {i} missing policy_id")
            else:
                allowed_policy_ids.add(policy_id)
            if not _is_sha256(item.get("content_sha256")):
                errors.append(f"claim policy {i} invalid content_sha256")
    if certificate.get("certification_class") == "CUSTOM":
        if "base_canonical_calibration_id" not in identity:
            errors.append("CUSTOM identity missing base_canonical_calibration_id")
        if not isinstance(identity.get("deviations"), list):
            errors.append("CUSTOM identity missing deviations")
    gates = certificate.get("gate_results")
    if not isinstance(gates, dict):
        errors.append("gate_results must be an object")
    else:
        for name in (f"G{i}" for i in range(1, 10)):
            result = gates.get(name)
            if not isinstance(result, dict):
                errors.append(f"gate_results missing {name}"); continue
            if result.get("status") not in {"PASS", "CONDITIONAL", "FAIL", "NOT APPLICABLE", "NOT TESTED"}:
                errors.append(f"invalid {name} status")
            binding = result.get("criterion_binding")
            if not binding:
                errors.append(f"missing {name} criterion_binding")
            else:
                policy_id = str(binding).split("#", 1)[0]
                if policy_id not in allowed_policy_ids:
                    errors.append(f"unbound criterion policy for {name}: {policy_id}")
        if identity.get("gate_policy_id") == "SFM-AVLE-GATES/1.0.0":
            for name in ("G4", "G5"):
                result = gates.get(name, {})
                if result.get("status") in {"PASS", "CONDITIONAL"}:
                    policy_id = str(result.get("criterion_binding", "")).split("#", 1)[0]
                    if policy_id == "SFM-AVLE-GATES/1.0.0":
                        errors.append(f"{name} assessed claim requires claim-specific policy binding")
    if isinstance(gates, dict):
        gate_statuses = [gates[g].get("status") for g in (f"G{i}" for i in range(1, 10)) if isinstance(gates.get(g), dict)]
        cert_status = certificate.get("status")
        if cert_status == "PASS":
            if any(x in {"FAIL", "CONDITIONAL", "NOT TESTED"} for x in gate_statuses):
                errors.append("PASS certificate contains non-PASS/non-NA gate status")
            if gates.get("G1", {}).get("status") != "PASS" or gates.get("G8", {}).get("status") != "PASS":
                errors.append("PASS certificate requires G1 and G8 PASS")
        elif cert_status == "CONDITIONAL PASS":
            if any(x == "FAIL" for x in gate_statuses):
                errors.append("CONDITIONAL PASS certificate contains FAIL gate")
            if not any(x == "CONDITIONAL" for x in gate_statuses):
                errors.append("CONDITIONAL PASS requires at least one CONDITIONAL gate")
            if gates.get("G1", {}).get("status") == "NOT TESTED" or gates.get("G8", {}).get("status") == "NOT TESTED":
                errors.append("CONDITIONAL PASS requires G1/G8 assessed")
        elif cert_status == "FAIL" and not any(x == "FAIL" for x in gate_statuses):
            errors.append("FAIL certificate requires at least one FAIL gate")

    lifecycle = certificate.get("lifecycle")
    if not isinstance(lifecycle, dict) or not isinstance(lifecycle.get("supersedes"), list):
        errors.append("lifecycle.supersedes must be an array")
    cert_id = certificate.get("certification_id")
    if not isinstance(cert_id, str) or not cert_id.startswith("SFM-AVLE-CERT/") or len(cert_id) != len("SFM-AVLE-CERT/") + 64:
        errors.append("invalid certification_id")
    elif cert_id != derive_certification_id(certificate):
        errors.append("certification_id does not match canonical identity payload")
    if isinstance(gates, dict) and isinstance(identity, dict):
        expected_gate_digest = sha256_object(gates)
        if identity.get("gate_results_sha256") != expected_gate_digest:
            errors.append("gate_results_sha256 does not match gate_results")
    if repo is not None:
        errors.extend(_validate_current_artifact_binding(certificate, repo))
    return errors


def validate_ai_governance_report(certificate: dict, report: dict, repo: str | Path | None = None) -> list[str]:
    from . import SPEC_VERSION

    identity = certificate.get("identity", {}) if isinstance(certificate, dict) else {}
    if identity.get("spec_version") not in VERIFIABLE_SPEC_VERSIONS:
        return ["unsupported spec_version for certificate verification"]
    if identity.get("spec_version") != SPEC_VERSION:
        return []
    coverage = identity.get("coverage", {}) if isinstance(identity, dict) else {}
    ai_text = {"HA", "AH", "AA"}
    ai_speech = {"S-HA", "S-AH", "S-AA"}
    has_ai = bool(ai_text.intersection(coverage.get("text_channels", [])) or ai_speech.intersection(coverage.get("speech_channels", [])))
    if not has_ai:
        return []
    errors: list[str] = []
    gov = report.get("ai_benchmark_governance") if isinstance(report, dict) else None
    if not isinstance(gov, dict):
        return ["AI-containing certificate missing ai_benchmark_governance report block"]
    if gov.get("applicability") != "REQUIRED":
        errors.append("AI benchmark governance applicability must be REQUIRED")
    policy_id = gov.get("policy_id")
    policy_sha = gov.get("policy_sha256")
    bindings = {
        x.get("policy_id"): x.get("content_sha256")
        for x in identity.get("claim_policies", []) if isinstance(x, dict)
    }
    if not policy_id or bindings.get(policy_id) != policy_sha:
        errors.append("AI benchmark governance policy is not bound into certificate claim_policies")
    if repo is not None and policy_id == "AI-CERT-BENCH/1.0.0":
        path = Path(repo) / "spec/3.8.0/certification/ai-benchmark-policy-1.0.0.yaml"
        expected = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if policy_sha != expected:
            errors.append("AI benchmark governance policy digest does not match normative artifact")

    status = gov.get("status")
    cert_status = certificate.get("status")
    if status == "PASS":
        hidden = gov.get("hidden_certification", {})
        required = ("generator_id", "generator_version", "generator_source_sha256", "seed_commitment_sha256", "split_id", "item_content_sha256", "custodian_id", "access_log_sha256")
        for key in required:
            if hidden.get(key) in (None, ""):
                errors.append(f"AI governance PASS missing hidden_certification.{key}")
        for key in ("generator_source_sha256", "seed_commitment_sha256", "item_content_sha256", "access_log_sha256"):
            if hidden.get(key) is not None and not _is_sha256(hidden.get(key)):
                errors.append(f"AI governance invalid SHA-256: hidden_certification.{key}")
        if hidden.get("public_exact_overlap_count") != 0 or hidden.get("public_exact_overlap_status") != "PASS":
            errors.append("AI governance PASS requires zero public exact overlap")
        if hidden.get("generator_collapse_audit_status") != "PASS":
            errors.append("AI governance PASS requires generator collapse audit PASS")
        release = gov.get("release_and_retirement", {})
        if release.get("release_mode") not in {"EMBARGOED-ACTIVE", "RELEASE-ON-RETIREMENT", "NEVER-PUBLIC-SEED-ESCROWED"}:
            errors.append("AI governance PASS requires a valid release_mode")
        commitment = hidden.get("seed_commitment_sha256")
        benches = identity.get("benchmarks", [])
        if commitment and not any(isinstance(b, dict) and b.get("seed_commitment_sha256") == commitment for b in benches):
            errors.append("AI governance seed commitment is not present in certificate benchmark identity")
    elif status == "CONTAMINATION-CONTROL-LIMITED":
        if cert_status == "PASS":
            errors.append("CONTAMINATION-CONTROL-LIMITED cannot issue PASS certificate")
        exc = gov.get("exception", {})
        if not exc.get("used") or not exc.get("reason"):
            errors.append("CONTAMINATION-CONTROL-LIMITED requires documented exception")
    elif status == "FAIL":
        if cert_status != "NOT CERTIFIED":
            errors.append("AI benchmark governance FAIL requires NOT CERTIFIED")
    elif status in {"NOT-ASSESSED", None}:
        if cert_status in {"PASS", "CONDITIONAL PASS"}:
            errors.append("AI benchmark governance must be assessed before certification")
    elif status != "NOT-APPLICABLE":
        errors.append("invalid AI benchmark governance status")
    return errors


def finalize_certificate(draft: dict, repo: str | Path | None = None) -> dict:
    cert = copy.deepcopy(draft)
    if not isinstance(cert.get("identity"), dict):
        raise ValueError("identity must be present before finalization")
    if cert["identity"].get("spec_version") not in ISSUABLE_SPEC_VERSIONS:
        raise ValueError("unsupported spec_version for certificate issuance")
    if not isinstance(cert.get("gate_results"), dict):
        raise ValueError("gate_results must be present before finalization")
    cert["identity"]["gate_results_sha256"] = sha256_object(cert["gate_results"])
    cert["certification_id"] = derive_certification_id(cert)
    errors = validate_final_certificate(cert, repo=repo)
    if errors:
        raise ValueError("invalid final certificate: " + "; ".join(errors))
    return cert


def implementation_source_sha256(repo: str | Path = ".") -> str:
    root = Path(repo)
    candidates: list[Path] = []
    candidates.extend(sorted((root / "reference/sfm_avle_ref").glob("*.py")))
    candidates.extend(sorted((root / "reference/schemas").glob("*.json")))
    candidates.extend(sorted((root / "reference/profiles").glob("*.json")))
    candidates.append(root / "reference/pyproject.toml")
    h = hashlib.sha256()
    for path in candidates:
        if not path.exists():
            continue
        rel = path.relative_to(root).as_posix().encode("utf-8")
        h.update(len(rel).to_bytes(4, "big")); h.update(rel)
        data = path.read_bytes(); h.update(len(data).to_bytes(8, "big")); h.update(data)
    return h.hexdigest()
