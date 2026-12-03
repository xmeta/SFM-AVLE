# Matched-world local pilot 0.1.1: execution and limits

Status: **STOPPED before any inference request**. Public-development feasibility attempt, not a certification experiment.

## Method
The revised protocol and plan were preregistered before execution in [#96](https://github.com/xmeta/SFM-AVLE/issues/96#issuecomment-7387901350). Version 0.1.0 was not run. The revised plan uses 9 arms, 8 identical world-conditioned truth cells per arm, and 4 discriminating pairs. The shared semantics were corrected before inference following independent review. Plan SHA-256: `1a106de3b5db32116788bd8956256ed61bc7a047a6ed6be6a86c702e8f351d43`. The registered HEAD `27643e1db85c0a3866c8535f02672f9820d4f373` received [independent pre-run approval](https://github.com/xmeta/SFM-AVLE/pull/145#pullrequestreview-6175815804) and [successful CI](https://github.com/xmeta/SFM-AVLE/actions/runs/47172053950). Qwen2.5-3B-Instruct Q4_K_M and llama-server b12774, CPU-only 8 threads, one loopback server, no paid API or external inference. Model and server SHA-256 pins passed at runtime. No retry.

## Observed outcome
- Started 2026-12-03 18:22:39 UTC (2026-12-04 JST).
- Stopped after 45.366 s, exit code 2, `STOPPED-ValueError`.
- Local log stopped at model loading, before a ready signal; the readiness deadline is the likely immediate trigger (45 s). Exact underlying cause is not established; the runner only preserves the exception class. The model warning about a control-looking token is not sufficient to establish causation.
- 0 POST attempts, 0/9 observed batches, 0/72 observed item-arm judgments. Nine missing rows, not incorrect judgments. No accuracy, token usage, Brier score, empirical front, independent confirmation or CVL promotion. Formal surface byte counts in the plan remain computable but are not empirical cost/fidelity measurements.

## Reproduce the recorded outcome
From a clean LF-preserving checkout of this revision, without model download or network access, run:

```sh
PYTHONPATH=reference:. python -B -m research.lojban_tavi.local_world_pilot_replay \
  --plan research/lojban_tavi/local_world_pilot_plan.json \
  --pin 1a106de3b5db32116788bd8956256ed61bc7a047a6ed6be6a86c702e8f351d43 \
  --evidence research/lojban_tavi/local_world_pilot_evidence.json
```

Expected: observed_batches=0, frontier_status=INCOMPLETE, both fronts null, all nine rows MISSING. Export and replay both succeeded on the local snapshot. The package preserves the exact UTF-8 bytes and SHA-256 of the start and summary records. There were no attempt or response files. The private runtime log is not published because it contains a local absolute path; its SHA-256 is retained in the original summary. This is consistency replay, not independent reproduction of the model process. The local Windows checkout had CRLF differences, so a separate snapshot was verified against the registered GitHub source blobs.

## Implications
The pilot is not evidence for or against any language. Do not substitute this stop for #95's 48-response original archive, #96's 256-request experiment, or an independent confirmation. Do not rerun 0.1.1. A new preregistration may separate model readiness diagnosis from the inference budget, record failure stage and available resource evidence, and select a viable fixed local setup before any study responses are collected. Keep all existing results; do not increase the budget after viewing outcomes.
