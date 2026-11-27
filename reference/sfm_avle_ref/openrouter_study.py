"""Free-only OpenRouter pilots over explicitly frozen public-development corpora."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import http.client
import os
from pathlib import Path
import re
import ssl
import sys

from . import decoder_trial as trial
from . import local_decoder as local
from . import paired_study as paired
from . import paired_corpus as corpus
from . import paired_composition as composition
from .util import canonical_json, sha256_json

PROTOCOL = "PAIR-REL-OPENROUTER-FREE/1.1.0"
ADAPTER_ID = "sfm-avle-openrouter-free"
ADAPTER_REVISION = "1.3.0"
COMP_PROTOCOL = "PAIR-COMP-OPENROUTER-FREE/1.0.0"
COMP_PIN = "6243cde572a67dc36f5a86e9a31e9d88b43916a6509b449bc2fe59d5b34b0a13"
CORPUS_IDS = (corpus.CORPUS_ID, composition.CORPUS_ID)
HOST = "openrouter.ai"
ENDPOINT = "/api/v1/chat/completions"
GAP_SECONDS = 3.2
MANIFEST = "openrouter-study.json"
PREFIX = b"SFM-OPENROUTER-DIAGNOSTIC/1 "
POLICY = {"repetitions_per_arm": 1, "max_requests_per_arm": 48,
          "max_requests_per_study": 144, "minimum_gap_seconds_after_response": GAP_SECONDS,
          "minimum_hours_between_completed_arm_and_next_start": 24,
          "remaining_daily_quota": "OPERATOR-ATTESTED-AT-LEAST-48",
          "retry": "NONE", "infrastructure_failure": "STOP-IMMEDIATELY",
          "comparison": "COMPLETE-THREE-ARM-CENSUS-ONLY",
          "routing": "FIXED-FREE-MODEL-AND-PROVIDER-NO-FALLBACK",
          "price_ceiling": {"prompt": 0, "completion": 0, "request": 0}}
ERRORS = local.REASON_CODES | {"API-ERROR", "PROVIDER-ECHO", "COST-OR-USAGE", "KEY-UNAVAILABLE", "QUOTA-WINDOW"}


def corpus_contract(corpus_id):
    # Closed registry; neither path nor caller-provided manifest grants egress.
    if corpus_id == corpus.CORPUS_ID:
        return PROTOCOL, paired.GOLDEN_MANIFEST_SHA256, paired.N, corpus.LANGUAGES
    if corpus_id == composition.CORPUS_ID:
        return COMP_PROTOCOL, COMP_PIN, composition.N, composition.LANGUAGES
    raise ValueError("unsupported frozen corpus")


def frozen_files(corpus_id):
    _, pin, n, languages = corpus_contract(corpus_id)
    if corpus_id == corpus.CORPUS_ID:
        return paired.frozen_corpus()
    files = composition.build()
    raw = files["manifest.json"]
    manifest = trial.parse_json(raw)
    if (trial.digest(raw) != pin or manifest["corpus_id"] != corpus_id
            or set(files) != set(manifest["files"]) | {"manifest.json"}):
        raise ValueError("PAIR-COMP golden manifest mismatch")
    for name, expected in manifest["files"].items():
        if trial.digest(files[name]) != expected:
            raise ValueError("golden corpus file mismatch")
    # Preserve the separately reviewed original bytes in Git as well as the pin.
    archive = Path(__file__).resolve().parents[2] / "validation/empirical/corpora/pair-comp-1.0.0"
    if (archive.is_symlink() or set(p.name for p in archive.iterdir()) != set(files)):
        raise ValueError("PAIR-COMP original corpus file set mismatch")
    for name, raw in files.items():
        path = archive / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != raw:
            raise ValueError("PAIR-COMP original corpus bytes mismatch")
    for lang, leu in languages.items():
        doc = trial.parse_json(files[f"{lang}-surfaces.json"])
        if doc["leu_id"] != leu or len(doc["items"]) != n:
            raise ValueError("PAIR-COMP arm contract mismatch")
    return files


def utcnow():
    return datetime.now(timezone.utc)


def config_from(raw):
    cfg = trial.parse_json(raw)
    fields = {"schema", "model_family", "model_id", "model_revision", "provider_slug",
              "provider_name", "temperature", "max_tokens", "http_timeout_seconds"}
    if not isinstance(cfg, dict) or set(cfg) != fields or cfg["schema"] != "sfm-avle-openrouter-free-config/v1":
        raise ValueError("invalid OpenRouter free configuration")
    for field in ("model_family", "model_revision", "provider_name"):
        trial.identifier(cfg[field], field)
    if not isinstance(cfg["model_id"], str) or re.fullmatch(r"[a-z0-9._-]+/[a-z0-9._-]+:free", cfg["model_id"]) is None or cfg["model_id"].startswith("openrouter/"):
        raise ValueError("a fixed non-router :free model ID is required")
    if not isinstance(cfg["provider_slug"], str) or re.fullmatch(r"[a-z0-9._/-]+", cfg["provider_slug"]) is None:
        raise ValueError("an explicit provider slug is required")
    # Reuse numeric validation without exposing a configurable remote host.
    local.config_from(local.json_bytes({
        "schema": "sfm-avle-local-chat-config/v1", "host": "127.0.0.1", "port": 1,
        **{k: cfg[k] for k in ("model_family","model_id","model_revision","temperature","max_tokens","http_timeout_seconds")}}))
    return cfg


def api_key():
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key or re.fullmatch(r"[\x21-\x7e]+", key) is None:
        raise local.AdapterFailure("KEY-UNAVAILABLE", "OPENROUTER_API_KEY is required")
    return key


def require_consent(ack_public_cloud):
    if ack_public_cloud is not True:
        raise ValueError("explicit consent to send the public-development corpus is required")


def request_payload(cfg, request, *, ack_public_cloud=False, language=None, corpus_id=corpus.CORPUS_ID):
    require_consent(ack_public_cloud)
    cfg = config_from(local.json_bytes(cfg))
    if (not isinstance(request, dict) or set(request) != {"schema","task","language_specification","surface"}
            or request["schema"] != "sfm-avle-decoder-request/v1"
            or request["task"] != "decode the surface into CMR"):
        raise ValueError("invalid decoder request")
    if language not in paired.ARMS:
        raise ValueError("explicit frozen corpus arm required")
    files = frozen_files(corpus_id)
    spec = files[f"{language}-specification.txt"].decode("utf-8")
    surfaces = trial.parse_json(files[f"{language}-surfaces.json"])["items"]
    if not any(request == trial.request_for(row["surface"], spec) for row in surfaces):
        raise ValueError("request is not an exact frozen corpus item in the selected arm")
    return {"model": cfg["model_id"], "temperature": cfg["temperature"],
            "max_tokens": cfg["max_tokens"], "stream": False,
            "provider": {"only": [cfg["provider_slug"]], "allow_fallbacks": False,
                         "require_parameters": True, "max_price": POLICY["price_ceiling"]},
            "usage": {"include": True},
            "messages": [{"role": "system", "content": local.SYSTEM},
                         {"role": "user", "content": canonical_json(request)}]}


def check_send_window(request, language, quota_requested_at, arm_started_at, corpus_id=corpus.CORPUS_ID):
    """Check the trusted host clock at the actual child send boundary."""
    if quota_requested_at is None and arm_started_at is None:
        if corpus_id != corpus.CORPUS_ID:
            raise ValueError("PAIR-COMP requires same-day send window")
        return
    if quota_requested_at is None or arm_started_at is None:
        raise ValueError("incomplete send window")
    requested, started = parse_time(quota_requested_at), parse_time(arm_started_at)
    files = frozen_files(corpus_id)
    items = trial.parse_json(files[f"{language}-surfaces.json"])["items"]
    first = min(items, key=lambda row: row["item_id"])
    spec = files[f"{language}-specification.txt"].decode("utf-8")
    is_first = request == trial.request_for(first["surface"], spec)
    # Read the clock after corpus reconstruction, immediately before the send.
    now = utcnow()
    if not requested <= started <= now or started-requested > timedelta(seconds=60):
        raise local.AdapterFailure("QUOTA-WINDOW", "invalid quota timing")
    if requested.date() != started.date() or now.date() != started.date():
        raise local.AdapterFailure("QUOTA-WINDOW", "UTC study day expired")
    # Only the first request of an arm needs a fresh quota snapshot.
    if is_first and now-requested > timedelta(seconds=60):
        raise local.AdapterFailure("QUOTA-WINDOW", "quota evidence expired before first completion")


def decode(cfg, request, *, ack_public_cloud=False, language=None,
           quota_requested_at=None, arm_started_at=None, corpus_id=corpus.CORPUS_ID):
    payload = canonical_json(request_payload(cfg, request, ack_public_cloud=ack_public_cloud, language=language, corpus_id=corpus_id)).encode("utf-8")
    key = api_key()
    check_send_window(request, language, quota_requested_at, arm_started_at, corpus_id)
    # Fixed TLS endpoint, certificate verification, no proxy, redirect or retry.
    conn = http.client.HTTPSConnection(HOST, 443, timeout=cfg["http_timeout_seconds"],
                                       context=ssl.create_default_context())
    response = None
    try:
        if quota_requested_at is not None:
            # Establish TLS first, then recheck after any connection/handshake delay.
            conn.connect()
            check_send_window(request, language, quota_requested_at, arm_started_at, corpus_id)
        conn.request("POST", ENDPOINT, body=payload,
                     headers={"Content-Type": "application/json", "Accept": "application/json",
                              "Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status != 200:
            raise local.AdapterFailure("HTTP-STATUS", "remote HTTP error", http_status=response.status)
        raw = local.read_body(response)
    except TimeoutError as exc:
        raise local.AdapterFailure("HTTP-TIMEOUT", "remote timeout") from exc
    except http.client.IncompleteRead as exc:
        raise local.AdapterFailure("HTTP-FRAMING", "remote incomplete HTTP response") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise local.AdapterFailure("HTTP-TRANSPORT", "remote transport failure") from exc
    finally:
        if response is not None:
            response.close()
        conn.close()
    try:
        envelope = trial.parse_json(raw)
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise local.AdapterFailure("API-JSON", "invalid remote envelope") from exc
    if not isinstance(envelope, dict) or "error" in envelope:
        raise local.AdapterFailure("API-ERROR", "remote API error")
    if envelope.get("model") != cfg["model_id"]:
        raise local.AdapterFailure("MODEL-ECHO", "remote model mismatch")
    if envelope.get("provider") != cfg["provider_name"]:
        raise local.AdapterFailure("PROVIDER-ECHO", "remote provider mismatch")
    usage = envelope.get("usage")
    # Fail closed if a provider reports a nonzero or absent cost. This check is
    # post-request evidence, not a guarantee of account-level zero charges.
    if (not isinstance(usage, dict) or type(usage.get("cost")) not in (int,float)
            or usage["cost"] != 0
            or any(type(usage.get(k)) is not int or usage[k] < 0
                   for k in ("prompt_tokens","completion_tokens","total_tokens"))):
        exc = local.AdapterFailure("COST-OR-USAGE", "zero reported cost and token usage required")
        if isinstance(usage, dict) and type(usage.get("cost")) in (int, float):
            exc.reported_cost = usage["cost"]
        raise exc
    choices = envelope.get("choices")
    if isinstance(choices, list) and any(isinstance(c, dict) and "error" in c for c in choices):
        raise local.AdapterFailure("API-ERROR", "remote choice error")
    content, info = local.interpret_envelope(envelope, cfg["model_id"])
    # Only typed, non-secret diagnostics; never store headers or the HTTP envelope.
    info["usage"] = {k: usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens","cost")}
    return content, info


def parse_diagnostic(stderr, status):
    fallback = {"reason": "PARENT-TIMEOUT" if status == "TIMEOUT" else "DIAGNOSTIC-UNAVAILABLE",
                "finish_reason": None, "http_status": None, "usage": None}
    if status == "TIMEOUT" or stderr is None or len(stderr) > 2048 or not stderr.startswith(PREFIX):
        return fallback
    try:
        info = trial.parse_json(stderr[len(PREFIX):])
        if not isinstance(info, dict) or set(info) not in (
                {"reason","finish_reason","http_status","usage"},
                {"reason","finish_reason","http_status","usage","reported_cost"}):
            return fallback
        if info["reason"] not in ERRORS or info["finish_reason"] not in local.FINISH_REASONS | {None,"UNSUPPORTED"}:
            return fallback
        code = info["http_status"]
        if code is not None and (type(code) is not int or not 100 <= code <= 599):
            return fallback
        usage = info["usage"]
        if usage is not None and (not isinstance(usage, dict)
                or set(usage) != {"prompt_tokens","completion_tokens","total_tokens","cost"}
                or type(usage["cost"]) not in (int,float) or usage["cost"] != 0
                or any(type(usage[k]) is not int or usage[k] < 0 for k in ("prompt_tokens","completion_tokens","total_tokens"))):
            return fallback
        if "reported_cost" in info and (info["reason"] != "COST-OR-USAGE"
                or usage is not None or type(info["reported_cost"]) not in (int,float)):
            return fallback
        return info
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
        return fallback


SUCCESS_REASONS = {"CONTENT", "REFUSAL", "NO-OUTPUT", "UNREQUESTED-TOOL", "CONTENT-FILTER"}


def validate_diagnostic(row):
    """Bind sanitized diagnostics to the actual child's stderr digest; no raw stderr disclosure."""
    info = row.get("adapter_diagnostic")
    if not isinstance(info, dict):
        raise ValueError("missing remote diagnostic")
    status, rc = row["status"], row["returncode"]
    if rc is None:
        # Parent timeout/launch failures cannot promise a complete child diagnostic.
        if status not in ("TIMEOUT", "ADAPTER-ERROR") or info != parse_diagnostic(None, status):
            raise ValueError("invalid parent failure diagnostic")
        return
    raw = PREFIX + local.json_bytes(info)
    if (parse_diagnostic(raw, status) != info
            or info["reason"] in ("PARENT-TIMEOUT", "DIAGNOSTIC-UNAVAILABLE")
            or row["stderr_bytes"] != len(raw) or row["stderr_sha256"] != trial.digest(raw)):
        raise ValueError("remote diagnostic does not match child stderr")
    reason, finish, http_status, usage = (info[k] for k in ("reason","finish_reason","http_status","usage"))
    if rc != 0:
        if status != "ADAPTER-ERROR" or reason in SUCCESS_REASONS or usage is not None:
            raise ValueError("inconsistent remote failure diagnostic")
        if reason == "HTTP-STATUS" and (http_status is None or http_status == 200):
            raise ValueError("inconsistent HTTP failure")
        return
    if (http_status != 200 or reason not in SUCCESS_REASONS or usage is None
            or status in ("TIMEOUT", "ADAPTER-ERROR") or "reported_cost" in info):
        raise ValueError("invalid successful remote diagnostic")
    if reason == "REFUSAL" and (status != "ABSTAIN" or row["stdout_hex"] != b'{"status":"abstain"}'.hex()):
        raise ValueError("inconsistent refusal")
    if reason in ("NO-OUTPUT", "UNREQUESTED-TOOL", "CONTENT-FILTER"):
        if status != "INVALID-RESPONSE" or row["stdout_bytes"] != 0:
            raise ValueError("inconsistent empty output")
    if (reason == "NO-OUTPUT" and finish not in ("stop","length")
            or reason == "CONTENT-FILTER" and finish != "content_filter"
            or reason in ("CONTENT","REFUSAL","NO-OUTPUT") and finish in ("tool_calls","function_call","content_filter")
            or finish == "UNSUPPORTED"):
        raise ValueError("inconsistent finish reason")


