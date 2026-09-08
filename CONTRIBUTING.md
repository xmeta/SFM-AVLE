# Contributing to SFM-AVLE

SFM-AVLE is maintained as a standards-style research specification. Changes should be reviewable, reproducible, and explicit about their normative impact.

## Workflow

This repository uses GitHub Flow.

1. Branch from current `main`.
2. Use `feature/*`, `fix/*`, `docs/*`, or `research/*`.
3. Make the smallest coherent change that leaves the complete specification internally consistent.
4. Open a Pull Request to `main`.
5. Review formulas, edge cases, profiles, report schema, and claim scope.
6. Merge after review; prefer squash merge for focused revisions.

Do not directly edit `main` during normal development.

## Released specification files

A released `SFM-AVLE_X.Y.Z.adoc` entry file and its included `spec/X.Y.Z/` tree are treated as immutable history. Normative corrections should normally be published as a new complete version tree rather than by rewriting an old version.

## Pull Requests

For a normative revision, describe:

- motivation
- changed requirements
- affected metrics/modules
- affected profiles/channels/populations
- mathematical edge cases
- backward compatibility and score comparability
- validation performed

Use the repository Pull Request template.

## Review priorities

Review in this order:

1. construct validity
2. mathematical completeness
3. normative consistency
4. benchmark reproducibility
5. claim scope
6. reporting/schema completeness
7. aggregation and double-counting risk
8. editorial clarity

See `AGENTS.md` for detailed editing and AI-agent rules.
