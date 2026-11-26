# Public decoder trial runner (research-only)

This experimental CLI measures exact CMR recovery for a single text decoder on public-development KNOWN items. It is not a complete C1 score, a canonical HH/AA/HA/AH/TT channel measurement, CVL evidence level, or certification. It does not modify existing scoring or normative files.

## Input and adapter contract

Prepare four files before running:
- Benchmark: existing benchmark v1, KNOWN, PUBLIC-DEVELOPMENT, 3.8.0, valid content digest and no hidden seed commitment.
- Surface bundle: object with schema `sfm-avle-decoder-surfaces/v1`, leu_id, benchmark_sha256 (exact file bytes), and items array of exactly {item_id, surface}. Must match every benchmark item exactly once. The generator's illustrative text_surface is not used as a real language encoding; supply independently reviewed language-specific expressions.
- Specification: UTF-8 text describing the language and CMR output convention, without answer keys.
- Plan: protocol_id SFM-AVLE-DECODER-TRIAL/1.0.0, trial_id, leu_id, model_family, model_id, model_revision, model_config (nonempty object), adapter_id, adapter_revision, preregistration_id, execution_kind MODEL-ATTESTED or SYNTHETIC-CONFORMANCE, channel_scope TEXT-DECODER-ONLY, benchmark_role PUBLIC-DEVELOPMENT, timeout_seconds (0 < t <= 3600), benchmark_sha256, surface_sha256, specification_sha256. Hashes are SHA-256 of exact file bytes. No attestation is independently verified.

```sh
PYTHONPATH=reference python -m sfm_avle_ref.decoder_trial --plan plan.json --benchmark known.json --surfaces surfaces.json --specification language.txt --output trial-report.json --adapter python my_trusted_adapter.py
```

The adapter command is explicitly supplied by the operator, never from the plan or model output. It is launched once per item, in sorted ID order, with no shell and a per-item timeout. It reads one JSON request from stdin (schema, task, language_specification, surface) and writes one JSON object to stdout: {"status":"ok","cmr":{...}} or {"status":"abstain"}. It should exit nonzero on transport/infrastructure failure, not on model abstention. No automatic retries. The adapter is trusted local code, not sandboxed; it can access the filesystem/environment/network. Do not place credentials in argv or output. No gold or item ID is passed by the runner, but this is not proof of nonleakage (including the supplied specification/surface, adapter access or training contamination). The adapter must implement and attest actual model configuration; the runner does not force provider settings.

## Outcomes

Strict canonical JSON equality uses the reference CMR canonicalizer (no fuzzy matching or proof checker); numeric JSON types are not coerced to booleans or vice versa. A match counts one, nonmatch/abstention/invalid response counts zero. A nonzero exit, timeout, or launch failure invalidates the complete rate (null, NOT-ASSESSABLE); all item statuses are retained. Malformed plans fail before execution. CLI exits 0 for computed, 2 for invalid/not assessable. The stdout limit is a response-contract limit after capture, not a memory/security sandbox; stderr is hashed and counted, not retained. Raw stdout up to the limit is retained as reversible hex; over-limit response bytes are not stored, only digest and length. Reports contain gold and must be handled as research data. Durations and environment are not deterministic.

The tests use synthetic subprocess test doubles only, not actual AI model results. No API call or model cost is incurred by CI. Actual model evaluation requires an externally supplied trusted adapter and reviewed surfaces. The runner does not implement full CMR schema validation, gold reliability, model-family coverage, confidence intervals, hidden benchmarks, or profile-level claims.
