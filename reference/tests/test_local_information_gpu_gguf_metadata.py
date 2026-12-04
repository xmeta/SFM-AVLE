import hashlib
import io
import struct
import unittest
import platform
import tempfile
from pathlib import Path
from research.lojban_tavi import local_information_gpu_gguf_metadata as g


def pack(fmt,*v):
    return struct.pack("<"+fmt,*v)


def string(b):
    return pack("Q",len(b))+b


def kv(name,kind,value):
    return string(name.encode())+pack("I",kind)+value


def fixture(*entries):
    return b"GGUF"+pack("IQQ",3,1,len(entries))+b"".join(entries)


class MetadataTest(unittest.TestCase):
    def test_selected_and_no_tensor_read(self):
        template=b"private template contents"
        tokens=[b"a",b"bc"]
        raw=fixture(kv("tokenizer.chat_template",8,string(template)),
                    kv("tokenizer.ggml.model",8,string(b"gpt2")),
                    kv("tokenizer.ggml.tokens",9,pack("IQ",8,2)+b"".join(map(string,tokens))),
                    kv("tokenizer.ggml.bos_token_id",4,pack("I",12)),
                    kv("qwen2.context_length",4,pack("I",32768)),
                    kv("private-key",8,string(b"private@example.invalid")))
        stream=io.BytesIO(raw+b"tensor sentinel")
        r=g.inspect_stream(stream)
        self.assertEqual(stream.tell(),len(raw))
        self.assertEqual(r["metadata_prefix_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(r["selected"]["tokenizer.chat_template"],{"utf8_bytes":len(template),"sha256":hashlib.sha256(template).hexdigest()})
        self.assertEqual(r["selected"]["tokenizer.ggml.tokens"]["sha256_length_prefixed_utf8_le64"],hashlib.sha256(b"".join(map(string,tokens))).hexdigest())
        self.assertEqual(r["selected"]["qwen2.context_length"],32768)
        self.assertNotIn("private",str(r))
        self.assertIsNone(r["server_tokenizer_template_equivalence"])
        self.assertIsNone(r["model_sha256"])

    def test_bad_headers(self):
        for raw in (b"",b"GGUF"+pack("IQQ",2,0,0),b"GGUF"+pack("IQQ",3,0,g.MAX_KEYS+1)):
            with self.assertRaises(ValueError):
                g.inspect_stream(io.BytesIO(raw))

    def test_malformed_metadata(self):
        item=kv("tokenizer.ggml.pre",8,string(b"valid"))
        for raw in (fixture(item,item),fixture(item)[:-1],
                    fixture(kv("x",8,pack("Q",g.MAX_STRING+1))),
                    fixture(kv("x",8,string(b"\xff"))),
                    fixture(kv("x",9,pack("IQ",8,g.MAX_ELEMENTS+1))),
                    fixture(kv("x",9,pack("IQ",9,1))),
                    fixture(kv("tokenizer.ggml.tokens",9,pack("IQ",4,0))),
                    fixture(kv("tokenizer.ggml.bos_token_id",5,pack("i",-1))),
                    fixture(kv("x",7,b"\x02"))):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    g.inspect_stream(io.BytesIO(raw))

    def test_numeric_arrays_and_budget(self):
        raw=fixture(kv("x",9,pack("IQ",6,2)+pack("ff",1,2)),
                    kv("tokenizer.ggml.add_bos_token",7,b"\x01"))
        self.assertEqual(g.inspect_stream(io.BytesIO(raw))["selected"],{"tokenizer.ggml.add_bos_token":True})
        from unittest.mock import patch
        with patch.object(g,"MAX_BYTES",len(raw)-1):
            with self.assertRaises(ValueError):
                g.inspect_stream(io.BytesIO(raw))


@unittest.skipUnless(platform.system()=="Linux" and platform.machine()=="x86_64", "Linux digest ABI")
class CompletedChainTest(unittest.TestCase):
    def test_completed_and_rejected_chain(self):
        raw=fixture(kv("tokenizer.ggml.bos_token_id",4,pack("I",12)))+b"tensor sentinel"
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/"synthetic.gguf"
            source.write_bytes(raw)
            checkpoints=root/"chain"
            expected=hashlib.sha256(raw).hexdigest()
            rec=g.chain.advance(source,checkpoints,expected_chain="",chunk_bytes=16,expected_sha256=expected)
            with self.assertRaises(ValueError):
                g.inspect(source,checkpoints,rec["chain"],expected)
            while rec["final_sha256"] is None:
                rec=g.chain.advance(source,checkpoints,expected_chain=rec["chain"],chunk_bytes=16,expected_sha256=expected)
            result=g.inspect(source,checkpoints,rec["chain"],expected)
            self.assertEqual(result["model_sha256"],expected)
            self.assertFalse(result["model_full_rehash_performed"])
            self.assertTrue(result["source_stat_before_after_match"])
            self.assertLess(result["metadata_bytes_read"],len(raw))
            for cp,pin in (("0"*64,expected),(rec["chain"],"0"*64)):
                with self.assertRaises(ValueError):
                    g.inspect(source,checkpoints,cp,pin)
            source.write_bytes(raw+b"x")
            with self.assertRaises(ValueError):
                g.inspect(source,checkpoints,rec["chain"],expected)


if __name__=="__main__":
    unittest.main()
