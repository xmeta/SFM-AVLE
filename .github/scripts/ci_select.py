"""Conservative CI routing for GitHub's checked-out commit.

No path-count limit, no changed-file API, no cache of successful checks.
Unknown paths or an unavailable/mismatched comparison select every suite.
"""
import json
import os
from pathlib import Path
import subprocess

SUITES = ("reference", "specification", "comparison", "archive", "parity", "target_use")
ALL = frozenset(SUITES)


# Standalone, self-checking scripts without downstream consumers.
STANDALONE = ("research/lojban_tavi/world_axis_coverage.py",)


def select(paths):
    selected = set()
    for path in paths:
        if path in STANDALONE or path in ("README.md", "CONTRIBUTING.md"):
            continue
        if path.startswith("research/target_use/"):
            selected.add("target_use")
        elif path.startswith("reference/tests/"):
            selected.add("reference")
        elif path.startswith("reference/sfm_avle_ref/"):
            selected.update(("reference", "comparison", "archive"))
        elif path.startswith("research/tavi/"):
            selected.update(("reference", "comparison", "parity"))
        elif path.startswith(("research/lojban_tavi/", "research/lexgen/")):
            selected.update(("reference", "comparison"))
        elif path.startswith("validation/"):
            selected.update(("reference", "archive"))
        elif path == "reference/check_draft_spec.py":
            selected.add("specification")
        else:
            # Specifications, fixtures, shared inputs, workflow changes,
            # new/unknown directories and policy changes: full coverage.
            return ALL
    return frozenset(selected)


def git(*args):
    return subprocess.check_output(
        ["git", *args], stderr=subprocess.PIPE, timeout=30
    )


def commit_id(value):
    if not isinstance(value, str) or len(value) != 40 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("invalid commit id")
    if value == "0"*40:
        raise ValueError("missing base commit")
    return value


def changed_paths(event_name, event, checked_out, run_git=git):
    head = commit_id(checked_out)
    if run_git("rev-parse", "HEAD").decode().strip() != head:
        raise ValueError("checkout mismatch")
    if event_name == "pull_request":
        base = commit_id(event["pull_request"]["base"]["sha"])
        source = commit_id(event["pull_request"]["head"]["sha"])
        # Read the real merge commit header, even with shallow boundaries.
        parents = [line[7:].decode("ascii") for line in
                   run_git("cat-file", "-p", head).split(b"\n\n", 1)[0].splitlines()
                   if line.startswith(b"parent ")]
        if parents != [base, source]:
            raise ValueError("PR merge parents mismatch")
    elif event_name == "push":
        if event["ref"] != "refs/heads/main" or event["after"] != head:
            raise ValueError("unexpected push")
        base = commit_id(event["before"])
    else:
        raise ValueError("not a change event")
    # Disable rename detection so both old and new paths enter the union.
    raw = run_git("diff", "--no-ext-diff", "--no-textconv", "--no-renames",
                  "--name-only", "-z", base, head, "--")
    if raw and not raw.endswith(b"\0"):
        raise ValueError("incomplete path list")
    return [part.decode("utf-8") for part in raw.split(b"\0")[:-1]]


def route(event_name, event, checked_out, run_git=git):
    if event_name in ("workflow_dispatch", "schedule"):
        return ALL, "full-requested"
    try:
        paths = changed_paths(event_name, event, checked_out, run_git)
        return select(paths), "changed-paths"
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return ALL, "diff-unavailable-full"


def main():
    try:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        selected, reason = route(os.environ["GITHUB_EVENT_NAME"], event, os.environ["GITHUB_SHA"])
    except (OSError, ValueError, KeyError, TypeError):
        selected, reason = ALL, "event-unavailable-full"
    # Run the cheap controls even on full runs. A missing file fails closed.
    import sys
    for script in STANDALONE:
        subprocess.run([sys.executable, "-I", "-B", script], check=True, timeout=15)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        for suite in SUITES:
            print(f"{suite}={'true' if suite in selected else 'false'}", file=out)
        print(f"reason={reason}", file=out)
    print(json.dumps({"reason": reason, "selected": sorted(selected),
                      "skipped": sorted(ALL-selected)}, sort_keys=True))


if __name__ == "__main__":
    main()
