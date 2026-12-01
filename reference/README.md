# SFM-AVLE executable reference harness

`reference/` is the **non-normative executable reference implementation** for SFM-AVLE 3.8.0. The normative source remains `SFM-AVLE_3.8.0.adoc` and `spec/3.8.0/`. If code and specification disagree, the specification wins and the harness must be corrected/versioned.

## Scope

The harness fixes implementation choices that can otherwise vary across evaluators:

- deterministic reference generators for `CONFORM`, `KNOWN`, `OPEN`, `ROBUST`, `VERIFY`, `INTERACT`, `BOUNDARY`, and `CROSSMODAL`;
- JSON Schema contracts for benchmark documents, profiles, CMR, and evaluation input;
- a reference JSON CMR plus deterministic canonicalization/equivalence interface;
- executable aggregation for all F/C/V/H/P/X/M/D/E formulas that are mechanically computable once their observations exist;
- exact C3a fidelity-threshold × reuse-horizon aggregation, including positive custom cell weights and `UNDEFINED` propagation;
- domain aggregation, Pareto comparison, CLQI-3, and calibration sensitivity helpers;
- canonical-profile projections pinned to the normative YAML by exact SHA-256;
- §24-compatible minimum-report generation with reference implementation version and Git commit;
- golden edge-case fixtures and deterministic tests;
- an adapter for the existing `validation/` CVL-1 synthetic construct-validation suite.

The generated benchmark items are deterministic **reference/conformance fixtures**, not a claim that a small synthetic item set is a scientifically validated certification benchmark. Certification datasets still need the benchmark construction, hidden-set, contamination, population, and CMR-gold requirements of the normative specification.


The checked-in `hidden-seed-conformance.json` is deliberately public and MUST NOT be used as a real certification secret. A real certification run creates a fresh secret+nonce outside the evaluated system, commits only its SHA-256 before the run, and retains the seed package under controlled access.

Known automation and evidence boundaries are documented in `LIMITATIONS.md`. C3a `(fidelity threshold, reuse horizon)` aggregation remains fully executable, and 3.8.0 portable certificate identity and hidden-benchmark governance is executable through `certify` / `validate-certificate`.

## Quick start

No runtime third-party Python package is required.

```bash
PYTHONPATH=reference python3 -m sfm_avle_ref.cli generate --family OPEN --seed 7 --count 4
PYTHONPATH=reference python3 -m sfm_avle_ref.cli make-seed-package --output /tmp/hidden-seed.json
PYTHONPATH=reference python3 -m sfm_avle_ref.cli generate-hidden --family OPEN --seed-package /tmp/hidden-seed.json --count 16 --output /tmp/hidden.json
PYTHONPATH=reference python3 -m sfm_avle_ref.cli audit-hidden /tmp/hidden.json
PYTHONPATH=reference python3 -m sfm_avle_ref.cli score reference/examples/evaluation-input.json
PYTHONPATH=reference python3 -m sfm_avle_ref.cli report reference/examples/evaluation-input.json --output /tmp/sfm-report.json
PYTHONPATH=reference python3 -m sfm_avle_ref.cli certify reference/fixtures/certification-draft.json --evaluation-report reference/fixtures/ai-governance-report.json --output /tmp/sfm-certificate.json
PYTHONPATH=reference python3 -m sfm_avle_ref.cli validate-certificate /tmp/sfm-certificate.json --evaluation-report reference/fixtures/ai-governance-report.json
PYTHONPATH=reference python3 -m unittest discover -s reference/tests -v
```

## Layout

