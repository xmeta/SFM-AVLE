import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sfm_avle_ref import x_ecosystem_drift as d
from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.report import generate_minimum_report, scored_to_report_input
from test_x_evidence_annex import fixture, raw


def snapshot(day, value, version="v1", family="SYNTHETIC-listener",
             channels=("S-AA",)):
    base,source,meta=fixture(channels)
    source["evaluation_date"]=day
    source["leu"]=copy.deepcopy(base["leu"])
    for ch,cell in source["observations"]["X3"]["cells"].items():
        for direction,key in d.annex.DIRECTIONS.items():
            cell[key]=value
            row=meta["slots"][ch]["directions"][direction]
            row["failures"]=round(16*(1-value))
            if row["listener"]["kind"]=="AI":
                row["listener"].update(version=version,family=family)
    return source,meta


def triple(source,meta):
    inp=scored_to_report_input(source,score_evaluation(source))
    inp["leu"]=copy.deepcopy(source["leu"])
    base=generate_minimum_report(inp,repo=d.ROOT)
    return bind(base,source,meta)


def bind(base,source,meta):
    br,sr=raw(base),raw(source)
    return br,sr,raw({**meta,"base_report_sha256":d.annex.digest(br),
                      "source_input_sha256":d.annex.digest(sr)})


def manifest(triples,kind=d.TYPES[0]):
    return {"schema":d.SCHEMA,"comparison_type":kind,"measurement_protocol_sha256":"a"*64,
            "snapshots":[{"date":d.annex.load(s)["evaluation_date"],
                          "roles":{ch:{direction:{r:row[r] for r in d.ROLES}
                                       for direction,row in cell["directions"].items()}
                                   for ch,cell in d.annex.load(a)["slots"].items()}}
                         for b,s,a in triples]}


def compare(triples,kind=d.TYPES[0]):
    return d.compare(raw(manifest(triples,kind)),triples)


