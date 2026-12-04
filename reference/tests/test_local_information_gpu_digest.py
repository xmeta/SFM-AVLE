import hashlib
import ctypes.util
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_digest as d


@unittest.skipUnless(platform.system()=='Linux' and platform.machine()=='x86_64' and ctypes.util.find_library('crypto')=='libcrypto.so.3','requires Linux x86_64 and OpenSSL 3 libcrypto')
class DigestTest(unittest.TestCase):
    def test_resume_exact(self):
        for data in (b'',b'a',bytes(range(256))*7+b'abc'):
            with tempfile.TemporaryDirectory() as td:
                root=Path(td); source=root/'source'; source.write_bytes(data); cp=root/'cp'; pin=''; offset=0
                while True:
                    r=d.advance(source,cp,chunk_bytes=131,expected_chain=pin)
                    self.assertEqual(r['start'],offset); self.assertLessEqual(r['end']-offset,131)
                    self.assertEqual(r['chunk_sha256'],hashlib.sha256(data[offset:r['end']]).hexdigest())
                    offset=r['end']; pin=r['chain']
                    if r['final_sha256'] is not None: break
                self.assertEqual(r['final_sha256'],hashlib.sha256(data).hexdigest())
                self.assertEqual(d.advance(source,cp,expected_chain=pin),r)

    def test_tamper_pin_and_source(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s=root/'source'; s.write_bytes(b'abc'*100); cp=root/'cp'
            r=d.advance(s,cp,chunk_bytes=73,expected_chain=''); path=cp/'000000000000.json'; raw=path.read_bytes()
            self.assertIsNone(r['final_sha256'])
            with self.assertRaises(ValueError): d.advance(s,cp,expected_chain='0'*64)
            modified={**r,'state':'0'*224}; path.write_bytes(d.encoded(modified))
            with self.assertRaises(ValueError): d.advance(s,cp,expected_chain=r['chain'])
            path.write_bytes(raw); s.write_bytes(b'def'*100)
            with self.assertRaises(ValueError): d.advance(s,cp,expected_chain=r['chain'])

    def test_torn_and_bounds(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s=root/'source'; s.write_bytes(b'abc'); cp=root/'cp'; cp.mkdir()
            with self.assertRaises(ValueError): d.advance(s,cp,chunk_bytes=d.MAX_CHUNK+1,expected_chain='')
            (cp/'000000000000.json').write_bytes(b'{')
            with self.assertRaises(ValueError): d.advance(s,cp,expected_chain='')

    def test_required_pin_and_final_pin(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s=root/'source'; s.write_bytes(b'abc'); cp=root/'cp'
            with self.assertRaises(TypeError): d.advance(s,cp)
            with self.assertRaises(ValueError): d.advance(s,cp,expected_chain=None)
            with self.assertRaisesRegex(ValueError,'final SHA256'): d.advance(s,cp,expected_chain='',expected_sha256='0'*64)
            failure=cp/'failure.json'; raw=failure.read_bytes()
            self.assertEqual(list(cp.iterdir()),[failure])
            with self.assertRaisesRegex(ValueError,'automatic retry prohibited'): d.advance(s,cp,expected_chain='',expected_sha256=hashlib.sha256(b'abc').hexdigest())
            self.assertEqual(failure.read_bytes(),raw)
            other=root/'other'; r=d.advance(s,other,expected_chain='',expected_sha256=hashlib.sha256(b'abc').hexdigest())
            original=(other/'000000000000.json').read_bytes()
            with self.assertRaisesRegex(ValueError,'final SHA256'): d.advance(s,other,expected_chain=r['chain'],expected_sha256='0'*64)
            self.assertEqual((other/'000000000000.json').read_bytes(),original)
            self.assertTrue((other/'failure.json').is_file())

    def test_file_types_overlap_and_metadata_limit(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s=root/'source'; s.write_bytes(b'abc'); cp=root/'cp'
            with self.assertRaises(ValueError): d.advance(s,root,expected_chain='')
            with self.assertRaises(ValueError): d.advance(s,s/'cp',expected_chain='')
            link=root/'link'; link.symlink_to(s)
            with self.assertRaises(ValueError): d.advance(link,cp,expected_chain='')
            link.unlink(); os.link(s,link)
            with self.assertRaises(ValueError): d.advance(s,cp,expected_chain='')
            link.unlink(); os.mkfifo(link)
            with self.assertRaises(ValueError): d.advance(link,cp,expected_chain='')
            cp.mkdir(exist_ok=True); (cp/'000000000000.json').write_bytes(b'x'*(d.MAX_CHECKPOINT_BYTES+1))
            with self.assertRaisesRegex(ValueError,'metadata limit'): d.advance(s,cp,expected_chain='')

    def test_count_limit(self):
        self.assertGreaterEqual(d.MAX_CHECKPOINTS*d.MAX_CHUNK,2104932768)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s=root/'source'; s.write_bytes(b'abc'); cp=root/'cp'
            with patch.object(d,'MAX_CHECKPOINTS',1):
                r=d.advance(s,cp,chunk_bytes=1,expected_chain='')
                with self.assertRaisesRegex(ValueError,'count limit'): d.advance(s,cp,expected_chain=r['chain'])

    def test_ancestor_links_and_root_swap(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); actual=root/'actual'; actual.mkdir(); s=actual/'source'; s.write_bytes(b'abc'); alias=root/'alias'; alias.symlink_to(actual,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'symlink ancestor'): d.advance(alias/'source',root/'cp',expected_chain='')
            with self.assertRaisesRegex(ValueError,'symlink ancestor'): d.advance(s,alias/'cp',expected_chain='')
            cp=root/'cp'; cp.mkdir(); moved=root/'moved'; original=d.Backend.update
            def swap(backend,ctx,data):
                original(backend,ctx,data)
                if data==b'abc': cp.rename(moved); cp.mkdir()
            with patch.object(d.Backend,'update',swap):
                with self.assertRaisesRegex(ValueError,'root identity changed'): d.advance(s,cp,expected_chain='')
            self.assertEqual(list(cp.iterdir()),[]); self.assertEqual(list(moved.iterdir()),[])

    def test_source_recheck_before_write(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); s=root/'source'; s.write_bytes(b'abc'); cp=root/'cp'; original=d.chain_of
            def mutate(record):
                result=original(record); s.write_bytes(b'def'); return result
            with patch.object(d,'chain_of',mutate):
                with self.assertRaisesRegex(ValueError,'source identity changed'): d.advance(s,cp,expected_chain='')
            self.assertEqual(list(cp.iterdir()),[])


if __name__=='__main__': unittest.main()
