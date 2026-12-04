"""Adverse-case checks for the generated-only durable checkpoint protocol."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_durable_fixture as d


@unittest.skipUnless(os.name=="posix", "Linux fixture only")
class DurableFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        with patch.object(tempfile, "tempdir", str(self.root)):
            self.f = d.old.Fixture()
        self.raw = d._snapshot(self.f,self.root)
        self.pin = d.d.digest(self.raw)

    def tearDown(self):
        # These tests own this generated-only temporary root.
        if not self.f.closed:
            os.close(self.f.root_fd)
            self.f.closed = True
        self.tmp.cleanup()

    def test_reopen_clean_checkpoint_and_lock(self):
        d._lock(self.f.root_fd)
        with self.assertRaises(OSError):
            d._restore(self.root,self.raw,self.pin)
        os.close(self.f.root_fd)
        self.f.closed = True
        f,n = d._restore(self.root,self.raw,self.pin)
        try:
            self.assertEqual(n,sum(d.old.SIZES))
            self.assertEqual(f.report()["confirmed_bytes"],0)
        finally:
            self.assertTrue(f.close())

    def test_corrupt_ticket_and_unacknowledged_suffix(self):
        with self.assertRaises(ValueError):
            d._restore(self.root,self.raw+b"x",self.pin)
        foreign = self.f.root/"foreign"
        foreign.write_bytes(b"owned-test-only")
        with self.assertRaises(ValueError):
            d._restore(self.root,self.raw,self.pin)
        self.assertEqual(foreign.read_bytes(),b"owned-test-only")

    def test_inode_and_mode_change(self):
        path = self.f.root/("dst-"+d.old.NAMES[0])
        path.chmod(0o700)
        with self.assertRaises(ValueError):
            d._restore(self.root,self.raw,self.pin)
        path.chmod(0o600)
        path.unlink()
        path.write_bytes(b"")
        path.chmod(0o600)
        with self.assertRaises(ValueError):
            d._restore(self.root,self.raw,self.pin)

    def test_capacity_and_budget_refusal_preserve_clean_state(self):
        with patch.object(os,"fstatvfs",return_value=SimpleNamespace(f_bavail=0,f_frsize=4096)):
            with self.assertRaises(ValueError):
                self.f.advance(self.f.chain,d.old.NAMES[0])
        with self.assertRaises(ValueError):
            self.f.advance(self.f.chain,d.old.NAMES[0],logical_io_limit=1)
        self.assertEqual(d._snapshot(self.f,self.root),self.raw)

    def test_terminal_and_unacknowledged_write(self):
        name=d.old.NAMES[0]
        report=self.f.advance(self.f.chain,name,interrupt=True)
        self.assertEqual(report["confirmed_bytes"],0)
        self.assertEqual(report["unconfirmed_reserved_bytes"],d.UNIT)
        terminal=d._snapshot(self.f,self.root)
        with self.assertRaises(ValueError):
            d._restore(self.root,self.raw,self.pin)
        with self.assertRaises(ValueError):
            d._restore(self.root,terminal,d.d.digest(terminal))
        os.close(self.f.root_fd)
        self.f.closed=True
        f,_=d._restore(self.root,terminal,d.d.digest(terminal),cleanup_only=True)
        self.assertTrue(f.close())

    def test_unknown_checkpoint_fields_and_no_live_mode(self):
        s=d.Supervisor()
        try:
            with self.assertRaises(ValueError):
                s.call("live")
            self.assertEqual(s.calls,0)
        finally:
            self.assertTrue(s.close())
