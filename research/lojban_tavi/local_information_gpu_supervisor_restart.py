"""Generated-only supervisor restart with an independent receipt authority.

The coordinator owns a fresh private directory and exact receipt pins.
Supervisors are independent processes, each reconstructed from the last
acknowledged state. Unknown outcomes seal the session; no suffix adoption.
This is not coordinator restart, power-loss proof or a live transfer API.
"""
import json
import multiprocessing as mp
import os
from pathlib import Path
import tempfile
import time

from . import local_information_gpu_durable_fixture as prior

old = prior.old
d = prior.d
require = prior.require
CAP = 128*1024
MAX_DISPATCH = 8
WALL = 150
REAUTH_RESERVE = 2*sum(old.SIZES)


def _read(fd, name, fp, pin):
    f = os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    try:
        require(old.fingerprint(os.fstat(f))==fp and 0<fp["size"]<=CAP,
                "receipt identity")
        raw=os.pread(f,CAP+1,0)
        require(len(raw)==fp["size"] and d.digest(raw)==pin
                and old.fingerprint(os.fstat(f))==fp
                ==old.fingerprint(os.stat(name,dir_fd=fd,follow_symlinks=False)),
                "receipt continuity")
        return raw
    finally:
        os.close(f)


def _state(s):
    return {"name":s.root.name,"identity":s.identity,"ticket":s.ticket,
            "pin":s.pin,"records":s.records,"calls":s.calls,
            "reauth_bytes":s.reauth_bytes,"sealed":s.sealed,
            "deadline":s.deadline}


def _reopen(parent,state,deadline):
    require(set(state)=={"name","identity","ticket","pin","records","calls",
        "reauth_bytes","sealed","deadline"}, "supervisor schema")
    name=state["name"]
    require(type(name) is str and Path(name).name==name
            and name.startswith("e1-durable-supervisor-"),"generated supervisor name")
    root=parent/name
    require(prior._directory(root)==state["identity"],"supervisor identity")
    require(type(state["calls"]) is int and 0<state["calls"]<=prior.MAX_CHILDREN
            and type(state["reauth_bytes"]) is int
            and 0<=state["reauth_bytes"]<=prior.MAX_REAUTH
            and type(state["sealed"]) is bool
            and type(state["deadline"]) in (int,float)
            and time.monotonic()<min(deadline,state["deadline"]), "persisted budget")
    records=state["records"]
    require(0<len(records)<=prior.MAX_CHILDREN
            and set(records)=={f"ticket-{i:02d}.json" for i in range(len(records))}
            and state["ticket"]==f"ticket-{len(records)-1:02d}.json",
            "ticket census")
    s=prior.Supervisor.__new__(prior.Supervisor)
    s.root=root
    s.fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        prior._lock(s.fd)
        s.identity=state["identity"]
        s.ticket,s.pin=state["ticket"],state["pin"]
        s.records=records
        s.calls,s.reauth_bytes=state["calls"],state["reauth_bytes"]
        s.finished=False
        s.sealed=state["sealed"]
        s.deadline=min(deadline,state["deadline"])
        raw=s._read(s.ticket,s.pin)
        t=json.loads(raw)
        require(t["terminal"] is s.sealed,"persisted terminal boundary")
        names=set()
        with os.scandir(s.fd) as entries:
            for e in entries:
                names.add(e.name)
                require(len(names)<=len(records)+1,"supervisor census overflow")
        require(names==set(records)|{t["name"]},"supervisor suffix")
        for n,fp in records.items():
            require(old.fingerprint(os.stat(n,dir_fd=s.fd,follow_symlinks=False))==fp,
                    "historical ticket identity")
        return s
    except BaseException:
        os.close(s.fd)
        raise


