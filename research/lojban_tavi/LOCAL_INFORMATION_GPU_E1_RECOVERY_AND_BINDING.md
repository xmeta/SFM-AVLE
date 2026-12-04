# E1 bounded recovery and evidence binding

Research-only, independent of PR 151. Existing integrated E1 draft and
preflight lock remain byte-identical. Seven new modules implement native
incremental materialization, failed-prefix reauthentication, GGUF metadata,
bounded PTX and version-qualified CUDA symbol inspection, a layout evidence
validator, and an offline contract bridge. None enables a live GPU launch.

## Observations and limits

The redacted aggregate is `local_information_gpu_e1_progress_v4.json`.
The completed backend source digest covers 222477048 bytes; its pinned PTX
observation reads only 12664 logical bytes and decodes a 99806-byte PTX
module targeting sm_75. This is neither native SASS evidence nor a test of
JIT, all kernels, or CUDA initialization. Full source identity is not a
completed independent target.

The original failed materialization has four committed units (67108864
bytes) and a fifth uncommitted 16777216-byte append. A separate recovery
directory verified one 4194304-byte unit (source, old committed bytes,
new write and new readback), then stopped at a second readback deadline.
The old directory is unchanged; the new failed directory is retained.
The two committed prefixes overlap; do not add their lengths. The new
target is incomplete (218282744 bytes remain uncommitted), and neither
failed directory may be automatically repaired or activated. Earlier
failed attempts and unsupported reflink remain negative evidence.

The native controller uses an explicitly selected OpenSSL 3 backend with
the existing materialization state/tail representation; it never patches
the locked portable implementation. External supervisors remain necessary.
Recovery limits payload to 4 MiB (four I/O legs, 16 MiB logical maximum).

Sixteen additional historical staged files (23006400 bytes) match their
fixed content pins. The previous failed base-alias reference was not
retried: an explicit canonical-source independent copy to a new directory
matched the fixed pin instead (979072 bytes). The staged CUBLASLt file
matches the full fixed SHA256 (751775824 bytes, 45 bounded chunks).
Together with earlier records, all 43 historical filename pins have
evidence bound by the new inventory validator: 23 independently placed
candidate files (20 with independent target whole-file hash evidence),
20 references. This is a scattered evidence census, not a complete
isolated runtime. The model's completed content digest is separate from
an isolated model placement. A full flat layout, complete official archive
member provenance and independent current payload verification remain open.

The CUDA symbol parser observes 97 relevant imports, and candidates
provide 97 name/version/SONAME matches. Shared GNU Verdef auxiliary
records are handled with bounded section-wide validation. The host driver
is explicitly a non-isolated WSL system dependency; its hardlinked
system file is never used as an isolated target. Driver selection,
transitive loader closure, relocations, symbol semantics and actual
CUDA ABI remain unverified. The previous CUBLAS archive member evidence
does not prove the other archive members.

The GGUF stream reader is bound to the completed fixed model digest.
It reads 5931190 bytes of metadata, 26 KV entries, no tensor descriptors
or tensor payload, and records declared 435 tensors, 151936 tokens,
151387 merges and template/special-token metadata. It does not execute
the tokenizer or prove server template equivalence.

## Offline reproduction

All input/output examples are repository-relative. Outputs are exclusive.
Do not use a failed journal as a runnable target. Do not place outputs
inside checkpoint directories. A local inventory contains private
locations and stat data: never publish it.

```sh
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_recover --source local-input/libggml-cuda.so --failed local-evidence/old-failed --output local-evidence/new-recovery --sha256 ee5f49ef23f475a6c0cef498fb41b9700b9819eee5144f6e97cfdc05cda06f2c --size 222477048 --committed-chain OLD_CHAIN --expected-chain= --max-bytes 4194304 --budget-seconds 10 --backend native
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_final_layout --inventory local-evidence/inventory.json --inventory-sha256 INVENTORY_PIN --output local-evidence/layout-summary.json
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_fatbin --source local-input/libggml-cuda.so --checkpoints local-evidence/backend-digest --expected-chain COMPLETE_CHAIN --expected-sha256 ee5f49ef23f475a6c0cef498fb41b9700b9819eee5144f6e97cfdc05cda06f2c --size 222477048 --output local-evidence/ptx.json
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_cuda_symbols --consumer local-input/libggml-cuda.so --provider local-input/libcublas.so.12 --provider local-input/libcublasLt.so.12 --provider local-input/libcudart.so.12 --output local-evidence/symbols.json
timeout -k 5 30 python3 -B -m research.lojban_tavi.local_information_gpu_gguf_metadata local-input/model.gguf local-evidence/model-checkpoints --expected-chain MODEL_CHAIN --output local-evidence/gguf.json
PYTHONPATH=reference:. python3 -B -m unittest discover -s reference/tests -p test_local_information_gpu_e1_contract_bridge.py -v
```

The symbols CLI additionally supports an explicit fixed WSL system
provider; this is a static host dependency observation, not isolation.
The public bridge lock is reproduced from the committed redacted
aggregate and exact source hashes by the final test above. Earlier
preflight source and plan/manifest locks are unchanged. The new bridge
binds the exact plan, manifest, ordered wires, model metadata and
engineering aggregate; it records the 3-attempt, 300-second, 3-ready
diagnostic boundary. The existing synthetic adapter and preflight
replay remain offline-only. The existing fixed wire total 442066 bytes,
5760 completion-token ceiling, context 4096, 144 informative and 36
withheld requests and nine arms remain unchanged. Actual rendered context,
HTTP/server behavior, diagnostic readiness, safety acceptance and
experiment preregistration remain unproved.

Single-point observed resource gates are blocked. No GPU launch or
evaluation POST was performed. No actual cost or semantic performance is
inferred: both fronts INCOMPLETE/null, no language change, no CVL-3 or
independent CVL-4 claim. Integration approval is not experiment approval.
