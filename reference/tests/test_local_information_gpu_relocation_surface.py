import io
import struct
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_relocation_surface as s


def fixture(*, target=0x400700, symbol=1, kind=7, relacount=None, relr=False):
    data = bytearray(2048)
    base = 0x400000
    tags = [(6, base+512), (11, 24), (7, base+640), (8, 24), (9, 24),
            (0x6ffffff0, base+600)]
    if relacount is not None:
        tags.append((0x6ffffff9, relacount))
    if relr:
        tags.extend(((36, base+704), (35, 8), (37, 8)))
    tags.append((0, 0))
    struct.pack_into("<16sHHIQQQIHHHHHH", data, 0,
                     b"\x7fELF\x02\x01\x01"+b"\0"*9, 3, 62, 1, base+1024,
                     64, 0, 0, 64, 56, 3, 64, 4, 0)
    struct.pack_into("<IIQQQQQQ", data, 64, 1, 5, 0, base, 0, len(data), len(data), 4096)
    struct.pack_into("<IIQQQQQQ", data, 120, 2, 4, 256, base+256, 0, len(tags)*16, len(tags)*16, 8)
    struct.pack_into("<IIQQQQQQ", data, 176, 3, 4, 440, base+440, 0,
                     len(s.INTERPRETER), len(s.INTERPRETER), 1)
    data[440:440+len(s.INTERPRETER)] = s.INTERPRETER
    for i, (tag, value) in enumerate(tags):
        struct.pack_into("<qQ", data, 256+i*16, tag, value)
    struct.pack_into("<IBBHQQ", data, 536, 1, 0x21, 0, 0, 0, 0)
    struct.pack_into("<HH", data, 600, 0, 2)
    struct.pack_into("<QQq", data, 640, target, (symbol << 32) | kind, 0)
    sections = {".dynsym": (0, 11, 0, base+512, 512, 48, 0, 0, 8, 24),
                ".gnu.version": (0, 0x6fffffff, 0, base+600, 600, 4, 0, 0, 2, 2)}
    return data, sections


def parse(data, sections, limit=s.MAX_TOTAL):
    budget = s.Budget(limit)
    with patch.object(s.loader.elf, "section_table", return_value=sections):
        result = s.parse(s.Reader(io.BytesIO(data), len(data), budget))
    return result, budget


class RelocationSurfaceTest(unittest.TestCase):
    def test_rela_and_interpreter(self):
        data, sections = fixture()
        result, budget = parse(data, sections)
        self.assertEqual(result["interpreter"], "FIXED-X86-64-ALIAS")
        self.assertTrue(result["entry_in_executable_file_segment"])
        self.assertEqual(result["rela_count"], 1)
        self.assertEqual(result["versioned_undefined_referenced_symbols"], 1)
        self.assertEqual(result["weak_undefined_referenced_symbols"], 1)
        self.assertEqual(result["logical_read_bytes"], budget.used)
        self.assertFalse(result["relocation_applied"])
        self.assertFalse(result["symbol_resolution_verified"])

    def test_corrupt(self):
        for kwargs, error in (({"target": 0x500000}, "target span"),
                              ({"symbol": 2}, "symbol index"),
                              ({"kind": 8}, "relative relocation symbol"),
                              ({"relacount": 1}, "RELACOUNT prefix")):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, error):
                parse(*fixture(**kwargs))

    def test_unsupported_and_budget(self):
        result, _ = parse(*fixture(relr=True))
        self.assertEqual(result["unsupported_encodings"], ["RELR"])
        self.assertFalse(result["relocation_applied"])
        with self.assertRaisesRegex(ValueError, "aggregate metadata cap"):
            parse(*fixture(), limit=63)

    def test_load_mapping(self):
        data, sections = fixture()
        struct.pack_into("<Q", data, 64+32, len(data)+1)
        with self.assertRaisesRegex(ValueError, "PT_LOAD"):
            parse(data, sections)
        data, sections = fixture()
        struct.pack_into("<Q", data, 120+8, 260)
        with self.assertRaisesRegex(ValueError, "PT_DYNAMIC mapping"):
            parse(data, sections)