def _run(conn,parent,raw,pin,action,deadline):
    s=None
    try:
        require(time.monotonic()<deadline,"coordinator deadline")
        if action=="create":
            require(raw is None and pin is None,"fresh only")
            tempfile.tempdir=str(parent)
            s=prior.Supervisor()
            prior._lock(s.fd)
            s.deadline=min(s.deadline,deadline)
            result=s.call("create")
        else:
            require(type(raw) is bytes and len(raw)<=CAP and d.digest(raw)==pin,
                    "external receipt pin")
            receipt=json.loads(raw)
            require(d.encoded(receipt)==raw and receipt["kind"]=="ack"
                    and receipt["parent_identity"]==prior._directory(parent),
                    "receipt authority")
            s=_reopen(parent,receipt["state"],deadline)
            if action=="crash-before-dispatch":
                os._exit(79)
            if action in ("advance","crash-after-commit"):
                result=s.call("advance",old.NAMES[1])
                if action=="crash-after-commit":
                    require("report" in result and not result["report"]["terminal"],
                            "unacknowledged generated commit")
                    os._exit(78)
            elif action=="whole":
                result=s.call("whole",old.NAMES[1])
            elif action=="cleanup":
                result=s.call("cleanup")
                require(result.get("clean") is True and s.close(),"owned cleanup")
                conn.send({"clean":True})
                return
            else:
                raise ValueError("fixed action")
        require("report" in result and result["report"]["terminal"] is False,
                "clean acknowledgement only")
        conn.send({"state":_state(s),"report":result["report"]})
        # Deliberate supervisor process exit, after acknowledgement is sent.
        os._exit(77)
    except (OSError,ValueError,KeyError,TypeError,EOFError):
        conn.send({"refused":True})
    finally:
        if s is not None and not s.finished:
            os.close(s.fd)
        conn.close()


class Coordinator:
    """No caller paths or payload; pins survive the supervisor process."""
    def __init__(self):
        require(os.name=="posix","Linux generated fixture only")
        self.root=Path(tempfile.mkdtemp(prefix="e1-restart-coordinator-"))
        self.identity=prior._directory(self.root)
        self.fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        prior._lock(self.fd)
        self.records={}
        self.chain=""
        self.ack=None
        self.sealed=False
        self.calls=0
        self.deadline=time.monotonic()+WALL
        self.closed=False
        self.cleaned=False
        self.cleanup_attempted=False
        self.cleanup_allowed=False

    def _check(self):
        require(not self.closed and prior._directory(self.root)==self.identity
                ==list(d.directory_identity(os.fstat(self.fd))),"coordinator identity")

    def _append(self,value):
        self._check()
        require(len(self.records)<2*MAX_DISPATCH,"receipt budget")
        value={**value,"previous":self.chain,"parent_identity":self.identity}
        raw=d.encoded(value)
        require(0<len(raw)<=CAP,"receipt byte cap")
        name=f"receipt-{len(self.records):02d}.json"
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,
                   0o600,dir_fd=self.fd)
        try:
            require(os.write(fd,raw)==len(raw),"short receipt")
            os.fsync(fd)
            fp=old.fingerprint(os.fstat(fd))
        finally:
            os.close(fd)
        os.fsync(self.fd)
        pin=d.digest(raw)
        require(_read(self.fd,name,fp,pin)==raw,"receipt readback")
        self.records[name]=(fp,pin)
        self.chain=pin
        return name

    def _verify(self):
        self._check()
        chain=""
        for name,(fp,pin) in self.records.items():
            raw=_read(self.fd,name,fp,pin)
            rec=json.loads(raw)
            require(d.encoded(rec)==raw and rec["previous"]==chain
                    and rec["parent_identity"]==self.identity,"receipt chain")
            chain=pin
        require(chain==self.chain,"receipt head")
        names=set()
        with os.scandir(self.fd) as entries:
            for e in entries:
                names.add(e.name)
                require(len(names)<=len(self.records)+1,"coordinator census overflow")
        expected=set(self.records)
        if self.ack is not None and not self.cleaned:
            fp,pin=self.records[self.ack]
            ack=json.loads(_read(self.fd,self.ack,fp,pin))
            expected.add(ack["state"]["name"])
        require(names==expected,"coordinator census")
        if self.ack is None:
            return None,None
        fp,pin=self.records[self.ack]
        return _read(self.fd,self.ack,fp,pin),pin

    def call(self,action):
        require(action in ("create","advance","whole","cleanup","crash-before-dispatch",
                           "crash-after-commit"),
                "fixed action")
        require(not self.cleaned and (action=="create")== (self.ack is None),"create boundary")
        require(not self.cleanup_attempted,"cleanup is terminal")
        if self.sealed and action!="cleanup":
            return {"status":"REFUSED-TERMINAL","credit":0}
        if action=="cleanup" and not self.cleanup_allowed:
            return {"status":"REFUSED-UNKNOWN-OUTCOME","credit":0}
        require(self.calls<MAX_DISPATCH and time.monotonic()<self.deadline,"dispatch budget")
        # Seal and durably reserve before dispatch, even for cleanup.
        self.sealed=True
        self.cleanup_allowed=False
        raw,pin=self._verify()
        if action=="cleanup":
            self.cleanup_attempted=True
        self.calls+=1
        self._append({"kind":"intent","action":action,"ack_pin":pin,"dispatch":self.calls,
                      "reauth_reserved_bytes":REAUTH_RESERVE})
        ctx=mp.get_context("spawn")
        recv,send=ctx.Pipe(duplex=False)
        p=ctx.Process(target=_run,args=(send,self.root,raw,pin,action,self.deadline))
        p.start()
        send.close()
        end=min(self.deadline,time.monotonic()+2*old.DEADLINE+5)
        result=None
        try:
            if recv.poll(max(0,end-time.monotonic())):
                try:
                    result=recv.recv()
                except EOFError:
                    pass
            p.join(max(0,end-time.monotonic()))
            require(not p.is_alive(),"supervisor timeout")
        finally:
            recv.close()
            if p.is_alive():
                p.terminate()
                p.join(2)
                if p.is_alive():
                    p.kill()
                    p.join(2)
        if action=="cleanup" and p.exitcode==0 and result=={"clean":True}:
            self._append({"kind":"cleanup","dispatch":self.calls})
            self.cleaned=True
            return {"status":"CLEANED"}
        if p.exitcode==77 and isinstance(result,dict) and "state" in result:
            self.ack=self._append({"kind":"ack","dispatch":self.calls,
                                  "state":result["state"],"report":result["report"]})
            self.sealed=False
            self.cleanup_allowed=True
            return {"status":"ACKNOWLEDGED","report":result["report"],
                    "supervisor_exit":77,"reauth_bytes":result["state"]["reauth_bytes"]}
        # Only the deliberately injected pre-dispatch exit is known to have
        # performed no fixture operation. Other unknown outcomes stay quarantined.
        self.cleanup_allowed=(action=="crash-before-dispatch" and p.exitcode==79)
        return {"status":"RECOVERY-BLOCKED","supervisor_exit":p.exitcode,"credit":0}

    def close(self):
        try:
            self._verify()
            require(self.cleaned,"cleanup not acknowledged")
            # Only exact receipts after verified child/supervisor cleanup.
            with os.scandir(self.fd) as entries:
                names=set()
                for e in entries:
                    names.add(e.name)
                    require(len(names)<=len(self.records),"quarantined supervisor")
            require(names==set(self.records),"receipt census")
            for n,(fp,pin) in self.records.items():
                _read(self.fd,n,fp,pin)
            for n in self.records:
                os.unlink(n,dir_fd=self.fd)
            os.fsync(self.fd)
            os.rmdir(self.root)
            return True
        finally:
            self.closed=True
            os.close(self.fd)


