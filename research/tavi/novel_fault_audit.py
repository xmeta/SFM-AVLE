"""Stratified novelty and propagation of a single valid definition-bit substitution."""
from dataclasses import asdict
from itertools import product
import json
from hashlib import sha256
from pathlib import Path

from research.tavi import novel, novel_audit as base

HERE = base.HERE
ROOT = base.ROOT
PIN = "de0f0ac87237e6c60ef9907670d378a3abe6c157"
KEYS = ("messages", "syllables", "ascii_bytes", "framing_bytes")
# Independent arithmetic: each declaration is 6 syllables/17 bytes,
# short-target queries 5/13, long-target queries 6/15, inline adds 4/12.
PREFIX = {
    1: ((2,11,30,2),(1,9,25,1)),
    2: ((4,22,60,4),(2,18,50,2)),
    4: ((6,32,86,6),(4,36,100,4)),
    8: ((10,52,138,10),(8,72,200,8)),
    16: ((18,100,258,18),(16,152,416,16)),
    32: ((34,188,482,34),(32,304,832,32)),
}
MUTATIONS = {"attempted":294912,"rejected":245760,"accepted_exact":0,
             "accepted_different":49152,"truth_changed":24576}


def verify_parent(report, parent_contract=None, parent_contract_raw=None):
    if parent_contract_raw is None:
        parent_contract_raw = (HERE / "novel_contract.json").read_bytes()
    if parent_contract is None:
        parent_contract = json.loads(parent_contract_raw)
    base.require(report.get("protocol") == parent_contract["id"], "parent protocol")
    base.require(report.get("contract_sha256") == sha256(parent_contract_raw).hexdigest(),
                 "parent contract sha256")
    base.require(report.get("certification_effect") == "NONE", "parent certification effect")
    base.require((report.get("sessions"), report.get("query_pairs"),
                  report.get("matched_per_candidate"),
                  report.get("definition_messages_full_sessions")) == (256,8192,8192,512),
                 "parent census")
    base.require(report.get("reuse_query_perturbations") == MUTATIONS, "parent mutation totals")
    expected = {str(k): {mode:{key:v*256 for key,v in zip(KEYS,values,strict=True)}
                        for mode,values in zip(("reuse","inline"),pair,strict=True)}
                for k,pair in PREFIX.items()}
    base.require(report.get("prefix_cost_totals") == expected, "parent prefix totals")


