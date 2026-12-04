import struct
import unittest
from pathlib import Path
from research.lojban_tavi import local_information_gpu_host_search as h


def fixture():
    strings=b"libc.so.6\0/lib/x86_64-linux-gnu/libc.so.6\0"
    header=h.MAGIC+struct.pack("<II",1,len(strings))+bytes(20)
    return header+struct.pack("<iIIIQ",771,72,82,0,0)+strings


class HostSearchTest(unittest.TestCase):
    def test_modern(self):
        self.assertEqual(h.parse_cache(fixture())[0][:2],
                         ("libc.so.6","/lib/x86_64-linux-gnu/libc.so.6"))

    def test_corrupt(self):
        for raw in (b"bad",fixture()[:-1],fixture()[:20]+struct.pack("<I",h.MAX_ENTRIES+1)+fixture()[24:],
                    fixture()[:52]+struct.pack("<I",0)+fixture()[56:]):
            with self.assertRaises(ValueError):
                h.parse_cache(raw)

    def test_limit(self):
        with self.assertRaises(ValueError):
            h.parse_cache(bytes(h.MAX_CACHE+1))

    def test_alias_policy(self):
        canonical=Path("/usr/lib/x86_64-linux-gnu/libc.so.6")
        self.assertEqual(h.alias_observation("/tmp/libc.so.6",canonical,{}),"OUTSIDE-FIXED-ALIAS-POLICY")
        with self.assertRaises(ValueError):
            h.alias_observation("/tmp/libc.so.6","/tmp/libc.so.6",{})


if __name__=="__main__":
    unittest.main()
