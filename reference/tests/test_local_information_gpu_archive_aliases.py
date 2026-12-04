import io
import tarfile
import unittest
from research.lojban_tavi import local_information_gpu_archive_aliases as a


def fixture(rows):
    f=io.BytesIO()
    with tarfile.open(fileobj=f,mode='w') as t:
        for name,target in rows:
            i=tarfile.TarInfo(name); i.type=tarfile.SYMTYPE; i.linkname=target; t.addfile(i)
    f.seek(0); return f


class AliasTest(unittest.TestCase):
    def test_header_only(self):
        pin={'bytes':17,'sha256':'1'*64}
        expected={'liba.so':pin,'liba.so.1':pin}
        r=a.scan_stream(fixture([('release/liba.so','liba.so.1')]),expected,limit=16384)
        self.assertEqual(r['consistent_alias_count'],1)
        self.assertFalse(r['alias_headers'][0]['payload_verified']);self.assertEqual(r['member_payload_hashes_computed'],0)
        self.assertFalse(r['full_inventory_verified'])

    def test_unsafe_and_ambiguous(self):
        p={'bytes':17,'sha256':'1'*64}; expected={'liba.so':p,'liba.so.1':p}
        r=a.scan_stream(fixture([('release/liba.so','..'+'/liba.so.1')]),expected,limit=16384)
        self.assertEqual(r['consistent_alias_count'],0); self.assertIsNone(r['alias_headers'][0]['target'])
        r=a.scan_stream(fixture([('a/liba.so','liba.so.1'),('b/liba.so','liba.so.1')]),expected,limit=16384)
        self.assertEqual(r['status'],'BLOCKED'); self.assertEqual(r['consistent_alias_count'],0)

