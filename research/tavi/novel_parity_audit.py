"""Exhaustive matched one-data-bit fault comparison, with parity limitations."""
from dataclasses import asdict
from hashlib import sha256
from itertools import combinations, product
import json

from research.tavi import novel, novel_audit as base, novel_parity as parity

PIN = "f84b2f79579503939d4eb500b8450dea93a9eae9"


def run():
    raw = (base.HERE / "novel_parity_contract.json").read_bytes()
    base.require(base.blob(raw) == PIN, "contract changed")
    c = json.loads(raw)
    for path, digest in c["parents"].items():
        base.require(base.blob((base.ROOT / path).read_bytes()) == digest, "parent changed")
    ctx = json.loads((base.HERE / "novel_contract.json").read_bytes())["context"]
    names = ctx["names"]
    fields = [(a,o,n,s) for a,o,s,n in product(ctx["acts"],ctx["objects"],ctx["polarity"],names)]
    token = {v:k for k,v in ctx["truth"].items()}
    groups = {}
    def session(mode, values, fault_name=None, positions=()):
        key = (mode, len(positions), "check" if positions == (4,) else "data" if len(positions)==1 else "other")
        out = groups.setdefault(key, dict.fromkeys(("sessions","cells","exact_ir","different_ir",
            "truth_changed","rejected_frames","retries","aborts","messages","syllables",
            "ascii_bytes","framing_bytes"),0))
        out["sessions"] += 1
        receiver = novel.Receiver() if mode == "bare" else parity.Receiver()
        installed = {}
        transcript = []
        for f in fields:
            name = f[2]
            if name not in installed:
                correct = values[name]
                bits = list(correct)
                if mode == "protected":
                    bits.append(bool(sum(correct) % 2))
                original = "do " + name + " " + " ".join(token[v] for v in bits)
                changed = list(bits)
                if name == fault_name:
                    for pos in positions:
                        changed[pos] = not changed[pos]
                initial = "do " + name + " " + " ".join(token[v] for v in changed)
                if mode == "bare":
                    receiver.define(initial)
                    transcript.append(initial)
                    installed[name] = tuple(changed[:4])
                else:
                    # Check rejection atomicity directly in a shadow session with
                    # exactly the same earlier accepted declarations.
                    shadow = parity.Receiver()
                    for prev, prior in installed.items():
                        payload = (*prior,bool(sum(prior)%2))
                        base.require(shadow.define("do "+prev+" "+" ".join(token[v] for v in payload))=="ya",
                                     "shadow setup failed")
                    before = shadow.snapshot()
                    observed = shadow.define(initial)
                    reject = name == fault_name and len(positions) % 2 == 1
                    base.require(observed == ("yi" if reject else "ya"), "parity detection mismatch")
                    if reject:
                        base.require(shadow.snapshot()==before,"rejection changed state")
                    frames, ok = parity.transmit(receiver, initial, original)
                    expected_frames = [initial,"yi",original,"ya"] if reject else [initial,"ya"]
                    base.require(frames == expected_frames and ok, "feedback/retry transcript mismatch")
                    transcript.extend(frames)
                    out["rejected_frames"] += int(reject)
                    out["retries"] += int(reject)
                    installed[name] = correct if reject else tuple(changed[:4])
            message = " ".join(f)
            transcript.append(message)
            gold = base.expected(f,values[name],ctx)
            got = asdict(receiver.query(message))
            base.require(got == base.expected(f,installed[name],ctx), "received semantics mismatch")
            base.require(receiver.snapshot()==installed,"dictionary mismatch")
            out["cells"] += 1
            out["exact_ir"] += int(got == gold)
            out["different_ir"] += int(got != gold)
            out["truth_changed"] += int(got["truth"] != gold["truth"])
        for k,v in base.measure(transcript).items():
            out[k] += v
    for masks in product(range(16),repeat=2):
        values = {n:tuple(bool(m & (1<<i)) for i in range(4)) for n,m in zip(names,masks,strict=True)}
        for mode in ("bare","protected"):
            session(mode,values)
        for name in names:
            for bit in range(4):
                for mode in ("bare","protected"):
                    session(mode,values,name,(bit,))
            session("protected",values,name,(4,))
            for pair in combinations(range(5),2):
                session("protected",values,name,pair)
    def expected(s,wrong,truth,retries,frames,syllables,byte_count):
        return {"sessions":s,"cells":s*32,"exact_ir":s*32-wrong,"different_ir":wrong,
                "truth_changed":truth,"rejected_frames":retries,"retries":retries,"aborts":0,
                "messages":s*frames,"syllables":s*syllables,"ascii_bytes":s*byte_count,
                "framing_bytes":s*frames}
    want = {
        ("bare",0,"other"):expected(256,0,0,0,34,188,482),
        ("protected",0,"other"):expected(256,0,0,0,36,192,492),
        ("bare",1,"data"):expected(2048,32768,8192,0,34,188,482),
        ("protected",1,"data"):expected(2048,0,0,2048,38,200,514),
        ("protected",1,"check"):expected(512,0,0,512,38,200,514),
        ("protected",2,"other"):expected(5120,81920,32768,0,36,192,492),
    }
    base.require(groups == want, "independent totals mismatch")
    return {"protocol":c["id"],"contract_sha256":sha256(raw).hexdigest(),
            "results":{"-".join(map(str,k)):v for k,v in groups.items()},
            "feedback_and_retry":"ASSUMED-INTACT","certification_effect":"NONE"}


if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
