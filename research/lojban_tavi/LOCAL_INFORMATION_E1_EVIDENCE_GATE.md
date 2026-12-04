# E1 public-development evidence boundary (unadopted research extension)

Base: bca0198cebc59451cc8581ce266cc9a7ba3fed6b (#166).
The fixed 180 requests, 442066 wire bytes, 5760 generated-token ceiling,
plan and manifest pins, scoring, stopping and full/public replay are unchanged.
The formal 256-request protocol, R1–R6 and #98 acceptance criteria are unchanged.

## Actual offline replay, not model inference

The new evidence gate uses the original runner's build, manifest, score,
replay and publication functions. Its synthetic-only fixtures contain complete
wire, attempt, response, inventory and summary records. All fixture writes
are confined to newly owned temporary directories. The original public
plan is rebuilt and checked against the registered SHA-256. The publication
path verifies full replay, original bytes, and public replay with only
auxiliary records omitted. The existing identifiability classifier is
applied to both actual replay outputs. No runtime execution or network call.

The fixed eight-key public lookup yields 936/936 semantic decisions,
432/432 latent matches, and 0/9 strong fixed-panel predicates. Its
marker-conditioned version yields 936/936 semantic decisions, 396/432
latent matches and 9/9 strong predicates. Both have synthetic token counts
and computed descriptive primary fronts. Neither establishes model origin,
independence, or semantic generalization. Exact compatibility with either
lookup is an output-level diagnostic, not a claim about hidden strategy.

The new assess interface takes original public-development artifacts rather
than accepting a caller's summary, provenance assertion or replay callback.
It returns separate public-panel diagnostics and a fail-closed scientific
admission result. The observed and planned decision denominators, per-arm
and decode-axis results, masked latent matches, and failure categories
are separate. Missing outcomes remain null when unobserved, rather than
being silently treated as incorrect. A malformed observed answer is not
a failed transport. Three synthetic stopped runs distinguish transport,
HTTP and invalid-envelope failures: each has 18 valid observations, one
format-invalid observation, one failed attempt and 160 unattempted requests.
The registered descriptive primary front may legitimately be computed after
the first 18 observations; scientific fronts remain INCOMPLETE/null.

## Separate prospective design candidate

The public synthetic counterfactual candidate constructs 72 abstract
finite-world rows using a fixed public seed. For each of the four axes
(predicate, direction, scope, negation), paired meanings differ in just
that axis. Worlds vary the truth of each meaning. For scope, the entailment
between the two quantifier patterns precludes both opposite signatures
at fixed negation, so two equal-truth control worlds and one distinguishing
world are used. Explicit label maps and field order are counterbalanced.
Two independently expressed finite truth algorithms agree.

With the four original world-target suffixes and a synthetic nuisance marker,
the first-decision projection of the #166 lookup attains 288/576; the
semantic oracle attains 576/576. Within each axis, target, marker, label map
and presentation-order cell, truth labels are exactly balanced, so any
deterministic predictor restricted to those features has accuracy 1/2.
The marker is NOT actual masking; all candidate rows are informative.
These are repeated synthetic conditions, not 576 independent samples.
The oracle consumes structured finite semantics, not language surfaces.
There is no empirical claim about nine languages, arbitrary shortcuts or
model internals; public synthetic data can itself be memorized.

Before adoption: independent preregistration of the sample and scoring,
separation of sample creation from execution, secrecy until frozen scoring,
independent evidence of origin and timing (not merely a self-reported hash),
equal candidate rendering and independent approval are required. CVL-3
and independent CVL-4 remain unmet. This is not a registered replacement.

## Admission and limits

The pinned v10/v14/v15 public evidence is checked. No new physical observation
was performed. The six E1 blockers remain; there is no new target/attachment
identity, joint resource sufficiency, sustained I/O, loader or allocation
evidence. GPU startups and evaluation POSTs are zero; transfer, startup and
evaluation remain separately unauthorized. Actual model cost and both
scientific fronts are null. No candidate language or acceptance condition
has been modified. A code review is not an independent scientific replication.

Run offline from the repository root with PYTHONPATH=reference:.:

```sh
python -B -m research.lojban_tavi.local_information_e1_evidence_gate
```

Expected exit is 2 (BLOCKED), including after successful synthetic tests.
No synthetic raw artifact is included in the published research extension.
