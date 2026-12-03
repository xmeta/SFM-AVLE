"""E1 GET-only diagnostic adapter, draft: actual launch is hard-disabled.

Offline tests exercise the controller with an injected synthetic adapter.
No CLI or public entry point can enable actual model startup in this revision.
"""
from contextlib import contextmanager
import errno
import csv
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import socket
import signal
import subprocess
import time

from . import local_information_gpu_environment as env

LIVE_EXECUTION_READY = False
HOST = "127.0.0.1"
ALLOWED_GET = ("/health", "/v1/models")
MAX_BODY = 65536


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()


def record(raw):
    return {"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}


def save(path, obj):
    with path.open("xb") as f:
        f.write(encoded(obj))


def error(stage, exc):
    n=getattr(exc,"errno",None)
    return {"stage":stage,"type":type(exc).__name__,"errno":n,"errno_name":errno.errorcode.get(n)}


def remaining(deadline, clock):
    t=deadline-clock()
    require(math.isfinite(t) and t>0,"deadline")
    return t


def port_of(manifest):
    args=manifest["server_args"]
    require(args.count("--host")==args.count("--port")==args.count("--alias")==1,"endpoint flags")
    require(args[args.index("--host")+1]==HOST and args[args.index("--alias")+1]==env.ALIAS,"endpoint identity")
    port=int(args[args.index("--port")+1])
    require(1024<=port<=65535,"port")
    return port


def listener_inodes(port, proc=Path("/proc")):
    """All TCP listeners at this port, including IPv6/wildcard conflicts."""
    result=set()
    for name in ("tcp","tcp6"):
        with (proc/"net"/name).open() as f:
            next(f)
            for line in f:
                cols=line.split()
                require(len(cols)>=10,"proc net format")
                if int(cols[1].rsplit(":",1)[1],16)==port and cols[3]=="0A":
                    result.add(cols[9])
    return result


def owned_listener(pid,port,proc=Path("/proc")):
    active=listener_inodes(port,proc)
    owned=set()
    for fd in (proc/str(pid)/"fd").iterdir():
        try:
            target=os.readlink(fd)
        except FileNotFoundError:
            continue
        m=re.fullmatch(r"socket:\[(\d+)\]",target)
        if m:
            owned.add(m[1])
    if not active:
        return "ABSENT"
    return "OWNED" if active<=owned else "CONFLICT"


def read_numeric(path,keys):
    result={}
    for line in path.read_text().splitlines():
        if ":" in line:
            k,v=line.split(":",1)
            if k in keys:
                result[k]=int(v.split()[0])
    return result


class LinuxAdapter:
    """Real WSL/Linux plumbing; launch guarded independently of controller.

    Resource reader is mandatory and must supply contemporaneous host+GPU+
    WSL measurements, including device/placement identity. No invented values.
    """
    def __init__(self,manifest,model,server,library_dir,resource_reader=None):
        self.manifest=manifest
        self.model=Path(model)
        self.server=Path(server)
        self.library_dir=Path(library_dir)
        self.resource_reader=resource_reader or (lambda: read_host_resources(self.model))
        self.port=port_of(manifest)
        self.process=None
        self.log=None
        self.probe_index=0

    def verify(self):
        from .local_information_gpu_runtime import verify_identity
        return verify_identity(self.manifest,self.model,self.server,self.library_dir)

    def clock(self):
        return time.monotonic()

    def sleep(self,seconds):
        time.sleep(seconds)

    def resources(self):
        # Host/VRAM readings are supplied by a separately validated reader.
        # Independently read WSL memory and owned RSS only; no other process data.
        data=dict(self.resource_reader())
        mem=read_numeric(Path("/proc/meminfo"),{"MemAvailable"})
        data["wsl_available_mib"]=mem["MemAvailable"]//1024
        for resource in ("cpu","io","memory"):
            line=Path("/proc/pressure",resource).read_text().splitlines()[0]
            m=re.search(r"avg10=([0-9.]+)",line)
            require(m is not None,"missing PSI")
            data[resource+"_psi_avg10_percent"]=float(m.group(1))
        if self.process is not None and self.process.poll() is None:
            rss=read_numeric(Path("/proc")/str(self.process.pid)/"status",{"VmRSS","VmSwap"})
            data["owned_rss_kib"]=rss.get("VmRSS")
            data["owned_swap_kib"]=rss.get("VmSwap")
        return data

    def prebind(self):
        require(not listener_inodes(self.port),"existing listener")
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind((HOST,self.port))

    def spawn(self,register,log_path,deadline):
        require(LIVE_EXECUTION_READY,"live startup disabled")
        require(self.process is None,"adapter already owns a process")
        remaining(deadline,self.clock)
        self.log=log_path.open("xb")
        self.probe_index=0
        try:
            from .local_information_gpu_runtime import process_environment
            p=subprocess.Popen([str(self.server),"--model",str(self.model),*self.manifest["server_args"]],
                cwd=self.server.parent,env=process_environment(self.library_dir),
                stdin=subprocess.DEVNULL,stdout=self.log,stderr=subprocess.STDOUT)
            # Ownership is registered immediately, before any fallible probes.
            self.process=p
            register(p)
        except BaseException:
            if self.process is None:
                self.log.close()
                self.log=None
            raise

    def alive(self,p):
        return p is self.process and p.poll() is None

    def ownership(self,p):
        require(self.alive(p),"owned process exited")
        return owned_listener(p.pid,self.port)

    def get(self,p,path,deadline):
        require(path in ALLOWED_GET,"GET allowlist")
        require(self.ownership(p)=="OWNED","listener not owned")
        timeout=min(2,remaining(deadline,self.clock))
        conn=http.client.HTTPConnection(HOST,self.port,timeout=timeout)
        def expired(_signum,_frame):
            raise TimeoutError("GET deadline")
        require(os.name=="posix" and signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),"absolute timer unavailable")
        previous=signal.signal(signal.SIGALRM,expired)
        try:
            signal.setitimer(signal.ITIMER_REAL,timeout)
            conn.request("GET",path)
            response=conn.getresponse()
            require(self.log is not None,"private original directory missing")
            filename=("health-%05d.json"%self.probe_index if path=="/health" else "models.json")
            self.probe_index+=1
            raw_path=Path(self.log.name).parent/filename
            size=0
            with raw_path.open("xb") as f:
                while True:
                    chunk=response.read1(min(8192,MAX_BODY+1-size))
                    if not chunk:
                        break
                    f.write(chunk)
                    size+=len(chunk)
                    require(size<=MAX_BODY,"response bound")
                    remaining(deadline,self.clock)
            require(response.length in (None,0),"incomplete body")
            raw=raw_path.read_bytes()
            obj=json.loads(raw)
            require(type(obj) is dict,"response object")
            require(self.ownership(p)=="OWNED","listener changed")
            remaining(deadline,self.clock)
            return response.status,obj
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
            signal.signal(signal.SIGALRM,previous)
            conn.close()

    def full_offload(self,p,log_path):
        require(self.alive(p),"owned process exited")
        # Local-only bounded tail. Exact marker is a candidate; runtime review
        # must verify semantics for the pinned backend before live activation.
        with log_path.open("rb") as f:
            f.seek(max(0,log_path.stat().st_size-262144))
            data=f.read(262144)
        matches=re.findall(rb"offloaded\s+(\d+)/(\d+)\s+layers to GPU",data)
        return bool(matches and int(matches[-1][0])==int(matches[-1][1])>0)

    def cleanup(self,p,deadline):
        require(p is self.process,"refuse non-owned cleanup")
        try:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=min(5,remaining(deadline,self.clock)))
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=remaining(deadline,self.clock))
            return p.poll() is not None and not listener_inodes(self.port)
        finally:
            if self.log is not None:
                self.log.close()
                self.log=None
            self.process=None


