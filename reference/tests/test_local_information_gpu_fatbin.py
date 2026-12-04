import io
import struct
import unittest
import tempfile
from pathlib import Path
from research.lojban_tavi import local_information_gpu_fatbin as f


class FatbinTest(unittest.TestCase):
    def test_bounded_entry(self):
        data=b"fixture"
        head=bytearray(80)
        struct.pack_into("<HHIQ",head,0,1,257,len(head),len(data))
        struct.pack_into("<I",head,28,75)
        body=bytes(head)+data
        blob=struct.pack("<IHHQ",0xba55ed50,1,16,len(body))+body
        rd=f.Reader(io.BytesIO(blob),len(blob))
        self.assertEqual(f.first_sm75(rd,{".nv_fatbin":(0,1,0,0,0,len(blob))}),
                         (data,len(blob),75))
        self.assertLess(rd.count,len(blob))
        with self.assertRaises(ValueError):
            f.first_sm75(f.Reader(io.BytesIO(blob[:-1]),len(blob)-1),
                         {".nv_fatbin":(0,1,0,0,0,len(blob)-1)})

    def test_limits(self):
        rd=f.Reader(io.BytesIO(b"x"),1)
        with self.assertRaises(ValueError):
            rd.read(0,2)
        with self.assertRaises(ValueError):
            f.decode_frame(b"not-zstd")

    def test_reject_incomplete_checkpoint_before_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            source=p/"source"
            source.write_bytes(b"fixture")
            checkpoints=p/"checkpoints"
            checkpoints.mkdir()
            with self.assertRaises(ValueError):
                f.inspect_pinned(source,checkpoints,expected_chain="1"*64,
                                 expected_sha256="2"*64,size=7)
            self.assertEqual(list(checkpoints.iterdir()),[])


if __name__=="__main__":
    unittest.main()
