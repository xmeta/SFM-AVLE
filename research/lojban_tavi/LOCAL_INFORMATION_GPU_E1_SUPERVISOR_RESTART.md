# E1 supervisor restart and resolution obligations

Phase I remains BLOCKED. New generated-only evidence extends v11 without
changing historical files, the fixed bridge, or production placement.

The outer coordinator holds a private directory, exclusive lock, exact
receipt fingerprints and digests, absolute same-boot monotonic deadline,
and a bounded dispatch census. Before each supervisor dispatch it seals
mutation and fsyncs an intent with reserved reauthentication bytes. A
separate supervisor process restores the externally pinned acknowledged
state, verifies ticket census and identity, then reuses the v11 fixture
executor. Only a clean child result and supervisor exit receipt can
advance external credit. Unknown outcomes remain terminal and quarantined.
Cleanup is allowed only from a known acknowledged state or the deliberately
injected pre-dispatch failure, and is not retried. No caller path or payload
is exposed through the demonstration CLI.

The new Linux generated exercise acknowledged three supervisor exits,
confirmed 4096 bytes and verified one whole generated file. Five dispatches
include a deliberate pre-dispatch exit 79 and owned cleanup. Copy/readback
16384 bytes, whole SHA 8192 bytes, successful reauthentication before
the failure 2117666 bytes; dispatch reauthentication reservation 10567850
bytes is a conservative bound, not a measured total. New credit after
the crash is zero. A separate regression kills the supervisor after an
inner commit but before external acknowledgement: the target contains
4096 bytes, the previous acknowledgement is unchanged, ordinary retry and
cleanup are refused. The test harness owns the disposable generated
root; production unknown-outcome cleanup is not established.
Additional regressions cover receipt and journal corruption, source and
target identity changes, lock conflicts and expired budget.

The outer coordinator remains live during these tests. Coordinator
restart, reboot, power-loss durability, a crash during the write itself,
hostile same-UID modification, and arbitrary-kill cleanup are not proved.
Neither the supervisor nor the coordinator implements live placement.

## Resolution and resource points

The pinned v9/v10/v11 records support a diagnostic dependency-first
strongly connected component condensation: llama-server 63 edges and
10 layers, libggml-cuda.so 51 edges and 6 layers. No nontrivial component
was observed in this finite graph. Per-edge obligations distinguish
exact provider names, separate alias inode pins, SONAME, RPATH/RUNPATH,
host precedence, direct versioned symbol deficits and later actual
relocation. The 22 RELA obligations retain binding, visibility and
root-conditioned candidates. All 44 exact placement pins remain in
the plan; this ordering is not actual loader order. No new ELF reads.

Windows native read-only observation: registry/volume mapping was
ambiguous (0.160859 seconds); backing free bytes unknown. The probe
requires a unique running WSL2 registration and explicit VHD filename,
rejects reparse points and nonlocal volumes, and checks registration
continuity. No VHD contents were read. A unique registered volume point
would still not establish the intended target's physical allocation.
Separate native Windows memory observation: 7514 MiB available, floor
6144 MiB, 0.000132 seconds. These observations and v11 WSL/VRAM points
are sequential historical points, not a simultaneous sample.

The fixed 44-object plan requires 3278668160 payload bytes,
3815539072 minimum free bytes (including 536870912 reserve),
3147 chunks, 19672008960 planned logical I/O bytes, at least 811
copy and 811 separate hash calls, 20 seconds external limit per call.
Production reauthentication overhead and sustained I/O time are unknown;
the generated-fixture budget does not supply a production time bound.

## Offline usage and scientific boundary

From the repository root with reference imports available:

`python -m research.lojban_tavi.local_information_gpu_restart_admission inspect`

The exact observation is pinned and the CLI emits a privacy-screened
BLOCKED result with exit 2. The standalone generated demonstration
accepts no arguments. Targeted tests cover six supervisor, six backing
and memory, three resolution and five admission cases.

All six E1 blockers remain. Existing flat 8/43, backend 16 MiB cap
exhausted, model prefix, GGUF target metadata gap 688310 bytes, fixed
180 requests, GPU0, POST0, cost null, both fronts INCOMPLETE/null and
language unchanged. No live copy/hash/archive scan, no cap bypass,
no restage or old failed attempt retry. Actual loader selection,
CUDA ABI, SASS/JIT, offload, physical isolation, sustained resources
and READY remain unproved. Separate production placement, startup
and evaluation approvals are required. No CVL-3 or independent CVL-4 credit.
