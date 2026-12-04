import copy
import unittest
from research.lojban_tavi import local_information_gpu_e1_contract_bridge as b


def metadata():
    selected={k:{"utf8_bytes":len(v),"sha256":b.sha(v)} for k,v in {
        "general.architecture":b"qwen2","tokenizer.ggml.model":b"gpt2",
        "tokenizer.ggml.pre":b"qwen2","tokenizer.chat_template":b"synthetic"}.items()}
    selected.update({k:{"count":100,"sha256_length_prefixed_utf8_le64":"1"*64} for k in b.gguf.ARRAY_KEYS})
    selected.update({"tokenizer.ggml.bos_token_id":1,"tokenizer.ggml.eos_token_id":2,
                     "tokenizer.ggml.padding_token_id":1,"qwen2.context_length":32768})
    return dict(format="GGUF-v3-LE",tensor_count=1,kv_count=len(selected),metadata_bytes_read=1024,
                metadata_prefix_sha256="2"*64,selected=selected,tensor_descriptors_or_data_read=False,
                model_sha256=b.gguf.MODEL_PIN,completed_chain="3"*64,server_tokenizer_template_equivalence=None,
                execution_authorized=False,model_bytes=2104932768,model_full_rehash_performed=False,
                source_stat_before_after_match=True,
                evidence_limit="Existing externally pinned local completion chain; not adversarial authentication.")


class BridgeTest(unittest.TestCase):
    def test_schema_and_rejections(self):
        m=metadata()
        self.assertEqual(b.validate_metadata(m,"3"*64),m["selected"])
        for key,value in (("qwen2.context_length",4095),("tokenizer.ggml.bos_token_id",100),
                          ("private.path","/private/file"),("tokenizer.ggml.eos_token_id",True)):
            bad=copy.deepcopy(m)
            bad["selected"][key]=value
            with self.assertRaises(ValueError):
                b.validate_metadata(bad,"3"*64)
        for key,value in (("execution_authorized",True),("server_tokenizer_template_equivalence",True),
                          ("completed_chain","4"*64),("bio","private")):
            with self.assertRaises(ValueError):
                b.validate_metadata({**m,key:value},"3"*64)

    def test_fixed_binding(self):
        m=metadata()
        pin=b.sha(b.e1.pilot.old.encoded(m))
        with self.assertRaises(ValueError):
            b.build(m,"0"*64,"3"*64)
        r=b.build(m,pin,"3"*64)
        self.assertEqual(r["request_count"],180)
        self.assertEqual(r["requested_context"],4096)
        self.assertEqual(len(r["wire_sha256_order"]),180)
        self.assertFalse(r["startup_authorized"])
        self.assertFalse(r["evaluation_posts_authorized"])
        self.assertIsNone(r["server_tokenizer_template_equivalence"])
        self.assertIsNone(r["fidelity_constrained_front"])
        self.assertEqual(r["frontier_status"],"INCOMPLETE")
        p={"schema":"E1-OFFLINE-PROGRESS/4","gpu_startup_count":0,"evaluation_posts":0,
           "execution_ready":False,"full_runtime_identity_verified":False,
           "physical_isolation_verified":False,"loader_closure_verified":False,
           "actual_cuda_abi_verified":False,"actual_sm75_verified":False,
           "model":{"sha256":r["model_sha256"],"completed_chain":r["completed_chain"],
                    "metadata_sha256":pin}}
        raw=b.e1.pilot.old.encoded(p)
        bound=b.bind_progress(r,raw,b.sha(raw))
        self.assertFalse(bound["formal_preregistration"])
        self.assertFalse(bound["runtime_identity_verified"])
        with self.assertRaises(ValueError):
            b.bind_progress(r,raw,"0"*64)
        p["gpu_startup_count"]=1
        raw=b.e1.pilot.old.encoded(p)
        with self.assertRaises(ValueError):
            b.bind_progress(r,raw,b.sha(raw))

    def test_public_lock(self):
        root=b.HERE
        lock=b.e1.pilot.old.strict_json((root/"local_information_gpu_e1_contract_bridge_lock.json").read_bytes())
        raw=(root/"local_information_gpu_e1_progress_v4.json").read_bytes()
        report=b.reproduce_public(raw,lock["progress_sha256"])
        data=b.e1.pilot.old.encoded(report)
        self.assertEqual(b.sha(data),lock["sha256"])
        self.assertEqual(len(data),lock["bytes"])
        self.assertEqual(report["source_pins"],lock["source_pins"])
        self.assertEqual(report["plan_sha256"],lock["plan_sha256"])
        self.assertEqual(report["manifest_sha256"],lock["manifest_sha256"])
        self.assertFalse(report["startup_authorized"])
        self.assertFalse(report["evaluation_posts_authorized"])


if __name__=="__main__":
    unittest.main()