def manifest_for(cfg, cfg_raw, evidence_raw, reference):
    if not evidence_raw.strip():
        raise ValueError("model revision/provider evidence required")
    return {"schema": "sfm-avle-adapter-evidence/v1", "adapter_id": ADAPTER_ID,
            "adapter_revision": ADAPTER_REVISION,
            **{k: cfg[k] for k in ("model_family","model_id","model_revision")},
            "model_config_sha256": sha256_json(cfg), "prepared_reference_source_sha256": reference,
            "artifacts": [{"artifact_id":"adapter-source","role":"ADAPTER-CODE","sha256":trial.digest(Path(__file__).read_bytes())},
                          {"artifact_id":"adapter-config","role":"ADAPTER-CONFIG","sha256":trial.digest(cfg_raw)},
                          {"artifact_id":"model-revision-evidence","role":"MODEL-REVISION-EVIDENCE","sha256":trial.digest(evidence_raw)}]}


SCHEDULES = ("daily-spaced", "same-utc-day")


def schedule_policy(schedule, corpus_id=corpus.CORPUS_ID):
    if schedule not in SCHEDULES:
        raise ValueError("unsupported study schedule")
    _, _, n, _ = corpus_contract(corpus_id)
    if corpus_id == composition.CORPUS_ID and schedule != "same-utc-day":
        raise ValueError("PAIR-COMP requires API-reported same-day quota")
    policy = dict(POLICY, max_requests_per_arm=n, max_requests_per_study=n*3)
    if schedule == "same-utc-day":
        policy.pop("minimum_hours_between_completed_arm_and_next_start")
        policy.update(remaining_daily_quota="API-REPORTED-AT-LEAST-ALL-UNSTARTED-ARM-REQUESTS",
                      minimum_seconds_between_arms=GAP_SECONDS,
                      date_rule="ALL-ARMS-START-AND-COMPLETE-ON-SAME-UTC-DATE",
                      quota_freshness="QUERY-START-TO-FIRST-COMPLETION-SEND-AT-MOST-60-SECONDS",
                      child_send_date_guard=True)
    return policy


