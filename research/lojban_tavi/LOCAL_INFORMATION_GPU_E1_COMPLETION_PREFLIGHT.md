# E1 whole-placement and conditional symbol preflight

This is an offline engineering preflight, not a transfer implementation or
an experiment approval. The prior fixed E1 bridge, exact candidate inventory,
partial flat journal, prefix chains, and the v7 and v8 observations are
rebound before constructing a hypothetical completion contract.

## Placement obligations

The old eight-file flat, its 3,864,768 verified bytes, the separate backend
16,777,216-byte prefix, and the separate model 5,242,880-byte prefix remain
unchanged. The old flat is not a writable continuation root. The backend
lifetime cap is exhausted. No alternate target, retry, cap change, copy,
whole-payload hash or archive scan is authorized by this module.

The actual authenticated inventory has 35 absent flat names (1,169,870,624
bytes). Twenty-two of these are individually within the old 2 MiB limit
(22,658,584 bytes in total); the other thirteen account for 1,147,212,040
bytes. Even the small-file total exceeds the old hard selection cap.
Five equal-content alias groups require separate regular single-link
inodes for all exact names; no deduplication credit is taken.

The two pinned root graphs have eleven required local names, of which
seven are unplaced: the four server names (24,071,024 bytes) and the
CUDA backend and two cuBLAS libraries (1,090,641,512 bytes). The combined
missing payload is 1,114,712,536 bytes. The remaining 32 historical names
(57,228,152 bytes) are outside these two static graphs, not dispensable
runtime files: dynamic backend loading is not verified. Exact names,
provider pins, edge classes, graph reachability and the required staged
consumer edge sets must agree. The deterministic BFS order is conditional
on the pinned graph, not observed dynamic loader search order.

For a separately reviewed, authorized future protocol, the dry run
enumerates 44 objects including the model. It gives zero completed bytes
to a hypothetical new layout; the old disjoint prefixes and flat are
not additive. At 1 MiB per chunk and at most four per call there are
3,147 chunks and at least 811 calls in each of the copy/readback and
separate whole-source/whole-target SHA phases. Logical I/O accounting
is 4 times payload for copy plus range readback and 2 times payload for
separate full digest passes, totaling 19,672,008,960 bytes. The 3,278,668,160
payload plus 512 MiB reserve requires at least 3,815,539,072 free bytes;
metadata overhead, actual allocation, physical block independence and
sustained I/O remain unverified. Twenty seconds per future transfer call
is a proposed limit, not evidence of achievable transfer performance.
No future transfer executor is implemented.

The synthetic journal validator distinguishes reserved but uncommitted
intent bytes from committed prefixes and rejects discontinuities, wrong
readback digests, excessive logical I/O or time. Its records are not
actual inode evidence. A future executor must bind owned independent
inodes and original stat identities, enforce exclusive intent before
write and fsync before commit, and terminate on short I/O, timeout,
resource, identity or journal failure. No automatic retry or repair of
an unmatched intent. The dry run cannot authorize or perform such an
executor's operations.

## New actual metadata observation

The four distinct staged content representatives and twelve canonical
host providers were observed with 2,961,303 bytes of bounded ELF metadata
reads. The program-header/dynamic and version-table observations are
bound to the old metadata pins; actual RELA table bytes match the prior
table digests. The new symbol analysis binds all 22 distinct-content
unversioned undefined referenced indices to the prior RELA census.
Ten imports have global binding and twelve have weak binding. Nine
global imports have one observed eligible local content candidate; one
global and twelve weak imports have no eligible export in the observed
provider pool. Visibility, version/default/hidden metadata and binding
are checked; no real symbol selection or relocation is claimed.

Conditional two-root scopes contain 25 obligations (some content appears
in both roots), with nine single observed candidates and sixteen with no
observed eligible candidate. These are not actual loader scopes. Missing
or unobserved providers cannot be excluded; same-content representatives
are mapped only to exact staged names, not interchangeable loaded inodes.
Versioned direct count 3,771 of 3,944 and the 173 legacy libc candidates
remain unchanged; no additional direct credit. The canonical host driver
is still nonisolated and no fallback is allowed.

The fixed GGUF source metadata extent is 5,931,190 bytes, which exceeds
the separate model target prefix by 688,310 bytes. This is a metadata
coverage deficit, not permission to append that range. Neither full
target metadata nor server tokenizer/context equivalence is verified.

## Resources and reproduction

The new read-only measurements used a host memory query, a GPU management
telemetry query, WSL available memory, filesystem type, and ext4 statvfs.
They are sequential, not simultaneous. VRAM free is 4,064 MiB (1,056 MiB
below the fixed threshold); WSL available is 4,822 MiB; Windows available
is 5,503 MiB (641 MiB below threshold). The current ext4 free point is
809,592,303,616 bytes. The backing-volume free value is inherited, not
remeasured, so joint current storage capacity is not established.
No processes were stopped, no GPU server started, and no system settings
were changed.

The CLI requires an externally pinned private configuration with
flat_admission, resource_point and host_inventory path/digest pairs.
It uses the fixed public v4/v7/v8 pins, checks current source evidence
and stage/prefix stat continuity without payload rehash, builds the dry
run, reads bounded new ELF metadata, and emits privacy-screened JSON to
stdout. A separate failure schema also exits 2, without exposing private
paths.

```text
python -B -m research.lojban_tavi.local_information_gpu_completion_preflight --config PRIVATE_CONFIG --config-sha256 CONFIG_SHA256
```

Use a finite external supervisor. The integrated read-only run was
supervised with a 30-second limit and completed in 21.104 seconds;
individual ELF observations have 2 MiB file and 8 MiB aggregate logical
read bounds. The recorded wall time covers the integrated metadata
preflight, not a separately timed symbol subprocess or a transfer.
Subsequent guard hardening adds a cooperative 20-second symbol observer
deadline (the external supervisor is still necessary), strict resource
schema validation, and strict integer journal offsets. Twelve targeted
synthetic tests passed. The plan, dependency order, conditional symbol
scope and resource assessment reproduced exactly from the pinned records
without further ELF reads; this is not a second physical measurement.
Independent preliminary review found that VER_NDX_LOCAL could incorrectly
be counted as an eligible external export. The parser now excludes index
zero from exports and has a targeted synthetic regression. A single
corrected, separately supervised symbol observation (20-second external
limit; observer 0.184 seconds, 2,961,303 logical ELF bytes) reproduced
the prior symbol record exactly, including all 22 obligations and 9/13
candidate counts. Its digest is
4f2cd5b8621a6e2e19628a06ffa7a55b22feebb91a20eb64b7f4d219c8ecc70d.
The original v9 result is unchanged. This targeted defect verification
adds metadata reads, not additional placement or source payload hashing.
The initial development symbol observation stopped on a host stat-key
schema mismatch; this was corrected before the integrated observation,
not a retry of a failed payload transfer.

The actual result is BLOCKED (exit 2), with all six previous blockers
retained. Canonical admission size 53,507 bytes, SHA-256
b29fd101d5d7b644f0a9f8531333f1b2f55c62308116df77be05c4933102a225.
GPU starts and POSTs remain zero. The fixed 180 requests and separate
startup and POST authorization conditions remain unchanged. No meaning
measurement, empirical cost, Pareto frontier or language design change
is claimed. Independent scientific CVL-3 and CVL-4 remain unfulfilled.
