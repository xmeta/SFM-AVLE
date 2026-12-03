"""Local speech pilot preparation and opt-in runner; never runs in reference CI.

No model download, API client, microphone or network request is implemented.
"""
from hashlib import sha1, sha256
from pathlib import Path
from math import gcd
from importlib.metadata import version
from time import perf_counter_ns
import argparse
import json
import os
import platform
import subprocess
import wave

from . import scope_selective_replay as replay

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = HERE / "local_speech_pilot_contract.json"
BLOB = "45488d251d5f1e1c373feff32e01e6773570aa2f"
REVISION = "2c733782da5604684829819a5eb744c193fe9398"
SEED = "SCOPE-LOCAL-SPEECH-PILOT/0.1.0:"
A = tuple("ktpmnsɾfai")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def encoded(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,
                       separators=(",",":"),allow_nan=False)+"\n").encode("utf-8")


def digest(raw):
    return sha256(raw).hexdigest()


def file_hash(path):
    h=sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def contract():
    raw=PATH.read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==BLOB,"contract changed")
    c=json.loads(raw)
    for path,pin in c["parents"].items():
        data=(ROOT/path).read_bytes()
        require(sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==pin,"parent changed")
    require(Path(replay.__file__).resolve()==(HERE/"scope_selective_replay.py").resolve(),"parent module")
    replay.contract()
    require(c["protocol"]=="TAVI-SCOPE-LOCAL-SPEECH-PILOT/0.1.0" and
            c["certification_effect"]=="NONE" and c["listener"]["revision"]==REVISION and
            c["execution"]["status"]=="NOT-RUN" and c["execution"]["approved_audio_trials"]==0,
            "contract identity")
    return c,digest(raw)


def plan():
    c,h=contract()
    book=replay.PHI.independent_book("scope-4")
    rows=[]
    gold={}
    for i,(phi,m) in enumerate(book.items(),65):
        sid=f"stim-{i:03d}"
        text=replay.PHI.parent.encode("scope-4",*m)
        require(replay.PHI.text_to_phi("scope-4",text)==phi,"stimulus mismatch")
        rows.append({"id":sid,"text":text})
        gold[sid]={"phi":list(phi),"meaning":list(m)}
    rows.sort(key=lambda r:(digest((SEED+r["id"]).encode("utf-8")),r["id"]))
    require(len(rows)==len(gold)==32,"stimulus census")
    stimuli={"protocol":c["protocol"],"contract_sha256":h,"rows":rows}
    answers={"protocol":c["protocol"],"contract_sha256":h,"by_id":gold}
    return stimuli,answers


def ctc_tokens(frame_ids, vocab, blank):
    """Collapse IDs first, then remove blank; preserve every other label exactly."""
    require(type(vocab) is dict and all(type(k) is str and type(v) is int and v>=0
            for k,v in vocab.items()) and len(set(vocab.values()))==len(vocab),"vocabulary")
    inv={v:k for k,v in vocab.items()}
    require(type(blank) is int and blank in inv,"blank ID")
    require(type(frame_ids) is list and all(type(v) is int and v in inv for v in frame_ids),
            "frame ID")
    ids=[]
    last=None
    for i in frame_ids:
        if i!=last and i!=blank:
            ids.append(i)
        last=i
    return ids,[inv[i] for i in ids]


def write_bytes_new(path,raw):
    with path.open("xb") as f:
        f.write(raw)


def write_new(path,value):
    write_bytes_new(path,encoded(value))


def prepare(out):
    stimuli,gold=plan()
    out.mkdir(parents=True,exist_ok=False)
    write_new(out/"stimuli.json",stimuli)
    write_new(out/"gold.json",gold)
    write_new(out/"plan.json",{"role":"UNEXECUTED-PILOT","contract_blob":BLOB,
                             "stimuli_sha256":digest(encoded(stimuli)),
                             "gold_sha256":digest(encoded(gold)),
                             "planned_trials":32,"approved_audio_trials":0})
    return out


def tree_hashes(path):
    require(path.is_dir(),"local data directory")
    files={p.relative_to(path).as_posix():file_hash(p)
           for p in sorted(path.rglob("*")) if p.is_file()}
    require(bool(files),"empty local data directory")
    return files


