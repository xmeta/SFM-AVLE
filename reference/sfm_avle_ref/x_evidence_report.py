"""rc.4 cross-modal evidence report; structural checks, not certification."""
from math import sqrt, exp, log, fsum
from pathlib import Path
import argparse
import json
import unicodedata

from . import x_evidence_annex as a

ROOT=a.ROOT
PATH=ROOT/"reference/fixtures/x-evidence-report-contract.json"
BLOB="9679e1bc18d34093827c6e829b850ec88c010090"
SCHEMA="X-EVIDENCE-REPORT/0.1.0"
APPS=("REQUIRED","OPTIONAL","N/A")
METRICS=("X1","X2","X3")
REFS=("benchmark","gold","procedure","sampling","resources","repair","records","uncertainty")
require=a.require


def contract():
    raw=PATH.read_bytes()
    require(a.blob(raw)==BLOB,"contract changed")
    c=a.load(raw)
    for path,pin in c["parents"].items():
        require(a.blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    require(Path(a.__file__).resolve()==(ROOT/"reference/sfm_avle_ref/x_evidence_annex.py").resolve(),
            "parent module")
    return c


def safe(value):
    # Prevent control/format characters from altering the rendered condition table.
    if isinstance(value,str):
        require(not any(unicodedata.category(ch) in ("Cc","Cf","Cs","Zl","Zp")
                        for ch in value),"unsafe display string")
    elif isinstance(value,dict):
        for k,v in value.items():
            safe(k)
            safe(v)
    elif isinstance(value,list):
        for v in value:
            safe(v)


def refs(obj,keys):
    a.fields(obj,keys,"artifact reference fields")
    for v in obj.values():
        a.hash_id(v)
    return obj


def equal_q(x,y):
    if x is None or y is None:
        require(x is None and y is None,"base quality mismatch")
    else:
        a.same_q(x,y)


def unique_strings(v):
    require(type(v) is list and all(type(x) is str for x in v) and
            len(v)==len(set(v)),"unique string list")
    return set(v)


def reason_counts(value,n):
    require(type(value) is dict,"reason counts")
    for k,v in value.items():
        a.identity(k,"reason")
        require(a.count(v)>0,"positive reason count")
    require(sum(value.values())==n,"reason count total")


def geometric(values):
    require(bool(values),"empty required aggregate")
    return 0.0 if 0 in values else exp(fsum(log(v) for v in values)/len(values))


def formal(metric,decl,base,app):
    a.fields(decl,("status","evidence_kind","components","refs"),"formal fields")
    status=decl["status"]
    require(decl["evidence_kind"] in ("FORMAL","SYNTHETIC"),"formal evidence kind")
    keys=a.FORMAL[metric]
    values=decl["components"]
    a.fields(values,keys,"formal components")
    for v in values.values():
        if v is not None:
            a.q(v)
    present=sum(v is not None for v in values.values())
    expected=("N/A" if app=="N/A" else "NOT-ASSESSED" if present==0
              else "COMPLETE" if present==2 else "INCOMPLETE")
    require(status==expected,"formal state")
    if app=="N/A":
        require(present==0 and decl["refs"] is None,"N/A formal evidence")
    elif present:
        refs(decl["refs"],("protocol","benchmark_gold","coverage"))
    elif decl["refs"] is not None:
        refs(decl["refs"],("protocol","benchmark_gold","coverage"))
    q=sqrt(values[keys[0]]*values[keys[1]]) if present==2 else None
    # The base scorer may omit an observed optional metric entirely.
    # Do not invent a base q or equate absence of a score with missing evidence.
    if not (app=="OPTIONAL" and status=="COMPLETE" and base["q"] is None):
        equal_q(base["q"],q)
    for key in keys:
        alias={"text_roundtrip":"text_to_phonology_to_text_semantic_roundtrip",
               "phonology_roundtrip":"phonology_to_text_to_phonology_semantic_roundtrip"}.get(key,key)
        for field in {key,alias}:
            if base.get(field) is not None:
                equal_q(base[field],values[key])
    return {**decl,"applicability":app,"base_q":base["q"]}


def direction(row,planned,channel):
    a.fields(row,("speaker","listener","date","evidence_kind","observed","missing",
                  "failures","missing_reasons","failure_reasons","fidelity","refs"),
             "direction record fields")
    require(row["evidence_kind"] in ("EMPIRICAL","SYNTHETIC"),"direction evidence kind")
    a.day(row["date"])
    for k,kind in zip(("speaker","listener"),a.CHANNELS[channel],strict=True):
        a.role(row[k],kind)
    n=a.count(planned)
    o,m,f=(a.count(row[k]) for k in ("observed","missing","failures"))
    require(n>0 and o+m==n and f<=o,"direction denominator")
    reason_counts(row["missing_reasons"],m)
    reason_counts(row["failure_reasons"],f)
    refs(row["refs"],REFS)
    value=row["fidelity"]
    if m:
        require(value is None,"incomplete direction fidelity")
    else:
        a.q(value)
    return {**row,"planned":n,"status":"COMPLETE" if m==0 else
            "NOT-ASSESSED" if o==0 else "INCOMPLETE"}


def validate(base_raw,source_raw,manifest_raw):
    c=contract()
    base,source,m=map(a.load,(base_raw,source_raw,manifest_raw))
    for doc in (base,source,m):
        safe(doc)
    a.fields(m,("schema","base_report_sha256","source_input_sha256"),"binding fields")
    require(m["schema"]==SCHEMA,"schema")
    require(a.hash_id(m["base_report_sha256"])==a.digest(base_raw),"base report digest")
    require(a.hash_id(m["source_input_sha256"])==a.digest(source_raw),"source input digest")
    a.fields(source,("profile","leu","evaluation_date","applicability","formal",
                     "planned_cells","cells"),"source fields")
    sfm=base["sfm_avle"]
    profile=source["profile"]
    require(sfm["version"]=="3.8.0","base version")
    for k in ("profile_id","required_text_channels","required_speech_channels",
              "required_cross_modal_directions","required_empirical_cross_modal_channels"):
        require(a.same_json(sfm[k],profile[k]),"profile mismatch: "+k)
    a.identity(sfm["profile_id"],"profile")
    checks=a.calibration_view(sfm["calibration"],profile)
    require(a.day(source["evaluation_date"])==sfm["evaluation_date"],"evaluation date")
    require(a.same_json(source["leu"],base["leu"]),"LEU mismatch")
    for k in ("language_name","language_version"):
        a.identity(base["leu"][k],"LEU "+k)
    apps=a.fields(source["applicability"],METRICS,"applicability")
    require(all(v in APPS for v in apps.values()),"applicability value")
    required=unique_strings(profile["required_metrics"])
    require({k for k,v in apps.items() if v=="REQUIRED"}==required.intersection(METRICS),
            "required metric mismatch")
    speech=unique_strings(sfm["required_speech_channels"])
    channels=unique_strings(sfm["required_empirical_cross_modal_channels"])
    require(channels<=speech and channels<=set(a.CHANNELS),"required empirical coverage")
    formal_directions=unique_strings(sfm["required_cross_modal_directions"])
    require(formal_directions<= {"T->PHI","PHI->T"},"formal coverage")
    if apps["X2"]=="REQUIRED":
        require(formal_directions=={"T->PHI","PHI->T"},"required formal directions")
    metrics=base["modality_interoperability"]
    f=a.fields(source["formal"],("X1","X2"),"formal metrics")
    intrinsic={k:formal(k,f[k],metrics[k],apps[k]) for k in f}
    plans,records=source["planned_cells"],source["cells"]
    require(type(plans) is dict and type(records) is dict and set(plans)==set(records),
            "planned cell census")
    cells={}
    required_cells=[]
    family_counts={}
    for cell_id,plan in sorted(plans.items()):
        a.identity(cell_id,"cell id")
        a.fields(plan,("applicability","channel","condition_id","speaker_population_id",
                       "listener_population_id","planned","role_identities"),"planned cell fields")
        app,ch=plan["applicability"],plan["channel"]
        require(app in ("REQUIRED","OPTIONAL") and ch in a.CHANNELS,"cell applicability/channel")
        for k in ("condition_id","speaker_population_id","listener_population_id"):
            a.identity(plan[k],k)
        a.fields(plan["planned"],a.DIRECTIONS,"planned directions")
        fixed=a.fields(plan["role_identities"],("speaker","listener"),"planned role identities")
        entry=a.fields(records[cell_id],a.DIRECTIONS,"cell directions")
        rows={d:direction(entry[d],plan["planned"][d],ch) for d in a.DIRECTIONS}
        require(all(row["date"]<=sfm["evaluation_date"] for row in rows.values()),"future observation")
        for role in ("speaker","listener"):
            left,right=(rows[d][role] for d in a.DIRECTIONS)
            require(a.same_json({k:v for k,v in left.items() if k!="settings_sha256"},
                                {k:v for k,v in right.items() if k!="settings_sha256"}),
                    "direction role identity mismatch")
            require(a.same_json(fixed[role],{k:v for k,v in left.items() if k!="settings_sha256"}),
                    "planned role identity mismatch")
            if left["kind"]=="HUMAN":
                require(left["population_protocol_id"]==plan[role+"_population_id"],
                        "human population mismatch")
            else:
                for d in a.DIRECTIONS:
                    key=(app,ch,d,role)
                    family_counts.setdefault(key,set()).add(rows[d][role]["family"])
        require(len({row["evidence_kind"] for row in rows.values()})==1,"mixed cell evidence")
        vals=[row["fidelity"] for row in rows.values()]
        q=sqrt(vals[0]*vals[1]) if None not in vals else None
        cells[cell_id]={**plan,"directions":rows,"cell_q":q,
                        "status":"COMPLETE" if q is not None else
                        "NOT-ASSESSED" if all(row["observed"]==0 for row in rows.values())
                        else "INCOMPLETE"}
        if app=="REQUIRED":
            required_cells.append(cell_id)
    required_channels={cells[k]["channel"] for k in required_cells}
    app=apps["X3"]
    if app=="N/A":
        require(not cells and not channels,"N/A X3 coverage")
    elif app=="OPTIONAL":
        require(not required_cells and not channels,"optional X3 required coverage")
    else:
        require(bool(required_cells) and required_channels==channels,"required X3 cell coverage")
        require(len({cells[k]["directions"]["T->A"]["evidence_kind"] for k in required_cells})==1,
                "mixed required evidence kinds")
    vals=[cells[k]["cell_q"] for k in required_cells]
    aggregate=geometric(vals) if vals and None not in vals else None
    x3=metrics["X3"]
    equal_q(x3["q"],aggregate)
    legacy=x3.get("by_speech_channel_population_cell",{})
    require(type(legacy) is dict,"legacy cell map type")
    if legacy:
        require(set(legacy)==set(cells),"legacy cell coverage")
        for k,entry in legacy.items():
            a.fields(entry,a.DIRECTIONS.values(),"legacy direction fields")
            for d,key in a.DIRECTIONS.items():
                equal_q(entry[key],cells[k]["directions"][d]["fidelity"])
    for key in ("text_to_acoustic_fidelity","acoustic_to_text_fidelity"):
        require(x3.get(key) is None,"legacy directional aggregate not supported")
    if app=="N/A":
        state="N/A"
    else:
        target=required_cells if required_cells else list(cells)
        state=("NOT-ASSESSED" if not target or all(cells[k]["status"]=="NOT-ASSESSED" for k in target)
               else "COMPLETE" if all(cells[k]["status"]=="COMPLETE" for k in target)
               else "INCOMPLETE")
    coverage=[{"applicability":k[0],"channel":k[1],"direction":k[2],"role":k[3],
               "declared_families":sorted(v),"status":"LIMITED-MODEL-COVERAGE" if len(v)<3
               else "INDEPENDENCE-UNVERIFIED"} for k,v in sorted(family_counts.items())]
    diag=base.get("diagnostics",{})
    return {"schema":SCHEMA,"contract_blob":BLOB,"role":c["role"],
            "base_report_sha256":a.digest(base_raw),"source_input_sha256":a.digest(source_raw),
            "binding_sha256":a.digest(manifest_raw),"base_report_ref":"EXACT-INPUT-BYTES",
            "leu":base["leu"],"profile_id":sfm["profile_id"],"calibration":sfm["calibration"],
            "evaluation_date":sfm["evaluation_date"],"intrinsic_formal":intrinsic,
            "ecosystem":{"applicability":app,"status":state,"base_q":x3["q"],
                         "planned_cells":plans,"cells":cells,"model_family_coverage":coverage},
            "temporal_stability":{"status":"NOT-ASSESSED-BY-ADAPTER",
                                  "base_diagnostic":diag.get("temporal_stability")},
            "overlap":{"p3_x3":diag.get("p3_x3_trial_share_and_correlation"),
                       "x3_exclusion_sensitivity":"NOT-ASSESSED-BY-ADAPTER",
                       "x4_policy":metrics.get("X4",{}).get("overlap_exclusion_policy")},
            "validation":{"identity_consistency":"DECLARED-FIELDS-CHECKED",
                          "calibration_checks":checks,"reference_resolution":"NOT-VERIFIED",
                          "provenance":"NOT-VERIFIED"},
            "certification_effect":"NONE","official_scores":"NO-NEW-SCORE"}


def render(view):
    lines=[SCHEMA+" / DECLARED EVIDENCE ONLY / PROVENANCE NOT VERIFIED",
           "Base 3.8.0 / no new score or certification",
           "LEU: "+view["leu"]["language_name"]+" / "+view["leu"]["language_version"],
           "Profile: "+view["profile_id"]+" / "+view["calibration"]["calibration_id"],
           "Base report SHA256: "+view["base_report_sha256"],
           "Intrinsic cross-modal suitability (formal evidence)"]
    for k,v in view["intrinsic_formal"].items():
        lines.append(f"  {k} {v['applicability']} {v['status']} {v['evidence_kind']}: "
                     f"q={v['base_q']}; components={v['components']}")
    e=view["ecosystem"]
    lines.append(f"Current ecosystem interoperability (conditional): {e['applicability']} "
                 f"{e['status']}; base X3={e['base_q']}")
    for k,c in e["cells"].items():
        lines.append(f"  {k} / {c['channel']} / {c['condition_id']} / {c['applicability']} "
                     f"{c['status']}; cell q={c['cell_q']}")
        for d,row in c["directions"].items():
            lines.append(f"    {d} / {row['date']} / {row['evidence_kind']} / {row['status']}; "
                         f"fidelity={row['fidelity']}; observed={row['observed']}/{row['planned']}; "
                         f"missing={row['missing']}; failures={row['failures']}")
            for role in ("speaker","listener"):
                system=row[role]
                who=(system["population_protocol_id"] if system["kind"]=="HUMAN" else
                     " / ".join(system[k] for k in ("provider","model","version","family")))
                lines.append(f"      {role}: {c[role+'_population_id']} / {who}")
                if system["kind"]=="AI" and system["version"]=="UNKNOWN":
                    lines.append("        UNKNOWN version: "+system["version_unknown_reason"])
    lines.extend("  "+str(row) for row in e["model_family_coverage"])
    lines.extend(["Temporal Stability: NOT-ASSESSED-BY-ADAPTER",
                  "P3/X3 overlap and X4 policy: see JSON; sensitivity NOT-ASSESSED-BY-ADAPTER",
                  "Reference resolution and provenance: NOT-VERIFIED"])
    return "\n".join(lines)+"\n"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("base","source","binding"):
        p.add_argument(name,type=Path)
    p.add_argument("--text",action="store_true")
    v=p.parse_args()
    out=validate(*(x.read_bytes() for x in (v.base,v.source,v.binding)))
    print(render(out) if v.text else json.dumps(out,ensure_ascii=False,indent=2),end="\n")


if __name__=="__main__":
    main()
