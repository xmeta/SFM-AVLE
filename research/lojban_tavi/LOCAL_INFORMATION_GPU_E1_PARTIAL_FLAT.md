# E1 partial flat placement and legacy symbol compatibility

Continuation from PR 157, main `c31d5e1f1276c96658f01be9720e80b383f56f9f`. No #151 dependency, no live runtime, no change to the fixed experiment lock.

## Bounded real placement

The existing kernel prefix API was used unchanged. Both prior targets passed metadata validation before advancing. Backend: 8 to 12 to 16 MiB, calls 1.637/1.580 seconds; the fixed 16 MiB lifetime cap is reached. Model: 1 to 5 MiB in 2.144 seconds. Each call has at most four 1 MiB units and 20 seconds external supervision; all operations exit 0. Read-only reread verifies each recorded range on the same target inode: backend 16,777,216 B (0.515 seconds), model 5,242,880 B (0.309 seconds). Remaining bytes 205,699,832 and 2,099,689,888 respectively. No unconfirmed written bytes in these targets. Source whole pins, target range pins and target whole-file hashes are distinct; the latter are null. Old failed targets and isolated ranges are not added or retried. No further large copy or lifetime cap extension.

A fresh independent partial flat directory contains eight selected historical names: libcudart.so.12; libggml-base.so, libggml-base.so.1, libggml-base.so.1.1.1; libggml.so, libggml.so.1, libggml.so.1.1.1; llama-server. Each is a distinct regular single-link non-executable inode with private owner/mode, exact historical source and whole-target SHA-256 at transfer, and intent/commit metadata. Alias names are separate regular copies, not links. Payload 3,864,768 B under 4 MiB selected budget; logical I/O 15,459,072 B; allocated 3,883,008 B. Transfer plus metadata validation 6.886 seconds under external 30-second supervision. No automatic retry, fresh root only, failure or incomplete intent rejected. Remaining 35 historical names totaling 1,169,870,624 B are not placed in this directory. Validation rereads pinned metadata and current stat, not the full payload again. Neither physical block independence nor complete runtime isolation is claimed.

## Provider identity and legacy symbol observation

Actual staged ELF metadata and version metadata match the prior proposed pins for all eight names (311,166 logical metadata bytes). The 36 directly observed needed edges are three staged local candidates, one local-not-placed (`libllama-server-impl.so`), 32 proposed non-isolated host candidates. This is not a transitive actual loader graph. The previous hypothetical graph still has zero unresolved edges; the actual flat directory does not. Existing source provenance, archive-member and alias-header evidence are inherited; no new archive scan or payload rehash.

For the prior 173 direct versioned symbol nonmatches, a bounded re-observation of 11 relevant real providers reads 346,076 ELF metadata bytes. Each version metadata digest and direct matched/missing census is checked against the prior pinned report. All 173 are narrow legacy host libc compatibility candidates: the selected non-isolated libpthread/libdl/librt provider has the required GNU version label, and the reachable explicit non-isolated libc exports the same name/version. Two weak, 171 strong. There is no new loader fallback or direct-match credit; 3,771/3,944 direct matches remain unchanged. A missing or ambiguous provider, other policy-unverified export, or no export in the observed subset is separately classified. Actual loader ordering/relocation/ABI and all kernel compatibility remain unverified.

## Integrated admission

The new offline admission calls the existing placement and fixed 180-request contract gate, validates both current prefix journals and the partial-flat evidence, checks direct legacy census and actual staged metadata, and preserves all six blockers. Actual exit 2, canonical SHA-256 `3537247a54f3fe9c6f42e68a80f2a72bea8b504938a8bd4b8417aa43c524ce38`. Final read-only replay matches exactly. Resource point (sequential): VRAM 3926/5120 MiB, WSL 4699/4096, host 7116/6144. VRAM deficit 1194 MiB. Fresh runtime+model lower bound 3,278,668,160 B plus 512 MiB reserve; ext4 free 809,879,011,328 B and VHD backing free 2,551,106,600,960 B, logical capacity passes. Actual physical allocation and sustained throughput are not proved. No process or system modification. Full flat and model placement are blocked; a future bounded whole-file staging protocol would need separate capacity, latency and final hash evidence; current prefix lifetime cap is not bypassed.

Reproduction: use repository-relative modules with externally pinned inputs and separate output directories under a bounded external wall-clock supervisor. Private records and locations are not distributed. `local_information_gpu_e1_progress_v7.json` contains public summaries and abstract record pins.

```text
python -m research.lojban_tavi.local_information_gpu_flat_stage --inventory INVENTORY --inventory-sha256 PIN --root NEW_ROOT --name PINNED_NAME
python -m research.lojban_tavi.local_information_gpu_flat_stage --inventory INVENTORY --inventory-sha256 PIN --root EXISTING_ROOT --verify-report-sha256 PIN
python -m research.lojban_tavi.local_information_gpu_legacy_symbols --config PRIVATE_CONFIG --config-sha256 PIN --output NEW_RECORD
python -m research.lojban_tavi.local_information_gpu_flat_admission --config PRIVATE_CONFIG --config-sha256 PIN --output NEW_RECORD
```

Legacy config keys inventory/host/provider each contain path and sha256. Flat admission config keys placement (existing placement config pin), stage (root and report_sha256), legacy (record path/pin). Reuse exact original 180=144+36, context 4096, wire 442,066 B, generation ceiling 5,760, no retry, fixed stop and replay rules, three 300-second diagnostic attempts and cleanup. GPU starts 0, evaluation POSTs 0, actual cost null, both fronts INCOMPLETE/null. No candidate language change or scientific certification. All safety and independent experimental approval conditions remain separate.
