"""Prototype source-bound X evidence annex. No score or certification issuance."""
from datetime import date
from hashlib import sha1, sha256
from math import isclose, isfinite, sqrt, prod
from pathlib import Path
import argparse
import json
import re

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "reference/fixtures/x-evidence-annex-contract.json"
BLOB = "e130886adfb6796bc87bdf88593fc995909a2394"
SCHEMA = "X-EVIDENCE-ANNEX/0.1.0"
CHANNELS = {"S-HH": ("HUMAN", "HUMAN"), "S-HA": ("HUMAN", "AI"),
            "S-AH": ("AI", "HUMAN"), "S-AA": ("AI", "AI")}
DIRECTIONS = {"T->A": "text_to_acoustic", "A->T": "acoustic_to_text"}
FORMAL = {"X1": ("neutral_structure_agreement", "semantic_correctness"),
          "X2": ("text_roundtrip", "phonology_roundtrip")}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(raw):
    return sha256(raw).hexdigest()


def blob(raw):
    return sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()


def pairs(items):
    result = {}
    for k,v in items:
        require(k not in result, "duplicate JSON key: "+k)
        result[k] = v
    return result


def nonfinite(v):
    raise ValueError("nonfinite JSON: "+v)


def load(raw):
    require(type(raw) is bytes, "exact input bytes required")
    def finite_float(s):
        v = float(s)
        require(isfinite(v), "nonfinite float")
        return v
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=nonfinite, parse_float=finite_float)