def read_host_resources(model):
    """Bounded WSL read-only probes; no server, no GPU context, no config change."""
    def run(argv):
        r=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,text=True,
                         timeout=4,check=False)
        require(r.returncode==0,"resource probe failed")
        return r.stdout.strip()
    started=time.monotonic()
    gpu=run(["/usr/lib/wsl/lib/nvidia-smi","--query-gpu=name,memory.total,memory.free,compute_cap",
             "--format=csv,noheader,nounits"])
    rows=list(csv.reader(gpu.splitlines(),skipinitialspace=True))
    require(len(rows)==1 and len(rows[0])==4,"single GPU identity required")
    name,total,free,cap=rows[0]
    host=run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
              "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"])
    fs=run(["findmnt","-n","-o","FSTYPE","-T",str(model)])
    return {"gpu_name":name.strip(),"vram_total_mib":int(total),"vram_free_mib":int(free),
            "compute_capability":cap.strip(),"host_available_mib":int(host)//1024,
            "dxg_present":Path("/dev/dxg").exists(),"model_filesystem":fs,
            "resource_probe_elapsed_seconds":time.monotonic()-started}


def _sample(adapter,baseline=None):
    # Persist only known numeric/identity fields, never arbitrary reader output.
    data=adapter.resources()
    fields=("vram_total_mib","vram_free_mib","wsl_available_mib","host_available_mib",
            "gpu_name","compute_capability","dxg_present","model_filesystem","owned_rss_kib","owned_swap_kib",
            "cpu_psi_avg10_percent","io_psi_avg10_percent","memory_psi_avg10_percent",
            "resource_probe_elapsed_seconds")
    data={k:data[k] for k in fields if k in data}
    assessment=env.assess_resources(data,baseline)
    return data,assessment


