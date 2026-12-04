import ctypes.util
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_kernel_copy as k


@unittest.skipUnless(platform.system()=='Linux' and platform.machine()=='x86_64' and ctypes.util.find_library('crypto')=='libcrypto.so.3' and hasattr(os,'copy_file_range'),'Linux x86_64 OpenSSL3 and copy_file_range required')
class KernelCopyTest(unittest.TestCase):
    def fixture(self,root):
        source_dir=root/'source-dir'; source_dir.mkdir(); s=source_dir/'source'; data=bytes(range(256))*8; s.write_bytes(data)
        cp=root/'cp'; sha=k.d.digest(data)
        r=k.d.advance(s,cp,expected_chain='',expected_sha256=sha)
        return s,data,dict(checkpoint_dir=cp,expected_chain=r['chain'],sha256=sha,size=len(data))

    def test_full_and_partial(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root)
            for offset,length in ((0,len(data)),(17,233)):
                out=root/f'out-{offset}'
                r=k.kernel_copy(s,out,offset=offset,length=length,**kw)
                self.assertEqual((out/'range.bin').read_bytes(),data[offset:offset+length])
                self.assertEqual(r['range_sha256'],k.d.digest(data[offset:offset+length]))
                self.assertEqual(r['independent_full_file_verified'],offset==0)
                self.assertEqual(r['target_full_sha256'],kw['sha256'] if offset==0 else None)
                self.assertEqual(sum(r['io'].values()),4*length)
                self.assertEqual(r['chain'],k.d.chain_of(r))
                self.assertEqual(r['intent_sha256'],k.d.digest((out/'intent.json').read_bytes()))
                self.assertEqual(set(p.name for p in out.iterdir()),{'intent.json','range.bin','commit.json'})
                with self.assertRaises(ValueError): k.kernel_copy(s,out,offset=offset,length=length,**kw)

    def test_short_copy_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root); out=root/'out'; actual=os.copy_file_range
            def short(a,b,n,**args): return actual(a,b,n-1,**args)
            with patch.object(k.os,'copy_file_range',side_effect=short) as copy:
                with self.assertRaisesRegex(ValueError,'short kernel copy'): k.kernel_copy(s,out,length=100,**kw)
                self.assertEqual(copy.call_count,1)
            self.assertEqual((out/'range.bin').stat().st_size,99)
            self.assertTrue((out/'failure.json').is_file()); self.assertFalse((out/'commit.json').exists())
            before=(out/'failure.json').read_bytes()
            with self.assertRaises(ValueError): k.kernel_copy(s,out,length=100,**kw)
            self.assertEqual((out/'failure.json').read_bytes(),before)

    def test_readback_failure_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root); out=root/'out'; actual=os.copy_file_range
            def wrong(a,b,n,**args):
                got=actual(a,b,n,**args); os.pwrite(b,b'X',0); return got
            with patch.object(k.os,'copy_file_range',side_effect=wrong) as copy:
                with self.assertRaisesRegex(ValueError,'readback mismatch'): k.kernel_copy(s,out,length=100,**kw)
                self.assertEqual(copy.call_count,1)
            self.assertTrue((out/'failure.json').is_file()); self.assertFalse((out/'commit.json').exists())
            self.assertEqual((out/'range.bin').read_bytes()[0:1],b'X')

    def test_incomplete_chain_and_budget(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s,data,kw=self.fixture(root); out=root/'out'; cp=root/'incomplete'
            r=k.d.advance(s,cp,expected_chain='',chunk_bytes=100)
            with patch.object(k.d,'advance',side_effect=AssertionError('must not read source')):
                with self.assertRaises(ValueError): k.kernel_copy(s,out,length=100,**{**kw,'checkpoint_dir':cp,'expected_chain':r['chain']})
            self.assertFalse(out.exists())
            with self.assertRaises(ValueError): k.kernel_copy(s,out,length=100,max_bytes=399,**kw)
            self.assertFalse(out.exists())


if __name__=='__main__': unittest.main()