def run(parent_report, parent_report_sha256=None):
    raw = (HERE / "novel_fault_contract.json").read_bytes()
    base.require(base.blob(raw) == PIN, "fault contract changed")
    c = json.loads(raw)
    for p in c["parent"].values():
        base.require(base.blob((ROOT / p["path"]).read_bytes()) == p["blob"], "parent changed")
    parent_raw = (ROOT / c["parent"]["contract"]["path"]).read_bytes()
    parent = json.loads(parent_raw)
    verify_parent(parent_report, parent, parent_raw)
    if parent_report_sha256 is None:
        parent_report_sha256 = sha256(
            json.dumps(parent_report, sort_keys=True).encode("utf-8")
        ).hexdigest()
    ctx = parent["context"]
    names = ctx["names"]
    # Independent population, never inferred from the candidate implementation.
    fields = [(a,o,n,s) for a,o,s,n in product(ctx["acts"],ctx["objects"],ctx["polarity"],names)]
    bit_token = {v:k for k,v in ctx["truth"].items()}
    def suffix(values):
        return " ".join(bit_token[v] for v in values)
    def declare(receiver,name,values):
        receiver.define("do "+name+" "+suffix(values))
    def tally(out,got,gold):
        out["cells"] += 1
        out["exact_ir"] += int(got == gold)
        out["different_ir"] += int(got != gold)
        out["truth_changed"] += int(got["truth"] != gold["truth"])
    strata = dict.fromkeys(("both_nonconstant","one_nonconstant","neither_nonconstant"),0)
    by_mode = {mode:dict.fromkeys(("cells","exact_ir","different_ir","truth_changed",
                                 "same_name_different_ir","other_name_different_ir",
                                 "later_different_ir"),0) for mode in ("reuse","inline")}
    events = malformed = 0
    for masks in product(range(16),repeat=2):
        k = sum(m not in (0,15) for m in masks)
        strata[("neither_nonconstant","one_nonconstant","both_nonconstant")[k]] += 1
        values = {n:tuple(bool(m & (1<<i)) for i in range(4)) for n,m in zip(names,masks,strict=True)}
        for name, bit in product(names,range(4)):
            events += 1
            bad = tuple(v if i != bit else not v for i,v in enumerate(values[name]))
            receiver = novel.Receiver()
            installed = set()
            corrupted_inline = False
            seen_target = False
            # One malformed declaration at this bit, before the corrected declaration.
            control = novel.Receiver()
            other = next(n for n in names if n != name)
            declare(control,other,values[other])
            before = control.snapshot()
            words = suffix(values[name]).split(" ")
            words[bit] = "za"
            base.reject(lambda:control.define("do "+name+" "+" ".join(words)), "invalid definition bit")
            base.require(control.snapshot() == before, "malformed declaration changed state")
            declare(control,name,values[name])
            base.require(control.snapshot() == values, "corrected declaration failed")
            malformed += 1
            for f in fields:
                n = f[2]
                msg = " ".join(f)
                if n not in installed:
                    declare(receiver,n,bad if n == name else values[n])
                    installed.add(n)
                gold = base.expected(f,values[n],ctx)
                got_reuse = asdict(receiver.query(msg))
                base.require(got_reuse == base.expected(f,bad if n == name else values[n],ctx),
                             "reuse corrupted-message semantics")
                use_bad = n == name and not corrupted_inline
                got_inline = asdict(novel.inline(msg+" "+suffix(bad if use_bad else values[n])))
                base.require(got_inline == base.expected(f,bad if use_bad else values[n],ctx),
                             "inline corrupted-message semantics")
                if use_bad:
                    corrupted_inline = True
                for mode,got in (("reuse",got_reuse),("inline",got_inline)):
                    out = by_mode[mode]
                    tally(out,got,gold)
                    out["same_name_different_ir" if n == name else "other_name_different_ir"] += int(got != gold)
                    out["later_different_ir"] += int(n == name and seen_target and got != gold)
                if n == name:
                    seen_target = True
                base.require(receiver.snapshot() == {n:bad if n == name else values[n] for n in installed},
                             "query changed installed dictionary")
            base.require(corrupted_inline, "inline fault not applied")
    base.require(strata == {"both_nonconstant":196,"one_nonconstant":56,"neither_nonconstant":4},
                 "strata mismatch")
    base.require(events == malformed == 2048, "event denominator")
    expected = {
        "reuse":{"cells":65536,"exact_ir":32768,"different_ir":32768,"truth_changed":8192,
                 "same_name_different_ir":32768,"other_name_different_ir":0,"later_different_ir":30720},
        "inline":{"cells":65536,"exact_ir":63488,"different_ir":2048,"truth_changed":512,
                  "same_name_different_ir":2048,"other_name_different_ir":0,"later_different_ir":0}}
    base.require(by_mode == expected, "fault propagation totals")
    return {"protocol":c["id"],"contract_sha256":sha256(raw).hexdigest(),
            "parent_report_sha256":parent_report_sha256,
            "session_strata":strata,"constant_masks":[0,15],"nonconstant_masks":14,
            "fault_events":events,"malformed_declaration_controls":malformed,
            "fault_propagation":by_mode,"parent_totals_verified":True,
            "certification_effect":"NONE"}


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parent_report",type=Path)
    args = cli.parse_args()
    parent_bytes = args.parent_report.read_bytes()
    print(json.dumps(run(json.loads(parent_bytes), sha256(parent_bytes).hexdigest()),
                     sort_keys=True,indent=2))
