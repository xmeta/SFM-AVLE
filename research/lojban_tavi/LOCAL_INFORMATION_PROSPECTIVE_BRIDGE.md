# Prospective nine-surface packet bridge — unadopted research candidate

Base: #167 / main 21f46f49b08c632f1840d5aa92a1e4212d310a49.
No changes to the registered 180 requests, 442066 wire bytes, 5760
completion-token cap, scoring/stopping/replay, formal 256 requests, R1–R6,
#95/#98, CVL criteria, or candidate language specifications.
The new packet protocol PROSPECTIVE-NINE-SURFACE/1 is a separate offline
candidate, not a replacement execution plan or an approved experiment.

## Technical change beyond #167

#167's abstract first-decision projection is not a wire-level comparison
of nine surfaces. This extension takes a bounded externally supplied
sample (two new directed 2x2 world tables, two disjoint balanced four-
meaning decode groups, two permutations of the complete 16-meaning
census). It rejects the eight exact old public worlds, malformed or
unbalanced inputs, and missing minimal-pair discrimination. This
rejection is not a contamination or independence guarantee.

The fixed parent plan is reconstructed by the original runner and
checked against its registered plan and manifest digests. Actual frozen
renderers and rule blocks produce nine surfaces (en, ja, mini, lojban,
tavi, scope-2, scope-3, scope-4 and ast). The finite sample compiler
preserves identical meaning cells and conditions across arms. Each arm
has 8 decode, 8 world and 4 masked requests, each of length 16 decisions.
The two informative tasks cross both answer mappings and both
presentation orders within each block. Order reversal changes both
presentation and answer order; these effects are not separately
identified. Masked controls are matched at the original order, retain
rules and label mapping, and remove the world and assertion surfaces.
They are interleaved with semantic conditions, not fixed to a late tail.
No causal interpretation of the remaining mask length/cache/order
effects is justified.

The candidate has 144 informative and 36 masked requests and 5760
maximum requested completion tokens; its actual wire size differs from
v0.5.0. The runtime context limit is not verified by an actual tokenizer.
The candidate is NOT authorized, has no network or execution function
and cannot be submitted to the unchanged fixed v0.5.0 runner.

## Executable handoff between roles

1. Sample custodian supplies canonical, bounded sample bytes to
   `execution(sample_raw)`. Freeze candidate rules, model/config, source
   version, task distribution, sample generation and selection criteria
   before any result is seen. Do not expose a held-out sample to developers
   or training pipelines. The function only compiles an input; it does not
   generate a hidden sample. Its validation of two finite worlds and
   paired orderings is a proposed finite design criterion, not an existing
   formal CVL-3 criterion.
2. The executor receives the execution packet only. It contains exact
   wire bytes (canonical JSON), arm/task/role and cost metadata, but no
   gold, answer-key digest, meaning census indices or matched-sequence
   mapping. World and surface information needed to answer the question
   necessarily remain visible. Never give the scorer packet or oracle
   inputs to the executor/model.
3. A separate scorer/custodian supplies an independent attributes and
   truth table through `grading(sample_raw, oracle_raw, execution_raw,
   execution_pin)`. The function checks the exact reconstructed execution
   bytes and compares the supplied table against both direct finite
   semantics and the frozen recursive scope evaluator. The scorer packet
   binds each gold vector to the corresponding exact wire digest.
4. After a future separately approved execution, the executor would
   record contiguous attempts, no retry, first terminal failure, raw
   response bytes and wire identities. `seal_transcript` makes a canonical
   byte packet without any scoring key. A separate custodian must preserve
   original bytes and independently timestamp and authenticate the plan,
   sample, scorer key and transcript in the required order. A hash of
   a small answer space alone is not secret; do not publish answer
   commitments enabling guessing. External custody or an appropriate
   binding and hiding commitment is required before exposure.
5. `score` verifies exact execution, scorer and transcript pins, recomputes
   the candidate execution/key from the supplied sample/oracle, uses the
   actual existing strict response-envelope scorer, and reports separate
   semantic/latent denominators, nine-arm results, four decode axes,
   world minimal-pair flip/nonflip strata, both-correct and relation
   diagnostics, and observed-format-invalid/terminal-failure/unattempted
   categories. Missing remains null, not an incorrect observed decision.
   Terminal transport, HTTP, envelope, deadline and interrupt are
   distinguished; malformed observed formats score zero. The synthetic
   fidelity front requires all informative results and usage, and excludes
   the masked controls. This interface cannot grant actual-model,
   independent-sample, provenance, certification or scientific-front
   credit. There is no public export of actual private packets.

