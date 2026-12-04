import hashlib
import tempfile
import unittest
import subprocess
from unittest.mock import Mock, patch
from pathlib import Path
from research.lojban_tavi import local_information_gpu_diagnostic_adapter as a


class AdapterTest(unittest.TestCase):
    def exercise(self, driver, status, count=1):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "new"
            r = a.simulate(driver, out)
            self.assertEqual(len(r["trials"]), count)
            self.assertEqual(r["trials"][-1]["status"], status)
            self.assertEqual(r["evaluation_posts"], 0)
            self.assertFalse(r["actual_stability_verified"])
            self.assertFalse(r["startup_authorized"])
            for name, m in r["inventory"].items():
                b = (out / name).read_bytes()
                self.assertEqual(m, dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest()))
            with self.assertRaises(FileExistsError):
                a.simulate(driver, out)
            return r

    def test_ready(self):
        self.assertTrue(self.exercise(a.SyntheticReady(), "READY", 3)["classification"]["criterion_satisfied"])

    def test_timeout(self):
        class Driver(a.SyntheticReady):
            def get(self, path, remaining):
                return 503, {}
        self.exercise(Driver(), "TIMEOUT")

    def test_owner_mismatch(self):
        class Driver(a.SyntheticReady):
            def identity(self):
                return "foreign"
            def cleanup(self, token, seconds):
                raise AssertionError("foreign cleanup")
        self.exercise(Driver(), "CLEANUP-ERROR")

    def test_cleanup_failure(self):
        class Driver(a.SyntheticReady):
            def exited(self, token):
                return False
        self.exercise(Driver(), "CLEANUP-ERROR")

    def test_resource_stop(self):
        class Driver(a.SyntheticReady):
            def snapshot(self):
                r = super().snapshot()
                if hasattr(self, "token"):
                    r["vram_free_mib"] = 0
                return r
        self.exercise(Driver(), "RESOURCE-STOP")

    def test_no_live_driver(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                a.simulate(object(), Path(td) / "new")

    def test_snapshot_schema(self):
        valid = a.SyntheticReady().snapshot()
        clean = a.resource_snapshot(valid)
        self.assertEqual(clean, valid)
        self.assertIsNot(clean, valid)
        for change in (
            {"vram_free_mib": float("nan")}, {"vram_free_mib": float("inf")},
            {"vram_free_mib": True}, {"vram_free_mib": -1},
            {"vram_free_mib": 1.5}, {"vram_free_mib": 2**63},
            {"dxg_present": 1}, {"gpu_name": "private biography"},
            {"model_filesystem": "/home/private-user/model"},
            {"compute_capability": "private@example.invalid"},
            {"bio": {"name": "synthetic-person"}},
            {"path": "/home/private-user/model"},
        ):
            with self.subTest(change=change):
                with self.assertRaises(a.InvalidSnapshot):
                    a.resource_snapshot({**valid, **change})
        for key in valid:
            with self.assertRaises(a.InvalidSnapshot):
                a.resource_snapshot({k:v for k,v in valid.items() if k != key})

    def test_private_snapshot_never_saved(self):
        class Driver(a.SyntheticReady):
            def snapshot(self):
                raw = super().snapshot()
                if hasattr(self, "token"):
                    raw.update(bio="synthetic-private-person",
                               path="/home/private-user/model")
                return raw
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "new"
            r = a.simulate(Driver(), out)
            self.assertEqual(len(r["trials"]), 1)
            row = r["trials"][0]
            self.assertEqual(row["status"], "RESOURCE-STOP")
            self.assertEqual(row["cleanup"], "OWNED-EXIT-CONFIRMED")
            self.assertEqual(row["reason"], "invalid-resource-schema")
            self.assertEqual(len(row["resources"]), 1)
            for f in out.iterdir():
                raw = f.read_bytes()
                for forbidden in (b"synthetic-private-person", b"/home/private-user/model", b'"bio"', b'"path"'):
                    self.assertNotIn(forbidden, raw)

    def test_final_snapshot_clock(self):
        class Driver(a.SyntheticReady):
            def __init__(self, final):
                self.final = final
                self.samples = 0
            def launch(self, trial, token):
                super().launch(trial, token)
                self.time = 1
            def snapshot(self):
                self.samples += 1
                if self.samples == 3:
                    self.time = self.final
                return super().snapshot()
        for value, status in ((301, "TIMEOUT"), (0, "STARTUP-ERROR"),
                              (float("nan"), "STARTUP-ERROR"),
                              (float("inf"), "STARTUP-ERROR")):
            with self.subTest(value=value):
                row = self.exercise(Driver(value), status)["trials"][0]
                self.assertIsNone(row["ready_seconds"])
        r = self.exercise(Driver(300), "READY", 3)
        self.assertEqual(r["trials"][0]["ready_seconds"], 300)

    def test_probe_clock_regression(self):
        class Driver(a.SyntheticReady):
            def launch(self, trial, token):
                super().launch(trial, token)
                self.time = 1
            def get(self, path, remaining):
                self.time = 0
                return super().get(path, remaining)
        row = self.exercise(Driver(), "STARTUP-ERROR")["trials"][0]
        self.assertEqual(row["http"], [["GET", "/health"]])


class OwnershipTest(unittest.TestCase):
    def test_stat_parser(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "123"
            p.mkdir()
            (p / "stat").write_bytes(b"123 (odd ) name) S " + b"0 " * 18 + b"987 0\n")
            self.assertEqual(a.proc_starttime(123, Path(td)), 987)
            with self.assertRaises(ValueError):
                a.proc_starttime(-1, Path(td))

    def owned(self):
        handle = Mock(spec=subprocess.Popen)
        handle.pid = 123
        handle.poll.return_value = None
        read = Mock(return_value=987)
        send = Mock()
        close = Mock()
        leader = a.OwnedLeader(handle, read_starttime=read, open_pidfd=Mock(return_value=8),
                               send_pidfd=send, close_pidfd=close)
        return leader, handle, read, send, close

    def test_pid_reuse(self):
        leader, handle, read, send, close = self.owned()
        read.return_value = 988
        self.assertEqual(leader.cleanup(), "UNCONFIRMED")
        send.assert_not_called()
        close.assert_called_once_with(8)

    def test_foreign_handle(self):
        with self.assertRaises(ValueError):
            a.OwnedLeader(object())
        leader, handle, read, send, close = self.owned()
        handle.pid = 124
        self.assertEqual(leader.cleanup(), "UNCONFIRMED")
        send.assert_not_called()

    def test_reaped(self):
        leader, handle, read, send, close = self.owned()
        handle.poll.return_value = 0
        self.assertEqual(leader.cleanup(), "OWNED-EXIT-CONFIRMED")
        send.assert_not_called()

    def test_timeout_and_escalation(self):
        leader, handle, read, send, close = self.owned()
        handle.wait.side_effect = subprocess.TimeoutExpired("synthetic", 1)
        with patch.object(a.time, "monotonic", return_value=0):
            self.assertEqual(leader.cleanup(2), "UNCONFIRMED")
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args_list[0].args[1], a.signal.SIGTERM)
        self.assertEqual(send.call_args_list[1].args[1], getattr(a.signal, "SIGKILL", 9))
        close.assert_called_once_with(8)

    def test_owned_exit(self):
        leader, handle, read, send, close = self.owned()
        handle.wait.return_value = 0
        self.assertEqual(leader.cleanup(), "OWNED-EXIT-CONFIRMED")
        send.assert_called_once_with(8, a.signal.SIGTERM, None, 0)


if __name__ == "__main__":
    unittest.main()
