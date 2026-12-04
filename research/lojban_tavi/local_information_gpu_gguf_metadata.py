"""Bounded GGUF v3 KV inspection, not a tokenizer or server equivalence proof."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
from . import local_information_gpu_digest as chain

MAX_BYTES = 32 * 1024 * 1024
MAX_ELEMENTS = 2_000_000
MAX_STRING = 4 * 1024 * 1024
MAX_KEYS = 16384
MODEL_PIN = "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d"
SCALARS = {0:"B",1:"b",2:"H",3:"h",4:"I",5:"i",6:"f",7:"B",10:"Q",11:"q",12:"d"}
TEXT_KEYS = frozenset(("tokenizer.ggml.model", "tokenizer.ggml.pre", "tokenizer.chat_template", "general.architecture"))
ARRAY_KEYS = frozenset(("tokenizer.ggml.tokens", "tokenizer.ggml.merges"))
ID_KEYS = frozenset("tokenizer.ggml."+k+"_token_id" for k in
    ("bos","eos","unknown","padding","separator","seperator","cls","mask","eot","eom","fim_pre","fim_suf","fim_mid","fim_pad","fim_rep","fim_sep"))
BOOL_KEYS = frozenset(("tokenizer.ggml.add_bos_token","tokenizer.ggml.add_eos_token","tokenizer.ggml.add_space_prefix"))
CONTEXT_KEYS = frozenset(k+".context_length" for k in ("qwen2","qwen3","llama","gemma","gemma2","gemma3","mistral","phi3"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Reader:
    def __init__(self, stream):
        self.stream = stream
        self.count = 0
        self.elements = 0
        self.hash = hashlib.sha256()

    def take(self, n):
        require(type(n) is int and 0 <= n <= MAX_BYTES-self.count, "metadata byte limit")
        b = self.stream.read(n)
        require(len(b) == n, "truncated metadata")
        self.count += n
        self.hash.update(b)
        return b

    def unpack(self, fmt):
        return struct.unpack("<"+fmt, self.take(struct.calcsize("<"+fmt)))[0]

    def string(self, limit=MAX_STRING):
        n = self.unpack("Q")
        require(n <= limit, "string limit")
        raw = self.take(n)
        try:
            raw.decode("utf-8", errors="strict")
        except UnicodeError:
            raise ValueError("invalid UTF-8 metadata") from None
        return raw

    def scalar(self, kind):
        require(kind in SCALARS, "unsupported metadata type")
        v = self.unpack(SCALARS[kind])
        if kind == 7:
            require(v in (0,1), "invalid boolean")
            return bool(v)
        return v

    def array(self, selected):
        kind, count = self.unpack("I"), self.unpack("Q")
        require(kind == 8 or kind in SCALARS, "unsupported array type")
        require(count <= MAX_ELEMENTS-self.elements, "array element limit")
        self.elements += count
        if selected:
            require(kind == 8, "tokenizer array type")
        h = hashlib.sha256() if selected else None
        if kind == 8:
            for _ in range(count):
                raw = self.string()
                if h is not None:
                    h.update(struct.pack("<Q",len(raw)))
                    h.update(raw)
        elif kind == 7:
            for _ in range(count):
                self.scalar(kind)
        else:
            remaining = count * struct.calcsize("<"+SCALARS[kind])
            require(remaining <= MAX_BYTES-self.count, "array byte limit")
            while remaining:
                n = min(remaining,65536)
                self.take(n)
                remaining -= n
        return {"count":count,"sha256_length_prefixed_utf8_le64":h.hexdigest()} if selected else None


def inspect_stream(stream):
    """Inspect header and metadata only; stop before the first tensor descriptor."""
    r = Reader(stream)
    require(r.take(4)==b"GGUF" and r.unpack("I")==3, "GGUF v3 little endian required")
    tensors, count = r.unpack("Q"), r.unpack("Q")
    require(count <= MAX_KEYS and tensors <= MAX_ELEMENTS, "header count limit")
    seen, selected = set(), {}
    for _ in range(count):
        key = r.string(4096)
        require(key and key not in seen, "duplicate or empty metadata key")
        seen.add(key)
        name = key.decode("utf-8")
        kind = r.unpack("I")
        if name in TEXT_KEYS:
            require(kind==8, "selected string type")
            raw = r.string()
            selected[name] = {"utf8_bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        elif name in ARRAY_KEYS:
            require(kind==9, "selected array type")
            selected[name] = r.array(True)
        elif name in ID_KEYS or name in CONTEXT_KEYS:
            require(kind in (0,2,4,10), "selected unsigned integer type")
            selected[name] = r.scalar(kind)
        elif name in BOOL_KEYS:
            require(kind==7, "selected boolean type")
            selected[name] = r.scalar(kind)
        elif kind==8:
            r.string()
        elif kind==9:
            r.array(False)
        else:
            r.scalar(kind)
    return {"format":"GGUF-v3-LE","tensor_count":tensors,"kv_count":count,
            "metadata_bytes_read":r.count,"metadata_prefix_sha256":r.hash.hexdigest(),
            "selected":selected,"tensor_descriptors_or_data_read":False,
            "model_sha256":None,"completed_chain":None,
            "server_tokenizer_template_equivalence":None,"execution_authorized":False}


def inspect(source, completed_checkpoint_dir, expected_chain, expected_sha256=MODEL_PIN):
    """Bind metadata to the existing #152 completed digest chain without rereading weights."""
    require(isinstance(expected_chain,str) and re.fullmatch(r"[0-9a-f]{64}",expected_chain), "external chain pin")
    require(isinstance(expected_sha256,str) and re.fullmatch(r"[0-9a-f]{64}",expected_sha256), "external model pin")
    source = chain.reject_ancestor_links(Path(source))
    root = chain.reject_ancestor_links(Path(completed_checkpoint_dir))
    # Preflight the final checkpoint BEFORE advance: incomplete chains must
    # never enter the resumable digest's source-reading branch.
    with chain.checked_root(root) as (fd, check_root), chain.open_regular(source) as f:
        src = chain.identity(os.fstat(f.fileno()))
        names = sorted(os.listdir(fd))
        require(0 < len(names) <= chain.MAX_CHECKPOINTS and
                names == [f"{i:012d}.json" for i in range(len(names))], "checkpoint census")
        previous = None
        offset = 0
        backend = chain.Backend()
        for index, name in enumerate(names):
            p = root / name
            with chain.open_regular(p) as cp:
                ident = chain.identity(os.fstat(cp.fileno()))
                require(ident["size"] <= chain.MAX_CHECKPOINT_BYTES, "checkpoint byte limit")
                raw = cp.read(chain.MAX_CHECKPOINT_BYTES+1)
                require(len(raw)==ident["size"] and chain.identity(os.fstat(cp.fileno()))==ident==chain.identity(p.lstat()), "checkpoint changed")
            import json
            record = json.loads(raw)
            require(raw==chain.encoded(record) and record["chain"]==chain.chain_of(record), "checkpoint integrity")
            require(record["version"]==chain.VERSION and record["backend"]==backend.identity and record["source"]==src and record["index"]==index, "checkpoint binding")
            require(record["previous_chain"]==(previous["chain"] if previous else None) and record["start"]==offset, "chain continuity")
            require(previous is None or previous["final_sha256"] is None, "checkpoint after completion")
            end = record["end"]
            require(type(end) is int and offset < end <= src["size"] and end-offset <= chain.MAX_CHUNK, "checkpoint range")
            require(isinstance(record["chunk_sha256"],str) and re.fullmatch(r"[0-9a-f]{64}",record["chunk_sha256"]), "chunk pin")
            ctx = backend.restore(record["state"],end)
            require(record["final_sha256"]==(backend.final(ctx) if end==src["size"] else None), "checkpoint final")
            previous, offset = record, end
        require(previous["chain"]==expected_chain and offset==src["size"] and previous["final_sha256"]==expected_sha256, "completed model chain required")
        result = inspect_stream(f)
        check_root()
        require(sorted(os.listdir(fd))==names, "checkpoint census changed")
        require(chain.identity(os.fstat(f.fileno()))==src==chain.identity(source.lstat()), "source identity changed")
    result.update(model_sha256=expected_sha256, completed_chain=expected_chain,
                  model_bytes=src["size"], model_full_rehash_performed=False,
                  source_stat_before_after_match=True,
                  evidence_limit="Existing externally pinned local completion chain; not adversarial authentication.")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("checkpoint_dir",type=Path)
    p.add_argument("--expected-chain",required=True)
    p.add_argument("--expected-sha256",default=MODEL_PIN)
    p.add_argument("--output",required=True,type=Path)
    a = p.parse_args()
    from . import local_information_gpu_resume as resume
    resume.reject_symlink_root(a.output)
    require(not a.output.exists() and not a.output.resolve().is_relative_to(a.checkpoint_dir.resolve()),
            "exclusive output outside checkpoint directory")
    result = inspect(a.source,a.checkpoint_dir,a.expected_chain,a.expected_sha256)
    with a.output.open("xb") as f:
        f.write(chain.encoded(result))


if __name__ == "__main__":
    main()
