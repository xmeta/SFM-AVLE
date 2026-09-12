# Reference-harness limitations

These are explicit evidence and automation boundaries, not silently imputed defaults.

## No known normative arithmetic blocker for the implemented 3.6.1 metric formulas

Issue #20 was resolved in SFM-AVLE 3.6.1. The harness now implements C3a over every Required `(fidelity threshold, reuse horizon, channel)` cell, including custom strictly-positive cell weights and `UNDEFINED -> q_cost=0` propagation.

## Evidence collection remains external where the specification requires it

The harness does not fabricate human, acoustic, model-family, independent-implementation, formal-assurance, or adjudication evidence. In particular, H/P/E empirical observations, X3 acoustic trials, independent F4 implementations, V2 assurance evidence, CMR gold annotation/reliability/adjudication, hidden benchmark governance, and AI model executions must be supplied by the relevant protocol.

The deterministic benchmark generators are conformance/reference fixtures. They are not by themselves certification-valid hidden datasets or empirical construct-validation evidence.
