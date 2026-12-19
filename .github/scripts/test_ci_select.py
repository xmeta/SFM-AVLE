import subprocess
import tempfile
import unittest
from pathlib import Path

from ci_select import STANDALONE, ALL, select, route


class SelectionTest(unittest.TestCase):
    def test_leaf_and_shared_paths(self):
        cases = [
            ([STANDALONE[0]], set()),
            ([STANDALONE[0], "reference/tests/test_scope.py"], {"reference"}),
            ([STANDALONE[0] + ".bak"], {"reference", "comparison"}),
            (["README.md"], set()),
            (["research/target_use/example.json"], {"target_use"}),
            (["reference/tests/test_scope.py"], {"reference"}),
            (["reference/sfm_avle_ref/paired_scope.py"], {"reference", "comparison", "archive"}),
            (["research/tavi/novel.py"], {"reference", "comparison", "parity"}),
            (["research/lexgen/run.py"], {"reference", "comparison"}),
            (["research/lojban_tavi/compare.py"], {"reference", "comparison"}),
            (["validation/empirical/new.json"], {"reference", "archive"}),
            (["reference/check_draft_spec.py"], {"specification"}),
            (["research/target_use/example.json", "research/tavi/novel.py"],
             {"target_use", "reference", "comparison", "parity"}),
            (["spec/3.9.0/01.adoc"], ALL),
            ([".github/workflows/reference-harness.yml"], ALL),
            (["reference/fixtures/new.json"], ALL),
            (["research/new_project.py"], ALL),
            (["AGENTS.md"], ALL),
        ]
        for paths, expected in cases:
            with self.subTest(paths=paths):
                self.assertEqual(select(paths), expected)

    def test_full_on_unavailable_or_forced(self):
        def fail(*args):
            raise subprocess.CalledProcessError(1, args)
        self.assertEqual(route("push", {}, "a"*40, fail), (ALL, "diff-unavailable-full"))
        for event in ("schedule", "workflow_dispatch"):
            self.assertEqual(route(event, {}, "", fail), (ALL, "full-requested"))
        self.assertEqual(route("pull_request", {}, "bad", fail)[0], ALL)

    def test_actual_git_merge_rename_deletion_and_missing_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, *args],
                                               stderr=subprocess.PIPE)
            def put(path):
                f = root/path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("same content\n")
            git("init", "-b", "main")
            git("config", "user.email", "ci@example.invalid")
            git("config", "user.name", "CI fixture")
            put("research/tavi/old.py")
            put("validation/empirical/delete.json")
            git("add", ".")
            git("commit", "-m", "base")
            base = git("rev-parse", "HEAD").decode().strip()
            git("checkout", "-b", "topic")
            (root/"research/target_use").mkdir()
            git("mv", "research/tavi/old.py", "research/target_use/new.py")
            git("rm", "validation/empirical/delete.json")
            git("commit", "-m", "move and delete")
            source = git("rev-parse", "HEAD").decode().strip()
            git("checkout", "main")
            git("merge", "--no-ff", "topic", "-m", "merge")
            head = git("rev-parse", "HEAD").decode().strip()
            event = {"pull_request":{"base":{"sha":base},"head":{"sha":source}}}
            expected = {"reference", "comparison", "parity", "archive", "target_use"}
            self.assertEqual(route("pull_request", event, head, git),
                             (expected, "changed-paths"))
            self.assertEqual(route("push", {"ref":"refs/heads/main","before":base,"after":head}, head, git),
                             (expected, "changed-paths"))
            event["pull_request"]["base"]["sha"] = "f"*40
            self.assertEqual(route("pull_request", event, head, git)[0], ALL)
            self.assertEqual(route("push", {"ref":"refs/heads/main","before":"f"*40,"after":head}, head, git)[0], ALL)
            self.assertEqual(route("push", {"ref":"refs/heads/main","before":base,"after":head}, source, git)[0], ALL)


if __name__ == "__main__":
    unittest.main()