def exercise():
    c=Coordinator()
    require(c.call("create")["status"]=="ACKNOWLEDGED","create acknowledgement")
    a=c.call("advance")
    require(a["report"]["confirmed_bytes"]==4096,"restart range")
    b=c.call("whole")
    require(b["report"]["whole_verified_files"]==1
            and b["report"]["confirmed_bytes"]==4096,"restart whole")
    fail=c.call("crash-before-dispatch")
    require(fail=={"status":"RECOVERY-BLOCKED","supervisor_exit":79,"credit":0},
            "supervisor crash boundary")
    require(c.call("advance")["status"]=="REFUSED-TERMINAL","no retry")
    # Cleanup may use the last exact acknowledged state, never an unknown suffix.
    require(c.call("cleanup")["status"]=="CLEANED" and c.close(),"owned cleanup")
    return {"schema":"E1-SUPERVISOR-RESTART-FIXTURE/1","fixture_only":True,
            "supervisor_restart_verified":True,"acknowledged_supervisor_exits":3,
            "supervisor_crash_before_dispatch_exit":79,"supervisor_dispatches":c.calls,
            "confirmed_generated_bytes":4096,"whole_verified_generated_files":1,
            "copy_logical_io":b["report"]["copy_logical_io"],
            "whole_hash_logical_io":b["report"]["whole_hash_logical_io"],
            "successful_reauth_bytes_before_crash":b["reauth_bytes"],
            "reauth_dispatch_reserved_bytes":c.calls*REAUTH_RESERVE,
            "crash_new_credit_bytes":0,"terminal_retry_refused":True,
            "owned_cleanup_confirmed":True,"coordinator_restart_verified":False,
            "crash_during_write_verified":False,"power_loss_verified":False,
            "live_executor_implemented":False,"actual_runtime_placement_credit":0,
            "live_transfer_authorized":False,"gpu_startup_count":0,"evaluation_posts":0}


if __name__=="__main__":
    import sys
    require(len(sys.argv)==1,"no caller arguments")
    print(d.encoded(exercise()).decode(),end="")
