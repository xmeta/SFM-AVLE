"""Offline exact-byte publication mapping for v0.5.0.

No network, model startup or inference. A synthetic fixture is never observed
evidence. Manual review is required even after automated privacy screening.
"""
import hashlib
import json
from pathlib import Path
import re
import tempfile

N = 180
PROTOCOL = "MATCHED-WORLD-LOCAL-INFORMATION/0.5.0"
PREFIX = "research/lojban_tavi/local_information_v050_evidence/"
MODULE = "research.lojban_tavi.local_information_pilot"
REQUIRED = frozenset(("plan.json", "runtime-manifest.json", "start.json", "end.json", "summary.json"))
AUX = frozenset(("models.json", "server-local.log"))
HEALTH = re.compile(r"health-[0-9]{5}\.json")
INDEXED = re.compile(r"([0-9]{3})-(wire|attempt|response)\.json")
HEX = re.compile(r"[0-9a-f]{64}")
SENSITIVE = re.compile(r"(?i)^(?:password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|email|phone|address|username|user_name|hostname|private_key|account_id|ssn|credit_card|cookie|set-cookie)$")
PATTERNS = {
    "absolute-path": r"(?i)(?:\b[a-z]:[\\/]|\\\\[^\\\s]+\\|file://|~[/\\]|(?:^|[\s\"'=:(])/(?:[^\s/]+/)+[^\s/]+|/(?:home|root|mnt|users|private|tmp|var|opt|etc|proc|sys|dev|workspace|workspaces|appdata|program files|run|srv|data|media|volumes)(?:/|\b))",
    "private-reference": r"(?i)(?:\.local-world-pilot-[0-9]+|(?:\.\.[/\\]))",
    "email": r"(?i)[a-z0-9.!#$%&'*+/=?^_{}|~-]+@[a-z0-9.-]+\.[a-z]{2,}",
    "secret": r"(?i)(?:\b(?:sk-(?:proj-)?[a-z0-9_-]{12,}|gh[pousr]_[a-z0-9]{12,}|github_pat_[a-z0-9_]{12,}|AKIA[A-Z0-9]{16}|AIza[a-z0-9_-]{20,}|xox[baprs]-[a-z0-9-]{10,})\b|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bBearer\s+[a-z0-9._~+/-]{8,}|\beyJ[a-z0-9_-]{8,}\.eyJ[a-z0-9_-]{8,}\.[a-z0-9_-]{8,})",
    "credential": r"(?i)\b(?:password|passwd|secret|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|authorization)\s*[:=]\s*['\"]?[^\s'\",;]{4,}",
    "phone-or-id": r"(?<![\dA-Za-z])(?:\+\d{1,3}[- ()]\d{1,4}[- ()]\d{2,4}[- ]\d{3,4}|\d{3}-\d{2}-\d{4}|0\d{1,3}-\d{2,4}-\d{4})(?![\dA-Za-z])",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(v):
    return (json.dumps(v, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()


def strict_json(raw):
    def pairs(seq):
        result={}
        for k,v in seq:
            require(k not in result,"duplicate JSON key")
            result[k]=v
        return result
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=invalid)


def metadata(raw):
    return {"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}


def record(raw):
    return {**metadata(raw),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def allowed(name):
    m=INDEXED.fullmatch(name)
    return name in REQUIRED or bool(m and int(m[1])<N)


def auxiliary(name):
    return name in AUX or bool(HEALTH.fullmatch(name))


def census(source):
    require(source.is_dir() and not source.is_symlink(),"invalid evidence directory")
    blobs={}
    for p in source.iterdir():
        require(p.is_file() and not p.is_symlink(),"nonregular evidence entry")
        require(allowed(p.name) or auxiliary(p.name),"unknown artifact")
        blobs[p.name]=p.read_bytes()
    return blobs


def privacy_scan(name,raw):
    """Fail closed on obvious sensitive content, never echo matching values."""
    def scan(s):
        for category,pat in PATTERNS.items():
            require(not re.search(pat,s),f"privacy blocked: {name}: {category}")
    def walk(x):
        if isinstance(x,str):
            scan(x)
        elif isinstance(x,list):
            for v in x:
                walk(v)
        elif isinstance(x,dict):
            for k,v in x.items():
                require(not SENSITIVE.fullmatch(k),f"privacy blocked: {name}: sensitive field")
                scan(k)
                walk(v)
    text=raw.decode("utf-8")
    try:
        obj=strict_json(raw)
    except ValueError:
        # A failed HTTP/envelope body can be plain text. All other records
        # must parse as strict JSON; replay decides whether body was observed.
        require(name.endswith("-response.json"),"invalid public JSON")
        scan(text)
        return
    walk(obj)


def inventory(blobs):
    require(REQUIRED<=set(blobs),"unfinalized evidence")
    require(all(allowed(n) or auxiliary(n) for n in blobs),"unknown artifact")
    end=strict_json(blobs["end.json"])
    inv=end["artifacts"]
    require(type(inv) is dict and set(inv)==set(blobs)-{"end.json","summary.json"},"inventory census")
    for n,v in inv.items():
        require(v==metadata(blobs[n]),"inventory digest mismatch")
    require(all(f"{i:03d}-wire.json" in blobs for i in range(N)),"wire census")
    attempts=end["attempts"]
    require(type(attempts) is list and len(attempts)<=N,"attempt census")
    for i in range(N):
        a=f"{i:03d}-attempt.json"
        r=f"{i:03d}-response.json"
        if i<len(attempts):
            require(a in blobs and strict_json(blobs[a])==attempts[i] and attempts[i]["sequence"]==i,"attempt identity")
            require(attempts[i]["response"]==(metadata(blobs[r]) if r in blobs else None),"response identity")
            require(attempts[i]["state"] in ("OBSERVED","FAILED"),"attempt state")
            if attempts[i]["state"]=="OBSERVED":
                require(r in blobs and attempts[i]["http_status"]==200 and attempts[i]["failure_message"] is None,"observed response")
            else:
                require(i==len(attempts)-1,"failed attempt suffix")
        else:
            require(a not in blobs and r not in blobs,"unregistered response or attempt")
    omitted=sorted(n for n in blobs if auxiliary(n))
    names=sorted(set(blobs)-set(omitted))
    return names,omitted


def equivalent(full,partial,omitted):
    require(full.get("omitted_artifacts")==[] and full.get("artifact_verification")=="ALL-LISTED-DIGESTS-MATCH","full replay metadata")
    expected={**full,"omitted_artifacts":omitted,"artifact_verification":"PARTIAL-ORIGINALS-NOT-VERIFIED" if omitted else "ALL-LISTED-DIGESTS-MATCH"}
    require(encoded(expected)==encoded(partial),"public replay differs")


def build_publication(source,plan_pin,manifest_pin,*,evidence_kind="SYNTHETIC",replay=None):
    """Return (manifest, repo-relative exact bytes), without writing any files.

    OBSERVED requires explicit caller provenance assertion and actual runner
    replay; replay cannot establish provenance by itself. Synthetic artifacts
    are labeled non-publishable and must not be submitted as observations.
    """
    require(evidence_kind in ("SYNTHETIC","OBSERVED"),"unknown evidence kind")
    require(HEX.fullmatch(plan_pin) and HEX.fullmatch(manifest_pin),"registered pins required")
    if evidence_kind=="OBSERVED":
        require(replay is None,"observed evidence cannot inject replay")
        from . import local_information_pilot
        replay=local_information_pilot.replay
        require(local_information_pilot.PROTOCOL==PROTOCOL,"runner protocol mismatch")
        require(local_information_pilot.EXECUTION_READY is True,"draft runner cannot publish observed evidence")
    else:
        require(callable(replay),"synthetic replay callback required")
    source=Path(source)
    blobs=census(source)
    names,omitted=inventory(blobs)
    require(metadata(blobs["plan.json"])["sha256"]==plan_pin and metadata(blobs["runtime-manifest.json"])["sha256"]==manifest_pin,"pin mismatch")
    plan=strict_json(blobs["plan.json"])
    runtime=strict_json(blobs["runtime-manifest.json"])
    if evidence_kind=="OBSERVED":
        require(runtime.get("execution_status")!="DRAFT-NOT-AUTHORIZED" and
                type(runtime.get("ready_seconds")) is int and runtime["ready_seconds"]>0,
                "draft runtime cannot publish observed evidence")
    end=strict_json(blobs["end.json"])
    full=strict_json(blobs["summary.json"])
    require(plan["protocol"]==end.get("protocol",PROTOCOL)==full["protocol"]==PROTOCOL,"protocol mismatch")
    require(full["run_status"]==end["run_status"] and full["run_status"] in ("COMPLETE","STOPPED"),"run status")
    observed=sum(a["state"]=="OBSERVED" for a in end["attempts"])
    require(full["observed_batches"]==observed and (full["run_status"]=="COMPLETE")== (observed==N),"observation census")
    require(len(plan["requests"])==N,"plan census")
    require(full["plan_sha256"]==plan_pin and full["manifest_sha256"]==manifest_pin,"summary pins")
    require(encoded(replay(source,plan_pin,manifest_pin))==encoded(full),"full replay differs from summary")
    for n in names:
        privacy_scan(n,blobs[n])
    with tempfile.TemporaryDirectory(prefix="v050-public-replay-") as tmp:
        stage=Path(tmp)
        for n in names:
            (stage/n).write_bytes(blobs[n])
        equivalent(full,replay(stage,plan_pin,manifest_pin,omitted),omitted)
        require(census(stage)=={n:blobs[n] for n in names},"staged bytes changed")
    require(census(source)==blobs,"originals changed")
    prefix=PREFIX if evidence_kind=="OBSERVED" else "synthetic-only/local_information_v050_evidence/"
    mapping={prefix+n:blobs[n] for n in names}
    argv=["python3","-B","-m",MODULE,"replay","--output",prefix.rstrip("/"),"--plan-pin",plan_pin,"--manifest-pin",manifest_pin]
    for n in omitted:
        argv.extend(("--omit",n))
    real_run_record=evidence_kind=="OBSERVED"
    manifest={"protocol":PROTOCOL,"evidence_kind":evidence_kind,
              "publication_module_sha256":metadata(Path(__file__).read_bytes())["sha256"],
              "real_run_record":real_run_record,
              "observed_evidence":real_run_record and observed>0,
              "publication_status":"CANDIDATE-MANUAL-REVIEW-REQUIRED" if evidence_kind=="OBSERVED" else "SYNTHETIC-NOT-FOR-PUBLICATION",
              "run_status":full["run_status"],"observed_batches":observed if evidence_kind=="OBSERVED" else None,
              "synthetic_observed_batches":observed if evidence_kind=="SYNTHETIC" else None,
              "plan_sha256":plan_pin,"manifest_sha256":manifest_pin,
              "public_records":{path:record(raw) for path,raw in mapping.items()},
              "omitted_records":{n:record(blobs[n]) for n in omitted},
              "omitted_verification":"metadata only; public replay does not verify omitted bytes",
              "full_replay_summary_equal":True,"public_replay_equal_except_omission_metadata":True,
              "replay_cwd":".","replay_env":{"PYTHONPATH":"reference:."},"replay_argv":argv,
              "privacy":"automated heuristic screening only; manual exact-byte review required",
              "certification_effect":"NONE"}
    return manifest,mapping
