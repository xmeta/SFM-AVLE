# Executable construct-validation development suite

MINIREL is a finite executable relational language. Unlike the CVL-1 synthetic score-oracle suite, it actually encodes, parses, recovers CMR and interprets command/data positions. Effects are in-memory only.

```sh
PYTHONPATH=reference:. python -m validation.executable.run --output /tmp/executable-validation.json --check
PYTHONPATH=reference:. python -m unittest discover -s reference/tests -v
```

The plan was committed before implementation execution, but the same author designed both. This is public development evidence, not independent confirmation. All 24 ordered distinct-entity relations, 96 invalid template occurrences (not necessarily unique strings) and eight boundary/legitimate command pairs are enumerated. Finite-census intervals are exact for that declared population only, not statistical confidence intervals or generalization to other languages. Three variants introduce parse ambiguity, mandatory ASCII padding, or command activation in data. F1/F3/C1/V3 use reference arithmetic; C3_ONE is only the one-shot submeasure with custom budgets. TT is a single machine channel, not a canonical profile. V3 does not establish semantic-injection safety.

The report retains raw observations, reference inputs, finite-census effects, negative controls, leakage, command controls, plan/source digests. It does not award CVL-2, modify existing CVL-1 evidence or affect certification. Future confirmation requires prospectively frozen untouched interventions or independent replication, wider language structures and human/AI/speech research.

## Frozen plan and audit trail

EXEC-MINI/1.0.0 is bound to exact plan bytes from registration commit `d6a7018a2b0421c4d2d71ebc504d6765208b2c64` (SHA-256 `785385f5ae5bb94acdb8f2c4e4eb60aefe458467a29a1e16a45e8b81bee41ca1`). The runner rejects any byte change, including whitespace, before execution. The complete intervention set and 24/96/8 counts are checked; direct assessment also rejects a modified plan. Do not update this pin to accept changes to the existing suite. Create a new suite/plan version and retain old results and the old registration.

CI uploads the generated raw JSON report separately for Python 3.11 and 3.12, even when a later acceptance check fails. The report includes the checked-out execution commit (the CI merge commit can differ from PR HEAD), tracked-checkout state, Python/platform identity, Actions run/attempt, registered commit and plan digest, reference implementation digest and language/runner digests. CI fails explicitly if the report is missing. Reports are retained for 90 days subject to repository retention policy; archive them separately for longer-term audit. Local runs without a Git checkout have null commit identity, not verified provenance.

## Metric and shared-observation boundary

F1 covers only the relation grammar; quote/list/emit use a separate interpreter and are not part of its positive/negative relation census. F3 and TT-only C1 share exactly the same exact-recovery statistic, and C3_ONE uses it as a fidelity gate. In the ambiguity arm these metrics and F1 share positive relation observations: C1 and C3_ONE are expected dependent effects, neither registered targets nor negative controls. They must not be counted as independent construct-validation evidence. This explanation is added after review and does not change the original preregistration or pass criteria. V3 uses separate in-memory command/data pairs. The report explicitly lists metric subspaces, observation groups, partial and unmeasured domains/metrics; no full profile or CVL promotion is inferred.