def _controller(manifest,output,adapter,*,synthetic):
    """Internal finite controller; synthetic testing is not hardware evidence."""
    require(synthetic or LIVE_EXECUTION_READY,"live startup disabled")
    output=Path(output)
    output.mkdir(exist_ok=False)
    save(output/"contract.json",{"manifest_sha256":record(encoded(manifest))["sha256"],
          "attempts":env.ATTEMPTS,"deadline_seconds":env.READY_DEADLINE_SECONDS,
          "cleanup_seconds":env.CLEANUP_SECONDS,"evaluation_posts":0,"synthetic":synthetic})
    trials=[]
    for i in range(env.ATTEMPTS):
        directory=output/f"trial-{i+1}"
        directory.mkdir()
        log=directory/"server-local.log"
        p=None
        row={"trial":i+1,"status":"STARTUP-ERROR","ready_seconds":None,"evaluation_posts":0,
             "cleanup":"NOT-STARTED","alias":None,"full_offload_verified":False,"http":[],"samples":[]}
        stage="verify"
        def register(handle):
            nonlocal p
            require(p is None and handle is not None,"duplicate ownership")
            p=handle
        try:
            # Static verifier runs on each trial, before any spawn.
            verification=adapter.verify()
            require(isinstance(verification,dict) and (synthetic or verification.get("status")=="STATIC-IDENTITY-VERIFIED"),"runtime identity missing")
            stage="resources-before"
            base,assessment=_sample(adapter)
            row["baseline"]=base
            if assessment["status"]!="RESOURCE-PREFLIGHT-PASS":
                row.update(status="RESOURCE-STOP",resource_reasons=assessment["reasons"])
            else:
                stage="bind"
                adapter.prebind()
                start=adapter.clock()
                deadline=start+env.READY_DEADLINE_SECONDS
                stage="spawn"
                adapter.spawn(register,log,deadline)
                require(p is not None,"ownership registration absent")
                row["status"]="TIMEOUT"
                for _ in range(env.READY_DEADLINE_SECONDS//env.POLL_SECONDS+1):
                    if not 0<=adapter.clock()-start<env.READY_DEADLINE_SECONDS:
                        break
                    stage="resources-running"
                    sample,assessment=_sample(adapter,base)
                    sample["elapsed_seconds"]=adapter.clock()-start
                    row["samples"].append(sample)
                    if assessment["status"]!="RESOURCE-PREFLIGHT-PASS":
                        row.update(status="RESOURCE-STOP",resource_reasons=assessment["reasons"])
                        break
                    if adapter.clock()>=deadline:
                        break
                    stage="ownership"
                    require(adapter.alive(p),"owned process exited")
                    ownership=adapter.ownership(p)
                    require(ownership in ("ABSENT","OWNED"),"port conflict or unknown ownership")
                    if ownership=="OWNED":
                        stage="health"
                        row["http"].append(["GET","/health"])
                        code,body=adapter.get(p,"/health",deadline)
                        row.setdefault("http_statuses",[]).append(code)
                        if code==200 and body=={"status":"ok"}:
                            stage="models"
                            row["http"].append(["GET","/v1/models"])
                            code,body=adapter.get(p,"/v1/models",deadline)
                            row["http_statuses"].append(code)
                            require(code==200 and isinstance(body,dict) and isinstance(body.get("data"),list)
                                    and any(isinstance(x,dict) and x.get("id")==env.ALIAS for x in body["data"]),"alias mismatch")
                            stage="offload"
                            require(adapter.full_offload(p,log) is True,"full offload not verified")
                            stage="resources-ready"
                            sample,assessment=_sample(adapter,base)
                            sample["elapsed_seconds"]=adapter.clock()-start
                            row["samples"].append(sample)
                            if assessment["status"]!="RESOURCE-PREFLIGHT-PASS":
                                row.update(status="RESOURCE-STOP",resource_reasons=assessment["reasons"])
                                break
                            elapsed=adapter.clock()-start
                            require(adapter.alive(p) and adapter.ownership(p)=="OWNED","ownership changed")
                            if 0<=elapsed<=env.READY_DEADLINE_SECONDS:
                                row.update(status="READY",ready_seconds=elapsed,alias=env.ALIAS,full_offload_verified=True)
                            break
                        require(code==503,"unexpected health response")
                    adapter.sleep(min(env.POLL_SECONDS,max(0,deadline-adapter.clock())))
        except BaseException as exc:
            row.update(status="STARTUP-ERROR",ready_seconds=None,error=error(stage,exc))
        finally:
            if p is not None:
                try:
                    ok=adapter.cleanup(p,adapter.clock()+env.CLEANUP_SECONDS) is True
                except Exception as exc:
                    ok=False
                    row["cleanup_error"]=error("cleanup",exc)
                row["cleanup"]="OWNED-EXIT-CONFIRMED" if ok else "UNCONFIRMED"
                if not ok:
                    row.update(status="CLEANUP-ERROR",ready_seconds=None)
            save(directory/"diagnostic.json",row)
            trials.append(row)
        if row["status"]!="READY":
            break
    classification=env.classify_trials(trials)
    summary={"evidence_kind":"SYNTHETIC-ONLY" if synthetic else "E1-GET-ONLY",
             "actual_stability_verified":False,"classification":classification,
             "evaluation_posts":0,"trials":trials}
    save(output/"summary.json",summary)
    files={}
    for path in sorted(output.rglob("*")):
        if path.is_file():
            # Raw logs remain private; inventory metadata only.
            files[path.relative_to(output).as_posix()]=record(path.read_bytes())
    save(output/"inventory.json",files)
    return summary


def synthetic_diagnose(manifest,output,adapter):
    require(not isinstance(adapter,LinuxAdapter),"real adapter forbidden in synthetic mode")
    return _controller(manifest,output,adapter,synthetic=True)


def diagnose(manifest,*,output,adapter=None,approval=None):
    """Hard-denied draft entry point; approval token alone cannot enable it."""
    raise ValueError("E1 live diagnosis not authorized in this revision")
