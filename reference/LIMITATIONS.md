# Reference-harness limitations

These are explicit boundaries, not silently imputed defaults.

## C3a reuse aggregation — normative blocker

SFM-AVLE 3.6.0 leaves the fidelity-threshold index `τ` free in the C3a reuse-score equation and then aggregates only over reuse horizon `h`, while canonical manifests/budgets define both threshold and horizon axes. GitHub Issue #20 tracks the normative fix.

Until #20 is resolved, this harness:

- computes C3 one-shot scoring exactly;
- computes C3 with `reuse: null` where a profile validly makes repeated-use N/A;
- **rejects raw C3a reuse input** with `SPEC-AMBIGUITY-C3A-TAU-AGGREGATION`;
- does not invent an aggregation over `(τ, h)` for certification.

This means the current harness is not yet an exact canonical C3 scorer for profiles that require repeated-use C3a. Issue #6 therefore must remain open until #20 is resolved and conformance fixtures are added.
