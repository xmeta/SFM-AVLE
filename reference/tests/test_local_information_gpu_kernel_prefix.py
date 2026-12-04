import ctypes.util
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_kernel_prefix as p


@unittest.skipUnless(platform.system()=='Linux' and platform.machine()=='x86_64' and ctypes.util.find_library('crypto')=='libcrypto.so.3' and hasattr(os,'copy_file_range'),'Linux x86_64 OpenSSL3 copy_file_range required')
class PrefixTest(unittest.TestCase):
    def setUp(self):
        guard=patch.object(p,'check_capacity')
        guard.start(); self.addCleanup(guard.stop)

    def test_capacity(self):
        p.capacity_gate(516*p.UNIT,2048*p.UNIT,4*p.UNIT)
        for values in ((515*p.UNIT,2048*p.UNIT,4*p.UNIT),(516*p.UNIT,2048*p.UNIT-1,4*p.UNIT),(1024*p.UNIT,4096*p.UNIT,5*p.UNIT)):
            with self.assertRaises(ValueError): p.capacity_gate(*values)

    def fixture(self,root,size=3*p.UNIT+17):
        sources=root/'sources'; sources.mkdir()
        s=sources/'source'; data=(bytes(range(256))*((size+255)//256))[:size]; s.write_bytes(data)
        sha=p.d.digest(data); cp=root/'cp'; r=p.d.advance(s,cp,expected_chain='',expected_sha256=sha)
        return s,data,dict(checkpoint_dir=cp,source_chain=r['chain'],sha256=sha,size=size)

    def test_resume(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root); out=root/'out'
            a=p.advance(s,out,expected_chain='',units=2,**kw)
            self.assertEqual(a['prefix_bytes'],2*p.UNIT)
            inode=(out/'prefix.bin').stat().st_ino
            b=p.advance(s,out,expected_chain=a['chain'],units=2,**kw)
            self.assertEqual(b['prefix_bytes'],len(data))
            self.assertEqual((out/'prefix.bin').read_bytes(),data)
            self.assertEqual((out/'prefix.bin').stat().st_ino,inode)
            self.assertEqual(b['logical_io_lifetime_bytes'],4*len(data))
            self.assertFalse(b['independent_full_file_verified']); self.assertIsNone(b['target_full_sha256'])
            with patch.object(p.os,'copy_file_range',side_effect=AssertionError('no transfer')):
                v=p.validate_prefix(s,out,expected_chain=b['chain'],readback=True,**kw)
                self.assertEqual(v['prefix_bytes'],len(data)); self.assertEqual(v['target_reread_bytes'],len(data))
                self.assertTrue(v['current_prefix_payload_verified']); self.assertIsNone(v['whole_file_sha256'])
                v=p.validate_prefix(s,out,expected_chain=b['chain'],**kw)
                self.assertFalse(v['current_prefix_payload_verified']); self.assertEqual(v['target_reread_bytes'],0)
            with self.assertRaises(ValueError): p.advance(s,out,expected_chain=b['chain'],**kw)

    def test_short_and_corrupt(self):
        for corruption in (False,True):
            with tempfile.TemporaryDirectory() as td:
                root=Path(td); s,data,kw=self.fixture(root); out=root/'out'; real=os.copy_file_range
                def bad(a,b,n,**args):
                    count=real(a,b,n if corruption else n-1,**args)
                    if corruption: os.pwrite(b,b'X',args['offset_dst'])
                    return count
                with patch.object(p.os,'copy_file_range',side_effect=bad) as call:
                    with self.assertRaisesRegex(ValueError,'readback mismatch' if corruption else 'short copy'): p.advance(s,out,expected_chain='',**kw)
                    self.assertEqual(call.call_count,1)
                self.assertTrue((out/'000-intent.json').exists())
                self.assertTrue((out/'000-failure.json').exists())
                self.assertFalse((out/'000-commit.json').exists())
                before=(out/'000-failure.json').read_bytes()
                with self.assertRaises(ValueError): p.advance(s,out,expected_chain='0'*64,**kw)
                self.assertEqual((out/'000-failure.json').read_bytes(),before)

    def test_resume_tamper_and_unfinished(self):
        for kind in ('target','commit','intent','chain'):
            with tempfile.TemporaryDirectory() as td:
                root=Path(td); s,data,kw=self.fixture(root); out=root/'out'
                a=p.advance(s,out,expected_chain='',units=1,**kw)
                if kind=='target':
                    with (out/'prefix.bin').open('ab') as f: f.write(b'x')
                elif kind=='commit':
                    (out/'000-commit.json').write_bytes(b'{}')
                elif kind=='intent':
                    (out/'001-intent.json').write_bytes(b'{}')
                with patch.object(p.os,'copy_file_range',side_effect=AssertionError('no transfer')):
                    with self.assertRaises((ValueError,KeyError)): p.advance(s,out,expected_chain='0'*64 if kind=='chain' else a['chain'],**kw)
                    with self.assertRaises((ValueError,KeyError)): p.validate_prefix(s,out,expected_chain='0'*64 if kind=='chain' else a['chain'],**kw)

    def test_claim_and_reread_rejections(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root); out=root/'out'
            a=p.advance(s,out,expected_chain='',units=1,**kw)
            with patch.object(p.os,'pread',return_value=b'X'*p.UNIT):
                with self.assertRaisesRegex(ValueError,'reread mismatch'): p.validate_prefix(s,out,expected_chain=a['chain'],readback=True,**kw)
            f=out/'000-commit.json'; r=p.read_record(f); r['independent_full_file_verified']=True; r['chain']=p.d.chain_of(r); f.write_bytes(p.d.encoded(r))
            with self.assertRaisesRegex(ValueError,'claim boundary'): p.validate_prefix(s,out,expected_chain=r['chain'],**kw)

    def test_lifetime_cap(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root,17*p.UNIT); out=root/'out'; chain=''
            for _ in range(4):
                r=p.advance(s,out,expected_chain=chain,**kw); chain=r['chain']
            self.assertEqual(r['prefix_bytes'],16*p.UNIT)
            self.assertEqual(r['logical_io_lifetime_bytes'],64*p.UNIT)
            with self.assertRaises(ValueError): p.advance(s,out,expected_chain=chain,**kw)


if __name__=='__main__': unittest.main()