def preflight_static(exe,data,model):
    """Inspect local files and metadata without launching an executable or model."""
    c,h=contract()
    exe,data,model=(p.resolve(strict=True) for p in (exe,data,model))
    require(exe.is_file() and data.name=="espeak-ng-data","local eSpeak paths")
    require(model.name==REVISION,"use the local official revision snapshot directory")
    require(all((model/p).is_file() for p in ("config.json","preprocessor_config.json","vocab.json")),
            "model files")
    require((model/"pytorch_model.bin").is_file() or (model/"model.safetensors").is_file(),"local weights")
    vocab=json.loads((model/"vocab.json").read_bytes())
    cfg=json.loads((model/"config.json").read_bytes())
    blank=cfg["pad_token_id"]
    ctc_tokens([],vocab,blank)
    require(set(vocab.values())==set(range(cfg["vocab_size"])),"model/vocab ID range")
    require(all(a in vocab and vocab[a]!=blank for a in A),"registered phoneme vocabulary coverage")
    versions={p:version(p) for p in ("torch","transformers","numpy","scipy")}
    require(tuple(map(int,versions["torch"].split("+")[0].split(".")[:2]))>=(2,6),
            "torch >=2.6 required for trusted local weight loading")
    stimuli,gold=plan()
    return {"role":"LOCAL-PREFLIGHT-NOT-EXECUTION-APPROVAL","contract_blob":BLOB,
            "contract_sha256":h,"stimuli_sha256":digest(encoded(stimuli)),
            "gold_sha256":digest(encoded(gold)),"model_id":c["listener"]["model"],
            "claimed_revision":REVISION,"revision_provenance":"OPERATOR-SUPPLIED-LOCAL-SNAPSHOT",
            "paths":{"exe":str(exe),"data":str(data),"model":str(model)},
            "exe_sha256":file_hash(exe),
            "espeak_data_hashes":tree_hashes(data),"model_file_hashes":tree_hashes(model),
            "versions":versions,"python":platform.python_version(),"platform":platform.platform(),
            "machine":platform.machine(),"processor":platform.processor(),
            "vocabulary_coverage":{a:a in vocab for a in A},"blank":blank,"cpu_threads":1,
            "runner_sha256":file_hash(Path(__file__)),
            "approved_audio_trials":0}


def preflight(exe,data,model,*,approved=None):
    """Compare approved static identities before invoking even --version.

    Initial inspection is for trusted local installations only. This is not
    a sandbox or protection against concurrent mutation of local assets.
    """
    static=preflight_static(exe,data,model)
    if approved is not None:
        require(type(approved) is dict and set(approved)==set(static)|{"espeak_version"},
                "approved preflight fields")
        require(encoded(static)==encoded({k:v for k,v in approved.items() if k!="espeak_version"}),
                "approved static preflight drift")
    ver=subprocess.run([static["paths"]["exe"],"--version"],capture_output=True,
                       check=True,timeout=10)
    result={**static,"espeak_version":ver.stdout.decode("utf-8","replace").strip()}
    if approved is not None:
        require(encoded(result)==encoded(approved),"approved version drift")
    return result


