# E1 bounded runtime progress, independent of PR 151

Research-only, no inference or launch authority. The five new modules depend
on the existing draft E1 environment and merged resumable digest infrastructure,
not on PR 151 or PR 153 code. Earlier engineering observations are inherited
as evidence, not executed again.

## Actual engineering observations

The public aggregate is `local_information_gpu_e1_progress_v3.json`. It
contains selected observed numbers, logical-byte counts, externally pinned
digests, and sizes/hashes of private originals. No serialized hash state,
local paths, inode values, raw logs or personal information are published.

* Qwen2.5-3B-Instruct Q4_K_M: all 2104932768 bytes now match the fixed
  SHA-256, via continuation of the previous 224 MiB checkpoint. No claim
  of isolated model placement follows.
* The CUDA 12.8 compressed archive (594377009 bytes) now matches its fixed
  full SHA-256. The previous llama.cpp archive proof is inherited.
* A bounded stream inspection of the pinned CUDA archive proves its first
  regular member, libcublas.so.12 (116388640 bytes), against the existing
  member pin. The existing staged file was separately hashed to the same
  pin. Other CUDA member provenance and full ABI remain unverified.
* 19 of the 20 previously missing file entries were independently copied,
  with source SHA-256, independent complete target readback SHA-256,
  distinct inode, nonexecutable target and explicit byte counts. Together
  with the previous three copies this accounts for 22 of the original
  23 missing entries. The remaining libggml-cuda.so is 222477048 bytes.
  Alias filenames are separate copies of canonical regular files, not links.
  These are separate candidate files, not a complete isolated flat runtime.
* Three independently verified candidate files were statically inspected
  using readelf with descriptor input and bounded output. Declared NEEDED
  edges, ELF64 x86-64 architecture and search metadata were observed.
  This is not actual loader selection, symbol/ABI resolution or CUDA
  architecture support. The conservative graph checker rejects ambiguous
  SONAME aliases, and does not resolve dynamic loading.
* The Linux pidfd API was available and a handle to the inspecting process
  itself was opened and closed without sending a signal. Actual GPU
  ownership/cleanup and descendant exit are not verified.

Previous timeouts, unsupported reflink, failed architecture inspection and
the failed model unit are retained. New digest units are at most 16 MiB;
the former failed 64 MiB unit was not automatically retried. A failed
connector dispatch was confirmed not to have created a journal before
issuing the intended new batch. The first staged-CUBLAS CLI invocation
failed argument parsing (no payload read); the corrected invocation used
the explicit empty-chain option syntax. The Linux test compiler deadline
was replaced by a read-only existing ELF transport test, not retried.

## Offline CLI contracts

All examples use repository-relative local inputs and exclusive outputs.
Actual external deadlines are mandatory. The batch journal contains an
intent before each unit and a checkpoint event only upon completion;
an unmatched intent is unresolved. No automatic retry is allowed.

```sh
timeout -k 5 60 python3 -B -m research.lojban_tavi.local_information_gpu_batch --source local-input/model.gguf --checkpoints local-evidence/model-checkpoints --output local-evidence/batch.jsonl --sha256 MODEL_SHA256 --size 2104932768 --expected-chain PREVIOUS_CHAIN --unit-bytes 16777216 --units 16 --budget-seconds 45
timeout -k 5 60 python3 -B -m research.lojban_tavi.local_information_gpu_exact_copy --source local-input/libggml.so.1.1.1 --output local-evidence/alias --target-name libggml.so.1 --sha256 543a065a12a6bfa7a99e0d98ea35fe68c7944c404e1f3d1849292e7b29812db7 --size 55960 --max-bytes 167880 --budget-seconds 15
timeout -k 5 60 python3 -B -m research.lojban_tavi.local_information_gpu_member --archive local-input/cudart-llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz --checkpoints local-evidence/cuda-digest --output local-evidence/member.json --archive-bytes 594377009 --archive-sha256 b8fd3ce0bf1a3f437bcd2b2df81e635828d58f3c9f0606faddbe813d56589590 --final-chain FINAL_CHAIN --final-index FINAL_INDEX --member-name cudart-llama-b12774-bin-ubuntu-cuda-12.8-x64/libcublas.so.12 --member-bytes 116388640 --member-sha256 18a5df540d156e9aff0363776fefab7884b614f122847b51c3eb1da772048e5c --compressed-limit 134217728 --decompressed-limit 134217728
timeout -k 5 60 python3 -B -m research.lojban_tavi.local_information_gpu_elf --root local-input/flat-candidate --policy local-input/elf-policy.json --output local-evidence/elf.json
PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_information_gpu_diagnostic_adapter --synthetic-ready --output local-evidence/synthetic-diagnostic
```

Use `--expected-chain=` only for a fresh digest chain. The one-unit copy
limit counts read + write + independent readback; its 32 MiB cap does not
support a large file. Filesystem and metadata overhead are outside the
logical byte budgets. Local checkpoint custody and stat continuity are
trust assumptions, not adversarial filesystem authentication.

## Diagnostic and scientific boundaries

The diagnostic adapter binds the existing E1 plan and exact 180 wire hashes.
It retains the fixed maximum of three 300-second attempts, GET-only endpoints,
resource gates and stop-after-failure rule. The synthetic adapter tests
ownership tokens, resource schema, deadline, cleanup and no retry. The
read-only process identity and owned-leader pidfd helpers have no live GPU
startup path; a numeric-PID fallback is forbidden. A leader exit does not
prove descendant cleanup. Synthetic success is not GPU stability.

The new single-point resource observation blocks initial VRAM and host
memory gates. No process was stopped or configuration changed. Individual
diagnostic authorization, stable resources, full isolated runtime identity,
CUDA ABI and actual sm_75, loader closure, rendered context equivalence,
formal preregistration, safety acceptance, independent experiment approval,
required CI and individual evaluation authorization are still required.

The fixed 144 informative plus 36 withheld requests, nine arms, 4096
context, planned 442066 wire bytes and 5760 completion token ceiling are
unchanged. Latent-label agreement is not semantic accuracy. No actual
GPU starts or evaluation POSTs; observed cost null, both fronts
INCOMPLETE/null, no candidate language changes. No CVL-3 or independent
CVL-4 claim or relaxation of issue acceptance conditions.