def quota_fields(value):
    if not isinstance(value, dict) or set(value) != {"used", "limit", "remaining"}:
        raise ValueError("unsupported free quota response")
    used, limit, remaining = (value[k] for k in ("used", "limit", "remaining"))
    if (any(type(n) is not int or n < 0 for n in (used, limit, remaining))
            or remaining != max(0, limit-used)):
        raise ValueError("invalid free quota counters")
    return dict(value)


def fetch_free_quota(timeout):
    """Read observed free quota extension on documented key endpoint; retain only counters."""
    conn = http.client.HTTPSConnection(HOST, 443, timeout=timeout, context=ssl.create_default_context())
    response = None
    try:
        conn.request("GET", "/api/v1/key", headers={"Authorization": "Bearer "+api_key(),
                                                  "Accept": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("free quota query failed")
        body = trial.parse_json(local.read_body(response))
        return quota_fields(body["data"]["free_model_daily_requests"])
    finally:
        if response is not None:
            response.close()
        conn.close()


def check_arm_window(schedule, start, end=None, previous_end=None, first_start=None):
    if previous_end is not None:
        gap = timedelta(hours=24) if schedule == "daily-spaced" else timedelta(seconds=GAP_SECONDS)
        if start < previous_end + gap:
            raise ValueError("arm spacing violation")
    if end is not None and end < start:
        raise ValueError("invalid completion timestamp")
    if schedule == "same-utc-day":
        day = (first_start or start).date()
        if start.date() != day or (end is not None and end.date() != day):
            raise ValueError("same UTC day study window expired")


def prepare_files(cfg_raw, evidence_raw, *, study_id, preregistration_id, timeout_seconds, order,
                  schedule="daily-spaced", corpus_id=corpus.CORPUS_ID):
    protocol, corpus_pin, n, languages = corpus_contract(corpus_id)
    policy = schedule_policy(schedule, corpus_id)
    cfg = config_from(cfg_raw)
    order = paired.validate_order(order)
    trial.identifier(study_id, "study_id")
    trial.identifier(preregistration_id, "preregistration_id")
    if type(timeout_seconds) not in (int,float) or not cfg["http_timeout_seconds"] < timeout_seconds <= 3600:
        raise ValueError("trial timeout must exceed HTTP timeout")
    files = frozen_files(corpus_id)
    files.update({"config.json":cfg_raw,"model-evidence":evidence_raw})
    reference = trial.execution_identity()["reference_source_sha256"]
    manifest = local.json_bytes(manifest_for(cfg,cfg_raw,evidence_raw,reference))
    for lang in order:
        p = {"protocol_id":trial.PROTOCOL,"trial_id":f"{study_id}/{lang}","leu_id":languages[lang],
             "preregistration_id":preregistration_id,"execution_kind":"MODEL-ATTESTED",
             "channel_scope":"TEXT-DECODER-ONLY","benchmark_role":"PUBLIC-DEVELOPMENT","timeout_seconds":timeout_seconds,
             "adapter_id":ADAPTER_ID,"adapter_revision":ADAPTER_REVISION,
             **{k:cfg[k] for k in ("model_family","model_id","model_revision")},
             "model_config":cfg,"benchmark_sha256":trial.digest(files["benchmark.json"]),
             "surface_sha256":trial.digest(files[f"{lang}-surfaces.json"]),
             "specification_sha256":trial.digest(files[f"{lang}-specification.txt"]),
             "adapter_manifest_sha256":trial.digest(manifest),"prepared_reference_source_sha256":reference}
        plan = local.json_bytes(p)
        trial.prepare(plan,files["benchmark.json"],files[f"{lang}-surfaces.json"],files[f"{lang}-specification.txt"],manifest)
        files[f"{lang}-plan.json"],files[f"{lang}-adapter-manifest.json"] = plan,manifest
    study = {"protocol_id":protocol,"study_id":study_id,"preregistration_id":preregistration_id,
             "execution_kind":"MODEL-ATTESTED","evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
             "corpus_id":corpus_id,"corpus_manifest_sha256":corpus_pin,
             "arm_order":order,"timeout_seconds":timeout_seconds,"schedule":schedule,"policy":policy,
             "prepared_reference_source_sha256":reference,"max_requested_completion_tokens":n*3*cfg["max_tokens"],
             "files":{k:trial.digest(v) for k,v in sorted(files.items())}}
    files[MANIFEST] = local.json_bytes(study)
    return files


def verify_bundle(bundle, pin):
    raw = (bundle/MANIFEST).read_bytes()
    if trial.digest(raw) != pin:
        raise ValueError("externally retained study digest mismatch")
    study = trial.parse_json(raw)
    if not isinstance(study,dict):
        raise ValueError("invalid study protocol")
    protocol, _, _, _ = corpus_contract(study["corpus_id"])
    if study.get("protocol_id") != protocol:
        raise ValueError("invalid study protocol")
    files = prepare_files((bundle/"config.json").read_bytes(),(bundle/"model-evidence").read_bytes(),
        study_id=study["study_id"],preregistration_id=study["preregistration_id"],
        timeout_seconds=study["timeout_seconds"],order=study["arm_order"],schedule=study["schedule"],corpus_id=study["corpus_id"])
    if set(p.name for p in bundle.iterdir()) != set(files):
        raise ValueError("study bundle file set mismatch")
    for name,data in files.items():
        if (bundle/name).read_bytes() != data:
            raise ValueError("study bundle bytes or reference mismatch: "+name)
    return study,files


def evidence_for(files):
    cfg = config_from(files["config.json"])
    return {"status":"LOCAL-FILE-DIGESTS-MATCHED-REMOTE-IDENTITY-UNVERIFIED",
            "config_sha256":trial.digest(files["config.json"]),
            "model_evidence_sha256":trial.digest(files["model-evidence"]),
            "prompt_sha256":trial.digest(local.SYSTEM.encode("utf-8")),
            "endpoint":"https://openrouter.ai/api/v1/chat/completions",
            "model_id":cfg["model_id"],"provider_slug":cfg["provider_slug"],"provider_name":cfg["provider_name"],
            "price_ceiling":POLICY["price_ceiling"],"server_identity_verified":False}


def result_dir(bundle):
    return bundle.resolve().with_name(bundle.resolve().name+".results")


def parse_time(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError("UTC timestamp required")
    return parsed


def collected(bundle, pin, study, files):
    _, _, n, _ = corpus_contract(study["corpus_id"])
    output = result_dir(bundle)
    reports = {}
    stop = False
    previous_end = None
    first_start = None
    for lang in study["arm_order"]:
        marker, path = output/f"{lang}-started.json",output/f"{lang}-report.json"
        if not marker.exists() and not path.exists():
            stop = True
            continue
        if stop or not marker.is_file():
            raise ValueError("study result order violation")
        started = trial.parse_json(marker.read_bytes())
        if (started.get("study_manifest_sha256") != pin or started.get("language") != lang
                or started.get("ack_public_cloud") is not True):
            raise ValueError("invalid attempt marker")
        start_time = parse_time(started["started_at"])
        if study["schedule"] == "daily-spaced":
            if (type(started.get("remaining_daily_quota_attested")) is not int
                    or started["remaining_daily_quota_attested"] < n):
                raise ValueError("invalid attested quota")
        else:
            quota = quota_fields(started.get("api_reported_free_quota"))
            requested = parse_time(started["quota_requested_at"])
            observed = parse_time(started["quota_observed_at"])
            if (quota["remaining"] < n*(3-len(reports))
                    or not requested <= observed <= start_time
                    or requested.date() != start_time.date()
                    or start_time-requested > timedelta(seconds=60)):
                raise ValueError("invalid or stale quota evidence")
        check_arm_window(study["schedule"],start_time,previous_end=previous_end,first_start=first_start)
        if first_start is None:
            first_start = start_time
        if not path.is_file():
            stop = True
            continue
        report = trial.parse_json(path.read_bytes())
        if (report.get("openrouter_study_manifest_sha256") != pin
                or report.get("attempt_marker_sha256") != trial.digest(marker.read_bytes())):
            raise ValueError("arm report study binding mismatch")
        complete,_ = paired.validate_report(report,lang,files,remote_evidence=evidence_for(files),allow_stopped=True,expected_n=n)
        end = parse_time(report["completed_at"])
        check_arm_window(study["schedule"],start_time,end,previous_end,first_start)
        previous_end = end
        for row in report["rows"]:
            validate_diagnostic(row)
        reports[lang] = report
        if not complete:
            stop = True
    return reports


def run_arm(bundle, pin, remaining=None, *, ack_public_cloud=False):
    require_consent(ack_public_cloud)
    study,files = verify_bundle(bundle,pin)
    _, _, n, _ = corpus_contract(study["corpus_id"])
    if study["schedule"] == "daily-spaced":
        if type(remaining) is not int or remaining < n:
            raise ValueError("insufficient attested remaining daily requests before arm")
    elif remaining is not None:
        raise ValueError("same UTC day schedule requires API-reported quota, not an attestation")
    api_key()  # Check presence, not validity, before creating an attempt marker.
    output = result_dir(bundle)
    output.mkdir(exist_ok=True)
    reports = collected(bundle,pin,study,files)
    if len(reports) == 3 or any(r["status"] != "COMPUTED" for r in reports.values()):
        raise ValueError("study complete or stopped; no retry")
    lang = study["arm_order"][len(reports)]
    if (output/f"{lang}-started.json").exists():
        raise ValueError("previous attempt incomplete; no retry")
    previous_end = None
    first_start = None
    if reports:
        end = parse_time(reports[study["arm_order"][len(reports)-1]]["completed_at"])
        previous_end = end
        first_marker = output/f'{study["arm_order"][0]}-started.json'
        first_start = parse_time(trial.parse_json(first_marker.read_bytes())["started_at"])
    check_arm_window(study["schedule"],utcnow(),previous_end=previous_end,first_start=first_start)
    path = output/f"{lang}-report.json"
    trial.preflight_report(path)
    marker = output/f"{lang}-started.json"
    if study["schedule"] == "same-utc-day":
        requested = utcnow()
        quota = fetch_free_quota(config_from(files["config.json"])["http_timeout_seconds"])
        observed = utcnow()
        if quota["remaining"] < n*(3-len(reports)):
            raise ValueError("insufficient API-reported free quota for all remaining arms")
        evidence = {"api_reported_free_quota":quota,"quota_requested_at":requested.isoformat(),
                    "quota_observed_at":observed.isoformat()}
    else:
        evidence = {"remaining_daily_quota_attested":remaining}
    started_at = utcnow()
    check_arm_window(study["schedule"],started_at,previous_end=previous_end,first_start=first_start)
    if study["schedule"] == "same-utc-day" and (not requested <= observed <= started_at
            or requested.date() != started_at.date() or started_at-requested > timedelta(seconds=60)):
        raise ValueError("quota evidence expired")
    trial.publish_report(marker,{"study_manifest_sha256":pin,"language":lang,
        "started_at":started_at.isoformat(),"ack_public_cloud":True,**evidence})
    marker_pin = trial.digest(marker.read_bytes())
    plan_raw,manifest = files[f"{lang}-plan.json"],files[f"{lang}-adapter-manifest.json"]
    argv = [sys.executable,"-m","sfm_avle_ref.openrouter_study","adapter","--config",str((bundle/"config.json").resolve()),
            "--config-sha256",trial.digest(files["config.json"]),"--language",lang,"--ack-public-cloud"]
    if study["corpus_id"] != corpus.CORPUS_ID:
        argv += ["--corpus-id",study["corpus_id"]]
    if study["schedule"] == "same-utc-day":
        argv += ["--quota-requested-at",requested.isoformat(),"--arm-started-at",started_at.isoformat()]
    report = trial.run(plan_raw,files["benchmark.json"],files[f"{lang}-surfaces.json"],
        files[f"{lang}-specification.txt"],argv,manifest_raw=manifest,
        diagnostics_parser=parse_diagnostic,expected_reference_sha256=study["prepared_reference_source_sha256"],
        stop_on_infrastructure_error=True,minimum_gap_seconds=GAP_SECONDS,
        diagnostic_validator=validate_diagnostic)
    report.update(openrouter_adapter_evidence=evidence_for(files),openrouter_study_manifest_sha256=pin,
                  attempt_marker_sha256=marker_pin,completed_at=utcnow().isoformat())
    try:
        verify_bundle(bundle,pin)
        check_arm_window(study["schedule"],started_at,parse_time(report["completed_at"]),previous_end,first_start)
        if any(row.get("diagnostic_contract_failure") for row in report["rows"]):
            raise ValueError("remote diagnostic contract failed during trial")
        paired.validate_report(report,lang,files,remote_evidence=evidence_for(files),allow_stopped=True,expected_n=n)
        for row in report["rows"]:
            validate_diagnostic(row)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        trial.publish_report(output/f"{lang}-unverified-report.json",report)
        raise
    trial.publish_report(path,report)
    return report


def summarize(bundle,pin):
    study,files = verify_bundle(bundle,pin)
    reports = collected(bundle,pin,study,files)
    complete = len(reports)==3 and all(r["status"]=="COMPUTED" for r in reports.values())
    output = result_dir(bundle)
    attempted = [lang for lang in study["arm_order"] if (output/f"{lang}-started.json").exists()]
    _, _, n, _ = corpus_contract(study["corpus_id"])
    return {"protocol_id":study["protocol_id"],"study_manifest_sha256":pin,"study":study,
            "started_arms":attempted,"not_started_arms":[lang for lang in study["arm_order"] if lang not in attempted],
            "attempted_items":{lang:len(reports[lang]["rows"]) if lang in reports else None for lang in paired.ARMS},
            "status":"COMPUTED" if complete else "NOT-ASSESSABLE",
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
            "arm_rates":{lang:reports[lang]["exact_recovery_rate"] if lang in reports else None for lang in paired.ARMS},
            "arm_report_sha256":{lang:trial.digest((result_dir(bundle)/f"{lang}-report.json").read_bytes()) for lang in reports},
            "paired_comparisons":paired.comparisons(reports,expected_n=n) if complete else None,
            "limitations":[("One sequential arm per 24 hours; date/provider/backend drift confounded with language"
                 if study["schedule"]=="daily-spaced" else "Same UTC date, fixed sequential arm order; within-day backend/time drift remains"),
                ("Quota attested by operator; no account-wide quota guarantee" if study["schedule"]=="daily-spaced"
                 else "API quota snapshots are not reservations; concurrent account use may exhaust quota"),
                "Reported zero cost and usage not an independently audited bill",
                "No general language inference, formal C1/C3, CVL or certification"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    prep = sub.add_parser("prepare")
    for name in ("config","model-evidence","bundle"):
        prep.add_argument("--"+name,type=Path,required=True)
    prep.add_argument("--study-id",required=True)
    prep.add_argument("--preregistration-id",required=True)
    prep.add_argument("--timeout-seconds",type=float,required=True)
    prep.add_argument("--order",nargs=3,choices=paired.ARMS,required=True)
    prep.add_argument("--schedule",choices=SCHEDULES,default="daily-spaced")
    prep.add_argument("--corpus-id",choices=CORPUS_IDS,default=corpus.CORPUS_ID)
    for name in ("verify","run-arm","summarize"):
        cmd=sub.add_parser(name)
        cmd.add_argument("--bundle",type=Path,required=True)
        cmd.add_argument("--study-sha256",required=True)
        if name=="run-arm":
            cmd.add_argument("--remaining-requests",type=int)
            cmd.add_argument("--ack-public-cloud",action="store_true",required=True)
        if name=="summarize":
            cmd.add_argument("--output",type=Path,required=True)
    adapter=sub.add_parser("adapter")
    adapter.add_argument("--config",type=Path,required=True)
    adapter.add_argument("--config-sha256",required=True)
    adapter.add_argument("--language",choices=paired.ARMS,required=True)
    adapter.add_argument("--corpus-id",choices=CORPUS_IDS,default=corpus.CORPUS_ID)
    adapter.add_argument("--ack-public-cloud",action="store_true",required=True)
    adapter.add_argument("--quota-requested-at")
    adapter.add_argument("--arm-started-at")
    args=parser.parse_args(argv)
    try:
        if args.command=="adapter":
            raw=args.config.read_bytes()
            if trial.digest(raw)!=args.config_sha256:
                raise ValueError("adapter config digest mismatch")
            content,info=decode(config_from(raw),trial.parse_json(sys.stdin.buffer.read()),
                ack_public_cloud=args.ack_public_cloud,language=args.language,
                quota_requested_at=args.quota_requested_at,arm_started_at=args.arm_started_at,corpus_id=args.corpus_id)
            sys.stderr.buffer.write(PREFIX+local.json_bytes(info))
            sys.stdout.buffer.write(content)
        elif args.command=="prepare":
            files=prepare_files(args.config.read_bytes(),args.model_evidence.read_bytes(),
                                study_id=args.study_id,preregistration_id=args.preregistration_id,
                                timeout_seconds=args.timeout_seconds,order=args.order,schedule=args.schedule,corpus_id=args.corpus_id)
            paired.write_bundle(args.bundle,files)
            print(trial.digest(files[MANIFEST]))
        elif args.command=="verify":
            verify_bundle(args.bundle,args.study_sha256)
            print("study bundle verified")
        elif args.command=="run-arm":
            report=run_arm(args.bundle,args.study_sha256,args.remaining_requests,ack_public_cloud=args.ack_public_cloud)
            print(report["status"])
            return 0 if report["status"]=="COMPUTED" else 2
        else:
            if args.output.resolve().is_relative_to(args.bundle.resolve()):
                raise ValueError("summary must be outside immutable bundle")
            result=summarize(args.bundle,args.study_sha256)
            trial.publish_report(args.output,result)
            print(result["status"])
            return 0 if result["status"]=="COMPUTED" else 2
    except (ValueError,OSError,TypeError,KeyError,AttributeError,RecursionError,OverflowError,http.client.HTTPException) as exc:
        if args.command=="adapter":
            info=local.diagnostic(exc.code,exc.finish,exc.http_status) if isinstance(exc,local.AdapterFailure) else local.diagnostic("CONFIG-OR-REQUEST")
            info["usage"]=None
            if isinstance(exc,local.AdapterFailure) and hasattr(exc,"reported_cost"):
                info["reported_cost"]=exc.reported_cost
            sys.stderr.buffer.write(PREFIX+local.json_bytes(info))
        else:
            # Avoid rendering remote content, key or untrusted configuration.
            print(f"OpenRouter study failed: {type(exc).__name__}",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
