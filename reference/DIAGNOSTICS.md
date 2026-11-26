# SFM-AVLE 3.9.0 draft diagnostic calculator

This is a separately versioned, non-normative implementation of §22B. It does not change the 3.8.0 score/report/certificate interfaces, does not issue certificates and provides no empirical CVL evidence.

## Usage

```bash
PYTHONPATH=reference python -m sfm_avle_ref.diagnostics reference/examples/paired-diagnostic.json
PYTHONPATH=reference python -m unittest discover -s reference/tests -v
```

Exit 0 = computed (including NO-SUPPORTED-POLICY); 2 = invalid or not assessable. The output includes an input byte digest and echoes provenance. A COMPUTED status does not validate the research assumptions.

## Input contract

All inputs contain protocol_id SFM-AVLE-COMPARE/1.0.0, kind paired or frontier, and metadata. Metadata contains nonempty leu_ids, benchmark_ids (versioned), profile_id, calibration_id, preregistration_id, evaluation_date, sampling_unit, estimand_scope, missing_data_rule, base_report_sha256 (list of exact SHA-256 digests of underlying reports), and iid_clusters_attested. Frontier also requires fixed_policies_independent_holdout_attested=true. Attestations are not independently verified; reviewers must inspect actual evidence. The reference calculator checks digest shape, not the referenced artifact contents.

- paired: alpha, replicates (integer >= 1000), seed (integer), rows [{cluster_id, a, b}]. A and B are matched cluster summaries; input order does not change the result. No automatic CLQI aggregation. The interval is a pointwise percentile bootstrap, not an equivalence test or simultaneous inference.
- frontier: alpha, thresholds (distinct values in (0,1]), cost_unit, policies [{policy_id, rows:[{cluster_id,fidelity,cost}]}]. All policies use identical cluster IDs. A fixed candidate set and independent iid holdout clusters are essential. The simultaneous fidelity bound is valid under those assumptions; selection of the observed least-cost eligible candidate is not a bound on its expected cost. Failures are included in both fidelity and cost.

Duplicate IDs, missing cells, nonfinite values, out-of-range fidelity and negative costs are invalid; never silently discard them. A missing attestation yields NOT-ASSESSABLE. More complex dependency structures require a preregistered alternative estimator. The example is synthetic conformance data, not a scientific evaluation.

## Remaining research

Benchmark linking, external validity, model interactions and collaborative reasoning are specification-level research protocols, not automated validated estimators. Empirical CVL-2/3, real benchmark generation and independent replication remain outstanding.