def audio_input(path):
    import numpy as np
    from scipy.signal import resample_poly
    with wave.open(str(path),"rb") as f:
        rate,n=f.getframerate(),f.getnframes()
        require(f.getnchannels()==1 and f.getsampwidth()==2 and
                f.getcomptype()=="NONE" and rate>0 and n>0,"PCM WAV format")
        raw=f.readframes(n)
    require(len(raw)==2*n,"truncated audio")
    x=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
    g=gcd(rate,16000)
    if rate!=16000:
        x=resample_poly(x,16000//g,rate//g)
    x=np.asarray(x,dtype="<f4")
    require(len(x)>0 and np.isfinite(x).all(),"resampled audio")
    return x,{"source_hz":rate,"source_frames":n,"duration_seconds":n/rate,
              "input_hz":16000,"input_samples":len(x),"input_sha256":digest(x.tobytes())}


def failure(e):
    return {"failure_type":type(e).__name__,"failure_detail":str(e)}


def command(trial, name, args, rec):
    """Preserve captured output and elapsed time even when the command fails."""
    start=perf_counter_ns()
    stdout=stderr=None
    info={"status":"FAILED","returncode":None,"timeout_seconds":None}
    try:
        result=subprocess.run(args,capture_output=True,check=True,timeout=30)
        stdout,stderr=result.stdout,result.stderr
        info.update(status="COMPLETE",returncode=result.returncode)
    except subprocess.CalledProcessError as e:
        stdout,stderr=e.stdout,e.stderr
        info.update(failure(e),returncode=e.returncode)
        raise
    except subprocess.TimeoutExpired as e:
        stdout,stderr=e.stdout,e.stderr
        info.update(failure(e),status="TIMEOUT",timeout_seconds=e.timeout)
        raise
    except BaseException as e:
        info.update(failure(e),status="STOPPED" if isinstance(e,KeyboardInterrupt) else "FAILED")
        raise
    finally:
        info["wall_ns"]=perf_counter_ns()-start
        rec[name+"_wall_ns"]=info["wall_ns"]
        for label,value in (("stdout",stdout),("stderr",stderr)):
            if value is not None:
                filename="tts.ipa.txt" if name=="ipa" and label=="stdout" else name+"."+label
                write_bytes_new(trial/filename,value)
                info[label+"_sha256"]=digest(value)
        write_new(trial/(name+".command.json"),info)


def load_listener(paths,actual):
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    import torch
    from transformers import Wav2Vec2FeatureExtractor,Wav2Vec2ForCTC
    torch.set_num_threads(1)
    model_path=paths["model"]
    extractor=Wav2Vec2FeatureExtractor.from_pretrained(model_path,local_files_only=True)
    model,loading=Wav2Vec2ForCTC.from_pretrained(model_path,local_files_only=True,
                                                output_loading_info=True)
    require(not any(loading.get(k) for k in ("missing_keys","mismatched_keys","error_msgs")),
            "incomplete checkpoint")
    model=model.cpu().eval()
    vocab=json.loads((Path(model_path)/"vocab.json").read_bytes())
    require(extractor.sampling_rate==16000 and model.config.vocab_size==len(vocab)
            and model.config.pad_token_id==actual["blank"],"loaded model configuration")
    return torch,extractor,model,vocab


def recognize(listener,trial,x,actual,rec):
    torch,extractor,model,vocab=listener
    inputs=extractor(x,sampling_rate=16000,return_tensors="pt")
    saved={}
    for key,tensor in inputs.items():
        array=tensor.detach().cpu().numpy()
        # Preserve all actual model input fields with explicit dtype and shape.
        array=array.astype(array.dtype.newbyteorder("<"),copy=False)
        raw=array.tobytes()
        filename="model_input.f32le" if key=="input_values" else "model_input."+key+".bin"
        write_bytes_new(trial/filename,raw)
        saved[key]={"file":filename,"sha256":digest(raw),"shape":list(array.shape),
                    "dtype":array.dtype.str}
    rec["model_inputs"]=saved
    with torch.inference_mode():
        logits=model(**inputs).logits
        require(logits.shape[-1]==len(vocab),"logit vocabulary dimension")
        frame_ids=logits.argmax(dim=-1)[0].tolist()
    ids,z=ctc_tokens(frame_ids,vocab,actual["blank"])
    write_new(trial/"recognition.json",{"frame_ids":frame_ids,"collapsed_ids":ids,"tokens":z})
    return z


def execute(out,manifest,approved_digest):
    # Operator must explicitly approve this exact local configuration.
    raw=manifest.read_bytes()
    require(digest(raw)==approved_digest,"approved manifest digest")
    registered=json.loads(raw)
    paths=registered["paths"]
    # Reserve the output before executing even preflight subprocesses or imports.
    prepare(out)
    write_bytes_new(out/"preflight.json",raw)
    require(file_hash(out/"preflight.json")==approved_digest,"saved approval digest")
    write_new(out/"start.json",{"status":"STARTED","preflight_sha256":approved_digest,
                               "contract_blob":BLOB,"runner_sha256":file_hash(Path(__file__)),
                               "planned_trials":32})
    stimuli,_=plan()
    observations={r["id"]:None for r in stimuli["rows"]}
    status={r["id"]:{"id":r["id"],"status":"NOT-STARTED","stage":"not-started"}
            for r in stimuli["rows"]}
    run_status="COMPLETED"
    stage="preflight"
    run_error={}
    try:
        actual=preflight(*(Path(paths[k]) for k in ("exe","data","model")),approved=registered)
        write_new(out/"preflight.recomputed.json",actual)
        require(encoded(actual)==encoded(registered),"preflight drift")
        stage="initialization"
        started=perf_counter_ns()
        try:
            listener=load_listener(paths,actual)
        finally:
            write_new(out/"initialization-timing.json",{"wall_ns":perf_counter_ns()-started})
        write_new(out/"initialized.json",{"status":"COMPLETE"})
        stage="trials"
        for row in stimuli["rows"]:
            sid=row["id"]
            trial=out/sid
            trial.mkdir()
            base=[paths["exe"],"--path="+str(Path(paths["data"]).parent),
                  "-v","es","-s","175","-p","50","-a","100","-g","0"]
            rec={"id":sid,"status":"MISSING","stage":"tts"}
            status[sid]=rec
            write_new(trial/"start.json",{"id":sid,"status":"STARTED"})
            z=None
            try:
                try:
                    command(trial,"tts",base+["-w",str(trial/"original.wav"),row["text"]],rec)
                finally:
                    wav=trial/"original.wav"
                    if wav.is_file():
                        rec["wav_sha256"]=file_hash(wav)
                        rec["wav_bytes"]=wav.stat().st_size
                rec["stage"]="ipa-diagnostic"
                # A failed diagnostic is a missing trial under the existing contract.
                command(trial,"ipa",base+["-q","--ipa=1",row["text"]],rec)
                rec["stage"]="resample"
                start=perf_counter_ns()
                try:
                    x,meta=audio_input(trial/"original.wav")
                    rec.update(meta)
                    write_bytes_new(trial/"input.f32le",x.tobytes())
                finally:
                    rec["resample_wall_ns"]=perf_counter_ns()-start
                rec["stage"]="asr"
                start=perf_counter_ns()
                try:
                    z=recognize(listener,trial,x,actual,rec)
                finally:
                    rec["asr_wall_ns"]=perf_counter_ns()-start
                rec.update(status="OBSERVED",stage="complete")
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,wave.Error) as e:
                rec.update(failure(e))
                z=None
            except BaseException as e:
                rec.update(failure(e),status="STOPPED")
                z=None
                raise
            finally:
                observations[sid]=z
                write_new(trial/"status.json",rec)
    except BaseException as e:
        run_status="STOPPED" if isinstance(e,KeyboardInterrupt) else "FAILED"
        run_error=failure(e)
        raise
    finally:
        write_new(out/"observations.json",observations)
        write_new(out/"summary.json",{"role":"LOCAL-DEVELOPMENT-PILOT-UNVERIFIED-PROVENANCE",
                                     "contract_blob":BLOB,"preflight_sha256":approved_digest,
                                     "observations_sha256":digest(encoded(observations)),
                                     "run_status":run_status,"run_stage":stage,**run_error,
                                     "trial_status":list(status.values()),
                                     "paired_diagnostic":replay.replay(observations),
                                     "certification_effect":"NONE","official_scores":"NOT-ASSESSED"})
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("prepare")
    p.add_argument("out",type=Path)
    p=sub.add_parser("preflight")
    for key in ("exe","data","model"):
        p.add_argument("--"+key,type=Path,required=True)
    p=sub.add_parser("execute")
    p.add_argument("out",type=Path)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--approved-sha256",required=True)
    p.add_argument("--approve-local-run",action="store_true",required=True,
                   help="Operator confirms separate authorization and trusted installed local assets.")
    args=parser.parse_args()
    if args.command=="prepare":
        prepare(args.out)
    elif args.command=="preflight":
        print(encoded(preflight(args.exe,args.data,args.model)).decode(),end="")
    else:
        execute(args.out,args.manifest,args.approved_sha256)


if __name__=="__main__":
    main()
