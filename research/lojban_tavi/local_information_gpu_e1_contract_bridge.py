"""Offline binding of fixed E1 wires to GGUF metadata, not execution approval."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from . import local_information_gpu_environment as e1
from . import local_information_gpu_gguf_metadata as gguf
from . import local_information_gpu_resume as resume
from . import local_information_gpu_integrated_preflight as preflight

HERE = Path(__file__).parent
CONTEXT = 4096
SOURCES = ("local_information_pilot.py", "local_information_analysis.py",
           "local_information_panel.py", "local_information_gpu_environment.py",
           "local_information_gpu_integrated_preflight.py", "local_information_publication.py",
           "local_information_gpu_diagnostic_adapter.py", "local_information_gpu_gguf_metadata.py",
           "local_information_costs.py", "local_information_gpu_native_materialize.py",
           "local_information_gpu_recover.py", "local_information_gpu_final_layout.py",
           "local_information_gpu_fatbin.py", "local_information_gpu_cuda_symbols.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_ok(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def unsigned(value, maximum=2**64-1):
    return type(value) is int and 0 <= value <= maximum


def validate_metadata(m, expected_chain):
    fields = {"format", "tensor_count", "kv_count", "metadata_bytes_read",
              "metadata_prefix_sha256", "selected", "tensor_descriptors_or_data_read",
              "model_sha256", "completed_chain", "server_tokenizer_template_equivalence",
              "execution_authorized", "model_bytes", "model_full_rehash_performed",
              "source_stat_before_after_match", "evidence_limit"}
    require(type(m) is dict and set(m)==fields, "metadata schema")
    require(m["format"]=="GGUF-v3-LE" and m["model_sha256"]==gguf.MODEL_PIN
            and digest_ok(expected_chain) and m["completed_chain"]==expected_chain, "model/chain binding")
    require(m["tensor_descriptors_or_data_read"] is False
            and m["model_full_rehash_performed"] is False
            and m["source_stat_before_after_match"] is True
            and m["execution_authorized"] is False
            and m["server_tokenizer_template_equivalence"] is None, "metadata evidence boundary")
    require(m["evidence_limit"]=="Existing externally pinned local completion chain; not adversarial authentication.", "metadata provenance")
    require(unsigned(m["tensor_count"],gguf.MAX_ELEMENTS) and unsigned(m["kv_count"],gguf.MAX_KEYS)
            and unsigned(m["metadata_bytes_read"],gguf.MAX_BYTES) and m["metadata_bytes_read"]>=24
            and m["model_bytes"]==2104932768 and m["model_bytes"]>=m["metadata_bytes_read"]
            and digest_ok(m["metadata_prefix_sha256"]), "metadata bounds")
    selected=m["selected"]
    require(type(selected) is dict and len(selected)<=m["kv_count"], "selected census")
    required={"general.architecture","tokenizer.ggml.model","tokenizer.ggml.pre",
              "tokenizer.chat_template","tokenizer.ggml.tokens","tokenizer.ggml.merges",
              "tokenizer.ggml.bos_token_id","tokenizer.ggml.eos_token_id",
              "tokenizer.ggml.padding_token_id","qwen2.context_length"}
    require(required<=set(selected), "required metadata missing")
    for key,value in selected.items():
        if key in gguf.TEXT_KEYS:
            require(type(value) is dict and set(value)=={"utf8_bytes","sha256"}
                    and unsigned(value["utf8_bytes"],gguf.MAX_STRING)
                    and digest_ok(value["sha256"]), "string metadata")
        elif key in gguf.ARRAY_KEYS:
            require(type(value) is dict and set(value)=={"count","sha256_length_prefixed_utf8_le64"}
                    and unsigned(value["count"],gguf.MAX_ELEMENTS)
                    and digest_ok(value["sha256_length_prefixed_utf8_le64"]), "array metadata")
        elif key in gguf.ID_KEYS:
            require(unsigned(value) and value<selected["tokenizer.ggml.tokens"]["count"], "special ID range")
        elif key in gguf.CONTEXT_KEYS:
            require(unsigned(value) and value>0, "context metadata")
        elif key in gguf.BOOL_KEYS:
            require(type(value) is bool,"boolean metadata")
        else:
            raise ValueError("unregistered metadata key")
    require(selected["general.architecture"]=={"utf8_bytes":5,"sha256":sha(b"qwen2")}, "architecture mismatch")
    require(selected["qwen2.context_length"]>=CONTEXT, "declared context too small")
    return selected


def build(metadata, expected_metadata_sha256, expected_chain):
    """Validate externally pinned canonical metadata and produce offline binding."""
    encode=e1.pilot.old.encoded
    selected=validate_metadata(metadata,expected_chain)
    require(digest_ok(expected_metadata_sha256) and sha(encode(metadata))==expected_metadata_sha256, "metadata pin")
    plan, manifest, draft, env=preflight.parents()
    require(env["model_sha256"]==metadata["model_sha256"]
            and env["draft_plan_sha256"]==sha(encode(plan)), "E1 plan binding")
    requests=plan["requests"]
    require(len(requests)==180 and [q["sequence"] for q in requests]==list(range(180)), "request census")
    require(requests[:144]==e1.pilot.parents()[0]["requests"], "parent requests changed")
    wires=[]
    for q in requests:
        raw=encode(q["wire"])
        require(sha(raw)==q["wire_sha256"] and len(raw)==q["wire_utf8_bytes"], "wire pin")
        wires.append(q["wire_sha256"])
    require(wires==env["wire_sha256_order"] and sum(q["wire"]["max_tokens"] for q in requests)==5760
            and sum(q["wire_utf8_bytes"] for q in requests)==442066, "E1 wire budget")
    args=env["server_args"]
    require(args.count("--ctx-size")==1 and args[args.index("--ctx-size")+1]==str(CONTEXT), "context contract")
    require(e1.pilot.EXECUTION_READY is False and env["runtime_ready"] is False
            and env["evaluation_posts_authorized"] is False, "draft execution boundary")
    require(env["diagnostic"]["attempts"]==3 and
            env["diagnostic"]["ready_deadline_seconds"]==300 and
            env["diagnostic"]["retry_after_failure"] is False,"diagnostic policy")
    return {"schema":"E1-GGUF-CONTRACT-BRIDGE/1","status":"OFFLINE-BINDING-ONLY",
            "metadata_sha256":expected_metadata_sha256,"model_sha256":metadata["model_sha256"],
            "completed_chain":expected_chain,"metadata_prefix_sha256":metadata["metadata_prefix_sha256"],
            "plan_sha256":sha(encode(plan)),"environment_sha256":sha(encode(env)),
            "manifest_sha256":sha(encode(manifest)),
            "source_pins":{name:sha((HERE/name).read_bytes()) for name in SOURCES},
            "bridge_source_sha256":sha(Path(__file__).read_bytes()),
            "request_count":180,"wire_sha256_order":wires,"completion_token_ceiling":5760,
            "planned_wire_bytes":442066,
            "semantic_requests":144,"latent_requests":36,
            "diagnostic_attempts":3,"diagnostic_deadline_seconds":300,
            "diagnostic_required_ready":3,"retry_after_failure":False,
            "declared_model_context":selected["qwen2.context_length"],"requested_context":CONTEXT,
            "special_ids":{k:v for k,v in selected.items() if k in gguf.ID_KEYS},
            "tokenizer_metadata":{k:v for k,v in selected.items() if k in gguf.TEXT_KEYS|gguf.ARRAY_KEYS|gguf.BOOL_KEYS},
            "actual_rendered_context_verified":None,"server_tokenizer_template_equivalence":None,
            "runtime_identity_verified":None,"readiness_verified":None,
            "startup_authorized":False,"evaluation_posts_authorized":False,
            "observed_evidence":False,"frontier_status":"INCOMPLETE",
            "fidelity_constrained_front":None,"descriptive_front":None,
            "limits":"Metadata and source binding only; no server equivalence, readiness or evaluation approval."}


def bind_progress(bridge, raw, expected_sha256):
    """Bind the redacted observed engineering aggregate, not an execution manifest."""
    from . import local_information_publication as publication
    require(digest_ok(expected_sha256) and sha(raw)==expected_sha256 and len(raw)<=65536,
            "engineering evidence pin")
    publication.privacy_scan("engineering-progress.json",raw)
    p=e1.pilot.old.strict_json(raw)
    require(p["schema"]=="E1-OFFLINE-PROGRESS/4" and p["gpu_startup_count"]==0 and
            p["evaluation_posts"]==0 and p["execution_ready"] is False and
            p["full_runtime_identity_verified"] is False and
            p["physical_isolation_verified"] is False and
            p["loader_closure_verified"] is False and
            p["actual_cuda_abi_verified"] is False and p["actual_sm75_verified"] is False,
            "engineering gate boundary")
    require(p["model"]["sha256"]==bridge["model_sha256"] and
            p["model"]["completed_chain"]==bridge["completed_chain"] and
            p["model"]["metadata_sha256"]==bridge["metadata_sha256"],"model evidence binding")
    return {**bridge,"engineering_evidence_sha256":expected_sha256,
            "engineering_evidence_bytes":len(raw),
            "engineering_status":"BLOCKED-NON-INFERENCE",
            "runtime_identity_verified":False,"physical_isolation_verified":False,
            "loader_closure_verified":False,"actual_cuda_abi_verified":False,
            "actual_sm75_verified":False,"actual_stability_verified":False,
            "formal_preregistration":False,"actual_observed_cost":None}


def reproduce_public(raw, expected_sha256):
    """Reproduce the metadata/evidence binding from its redacted public aggregate."""
    from . import local_information_publication as publication
    require(type(raw) is bytes and len(raw)<=65536 and digest_ok(expected_sha256)
            and sha(raw)==expected_sha256,"public progress pin")
    publication.privacy_scan("engineering-progress.json",raw)
    p=e1.pilot.old.strict_json(raw)
    model=p["model"]
    bridge=build(p["gguf"],model["metadata_sha256"],model["completed_chain"])
    return bind_progress(bridge,raw,expected_sha256)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--metadata",required=True,type=Path)
    p.add_argument("--metadata-sha256",required=True)
    p.add_argument("--expected-chain",required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--progress",type=Path)
    p.add_argument("--progress-sha256")
    a=p.parse_args()
    resume.reject_symlink_root(a.metadata)
    resume.reject_symlink_root(a.output)
    require(not a.output.exists(),"exclusive output required")
    f, fp=resume.open_regular(a.metadata)
    with f:
        require(fp["st_size"]<=65536,"metadata record limit")
        raw=f.read(65537)
        resume.unchanged(a.metadata,f,fp)
    require(len(raw)<=65536,"metadata record limit")
    metadata=e1.pilot.old.strict_json(raw)
    require(raw==e1.pilot.old.encoded(metadata),"canonical metadata required")
    result=build(metadata,a.metadata_sha256,a.expected_chain)
    require((a.progress is None)==(a.progress_sha256 is None),"engineering evidence pair")
    if a.progress is not None:
        resume.reject_symlink_root(a.progress)
        f,fp=resume.open_regular(a.progress)
        with f:
            require(fp["st_size"]<=65536,"engineering record limit")
            progress=f.read(65537)
            resume.unchanged(a.progress,f,fp)
        result=bind_progress(result,progress,a.progress_sha256)
    with a.output.open("xb") as out:
        out.write(e1.pilot.old.encoded(result))


if __name__=="__main__":
    main()
