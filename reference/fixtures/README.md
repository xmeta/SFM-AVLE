# Golden edge-case fixtures

These fixtures lock SFM-AVLE 3.8.0 implementation conventions that are easy for independent evaluators to implement differently.

- `denominator-zero.json` — V1 category with no positive gold is excluded, not silently scored as a normal zero category.
- `unreachable.json` — C3/C5 `UNDEFINED` fidelity threshold maps to `q_cost = 0` while remaining diagnostically distinguishable from a finite high cost.
- `na.json` — a Required metric cannot be converted to `N/A` at scoring time.
- `undecided.json` — semantic equivalence `UNDECIDED` remains a distinct state and is never success.
- `crossmodal.json` — X1–X3 score semantic/structural success rather than literal string identity.

- `c3a-reuse.json` — C3a equal/custom weighting and `(tau,h)` aggregation golden values.

- `certification-draft.json` — portable certification identity/canonicalization conformance fixture; reference-only, not an empirical certification.

- `hidden-seed-conformance.json` — public test-only seed package for deterministic commitment/generator conformance; never a real certification secret.
- `ai-governance-report.json` — reference-only governance PASS fixture used to test certificate/report binding.
