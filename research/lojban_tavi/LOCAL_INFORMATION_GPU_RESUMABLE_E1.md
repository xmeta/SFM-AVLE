# E1 bounded runtime verification (research only)

This is a main-based offline continuation of the E1 draft in
`research/lojban_tavi/LOCAL_INFORMATION_GPU_E1.md`. It does not import the
proposed runtime, live adapter, contract or replay modules in PR #151.
It neither resolves that PR's outstanding publication gate nor authorizes
GPU diagnosis or the fixed 180-request experiment.

## Evidence and method

The earlier full assembly (600 seconds) and partial staging (300 seconds)
both reached their external deadlines. Preserve those originals. Of 43
required staged entries, 20 had completed local records and 23 lacked one.
The incomplete CUDA backend is not executable evidence. The local filesystem
reflink probe returned unsupported; no hardlink or implicit ordinary-copy
fallback is permitted. Reference verification is not physical isolation.

The catalog reads only small existing records and file identities, comparing
historical server and library pins from the already integrated CPU/E1 parent.
It cannot establish current content or official archive-member provenance.
`resume` can verify selected complete files against those records with a
per-invocation unit and logical-byte budget. Completed units are reused only
under a trusted local output and unchanged file identities. A failed unit
is not retried automatically. The cooperative unit deadline does not bound
catalog checks or blocking system calls; use a separate finite supervisor.
No inference or loader execution is performed.

The digest helper continues ordinary SHA-256 over one source chunk per call,
with a maximum of 64 MiB, an externally retained previous chain pin, immutable
checkpoint records, source identity checks and a bounded metadata census.
The Linux x86_64 OpenSSL 3 ABI is verified with an independent hashlib fixture.
Its serialized internal state is private and nonportable across unvalidated
ABIs. The checkpoint chain detects accidental corruption relative to a trusted
pin, not malicious rewriting of all local evidence. Final full-file SHA-256
must be compared with the externally fixed model/archive pin; a partial
chunk digest is never a full identity. File identity checks do not guarantee
security against an adversary controlling the filesystem or process.
Metadata record-count limits do not bound the memory or time of every
directory enumeration in an adversarially large directory. Path checks
are snapshots, not atomic ancestry traversal. For strict supervision,
configure a bounded escalation to forced termination; blocked kernel I/O
can still prevent an immediate exit.

The aggregate in `local_information_gpu_resumable_evidence.json` records
actual non-inference observations: a catalog of 20 complete and 23 missing
records, one 728800-byte CUDA library matched to its historical local record,
and two successive 8 MiB model chunks with a contiguous 16 MiB prefix.
The initial catalog command and a later selected-file verification timed out;
loading the small parent pin map separately enabled the successful catalog.
One command-quoting error preceded that success; it did not run the catalog.
No causal diagnosis of the timeouts is established. The second chunk uses
the first returned chain pin, not a restart. The first chunk and first
selected-file verification preceded the latest path-boundary hardening;
the second chunk uses the hardened digest implementation. No final model
digest or archive-member proof has been obtained.

## Reproduction (offline, paths chosen locally)

From the repository root, use repository-relative local inputs and outputs.
The examples are schematic paths, not distributed runtime files. Preserve
failed outputs and choose a new output location for a new authorized attempt.

```sh
timeout 30 python3 -B -m research.lojban_tavi.local_information_gpu_resume catalog --source local-input/staged-runtime --output local-evidence/catalog.json
timeout 30 python3 -B -m research.lojban_tavi.local_information_gpu_resume resume --source local-input/staged-runtime --output local-evidence/resume --checkpoint local-evidence/catalog.json --checkpoint-pin CATALOG_SHA256 --budget-seconds 20 --max-units 1 --unit libcudart.so.12 --max-bytes 1048576
timeout 30 python3 -B -m research.lojban_tavi.local_information_gpu_digest local-input/model.gguf local-evidence/model-digest --expected-chain '' --chunk-bytes 8388608 --expected-sha256 626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d
```

Retain the returned chain pin separately for the next invocation. A supervisor
deadline is not a guarantee that a checkpoint was committed; inspect the
existing local originals, do not silently restart a failed unit. Catalogs,
checkpoint state, filesystem identities, raw logs and local paths are not
public artifacts. Only the allowlisted aggregate evidence may be published.

## Remaining gates

Missing runtime files still require independently verified materialization;
complete archive-to-member provenance, current full model pin, complete
isolated loader closure and actual binary sm_75 compatibility are unverified.
The earlier static architecture listing timed out. Compiler target support
does not establish binary compatibility. Resource thresholds remain provisional;
prior single observations did not meet the initial VRAM and host memory minima.

All original E1 and Phase I gates remain. The 3/3 READY diagnostic requires
separate approval and has not run. No evaluation POST is authorized or made.
The 180-request draft, including 144 semantic and 36 latent-control requests,
is unchanged. The current empirical score and observed costs remain unmeasured;
both fronts are INCOMPLETE with null contents. No candidate-language change
is justified by these engineering results. This is not CVL-3 or independent
CVL-4 evidence, and no Issue acceptance checkbox is satisfied by it alone.
