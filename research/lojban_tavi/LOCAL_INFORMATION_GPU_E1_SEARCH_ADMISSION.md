# E1 search and relocation-surface admission (offline)

This successor to the partial flat admission is an engineering observation,
not an inference experiment. It preserves the #158 fixed contract and all
six admission blockers. The public v8 record binds the previous v7 evidence,
the previous canonical admission, and the new canonical offline result.

## New observed evidence

- The actual modern glibc cache was read within its 4 MiB cap (46,976 bytes).
  The pinned 12 host providers were observed once each (565,246 ELF metadata
  bytes). Each had a single cache entry with an authenticated canonical
  alias. The fixed interpreter alias was independently observed. Cache flags,
  extension/hwcaps semantics, environment and search precedence are not
  resolved. No cache observation confers fallback or relocation credit.
- The exact server dependency graph requires seven local names and eight
  host names. Three required local names are staged. The four missing names
  were re-observed from authenticated, separate historical exact-copy
  candidates (3,250,390 ELF metadata bytes); source/proposed dynamic metadata
  and version metadata pins match. All four remain outside the actual flat
  root.

| Missing exact filename | Payload bytes |
|---|---:|
| libllama-server-impl.so | 7,821,272 |
| libllama-common.so.1 | 7,104,568 |
| libllama.so.1 | 6,129,032 |
| libmtmd.so.1 | 3,016,152 |
| Total | 24,071,024 |

Every missing file exceeds the existing 2 MiB individual cap; the total
exceeds both the prior 4 MiB selection and the 8 MiB hard stage cap. The
arithmetic sum with the existing eight files is 27,935,792 bytes, not a
staging grant or a complete runtime. No existing root may be reused for a
new stage, and a separate target may not bypass a lifetime cap.

- The actual eight staged files (four distinct content pins) were inspected
  for loader-visible PT_LOAD, PT_DYNAMIC, PT_INTERP, mapped dynamic symbol
  and version extents, and bounded x86-64 RELA table shape, symbol indices,
  target spans and RELACOUNT prefix. The new read count was 208,733 bytes.
  The 3,790 RELA entries across physical files correspond to 1,904 entries
  across distinct content pins; undefined referenced symbol-index counts
  are 719 and 359 respectively (unversioned 52 and 22; versioned 667 and
  337; weak 32 and 16). These are per-file obligations, not globally unique
  symbols or resolved relocations. Unsupported formats and types are
  explicitly reported; an inspected span is not proof of writable mapping,
  addend validity, TLS/IFUNC semantics, ABI or actual symbol resolution.
- The 36 previous direct edges retain their classifications: three staged
  local candidates, one unplaced local dependency and 32 proposed
  nonisolated host edges. Additional evidence records three staged static
  candidates, one authenticated missing dependency over cap, and 32
  single-cache-alias observations. The interpreter alias is consistent at
  observation. The 173 legacy compatibility candidates receive no direct
  symbol credit; the previous 3,771/3,944 direct count remains unchanged.
  The three required staged local consumers have 13 observed direct
  dependency edges. Their exact name/status set must match the pinned
  proposed graph; a graph that omits an actual unplaced dependency is
  rejected. This completeness check was added after independent preliminary
  review. The corrected code reproduced the same canonical admission
  from pinned metadata without reading or writing new runtime payload.

## Reproduce (offline only)

Use an externally pinned private JSON config with the keys
`flat_admission` (previous config path and sha256), `prior_admission_sha256`
(canonical prior result), and `host_inventory` (path and sha256). The
previous config and its referenced evidence remain unchanged. The CLI
reproduces the prior admission and its fixed bridge binding, observes the
new surfaces, and rechecks the pinned stage journal and stat continuity.
The result is privacy-screened JSON on stdout; failure output contains
only a failure class, never the private configuration or filenames from
an untrusted cache. No output file is created by the CLI.

```text
python -B -m research.lojban_tavi.local_information_gpu_search_admission --config PRIVATE_CONFIG --config-sha256 CONFIG_SHA256
```

Use a finite external supervisor (20 seconds for the integrated CLI).
ELF reads are logically counted and individually capped at 2 MiB for each
missing candidate and staged relocation surface; each new ELF observer
has an 8 MiB aggregate cap. The cache read cap is separate. Pinned JSON
and stat/journal checks are separate bounded metadata operations. The
observations are not atomic. No payload copy, whole-payload hash, archive
scan, loader invocation, GPU startup or HTTP request is performed.

The actual integrated run returned 2 (BLOCKED) after 15.88 seconds,
reproducing the prior admission and adding 4,024,369 ELF metadata bytes
plus the 46,976-byte cache observation. Its canonical result digest is
`e2c7ca2b90a257e0621f1b70db0f0079d077c20689b9a0567fc701f4924879ce`.
An error also exits 2, but uses a distinct failure schema. The public v8
record contains the new observations and their binding to the prior
evidence; it is not a replacement for private input records.

## Remaining constraints

All six #158 blockers remain. The actual flat is still 8/43 files; the
backend prefix is at its 16 MiB lifetime cap, and the model prefix is
unchanged. Complete physical placement needs a separately authorized
finite protocol, not a larger value passed to the existing stage. The
prior storage point passes the logical capacity lower bound only;
physical VHD allocation and sustained I/O are unproved. The resource
point is inherited, not a fresh observation (free VRAM 3,926/5,120 MiB,
deficit 1,194 MiB). Complete archive provenance is still unproved.

No inference cost or meaning fidelity is measured. Actual loader,
relocation, search precedence, GPU ABI, runtime identity, server context
equivalence and readiness remain unverified. The fixed 180 requests,
both null Pareto fronts, and all scientific acceptance conditions remain
unchanged. A future E1 startup or evaluation POST requires its separate
user authorization and the existing experimental acceptance procedure.
