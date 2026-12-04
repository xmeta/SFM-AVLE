# E1 independent materialization and integrated offline preflight

Research implementation only, based on merged PR #152. It does not import
the unmerged runtime, live adapter, GPU scoring contract or replay proposed
in PR #151. That separate publication gate remains unresolved.

## Actual non-inference engineering evidence

The machine-readable aggregate is `local_information_gpu_e1_progress_v2.json`.
It carries only the selected non-private values and hashes/sizes of local
records. Private inode/stat data, raw logs and source locations are excluded.

- The model continuation advanced from 16 MiB to 224 MiB without rereading
  earlier payload. The fourth 64 MiB unit in a finite batch hit the external
  deadline; its checkpoint is absent. The full model pin is not verified.
- The 220356732-byte llama.cpp compressed distribution matched the pinned
  SHA-256 through four bounded chunks. Five complete regular members in a
  bounded prefix were linked to the same archive under trusted local custody.
  Four of those members match the historical required runtime pins.
- The CUDA distribution prefix stopped at a large member, before its content
  was hashed. Its full archive hash and member provenance remain unverified.
- Three previously missing entries have independent, nonexecutable copies
  with incremental readback, distinct inodes, and separate full target
  SHA-256 checks: the server, libggml.so.1.1.1 and libllama-fit-params-impl.so.
  The two library hashes match the pinned archive prefix. The server's
  archive member has not been observed. These are separate candidate files,
  not a complete directory layout or an executable isolated runtime.
- Static ELF header, dynamic and section metadata for the original server
  and CUDA backend were read without executing them. CUDA 12 dependency
  names and GPU code sections are observed. Actual sm_75 code compatibility,
  full CUDA ABI and isolated loader closure remain unverified.

Old timeouts, unsupported reflink and failed architecture inspection remain
negative evidence. The new methods do not retry failed units automatically.
No cause of timeout is established by these observations.

## Bounded methods and trust boundary

`local_information_gpu_archive` reads a limited compressed/decompressed tar
prefix without extracting or executing members. Whole-member hashes are
reported only for completed regular members; links are never dereferenced.
The separate binding operation requires an external scan record pin and a
completed, externally pinned digest chain for the same source file. It does
not advance a partial digest. Tar end is not proof of a verified full
compressed archive or complete member inventory. Logical byte budgets
exclude filesystem and decoder buffering overhead.

`local_information_gpu_materialize` reserves bounded logical I/O for source
read, target append and new-byte target readback. A fresh exclusive journal
and external chain pin are mandatory. A torn intent, source change, mismatch
or recorded failure blocks reuse. The portable incremental SHA-256
implementation is checked against hashlib; large-file throughput has not
been demonstrated. The incremental completion marker is not an independent
whole-target rehash. The three small actual targets were separately hashed.
Nonexecutable files cannot be activated on the strength of this marker.
Trusted local custody and stat continuity are assumptions, not protection
against an adversary rewriting all local records or racing ancestor changes.
The cooperative deadline excludes some metadata work and blocked I/O; use a
finite external supervisor with bounded escalation.

## Offline reproduction examples

Use local, repository-relative input and output locations. Examples are
schematic; no runtime files or private originals are distributed. New output
locations must be exclusive, and failed originals must be retained.

```sh
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_archive local-input/llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz local-evidence/prefix.json --compressed-limit 4194304 --decompressed-limit 8388608 --member-limit 16
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_archive local-input/llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz local-evidence/bound.json --bind-scan local-evidence/prefix.json --scan-pin SCAN_SHA256 --digest-root local-evidence/archive-digest --final-chain FINAL_CHAIN --final-index FINAL_INDEX
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_materialize --source local-input/libggml.so.1.1.1 --output local-evidence/materialize --sha256 543a065a12a6bfa7a99e0d98ea35fe68c7944c404e1f3d1849292e7b29812db7 --size 55960 --expected-chain '' --max-bytes 98304 --budget-seconds 20
python3 -B -m research.lojban_tavi.local_information_gpu_integrated_preflight --output local-evidence/preflight.json
```

Use the returned chain pin for the next materialization call. Never infer
successful completion from a timeout or an unverified partial file.

## Fixed offline evaluation connection

`local_information_gpu_integrated_preflight` binds the exact v050 plan,
manifest, cost lock and E1 draft to the partial engineering evidence and
source hashes. Its compact lock pins the regenerated full preflight output.
It retains the old 144 request dictionaries unchanged, 36 withheld controls,
9 arms, exact wire order, 442066 planned bytes, 5760 completion cap and 4096
context. Every context row has null rendered prompt/tokenizer/grammar
equivalence observations. The original 90-second request and 3600-second
total proposed limits remain; evaluation readiness deadline is not fixed.

Synthetic fixtures exercise existing exact replay, cost accounting and
full/public replay for stopped and complete runs without running a process
or transmitting requests. They are explicitly nonpublishable as observations.
Malformed observed responses are distinct from missing responses; withheld
latent-label agreement is not semantic correctness and never enters the
semantic denominator or frontier. Planned reuse remains hypothetical.

All operational gates stay false. The actual GET-only diagnostic still
requires an approved adapter and separate user authorization, three out of
three READY within 300 seconds each, fixed resource bounds, verified full
offload and owned cleanup. No real diagnostic or evaluation activation path
is provided by this preflight. The older proposed live adapter remains
unmerged. Formal context equivalence, actual resource stability, safety and
acceptance gates, preregistration, independent experiment preapproval and
individual evaluation approval remain outstanding.

Actual evaluation POST count is zero, observed costs are null, both fronts
are INCOMPLETE with null contents, and no candidate language is changed.
Nothing here establishes CVL-3, independent CVL-4 or general language
quality. No issue acceptance criterion is relaxed.
