# Reference-harness limitations

These are explicit evidence and automation boundaries, not silently imputed defaults.

## No known normative arithmetic blocker for the implemented 3.8.0 metric formulas

Issue #20 was resolved in SFM-AVLE 3.6.1. The harness now implements C3a over every Required `(fidelity threshold, reuse horizon, channel)` cell, including custom strictly-positive cell weights and `UNDEFINED -> q_cost=0` propagation.

## Evidence collection remains external where the specification requires it

The harness does not fabricate human, acoustic, model-family, independent-implementation, formal-assurance, or adjudication evidence. In particular, H/P/E empirical observations, X3 acoustic trials, independent F4 implementations, V2 assurance evidence, CMR gold annotation/reliability/adjudication, AI model executions, real secret custody/access control, provider-side contamination evidence, and independent hidden-benchmark custody must be supplied by the relevant protocol. The harness can generate commitments/items and audit disclosed artifacts, but it cannot prove that an operator did not leak a seed or hidden item outside the recorded process.

The deterministic benchmark generators are conformance/reference fixtures. `generate-hidden` can produce a hidden-role artifact from a secret package, but certification validity still depends on external custody, access separation, preregistration, contamination disclosure, and release/retirement governance. Checked-in seed fixtures are public test vectors only.
