import hashlib
import io
import tarfile
import unittest

from research.lojban_tavi import local_information_gpu_archive_members as m


def stream(entries):
    f = io.BytesIO()
    with tarfile.open(fileobj=f, mode="w") as archive:
        for name, data in entries:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    f.seek(0)
    return f


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class MemberTest(unittest.TestCase):
    def test_ambiguous_expected_basename_revokes_match(self):
        data=b"same"
        r=m.scan_stream(stream([("a/liba.so",data),("b/liba.so",data)]),{"liba.so":pin(data)},set(),decompressed_limit=16384,member_limit=8)
        self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(r["new_pin_matches"],0)
        self.assertEqual([x["status"] for x in r["members"]],["AMBIGUOUS-MEMBER-NAME"]*2)

    def test_skip_and_new_pin(self):
        a, b = b"old"*100, b"new"*100
        f = stream([("release/liba.so",a),("release/libb.so",b)])
        r = m.scan_stream(f,{"liba.so":pin(a),"libb.so":pin(b)},{"liba.so"},decompressed_limit=16384,member_limit=8)
        self.assertEqual([x["status"] for x in r["members"]],["SKIPPED-NOT-REHASHED","PIN-MATCH"])
        self.assertIsNone(r["members"][0]["sha256"])
        self.assertEqual(r["new_pin_matches"],1)

    def test_large_payload_boundary(self):
        a = b"x"*32768
        r = m.scan_stream(stream([("release/liba.so",a)]),{"liba.so":pin(a)},set(),decompressed_limit=8192,member_limit=4)
        self.assertEqual(r["status"],"BYTE-BUDGET-STOP")
        self.assertEqual(r["members"][0]["status"],"PAYLOAD-EXCEEDS-REMAINING-BUDGET")
        self.assertLessEqual(r["decompressed_bytes_read"],8192)
        self.assertEqual(r["new_pin_matches"],0)

    def test_mismatch_and_unsafe_name(self):
        r = m.scan_stream(stream([("release/liba.so",b"x"),("release/libb.so",b"y")]),
                          {"liba.so":pin(b"z"),"libb.so":pin(b"long")},set(),decompressed_limit=16384,member_limit=8)
        self.assertEqual([x["status"] for x in r["members"]],["HASH-MISMATCH","SIZE-MISMATCH"])
        self.assertEqual(r["new_pin_matches"],0)
        r = m.scan_stream(stream([("../liba.so",b"x")]),{"liba.so":pin(b"x")},set(),decompressed_limit=8192,member_limit=4)
        self.assertEqual(r["status"],"BLOCKED")
        self.assertEqual(r["members"],[])


if __name__ == "__main__":
    unittest.main()
