"""Fixed public-development axis and response-channel discrimination, v0.4.0.

Uses the already validated loopback transport and strict envelope scorer; new
generation and scoring are isolated from all prior contracts and observations.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import random
import re
import signal
import socket
import subprocess
import time

from . import local_short_answer_pilot as prior
from . import local_axis_panel as panel
from . import local_axis_analysis as analysis

old = prior.old
require = prior.require
http, stop, verify_runtime = prior.http, prior.stop, prior.verify_runtime
utc, remaining, Failure = prior.utc, prior.remaining, prior.Failure
artifact, hex_digest, failure_code = prior.artifact, prior.hex_digest, prior.failure_code
http_client = prior.http_client
HOST, PORT = prior.HOST, prior.PORT
AXES, VALUES, LABELS = prior.AXES, prior.VALUES, prior.LABELS
HERE = prior.HERE
PROTOCOL = "MATCHED-WORLD-LOCAL-AXIS/0.4.0"
PARENT_PIN = "52b11e6e212ba1e49ba358d24d84149fd4a1527b8840d37a1f14396e5c4b7dc8"
PARENT_MANIFEST_PIN = "70f5ecf95db7362faa529c697c8cf7365bb2cecd126ddc35aba7633b70bd0e7e"
PARENT_RUNNER_PIN = "41f2f145a8aec9ce733520b9811c44091f77342f2eab6a7869bcc47afa8879e9"
N = 144
SEED = 2026120404
LIMITS = ("Public-development finite domains with two members in each group; no independent holdout. "
          "One CPU model, one run. Full fixed context reused for matched single/batch and "
          "position permutations; the target query, output length, and grammar differ. "
          "Order/cache effects are not eliminated. Scope single-attribute and two scope "
          "world endpoints are budget-limited subsets; other axes tested in batches. "
          "No human, audio, new primitive, applied use, scientific replication or certification claim. "
          "Permutation changes answer target order, not assertion/table presentation order; "
          "the fixed first primary block confounds mode and execution order. "
          "Negation nonflip is a fixed-proposition world-change control, not a negation minimal pair; "
          "overlapping pairs are not independent.")

CONTRACT = {
    "split": "PUBLIC-DEVELOPMENT; public census only; scope-00/15 previously observed, no train or independent confirmation set",
    "selection": "fixed seed, gold-only balanced selection; no model results used",
    "primary": "18 free original-order batches; common 8 attributes and 16 world decisions per arm",
    "controls": "126 other requests; all arms same 14 conditions, including both single-scope endpoints in each task; grammar adds only the grammar key; shared context before target query",
    "format": "exact ASCII AB or TF, exact registered length, finish_reason stop, no tool calls, no trim/repair; malformed envelope stops, format invalid is observed zero",
    "stopping": "one sequential localhost run; at most 144 POST, no retry, first transport/HTTP/envelope/deadline failure stops; preserve failed attempt and missing suffix; no imputation",
    "statistics": "descriptive counts and strict denominators, valid subset separately; pairs share cells; no p-values, causal claims, equivalence, or generalization; Brier unavailable without probability responses",
    "fidelity": "all 18 primary batches observed and usage valid for front; qualified arm requires both strict formats and 8/8 attributes plus 16/16 truth judgments; descriptive front requires both formats and maximizes separate correct counts; minimize surface bytes, full wire bytes, server reported total tokens",
    "reuse": "hypothetical N=1,10,100 repeated primary episode; N*(wire_bytes-rule_bytes)+rule_bytes (one rule block per task); raw UTF-8 rule bytes only, not measured cache/learning/definition acquisition; JSON escaping and other common instruction bytes remain in wire",
    "cost": "request wire bytes include all definitions, context, instructions, grammar where applicable; surface bytes count each presented assertion; rule bytes are candidate-specific initial explanation, not total acquisition cost; request elapsed_ns and response bytes preserved separately",
    "budget": "120s readiness; 90s each request; 3600s overall; 4096 context; completion caps 8/32/64 per request, 4032 total maximum requested completion tokens; prompt budget bounded by context, one sequence per POST",
    "budget_basis": "v0.3.0 completed 75 requests in 352.272s including startup; more context and longer batch answers here, so 3600s absolute cap, not a guaranteed completion time",
    "diagnostic": "constant and alternating baselines exactly half per full order; arbitrary identical position string across complementary orders exactly half across orders; no guarantee against item-ID memorization or adaptive position strategies",
    "external_validity": "use #143 scope/coverage and withholding principles; not a conforming applied-use claim or full target-use report; target distribution unknown; no transport or independent sample"
}


def parents():
    require(old.file_digest(Path(prior.__file__)) == PARENT_RUNNER_PIN, "parent runner pin")
    p = prior.load_plan((HERE / "local_short_answer_plan.json").read_bytes(), PARENT_PIN)
    m = prior.load_manifest((HERE / "local_short_answer_manifest.json").read_bytes(), PARENT_MANIFEST_PIN, PARENT_PIN)
    return p, m


def build():
    previous, _ = parents()
    data = panel.build_panel()
    _, _, census = old.matched.prepare()
    lookup = {r["id"]:r for r in census}
    dec, wc = data["decode_cells"], data["world_cells"]
    perm = data["permutation"]
    require(len(dec)==2 and len(wc)%4==0, "balanced panel census")
    sp = next(p["indices"] for p in data["world_pairs"] if p["axis"] == "scope" and wc[p["indices"][0]]["gold"] != wc[p["indices"][1]]["gold"])
    require(len(sp)==2, "scope single endpoints")
    prior_wire = {r["arm"]: r["wire"] for r in previous["requests"] if r["task"]=="world" and r["constraint"]=="free"}
    reqs=[]
    for arm,template in prior_wire.items():
        rules=template["messages"][0]["content"].split("\n\nRules:\n",1)[1].split("\n\nWorld tables:\n",1)[0]
        def surface(item):
            row=lookup[item]
            return json.dumps(row["ast"],sort_keys=True,separators=(",",":")) if arm=="ast" else row["surfaces"][arm]
        def opts(c):
            return "; ".join(AXES[a]+": "+", ".join(letter+"="+LABELS[a][VALUES[a].index(v)] for letter,v in zip("AB",o)) for a,o in enumerate(c["options"]))
        # Context order does not change with answer order or queried subset.
        dctx = "\n".join(f"D{i+1}. {surface(c['item_id'])}\n{opts(c)}" for i,c in enumerate(dec))
        worlds=old.world.worlds
        tables="\n\n".join(w+"\n"+worlds.world_text(w) for w in sorted({c["world"] for c in wc}))
        wctx="\n".join(f"W{i+1}. {c['world']}: {surface(c['item_id'])}" for i,c in enumerate(wc))
        def add(task,mode,indices,axes):
            indices=list(indices); axes=list(axes)
            if task=="decode":
                gold="".join(dec[i]["gold"][a] for i in indices for a in axes)
                context="\n\nAssertions and option labels:\n"+dctx
                target=", ".join(f"D{i+1}.{AXES[a]}" for i in indices for a in axes)
                alpha="AB"; surface_bytes=sum(len(surface(c["item_id"]).encode()) for c in dec)
            else:
                gold="".join(wc[i]["gold"] for i in indices)
                context="\n\nWorld tables:\n"+tables+"\n\nAssertions:\n"+wctx
                target=", ".join(f"W{i+1}" for i in indices)
                alpha="TF"; surface_bytes=sum(len(surface(c["item_id"]).encode()) for c in wc)
            task_rules = rules.replace("Variables are bound; use the complete supplied world.", "Variables are bound.") if task=="decode" else rules
            instruction = " Use T for true and F for false." if task=="world" else " Use the listed A/B options."
            prompt=prior.parent.COMMON+"\n\nRules:\n"+task_rules+context+"\n\nAnswer only these targets, in this order: "+target+"."+instruction+" Return exactly "+str(len(gold))+" consecutive uppercase "+alpha[0]+"/"+alpha[1]+" characters, no spaces or explanation."
            wire={**template,"max_tokens":8 if len(gold)==1 else 32 if len(gold)<=8 else 64,"messages":[{"role":"user","content":prompt}]}
            for constraint in ("free","grammar"):
                payload=dict(wire)
                if constraint=="grammar": payload["grammar"]="root ::= "+" ".join(["["+alpha+"]"]*len(gold))
                raw=old.encoded(payload)
                reqs.append(dict(arm=arm,task=task,mode=mode,constraint=constraint,cell_indices=indices,axis_indices=axes,gold=gold,wire=payload,wire_sha256=old.digest(raw),wire_utf8_bytes=len(raw),surface_utf8_bytes=surface_bytes,rule_utf8_bytes=len(task_rules.encode())))
        add("decode","batch",range(2),range(4))
        add("decode","batch-permuted",[1,0],range(4))
        for i in range(2): add("decode","single",[i],[2])
        add("world","batch",range(len(wc)),[])
        add("world","batch-permuted",perm,[])
        for i in sp: add("world","single",[i],[])
    # Complete primary free batch census first. Shuffle all remaining matched
    # conditions before responses, so order is fixed and not chosen from results.
    rng=random.Random(SEED)
    primary=[r for r in reqs if r["mode"]=="batch" and r["constraint"]=="free"]
    controls=[r for r in reqs if r not in primary]
    rng.shuffle(primary); rng.shuffle(controls); reqs=primary+controls
    require(len(reqs)==N and len(primary)==18, "request census")
    for i,r in enumerate(reqs): r["sequence"]=i
    return {**data,"panel_limits":data["limits"],"contract":CONTRACT,"protocol":PROTOCOL,"parent_plan_sha256":PARENT_PIN,"parent_manifest_sha256":PARENT_MANIFEST_PIN,"parent_runner_sha256":PARENT_RUNNER_PIN,"runner_sha256":old.file_digest(Path(__file__)),"panel_sha256":old.file_digest(Path(panel.__file__)),"analysis_sha256":old.file_digest(Path(analysis.__file__)),"gold_sha256":old.file_digest(Path(prior.parent.independent_gold.__file__)),"evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE","seed":SEED,"limits":LIMITS,"requests":reqs,"completion_token_ceiling":sum(r["wire"]["max_tokens"] for r in reqs),"target_use":{"reference":"3.9.0-rc.5 section 24.2 / #143","intended_use":"public development discrimination of representation decoding and finite world judgment","target_population":"fixed Qwen2.5-3B CPU instance only","channel":"text","sampling_frame":"fixed public 16-structure, 8-world census; selected pairs not random independent observations","distribution_status":"UNKNOWN-TARGET-DISTRIBUTION","transport_evidence_status":"NOT-ASSESSED","applied_use_claim":"WITHHELD","independent_unit":"one model execution; repeated cells dependent","inference":"descriptive; no p-values or generalization"}}


def build_manifest(plan_pin):
    _,m=parents()
    return {**m,"protocol":PROTOCOL,"plan_sha256":plan_pin,"total_execution_seconds":3600}


def load_plan(raw,pin):
    require(hex_digest(pin) and old.digest(raw)==pin and raw==old.encoded(build()),"registered plan mismatch")
    return old.strict_json(raw)


def load_manifest(raw,pin,plan_pin):
    require(hex_digest(pin) and old.digest(raw)==pin and raw==old.encoded(build_manifest(plan_pin)),"registered manifest mismatch")
    return old.strict_json(raw)


score_response=prior.score_response


def summarize(plan,responses):
    require(set(responses)<=set(range(N)),"unknown response")
    rows=[]
    for req in plan["requests"]:
        raw=responses.get(req["sequence"])
        row={k:v for k,v in req.items() if k not in ("wire","gold")}
        row["decision_denominator"]=len(req["gold"])
        if raw is None:
            row.update(status="MISSING",format_valid=None,correct=None,decisions=None,server_reported_usage=None,response_sha256=None,finish_reason=None)
        else:
            s=score_response(raw,req); correct=s.pop("correct")
            row.update(s,status="OBSERVED",correct=sum(correct),response_sha256=old.digest(raw))
        rows.append(row)
    return {"protocol":PROTOCOL,"planned_batches":N,"observed_batches":len(responses),"evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE","inference":"NOT-ASSESSABLE","limits":plan["limits"],"rows":rows,"comparison":analysis.summarize(rows,plan)}


def run(args):
    plan_raw, manifest_raw = args.plan.read_bytes(), args.manifest.read_bytes()
    plan = load_plan(plan_raw, args.plan_pin)
    m = load_manifest(manifest_raw, args.manifest_pin, args.plan_pin)
    verify_runtime(m, args.model, args.server)
    out = args.output
    out.mkdir(exist_ok=False)
    (out / "plan.json").write_bytes(plan_raw)
    (out / "runtime-manifest.json").write_bytes(manifest_raw)
    for i, req in enumerate(plan["requests"]):
        (out / f"{i:03d}-wire.json").write_bytes(old.encoded(req["wire"]))
    started = time.monotonic()
    start = {"protocol": PROTOCOL, "plan_sha256": args.plan_pin, "manifest_sha256": args.manifest_pin,
             "wrapper_sha256": old.file_digest(Path(__file__)), "started_utc": utc(),
             "platform": platform.system(), "machine": platform.machine(), "python": platform.python_version(),
             "logical_cpus": os.cpu_count(), "memory_bytes": memory_bytes(),
             "model_sha256": m["model_sha256"], "server_sha256": m["server_sha256"],
             "runtime_dependencies": m["runtime_dependencies"]}
    old.write(out / "start.json", start)
    deadline = started + m["total_execution_seconds"]
    proc, attempts = None, []
    stage, error = "STARTUP", None
    def interrupted(_signum, _frame):
        raise KeyboardInterrupt
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with socket.socket() as s:
            s.bind((HOST, PORT))
        with (out / "server-local.log").open("xb") as log:
            proc = subprocess.Popen([str(args.server.resolve()), "--model", str(args.model.resolve()), *m["server_args"]],
                cwd=args.server.resolve().parent, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LD_LIBRARY_PATH": str(args.server.resolve().parent)},
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            stage = "READINESS"
            ready = min(deadline, started + m["ready_seconds"])
            probe = 0
            while True:
                remaining(ready)
                if proc.poll() is not None:
                    raise Failure("SERVER_EXIT")
                try:
                    code, raw = http("GET", "/health", None, min(ready, time.monotonic()+2), out / f"health-{probe:05d}.json")
                    if code == 200 and old.strict_json(raw).get("status") == "ok":
                        break
                except (OSError, http_client.HTTPException, ValueError, Failure):
                    pass
                probe += 1
                time.sleep(min(.5, remaining(ready)))
            stage = "MODEL_ENDPOINT"
            code, raw = http("GET", "/v1/models", None, min(deadline, time.monotonic()+5), out / "models.json")
            if code != 200 or not any(x.get("id") == plan["requests"][0]["wire"]["model"] for x in old.strict_json(raw).get("data", [])):
                raise Failure("MODEL_ENDPOINT")
            stage = "REQUEST"
            for i, req in enumerate(plan["requests"]):
                remaining(deadline)
                if proc.poll() is not None:
                    raise Failure("SERVER_EXIT")
                path = out / f"{i:03d}-response.json"
                a = {"sequence": i, "arm": req["arm"], "task": req["task"], "wire_sha256": req["wire_sha256"], "started_utc": utc(), "http_status": None, "state": "FAILED", "failure_message": None}
                t = time.monotonic_ns()
                try:
                    code, raw = http("POST", "/v1/chat/completions", old.encoded(req["wire"]), min(deadline, time.monotonic()+m["request_timeout_seconds"]), path)
                    a["http_status"] = code
                    if code != 200:
                        raise Failure("HTTP_STATUS")
                    try:
                        score_response(raw, req)
                    except Exception:
                        raise Failure("ENVELOPE") from None
                    a["state"] = "OBSERVED"
                except BaseException as exc:
                    a["failure_message"] = failure_code(exc)
                    raise
                finally:
                    a.update(ended_utc=utc(), elapsed_ns=time.monotonic_ns()-t, response=artifact(path))
                    attempts.append(a)
                    old.write(out / f"{i:03d}-attempt.json", a)
    except BaseException as exc:
        error = failure_code(exc)
    finally:
        try:
            stop(proc)
        finally:
            signal.signal(signal.SIGTERM, previous)
    end = {"run_status": "COMPLETE" if error is None else "STOPPED", "failure_stage": stage if error else None,
           "failure_message": error, "ended_utc": utc(), "elapsed_seconds": time.monotonic()-started,
           "attempts": attempts, "artifacts": {p.name: artifact(p) for p in sorted(out.iterdir())}}
    old.write(out / "end.json", end)
    report = replay(out, args.plan_pin, args.manifest_pin)
    old.write(out / "summary.json", report)
    return 0 if error is None and report["observed_batches"] == N else 2


def memory_bytes():
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def replay(out, plan_pin, manifest_pin, omitted=()):
    plan = load_plan((out / "plan.json").read_bytes(), plan_pin)
    m = load_manifest((out / "runtime-manifest.json").read_bytes(), manifest_pin, plan_pin)
    start = old.strict_json((out / "start.json").read_bytes())
    end = old.strict_json((out / "end.json").read_bytes())
    require(start["protocol"] == PROTOCOL and start["plan_sha256"] == plan_pin and start["manifest_sha256"] == manifest_pin, "start pins")
    require(start["wrapper_sha256"] == old.file_digest(Path(__file__)), "wrapper pin")
    require(all(start[k] == m[k] for k in ("model_sha256", "server_sha256", "runtime_dependencies")), "runtime record")
    files = end["artifacts"]
    omitted_set = set(omitted)
    require(len(omitted_set) == len(omitted) and all(name in files and (name in {"server-local.log", "models.json"} or re.fullmatch(r"health-[0-9]{5}\.json", name)) for name in omitted_set), "omitted artifact scope")
    require(set(files) - omitted_set == {p.name for p in out.iterdir()} - {"end.json", "summary.json"}, "artifact census")
    for name, expected in files.items():
        require(Path(name).name == name and type(expected) is dict and hex_digest(expected.get("sha256")) and type(expected.get("bytes")) is int and expected["bytes"] >= 0, "artifact metadata")
        if name not in omitted_set:
            require(artifact(out / name) == expected, "artifact digest")
    responses = {}
    attempts = end["attempts"]
    require(len(attempts) <= N, "attempt census")
    for i, req in enumerate(plan["requests"]):
        require((out / f"{i:03d}-wire.json").read_bytes() == old.encoded(req["wire"]), "wire replay")
        response = out / f"{i:03d}-response.json"
        attempt = out / f"{i:03d}-attempt.json"
        if i >= len(attempts):
            require(not response.exists() and not attempt.exists(), "unregistered attempt")
            continue
        a = attempts[i]
        require(old.strict_json(attempt.read_bytes()) == a and a["sequence"] == i and a["arm"] == req["arm"] and a["task"] == req["task"] and a["wire_sha256"] == req["wire_sha256"] and a["response"] == artifact(response), "attempt identity")
        if a["state"] == "OBSERVED":
            require(a["http_status"] == 200 and a["failure_message"] is None, "observed status")
            responses[i] = response.read_bytes()
        else:
            require(a["state"] == "FAILED" and i == len(attempts)-1, "failed attempt must stop")
    require((end["run_status"] == "COMPLETE") == (len(responses) == N), "completion census")
    result = summarize(plan, responses)
    result.update(protocol=PROTOCOL, parent_protocol=prior.PROTOCOL, plan_sha256=plan_pin, manifest_sha256=manifest_pin,
                  **{k: end[k] for k in ("run_status", "failure_stage", "failure_message", "ended_utc", "elapsed_seconds", "attempts")}, started_utc=start["started_utc"])
    result.update(omitted_artifacts=sorted(omitted_set), artifact_verification="PARTIAL-ORIGINALS-NOT-VERIFIED" if omitted_set else "ALL-LISTED-DIGESTS-MATCH")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    for key in ("plan", "manifest"):
        prepare.add_argument("--"+key, type=Path, required=True)
    for cmd in ("run", "replay"):
        p = sub.add_parser(cmd)
        p.add_argument("--output", type=Path, required=True)
        p.add_argument("--plan-pin", required=True)
        p.add_argument("--manifest-pin", required=True)
        if cmd == "run":
            for key in ("plan", "manifest", "model", "server"):
                p.add_argument("--"+key, type=Path, required=True)
        else:
            p.add_argument("--omit", action="append", default=[])
    args = parser.parse_args()
    if args.command == "prepare":
        plan = build()
        old.write(args.plan, plan)
        pin = old.file_digest(args.plan)
        old.write(args.manifest, build_manifest(pin))
        print(json.dumps({"plan_sha256": pin, "manifest_sha256": old.file_digest(args.manifest)}))
        return 0
    if args.command == "run":
        return run(args)
    print(json.dumps(replay(args.output, args.plan_pin, args.manifest_pin, args.omit), ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
