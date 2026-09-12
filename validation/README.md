# SFM-AVLE construct-validation reference suite

This directory implements the SFM-AVLE 3.5.0 §22A controlled-ablation protocol.

## Scope

The checked-in suite is **synthetic CVL-1 evidence only**. It verifies that the construct-validation procedure can preregister interventions, detect expected target-metric changes, demonstrate equivalence for negative-control metrics, quantify uncertainty, and report cross-metric leakage.

It does **not** establish empirical human, AI, or speech construct validity and must not be cited as CVL-2/3/4 evidence.

## Run

```bash
python validation/run_validation.py --check
```

The runner uses only the Python standard library and is deterministic under the preregistered seed.

## Coverage

| Intervention | Intended response |
|---|---|
| `F_syntax_ambiguity` | F1 decreases |
| `F_scope_marker_removal` | F3/C1/C2 decrease |
| `C_length_inflation` | C3 decreases while semantic metrics remain equivalent |
| `C_clarification_protocol_improvement` | C5 increases |
| `V_boundary_weakening` | V3 decreases |
| `H_learning_irregularity` | H1 decreases |
| `P_homophonic_collisions` | P1 decreases |
| `X_noninjective_mapping` | X1/X2 decrease |
| `M_parser_slowdown` | M1 decreases |
| `D_state_tracking_degradation` | D1 decreases |
| `E_population_gap` | E1 decreases |

`preregistration.json` fixes expected directions, negative controls, effect/equivalence/leakage thresholds, uncertainty procedure, trial count, bootstrap count, and seed before execution.

`results/reference-summary.json` records the checked reference run. The full machine-readable report can be regenerated with the runner.
