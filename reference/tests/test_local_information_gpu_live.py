"""Offline E1 controller tests; no model startup or real HTTP."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from research.lojban_tavi import local_information_gpu_live as live

BASE={"vram_total_mib":8192,"vram_free_mib":6000,"wsl_available_mib":5000,
      "host_available_mib":7000,"gpu_name":"NVIDIA GeForce RTX 2070 SUPER",
      "compute_capability":"7.5","dxg_present":True,"model_filesystem":"ext4"}


class Adapter:
    def __init__(self, failure=None):
        self.failure=failure
        self.t=0
        self.started=0
        self.cleaned=0
        self.calls=[]
        self.p=None

    def verify(self):
        if self.failure=="pin":
            raise ValueError("pin")
        return {"verified":True}

    def resources(self):
        return {**BASE,"vram_free_mib":100 if self.p and self.failure=="resources" else 6000}

    def prebind(self):
        if self.failure=="bind":
            raise OSError(98,"busy")

    def clock(self):
        return self.t

    def sleep(self,seconds):
        self.t+=seconds

    def spawn(self,register,log,deadline):
        self.started+=1
        self.p=object()
        register(self.p)
        log.write_bytes(b"private synthetic log")
        if self.failure=="partial":
            raise OSError("partial startup")

    def alive(self,p):
        return p is self.p

    def ownership(self,p):
        return "CONFLICT" if self.failure=="conflict" else "ABSENT" if self.failure=="timeout" else "OWNED"

    def get(self,p,path,deadline):
        self.calls.append(path)
        if path=="/health":
            return 200,{"status":"ok"}
        return 200,{"data":[{"id":"wrong" if self.failure=="alias" else live.env.ALIAS}]}

    def full_offload(self,p,log):
        return self.failure!="offload"

    def cleanup(self,p,deadline):
        assert p is self.p
        self.cleaned+=1
        self.p=None
        return self.failure!="cleanup"


class LiveTest(unittest.TestCase):
    def run_fixture(self,failure=None):
        a=Adapter(failure)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"new"
            result=live.synthetic_diagnose({"synthetic":True},out,a)
            inventory=json.loads((out/"inventory.json").read_bytes())
            for name,m in inventory.items():
                self.assertEqual(m,live.record((out/name).read_bytes()))
            self.assertEqual(result["evidence_kind"],"SYNTHETIC-ONLY")
            self.assertFalse(result["actual_stability_verified"])
            self.assertEqual(result["evaluation_posts"],0)
            with self.assertRaises(FileExistsError):
                live.synthetic_diagnose({},out,a)
            return result,a

    def test_three_ready(self):
        r,a=self.run_fixture()
        self.assertTrue(r["classification"]["criterion_satisfied"])
        self.assertEqual((a.started,a.cleaned),(3,3))
        self.assertEqual(a.calls,["/health","/v1/models"]*3)

    def test_failures_stop_no_retry(self):
        for failure,status,starts in (("pin","STARTUP-ERROR",0),("bind","STARTUP-ERROR",0),
              ("partial","STARTUP-ERROR",1),("resources","RESOURCE-STOP",1),
              ("conflict","STARTUP-ERROR",1),("timeout","TIMEOUT",1),
              ("alias","STARTUP-ERROR",1),("offload","STARTUP-ERROR",1),("cleanup","CLEANUP-ERROR",1)):
            with self.subTest(failure=failure):
                r,a=self.run_fixture(failure)
                self.assertFalse(r["classification"]["criterion_satisfied"])
                self.assertEqual(len(r["trials"]),1)
                self.assertEqual(r["trials"][0]["status"],status)
                self.assertEqual((a.started,a.cleaned),(starts,starts))
                if failure in ("pin","bind","partial","resources","conflict","timeout"):
                    self.assertEqual(a.calls,[])

    def test_hard_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"out"
            with patch.object(live.subprocess,"Popen") as spawn,patch.object(live.http.client,"HTTPConnection") as http:
                with self.assertRaises(ValueError):
                    live.diagnose({},output=out,approval="fake approval")
                self.assertFalse(out.exists())
                adapter=live.LinuxAdapter({"server_args":["--host","127.0.0.1","--port","18082","--alias",live.env.ALIAS]},
                    Path(tmp)/"model",Path(tmp)/"server",Path(tmp),lambda:BASE)
                with self.assertRaises(ValueError):
                    adapter.spawn(lambda p:None,out,adapter.clock()+300)
                with self.assertRaises(ValueError):
                    live.synthetic_diagnose({},out,adapter)
                with self.assertRaises(ValueError):
                    adapter.get(None,"/v1/chat/completions",adapter.clock()+1)
                spawn.assert_not_called()
                http.assert_not_called()

    def test_port_parser_and_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc=Path(tmp)
            (proc/"net").mkdir()
            (proc/"net"/"tcp").write_text("header\n0: 0100007F:46A2 00000000:0000 0A 0:0 0:0 0 0 0 123\n")
            (proc/"net"/"tcp6").write_text("header\n")
            self.assertEqual(live.listener_inodes(18082,proc),{"123"})
            (proc/"42"/"fd").mkdir(parents=True)
            with patch.object(live.os,"readlink",return_value="socket:[123]"):
                (proc/"42"/"fd"/"1").touch()
                self.assertEqual(live.owned_listener(42,18082,proc),"OWNED")
            with patch.object(live.os,"readlink",return_value="socket:[456]"):
                self.assertEqual(live.owned_listener(42,18082,proc),"CONFLICT")


if __name__=="__main__":
    unittest.main()