The functions take bytes in memory; there is no CLI accepting a private
sample path. Only the explicitly public synthetic example is run by the
offline CLI. The digest is a byte-consistency check, not a timestamp,
proof of independence, authenticated researcher identity, consent or
proof that the actual model was used. A new approved execution contract
must connect actual original timing, token usage, resource accounting,
model/runtime identities, context checks, stops, full/private replay,
privacy-reviewed public replay and independent scoring to these packets.
The original runner is not changed or used to POST these candidate wires.

## Actual finite result

The public example uses two distinct relation worlds and eight decode
structures in two balanced groups. Every one of the eight minimal pairs
per axis is truth-distinguishing in at least one world. Across the two
blocks each ordered gold vector is the bitwise complement of the other,
conditional on arm/task/role/label map/order. Thus any predictor constrained
to use the same vector within that stratum has exactly 1/2 accuracy,
including a lookup trained on the first block. This is a narrower
hypothesis class than arbitrary nonsemantic strategies; a predictor
using the cross-request sequence or sample identity can evade it.

A separate wire-only oracle parses the actual visible assertions and
complete directed world table, interprets the label choices, and uses
explicit object relations and quantified evaluation. It does not read
the grading key. It uses the existing frozen fragment decoders for AST,
en, ja, mini, Tavi and the three Scope registers; for Lojban it uses a new
strict token recognizer of only the registered prenex assertion fragment,
not the external PEG/WASM parser or a new full-language validation.
The oracle has no semantic access to masked inputs and gives those a
constant response, not hidden gold. The existing raw-response scorer
grades the actual synthetic envelopes.

Result: restricted lookup 1152/2304 semantic decisions, wire-only
finite oracle 2304/2304; both masked latent 288/576. All nine arms and
four axes are covered. No independent observations are asserted. Counts
are repeated finite cells, not independent sample units. The two worlds
and the finite registered grammar remain a public, learnable example.
The synthetic cost/fidelity result is a diagnostic only: real token
cost, latency, learning, repair, resource expenditure and scientific
Pareto fronts are unknown.

## Scientific critical path (unchanged formal requirements)

* R1/#95 is still BLOCKED (0/4). The original custodian must safely
  provide the 98 authorized records (48 attempts, 48 observations,
  start and summary), frozen plan/source provenance, privacy screening
  and independent 48-response re-scoring, including token/Brier. The
  previously blocked original-audit path must not be bypassed.
* The adopted G1–G6/R1–R6 and #96/#97/#98 conditions remain authoritative.
  Before empirical construct validation, independently preregister
  baseline/variant IDs/digests, intervention/nuisance controls, target
  and negative-control metrics, expected direction, effect size and
  uncertainty method, minimum target effect, equivalence margin,
  leakage bound, exclusion/missing/multiplicity policies. These are the
  actual 3.8.0 section 22A.2–7 requirements; no threshold is selected
  post hoc here.
* CVL-3 requires empirical construct validation representing the required
  human/AI/speech population/channel, multiple intervention families or
  held-out interventions. CVL-4 requires independent preregistered
  replication on development-unused holdout/hidden intervention; this
  project additionally retains its stricter independent researcher,
  implementation, sample and measurement conditions. Required-domain
  minimum governs overall CVL; this text-only finite bridge does not
  establish CVL-3 or CVL-4 or cover all domains.
* For an actual held-out experiment, an independent research custodian
  must create and preserve the unseen sample and independent oracle,
  pre-freeze the intervention design, sampling frame and independent
  unit, verify equal meaning rendering and decoder limits, document
  contamination controls, and supply authenticated time/role evidence.
  A separate evaluator executes only after authorization; a separate
  scorer freezes the raw transcript before inspecting outcomes. A
  genuinely independent replication requires another implementation
  and independent sample and actual results. Neither exists here.
* Formal #96 256 requests, preregistered effect/uncertainty procedures
  and #97 cost/fidelity/target-use/learning/human/speech/robustness
  conditions are not replaced by this small candidate. Only real
  evidence could support candidate design changes or Pareto selection.

## Physical and execution boundary

Pinned #167 observation and inventory remain unchanged. Six E1 blockers
remain. No new authorized physical observation, payload transfer,
GPU startup, formal POST, WSL invocation or independent sample access.
No authenticated target-to-guest-to-host attachment crosswalk, joint
resource or sustained I/O proof, independent durable anchor evidence,
actual loader/provider/ABI proof, or GGUF gap resolution was obtained.
Separate transfer, startup and evaluation approvals remain absent.

Run only the public offline demonstration from repository root:
`PYTHONPATH=reference:. python -B -m research.lojban_tavi.local_information_prospective_bridge`.
Expected exit 2 (BLOCKED) even after success. An independent code review
and CI are not a CVL-4 replication.
