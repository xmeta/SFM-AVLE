"""New coordinator-boundary cases, exclusively disposable generated roots."""
import json
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_coordinator_recovery as r


@unittest.skipUnless(os.name=="posix","Linux generated fixture only")
class CoordinatorRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        with patch.object(tempfile,"tempdir",self.tmp.name):
            self.a=r.Anchor()

    def tearDown(self):
        if not self.a.closed:
            os.close(self.a.fd)
            self.a.closed=True
        # Test harness created and owns the entire disposable root.
        self.tmp.cleanup()

    def create(self):
        self.assertEqual(self.a.call("create")["status"],"ACKNOWLEDGED")
        raw,pin=self.a._verify()
        state=json.loads(raw)["state"]
        return state,self.a.root/state["name"]

    def test_inner_ack_without_outer_ack_is_quarantined(self):
        state,root=self.create()
        ack=self.a.ack
        self.assertEqual(self.a.call("crash-after"),
                         {"status":"RECOVERY-BLOCKED","exit":82,"credit":0})
        self.assertEqual(self.a.ack,ack)
        self.assertEqual(len(list(root.glob("receipt-*.json"))),4)
        self.assertEqual(self.a.call("advance")["status"],"REFUSED-TERMINAL")
        self.assertEqual(self.a.call("cleanup")["status"],"REFUSED-TERMINAL")
        with self.assertRaises(ValueError):
            self.a.close()
        self.assertTrue(root.exists())

    def test_stale_state_and_exclusive_lock(self):
        state,root=self.create()
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            r.prior._lock(fd)
            with self.assertRaises(OSError):
                r._restore(self.a.root,state,self.a.deadline)
        finally:
            os.close(fd)
        self.assertEqual(self.a.call("advance")["status"],"ACKNOWLEDGED")
        with self.assertRaises(ValueError):
            r._restore(self.a.root,state,self.a.deadline)
        self.assertEqual(self.a.call("cleanup")["status"],"CLEANED")
        self.assertTrue(self.a.close())

    def test_coordinator_receipt_corruption(self):
        state,root=self.create()
        p=root/state["ack"]
        p.write_bytes(p.read_bytes()+b"x")
        self.assertEqual(self.a.call("advance")["status"],"RECOVERY-BLOCKED")
        self.assertEqual(self.a.call("cleanup")["status"],"REFUSED-TERMINAL")

    def test_anchor_receipt_corruption_and_budget(self):
        self.create()
        saved=self.a.deadline
        self.a.deadline=time.monotonic()-1
        with self.assertRaises(ValueError):
            self.a.call("advance")
        self.a.deadline=saved
        self.assertEqual(self.a.calls,1)
        p=self.a.root/self.a.ack
        p.write_bytes(p.read_bytes()+b"x")
        with self.assertRaises(ValueError):
            self.a.call("advance")
        self.assertTrue(self.a.sealed)
        self.assertEqual(self.a.calls,1)

    def test_before_dispatch_exit_is_terminal(self):
        self.create()
        self.assertEqual(self.a.call("crash-before"),
                         {"status":"RECOVERY-BLOCKED","exit":81,"credit":0})
        self.assertEqual(self.a.call("advance")["status"],"REFUSED-TERMINAL")

    def test_target_identity_change(self):
        state,root=self.create()
        ack=json.loads((root/state["ack"]).read_bytes())
        s=ack["state"]
        sup=root/s["name"]
        ticket=json.loads((sup/s["ticket"]).read_bytes())
        target=sup/ticket["name"]/("dst-"+r.old.NAMES[1])
        target.chmod(0o700)
        self.assertEqual(self.a.call("advance")["status"],"RECOVERY-BLOCKED")
        self.assertEqual(target.stat().st_size,0)

    def test_source_inode_replacement_preserves_original_and_refuses(self):
        state,root=self.create()
        ack=json.loads((root/state["ack"]).read_bytes())
        s=ack["state"]
        sup=root/s["name"]
        ticket=json.loads((sup/s["ticket"]).read_bytes())
        source=sup/ticket["name"]/("src-"+r.old.NAMES[1])
        payload=source.read_bytes()
        saved=root.parent.parent/"test-saved-generated-source"
        source.rename(saved)
        source.write_bytes(payload)
        source.chmod(0o600)
        self.assertNotEqual(saved.stat().st_ino,source.stat().st_ino)
        self.assertEqual(self.a.call("advance")["status"],"RECOVERY-BLOCKED")
        self.assertEqual(saved.read_bytes(),payload)
        self.assertEqual(source.read_bytes(),payload)