- `sfm_avle_ref/benchmarks.py` — deterministic public/hidden generators, seed commitments, overlap and generator-collapse audits.
- `sfm_avle_ref/cmr.py` — CMR canonicalization and `EQUIVALENT / NOT_EQUIVALENT / UNDECIDED` contract.
- `sfm_avle_ref/scoring.py` — metric-level formulas and edge-case rules.
- `sfm_avle_ref/engine.py` — metric → domain → CLQI execution.
- `sfm_avle_ref/report.py` — §24 report skeleton/population and implementation pinning.
- `sfm_avle_ref/certification.py` — portable certificate canonicalization, content-addressed ID generation, artifact binding, and final validation.
- `sfm_avle_ref/profiles.py` — canonical manifest projection and SHA-256 pinning.
- `sfm_avle_ref/validation_adapter.py` — import of framework construct-validation summary evidence.
- `schemas/` — machine-readable contracts, including the byte-identical copy of the normative portable-certification schema.
- `profiles/` — cached executable projections of the current 3.8.0 canonical manifests (`CR-T/5.0.0`, `CR-S/5.0.0`, `AV-M/4.0.0`, `IL-A/4.0.1`); tests detect drift from normative YAML.
- `fixtures/` — golden denominator-zero, unreachable, N/A, UNDECIDED, cross-modal, hidden-seed/governance, and reference-only certification conformance cases.
- `tests/` — conformance and determinism tests.
- `examples/` — complete 25-metric machine-readable example.

## Automation boundary

The harness computes formulas; it does **not fabricate observations**. The following still require empirical collection, an external system, or human adjudication when applicable:

- H1–H3 human acquisition/processing/audit experiments;
- P1 empirical, P2, and P3 speech/population experiments;
- X3 empirical acoustic/human/TTS/ASR conversion trials;
- E1 population-stratified performance measurements;
- F4 genuinely independent implementations;
- formal-assurance evidence level for V2;
- CMR gold construction, independent annotation, reliability analysis input, and adjudication;
- AI model-family executions and exact model/configuration capture;
- certification decisions that depend on hidden benchmark governance, G1–G9, CVL, or profile-specific claim scope.

For these constructs, the reference implementation accepts measured observations and performs the normative arithmetic/aggregation. It must not substitute synthetic values for missing empirical evidence.

## Versioning and reproducibility

The package version is `0.4.0`. Every generated minimum report contains:

```json
"reference_implementation": {
  "name": "sfm-avle-reference",
  "version": "0.4.0",
  "commit": "<40-hex Git commit>"
}
```

Use a clean committed checkout for certification-oriented runs. `SFM_AVLE_REFERENCE_COMMIT` may be set only when execution occurs from a source bundle without `.git`; the caller is responsible for ensuring that value identifies the exact source used.

## 3.9.0 draft research diagnostics

See [DIAGNOSTICS.md](DIAGNOSTICS.md) for the separately versioned comparison calculator. The 3.8.0 scoring and certificate CLI remain unchanged; this extension does not issue 3.9.0 certificates.

## Public decoder development trials

See [DECODER-TRIAL.md](DECODER-TRIAL.md) for an optional external decoder adapter runner. It collects public-development exact-recovery observations, not canonical scores or certification evidence.

## ローカルLLM接続

[LOCAL-DECODER.md](LOCAL-DECODER.md) に公開開発用のループバック接続と実験入力の準備手順を記載。

## 対応付き公開開発コーパス

[PAIRED-CORPUS.md](PAIRED-CORPUS.md) は共通CMRを用いた3つの限定言語表現の実験入力と制約を記述する。

## 対応付きdecoder比較実験

[PAIRED-STUDY.md](PAIRED-STUDY.md) は初版コーパスの固定、全armの計画束縛・実行・対応比較を記述する。

量化順・述語・動作主の違いが有限世界での真偽に現れる条件と、16式を用いた再計算手順は [PAIRED-SCOPE-CHOICE.md](PAIRED-SCOPE-CHOICE.md) に記載する。

## OpenRouter無料モデルによる公開開発用評価

[OPENROUTER-STUDY.md](OPENROUTER-STUDY.md) は固定無料モデルと日次制限に対応する試験経路を記述する。