class XEcosystemDriftTest(unittest.TestCase):
    def test_complete_real_report_path(self):
        snapshots=[triple(*snapshot(day,q,version)) for day,q,version in
                   (("2000-01-01",.25,"v1"),("2000-01-02",.5,"v2"),("2000-01-03",.75,"v3"))]
        v=compare(snapshots)
        self.assertEqual(v["status"],"DESCRIPTIVE-ONLY")
        self.assertEqual(v["comparison_basis"],"DECLARED-SCOPE-ONLY")
        self.assertEqual(v["preregistration"],"NOT-VERIFIED")
        self.assertEqual(v["item_pairing"],"NOT-VERIFIED")
        self.assertEqual(len(v["pair_checks"]),3)
        a=v["diagnostic"]
        self.assertAlmostEqual(a["mean"],.5)
        self.assertAlmostEqual(a["population_variance"],1/24)
        self.assertAlmostEqual(a["last_minus_first"],.5)
        self.assertEqual(a["base_q_series"],[.25,.5,.75])
        self.assertEqual(a["direction_and_cell_series"]["S-AA"]["cell_q"],[.25,.5,.75])
        self.assertEqual(v["snapshots"][0]["source_input_sha256"],d.annex.digest(snapshots[0][1]))

    def test_composition_and_mixed_trajectory(self):
        a=triple(*snapshot("2000-01-01",.25,family="F1"))
        b=triple(*snapshot("2000-01-02",.5,family="F2"))
        c=triple(*snapshot("2000-01-03",.75,family="F1"))
        v=compare([a,b],d.TYPES[1])
        self.assertEqual(v["status"],"DESCRIPTIVE-ONLY")
        self.assertAlmostEqual(v["diagnostic"]["population_variance"],1/64)
        self.assertEqual(compare([a,b])["status"],"NOT-COMPARABLE")
        v=compare([a,b,c],d.TYPES[1])
        self.assertEqual(v["status"],"NOT-COMPARABLE")
        self.assertTrue(any(r["reason"]=="COMPARISON-TYPE-MISMATCH" and
                            r["before"]=="2000-01-01" and r["after"]=="2000-01-03"
                            for r in v["reasons"]))
        self.assertIsNone(v["diagnostic"]["population_variance"])

    def test_fixed_scope_and_direction_identity(self):
        a=triple(*snapshot("2000-01-01",.25))
        source,meta=snapshot("2000-01-02",.5)
        for field,value in (("benchmark_id","DIFFERENT"),("gold_sha256","e"*64),
                            ("procedure_sha256","e"*64),("planned",17)):
            s,m=copy.deepcopy((source,meta))
            row=m["slots"]["S-AA"]["directions"]["T->A"]
            row[field]=value
            if field=="planned":
                row["observed"]=value
            v=compare([a,triple(s,m)])
            self.assertEqual(v["status"],"NOT-COMPARABLE")
            self.assertIsNone(v["diagnostic"]["last_minus_first"])
        m=copy.deepcopy(meta)
        m["slots"]["S-AA"]["directions"]["A->T"]["listener"]["version"]="v2"
        v=compare([a,triple(source,m)])
        self.assertTrue(any(r["reason"]=="DIRECTION-ROLE-IDENTITY-MISMATCH" for r in v["reasons"]))
        m=copy.deepcopy(meta)
        m["slots"]["S-AA"]["directions"]["A->T"]["listener"]["settings_sha256"]="e"*64
        self.assertEqual(compare([a,triple(source,m)])["status"],"DESCRIPTIVE-ONLY")
        s=copy.deepcopy(source)
        s["leu"]["language_version"]="different"
        self.assertEqual(compare([a,triple(s,meta)])["status"],"NOT-COMPARABLE")

    def test_unknown_and_incomplete(self):
        a=triple(*snapshot("2000-01-01",.25))
        s,m=snapshot("2000-01-02",.5)
        unknown=copy.deepcopy(m)
        for row in unknown["slots"]["S-AA"]["directions"].values():
            row["listener"].update(version="UNKNOWN",version_unknown_reason="not disclosed")
        v=compare([a,triple(s,unknown)])
        self.assertEqual(v["status"],"NOT-COMPARABLE")
        self.assertTrue(any(r["reason"]=="UNKNOWN-AI-VERSION" for r in v["reasons"]))
        br,sr,ar=triple(s,m)
        base=d.annex.load(br)
        s["observations"]["X3"]["cells"]["S-AA"]["acoustic_to_text"]=None
        base["modality_interoperability"]["X3"]["q"]=None
        m["slots"]["S-AA"]["directions"]["A->T"].update(observed=12,missing=4)
        v=compare([a,bind(base,s,m)])
        self.assertEqual(v["status"],"INCOMPLETE")
        self.assertEqual(v["diagnostic"]["base_q_series"],[.25,None])
        self.assertIsNone(v["diagnostic"]["population_variance"])
        self.assertIsNone(v["diagnostic"]["direction_and_cell_series"])

    def test_human_and_manifest_binding(self):
        a=triple(*snapshot("2000-01-01",.25,channels=("S-HA",)))
        s,m=snapshot("2000-01-02",.5,channels=("S-HA",))
        b=triple(s,m)
        self.assertEqual(compare([a,b])["status"],"DESCRIPTIVE-ONLY")
        for row in m["slots"]["S-HA"]["directions"].values():
            row["speaker"]["population_protocol_id"]="DIFFERENT"
        v=compare([a,triple(s,m)])
        self.assertTrue(any(r["reason"]=="HUMAN-ROLE-DRIFT" for r in v["reasons"]))
        declared=manifest([a,b])
        declared["snapshots"][1]["roles"]["S-HA"]["directions"]={}
        with self.assertRaisesRegex(ValueError,"declared role mismatch"):
            d.compare(raw(declared),[a,b])
        with self.assertRaisesRegex(ValueError,"increasing dates"):
            compare([b,a])
        with self.assertRaisesRegex(ValueError,"base report digest"):
            compare([(a[0]+b" ",a[1],a[2]),b])

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(d.PATH.read_bytes()+b" ")
            with patch.object(d,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                d.contract()


if __name__=="__main__":
    unittest.main()