def contract():
    raw = PATH.read_bytes()
    require(blob(raw)==BLOB, "contract changed")
    c = load(raw)
    for path,pin in c["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin, "parent changed: "+path)
    return c


def fields(obj, keys, detail):
    require(type(obj) is dict and set(obj)==set(keys), detail)
    return obj


def text(v, detail):
    require(type(v) is str and v.strip()==v and bool(v) and
            all(ord(ch)>=32 and ord(ch)!=127 for ch in v), detail)
    return v


def identity(v, detail):
    require(text(v,detail)!="UNKNOWN",detail)
    return v


def hash_id(v):
    require(type(v) is str and re.fullmatch("[0-9a-f]{64}",v) is not None,"SHA256")
    return v


def day(v):
    require(type(v) is str and date.fromisoformat(v).isoformat()==v,"ISO evaluation date")
    return v


def q(v):
    require(type(v) in (float,int) and 0<=v<=1,"quality in [0,1]")
    return v


def same_q(actual,expected):
    require(isclose(q(actual),q(expected),rel_tol=1e-12,abs_tol=1e-12),"base quality mismatch")


def same_json(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


# Fields transferred by scored_to_report_input or resolved by
# generate_minimum_report. Non-null base-only values are not source-verified.
CAL_ID_FIELDS = ("canonical_manifest", "budget_registry_id", "budget_registry_path",
                 "certification_gate_policy_id", "certification_gate_policy_path",
                 "ai_certification_benchmark_policy_id", "ai_certification_benchmark_policy_path",
                 "base_canonical_calibration_id", "crosswalk_id")
CAL_HASH_FIELDS = ("canonical_manifest_sha256", "budget_registry_sha256",
                   "certification_gate_policy_sha256", "ai_certification_benchmark_policy_sha256")


def calibration_view(cal, profile):
    require(type(cal) is dict and type(profile) is dict,"calibration objects")
    for key in ("calibration_id","calibration_equivalence_id","mode"):
        require(identity(cal[key],"calibration "+key)==profile[key],"calibration mismatch: "+key)
    require(cal["mode"] in ("CANONICAL","CUSTOM"),"unsupported calibration mode")
    checked = {key:"MATCHED" for key in ("calibration_id","calibration_equivalence_id","mode")}
    for key in (*CAL_ID_FIELDS,*CAL_HASH_FIELDS):
        a,b=cal.get(key),profile.get(key)
        for v in (a,b):
            if v is not None:
                if key in CAL_HASH_FIELDS:
                    hash_id(v)
                else:
                    identity(v,"calibration "+key)
        if b is not None:
            # A declared source identity must survive into the base report.
            require(a is not None and same_json(a,b),"calibration mismatch: "+key)
            checked[key]="MATCHED"
        elif a is not None:
            checked[key]="BASE-ONLY-UNVERIFIED"
        else:
            checked[key]="UNDECLARED"
    a,b=cal.get("deviations",[]),profile.get("deviations",[])
    require(type(a) is list and type(b) is list,"calibration deviations type")
    require(same_json(a,b),"calibration mismatch: deviations")
    require(cal["mode"]!="CANONICAL" or not a,"canonical calibration deviations")
    checked["deviations"]="MATCHED" if "deviations" in cal and "deviations" in profile else "MATCHED-EMPTY-DEFAULT"
    return {"fields":checked,"artifact_resolution":"NOT-VERIFIED",
            "certification_identity":"NOT-VERIFIED"}


def count(v):
    require(type(v) is int and v>=0,"nonnegative integer count")
    return v


def role(value,kind):
    if kind=="HUMAN":
        fields(value,("kind","population_protocol_id","settings_sha256"),"human role fields")
        identity(value["population_protocol_id"],"human population protocol")
    else:
        fields(value,("kind","provider","model","version","version_unknown_reason","family",
                      "settings_sha256"),"AI role fields")
        for key in ("provider","model","family"):
            identity(value[key],"AI "+key)
        if text(value["version"],"AI version")=="UNKNOWN":
            identity(value["version_unknown_reason"],"unknown version reason")
        else:
            require(value["version_unknown_reason"] is None,"known version with unknown reason")
    require(value["kind"]==kind,"channel role mismatch")
    hash_id(value["settings_sha256"])
    return value


def formal_view(base, observations):
    result = {}
    for metric,keys in FORMAL.items():
        source=observations[metric]
        values={key:q(source[key]) for key in keys}
        record=base[metric]
        expected=sqrt(prod(values.values()))
        same_q(record["q"],expected)
        for key,value in values.items():
            alias={"text_roundtrip":"text_to_phonology_to_text_semantic_roundtrip",
                   "phonology_roundtrip":"phonology_to_text_to_phonology_semantic_roundtrip"}.get(key,key)
            for k in {key,alias}:
                if record.get(k) is not None:
                    same_q(record[k],value)
        result[metric]={"components":values,"base_q":record["q"]}
    return result


def validate(base_raw, source_raw, annex_raw):
    c=contract()
    base,source,annex=map(load,(base_raw,source_raw,annex_raw))
    fields(annex,("schema","base_report_sha256","source_input_sha256","slots",
                  "formal_protocol_sha256","formal_gold_sha256","formal_coverage_id",
                  "evidence_status"),"annex fields")
    require(annex["schema"]==SCHEMA,"annex schema")
    require(annex["evidence_status"] in ("SYNTHETIC","DECLARED-UNVERIFIED"),"evidence status")
    require(hash_id(annex["base_report_sha256"])==digest(base_raw),"base report digest")
    require(hash_id(annex["source_input_sha256"])==digest(source_raw),"source input digest")
    for k in ("formal_protocol_sha256","formal_gold_sha256"):
        hash_id(annex[k])
    identity(annex["formal_coverage_id"],"formal coverage")
    sfm=base["sfm_avle"]
    profile=source["profile"]
    require(sfm["version"]=="3.8.0","base version")
    for k in ("profile_id","required_cross_modal_directions","required_empirical_cross_modal_channels"):
        require(same_json(sfm[k],profile[k]),"profile mismatch: "+k)
    identity(sfm["profile_id"],"profile id")
    calibration_checks=calibration_view(sfm["calibration"],profile)
    require(day(sfm["evaluation_date"])==source["evaluation_date"],"date mismatch")
    leu=base["leu"]
    for k in ("language_name","language_version"):
        identity(leu[k],"LEU "+k)
    if "leu" in source:
        require(same_json(source["leu"],leu),"LEU mismatch")
    require(type(sfm["required_cross_modal_directions"]) is list and
            sorted(sfm["required_cross_modal_directions"])==["PHI->T","T->PHI"],
            "required formal directions")
    channels=sfm["required_empirical_cross_modal_channels"]
    require(type(channels) is list and bool(channels) and len(channels)==len(set(channels)) and
            all(k in CHANNELS for k in channels),"required empirical channels")
    require(set(channels)<=set(sfm["required_speech_channels"]) and
            same_json(sfm["required_speech_channels"],profile["required_speech_channels"]),
            "speech coverage mismatch")
    require(set(("X1","X2","X3"))<=set(profile["required_metrics"]),"prototype requires X1/X2/X3")
    metrics=base["modality_interoperability"]
    observations=source["observations"]
    formal=formal_view(metrics,observations)
    raw_cells=observations.get("X3",{}).get("cells",{})
    require(type(raw_cells) is dict and set(raw_cells)==set(channels),"source cell coverage")
    slots=annex["slots"]
    require(type(slots) is dict and set(slots)==set(channels),"slot coverage")
    cells={}
    family={"speaker":set(),"listener":set()}
    unknown=False
    complete=True
    for channel in sorted(channels):
        slot=fields(slots[channel],("acoustic_condition_id","directions"),"slot fields")
        identity(slot["acoustic_condition_id"],"acoustic condition")
        directions=fields(slot["directions"],DIRECTIONS,"slot directions")
        cell=fields(raw_cells[channel],DIRECTIONS.values(),"source cell components")
        rows={}
        for direction,key in DIRECTIONS.items():
            row=fields(directions[direction],("speaker","listener","planned","observed","missing",
                       "failures","benchmark_id","gold_sha256","records_sha256","uncertainty_method",
                       "procedure_sha256"),"direction fields")
            for k,kind in zip(("speaker","listener"),CHANNELS[channel],strict=True):
                system=role(row[k],kind)
                if kind=="AI":
                    family[k].add(system["family"])
                    unknown=unknown or system["version"]=="UNKNOWN"
            n,o,m,f=(count(row[k]) for k in ("planned","observed","missing","failures"))
            require(n>0 and o+m==n and f<=o,"direction denominator")
            identity(row["benchmark_id"],"benchmark")
            for k in ("gold_sha256","records_sha256","procedure_sha256"):
                hash_id(row[k])
            text(row["uncertainty_method"],"uncertainty method")
            # Full-denominator directional fidelity is not defined by this adapter
            # if any trial is missing; null is required, not an imputed zero.
            val=cell[key]
            if m:
                require(val is None,"incomplete direction must have null fidelity")
                complete=False
            else:
                q(val)
            rows[direction]={**row,"evaluation_date":sfm["evaluation_date"],"fidelity":val}
        cells[channel]={"acoustic_condition_id":slot["acoustic_condition_id"],"directions":rows}
    x3=metrics["X3"]
    if complete:
        expected=prod(sqrt(raw_cells[k]["text_to_acoustic"]*raw_cells[k]["acoustic_to_text"])
                      for k in channels)**(1/len(channels))
        same_q(x3["q"],expected)
    else:
        require(x3["q"] is None,"incomplete X3 aggregate must be null")
    # Legacy raw report cells are optional. Only the narrow source-key shape
    # can be reconciled; richer existing data must use a later adapter.
    existing=x3.get("by_speech_channel_population_cell",{})
    require(type(existing) is dict,"legacy cell map type")
    if existing:
        require(set(existing)==set(channels),"legacy cell coverage")
        for channel in channels:
            row=fields(existing[channel],DIRECTIONS.values(),"unsupported legacy cell shape")
            for key,value in row.items():
                target=raw_cells[channel][key]
                if target is None:
                    require(value is None,"legacy incomplete fidelity mismatch")
                else:
                    same_q(value,target)
    for key in ("text_to_acoustic_fidelity","acoustic_to_text_fidelity"):
        require(x3.get(key) is None,"legacy directional aggregate not supported by this adapter")
    counts={k:len(v) for k,v in family.items()
            if any(CHANNELS[ch][i]=="AI" for ch in channels for i,role_name in
                   enumerate(("speaker","listener")) if role_name==k)}
    limited=any(v<3 for v in counts.values())
    coverage="NOT-APPLICABLE" if not counts else (
        "LIMITED-MODEL-COVERAGE" if limited else "DECLARED-FAMILIES-INDEPENDENCE-UNVERIFIED")
    return {"schema":SCHEMA,"contract_blob":BLOB,"role":c["role"],"certification_effect":"NONE",
            "evidence_status":annex["evidence_status"],"provenance":"NOT-VERIFIED",
            "base_report_sha256":digest(base_raw),"source_input_sha256":digest(source_raw),
            "annex_sha256":digest(annex_raw),"profile_id":sfm["profile_id"],
            "calibration":sfm["calibration"],"calibration_checks":calibration_checks,
            "leu":leu,"evaluation_date":sfm["evaluation_date"],
            "intrinsic_formal":{"metrics":formal,"protocol_sha256":annex["formal_protocol_sha256"],
                                "gold_sha256":annex["formal_gold_sha256"],
                                "coverage_id":annex["formal_coverage_id"]},
            "ecosystem":{"status":"COMPLETE" if complete else "INCOMPLETE",
                         "base_x3_q":x3["q"],"cells":cells,"family_counts":counts,
                         "model_coverage":coverage,"unknown_ai_version":unknown},
            "temporal_stability":"NOT-ASSESSED",
            "overlap":{"p3_x3":base.get("diagnostics",{}).get("p3_x3_trial_share_and_correlation"),
                       "x4_policy":metrics.get("X4",{}).get("overlap_exclusion_policy"),
                       "x3_exclusion_sensitivity":"NOT-ASSESSED-BY-ADAPTER"},
            "official_scores":"NO-NEW-SCORE","certification":"NOT-ASSESSED-BY-ADAPTER"}


def render(view):
    """Plain-text display; call only with validate() output."""
    e=view["ecosystem"]
    lines=[f"{SCHEMA} — {view['evidence_status']} / PROVENANCE NOT VERIFIED",
           "Base 3.8.0; no new score or certification",
           f"LEU: {view['leu']['language_name']} / {view['leu']['language_version']}",
           f"Profile: {view['profile_id']} / {view['calibration']['calibration_id']}",
           f"Base report SHA256: {view['base_report_sha256']}",
           "Calibration identity fields: "+str(view["calibration_checks"]["fields"]),
           "Calibration artifact resolution and certification identity: NOT-VERIFIED",
           "Intrinsic formal interoperability"]
    for k,row in view["intrinsic_formal"]["metrics"].items():
        lines.append(f"  {k}: {row['base_q']} / {row['components']}")
    lines.append(f"Ecosystem-dependent empirical interoperability: {e['status']}; X3={e['base_x3_q']}")
    lines.append(f"  {e['model_coverage']}; claimed family counts={e['family_counts']}")
    for channel,cell in e["cells"].items():
        lines.append(f"  {channel} / {cell['acoustic_condition_id']}")
        for direction,row in cell["directions"].items():
            lines.append(f"    {direction} / {row['evaluation_date']}: fidelity={row['fidelity']}; "
                         f"observed={row['observed']}/{row['planned']}; missing={row['missing']}; "
                         f"failures={row['failures']}")
            for k in ("speaker","listener"):
                s=row[k]
                who=(s["population_protocol_id"] if s["kind"]=="HUMAN" else
                     f"{s['provider']} / {s['model']} / {s['version']} / {s['family']}")
                lines.append(f"      {k}: {who}")
                if s["kind"]=="AI" and s["version"]=="UNKNOWN":
                    lines.append(f"        UNKNOWN version: {s['version_unknown_reason']}")
    lines.extend(["Temporal Stability: NOT-ASSESSED",
                  "P3/X3 overlap and X4 policy: see validated view; sensitivity NOT-ASSESSED-BY-ADAPTER"])
    return "\n".join(lines)+"\n"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("base","source","annex"):
        parser.add_argument(key,type=Path)
    parser.add_argument("--text",action="store_true")
    a=parser.parse_args()
    v=validate(*(p.read_bytes() for p in (a.base,a.source,a.annex)))
    print(render(v) if a.text else json.dumps(v,ensure_ascii=False,indent=2),end="\n")


if __name__=="__main__":
    main()
