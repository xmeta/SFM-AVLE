"""New supervisor-boundary regressions, generated disposable roots only."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_supervisor_restart as r


@unittest.skipUnless(os.name=="posix","Linux generated fixtures only")
class SupervisorRestartTests(unittest.TestCase):
    def setUp(self):
        # Test harness owns this fresh outer root, including deliberately
        # corrupted generated contents. Never use this cleanup for runtime data.
        self.tmp=tempfile.TemporaryDirectory()
        with patch.object(tempfile,"tempdir",self.tmp.name):
            self.c=r.Coordinator()

    def tearDown(self):
        if not self.c.closed:
            os.close(self.c.fd)
            self.c.closed=True
        self.tmp.cleanup()

    def create(self):
        self.assertEqual(self.c.call("create")["status"],"ACKNOWLEDGED")
        raw,_=self.c._verify()
        state=json.loads(raw)["state"]
        root=self.c.root/state["name"]
        ticket=json.loads((root/state["ticket"]).read_bytes())
        return state,root,root/ticket["name"],ticket

    def test_crash_after_inner_commit_has_no_external_credit(self):
        state,root,fixture,ticket=self.create()
        old_ack=self.c.ack
        result=self.c.call("crash-after-commit")
        self.assertEqual(result,{"status":"RECOVERY-BLOCKED","supervisor_exit":78,"credit":0})
        self.assertEqual(self.c.ack,old_ack)
        self.assertEqual((fixture/("dst-"+r.old.NAMES[1])).stat().st_size,4096)
        self.assertEqual(self.c.call("advance")["status"],"REFUSED-TERMINAL")
        self.assertEqual(self.c.call("cleanup")["status"],"REFUSED-UNKNOWN-OUTCOME")
        with self.assertRaises(ValueError):
            self.c.close()
        self.assertTrue(root.exists())  # protocol did not adopt or remove suffix

    def test_journal_change_rejected_by_new_supervisor(self):
        _,_,fixture,ticket=self.create()
        name=next(iter(ticket["records"]))
        path=fixture/name
        original=path.read_bytes()
        path.write_bytes(original+b"x")
        self.assertEqual(self.c.call("advance")["status"],"RECOVERY-BLOCKED")
        self.assertEqual(path.read_bytes(),original+b"x")
        self.assertEqual(self.c.call("cleanup")["status"],"REFUSED-UNKNOWN-OUTCOME")

    def test_source_identity_change_rejected_by_new_supervisor(self):
        _,_,fixture,_=self.create()
        path=fixture/("src-"+r.old.NAMES[1])
        payload=path.read_bytes()
        # Keep the old inode alive so inode reuse cannot hide a replacement.
        path.rename(Path(self.tmp.name)/"test-replaced-source")
        path.write_bytes(payload)
        path.chmod(0o600)
        self.assertEqual(self.c.call("advance")["status"],"RECOVERY-BLOCKED")
        self.assertEqual(path.read_bytes(),payload)

    def test_target_identity_change_rejected_by_new_supervisor(self):
        _,_,fixture,_=self.create()
        path=fixture/("dst-"+r.old.NAMES[1])
        path.chmod(0o700)
        self.assertEqual(self.c.call("advance")["status"],"RECOVERY-BLOCKED")
        self.assertEqual(path.stat().st_size,0)

    def test_exclusive_supervisor_lock_conflict(self):
        _,root,_,_=self.create()
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            r.prior._lock(fd)
            self.assertEqual(self.c.call("advance")["status"],"RECOVERY-BLOCKED")
        finally:
            os.close(fd)

    def test_receipt_corruption_and_expired_budget(self):
        self.create()
        self.c.deadline=time.monotonic()-1
        calls=self.c.calls
        with self.assertRaises(ValueError):
            self.c.call("advance")
        self.assertEqual(self.c.calls,calls)
        self.c.deadline=time.monotonic()+10
        p=self.c.root/self.c.ack
        p.write_bytes(p.read_bytes()+b"x")
        with self.assertRaises(ValueError):
            self.c.call("advance")
        self.assertTrue(self.c.sealed)
        self.assertEqual(self.c.calls,calls)
