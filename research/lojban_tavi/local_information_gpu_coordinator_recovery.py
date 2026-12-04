"""Generated-only coordinator/receipt-manager restart, under a live anchor.

The anchor persists exact external state receipts and seals dispatch before
starting a new coordinator process. Reuse the v12 coordinator and all lower
fixture protocols. No caller path, payload, production switch, reboot or
anchor restart claim. Unknown outcomes are never adopted or retried.
"""
import json
import multiprocessing as mp
import os
from pathlib import Path
import tempfile
import time

from . import local_information_gpu_supervisor_restart as previous

prior = previous.prior
old = previous.old
d = previous.d
require = previous.require
CAP = 256*1024
MAX_CALLS = 6
WALL = 145
STATE_KEYS = {"name","identity","records","chain","ack","calls","deadline",
              "sealed","cleaned","cleanup_attempted","cleanup_allowed"}


def _snapshot(c):
    c._verify()
    return {"name":c.root.name, **{k:getattr(c,k) for k in STATE_KEYS-{"name"}}}


def _restore(parent, state, deadline):
    """Private reconstruction from a cooperating anchor's exact receipt."""
    require(set(state)==STATE_KEYS,"coordinator state schema")
    name=state["name"]
    require(type(name) is str and Path(name).name==name
            and name.startswith("e1-restart-coordinator-") and len(name)<=80,
            "generated coordinator name")
    root=parent/name
    require(prior._directory(root)==state["identity"],"coordinator directory pin")
    require(type(state["calls"]) is int and 1<=state["calls"]<=previous.MAX_DISPATCH
            and type(state["deadline"]) in (int,float)
            and time.monotonic()<min(deadline,state["deadline"]),
            "coordinator cumulative budget")
    require(all(type(state[k]) is bool for k in ("sealed","cleaned",
                 "cleanup_attempted","cleanup_allowed")), "state flags")
    # Only acknowledged, nonterminal checkpoints are eligible for restoration.
    require(not state["sealed"] and not state["cleaned"]
            and not state["cleanup_attempted"] and state["cleanup_allowed"],
            "clean acknowledgement boundary")
    records=state["records"]
    require(len(records)==2*state["calls"]
            and sorted(records)==[f"receipt-{i:02d}.json" for i in range(len(records))]
            and state["ack"]==f"receipt-{len(records)-1:02d}.json",
            "receipt census")
    c=previous.Coordinator.__new__(previous.Coordinator)
    c.root=root
    c.fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        prior._lock(c.fd)
        for key in STATE_KEYS-{"name"}:
            setattr(c,key,state[key])
        c.closed=False
        c.deadline=min(deadline,c.deadline)
        # Canonical sorted record order, independent of JSON insertion order.
        c.records={n:records[n] for n in sorted(records)}
        raw,pin=c._verify()
        last=None
        for i,(n,(fp,digest)) in enumerate(c.records.items()):
            rec=json.loads(previous._read(c.fd,n,fp,digest))
            require(rec["dispatch"]==i//2+1,"dispatch sequence")
            if i%2==0:
                require(rec["kind"]=="intent" and rec["ack_pin"]==last
                        and rec["action"] in ("create","advance","whole")
                        and rec["reauth_reserved_bytes"]==previous.REAUTH_RESERVE,
                        "intent boundary")
                require((i==0)==(rec["action"]=="create"),"fresh boundary")
            else:
                require(rec["kind"]=="ack" and rec["report"]["terminal"] is False,
                        "ack boundary")
                last=digest
        require(last==pin==c.chain and json.loads(raw)["kind"]=="ack",
                "last acknowledged pin")
        return c
    except BaseException:
        os.close(c.fd)
        raise


def _child(conn,parent,raw,pin,action,deadline):
    c=None
    try:
        require(time.monotonic()<deadline,"anchor deadline")
        if action=="create":
            require(raw is None and pin is None,"fresh create")
            tempfile.tempdir=str(parent)
            c=previous.Coordinator()
            c.deadline=min(c.deadline,deadline)
            result=c.call("create")
        else:
            require(type(raw) is bytes and 0<len(raw)<=CAP and d.digest(raw)==pin,
                    "external anchor pin")
            receipt=json.loads(raw)
            require(d.encoded(receipt)==raw and receipt["kind"]=="ack"
                    and receipt["anchor_identity"]==prior._directory(parent),
                    "external receipt identity")
            c=_restore(parent,receipt["state"],deadline)
            if action=="crash-before":
                os._exit(81)
            if action=="cleanup":
                require(c.call("cleanup")["status"]=="CLEANED" and c.close(),
                        "owned cleanup")
                conn.send({"clean":True})
                return
            require(action in ("advance","whole","crash-after"),"fixed action")
            result=c.call("advance" if action=="crash-after" else action)
            if action=="crash-after":
                require(result["status"]=="ACKNOWLEDGED","inner ack")
                os._exit(82)
        require(result["status"]=="ACKNOWLEDGED","inner acknowledgement")
        conn.send({"state":_snapshot(c),"report":result["report"]})
        # Deliberately exit the coordinator and its receipt manager.
        os._exit(80)
    except (OSError,ValueError,KeyError,TypeError,EOFError):
        conn.send({"refused":True})
    finally:
        if c is not None and not c.closed:
            os.close(c.fd)
        conn.close()


class Anchor:
    """Fresh generated root; external pins retained only by this live anchor."""
    def __init__(self):
        require(os.name=="posix","Linux fixture only")
        self.root=Path(tempfile.mkdtemp(prefix="e1-recovery-anchor-"))
        self.identity=prior._directory(self.root)
        self.fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        prior._lock(self.fd)
        self.records={}
        self.chain=""
        self.ack=None
        self.calls=0
        self.sealed=False
        self.cleaned=False
        self.closed=False
        self.deadline=time.monotonic()+WALL

    def _check(self):
        require(not self.closed and prior._directory(self.root)==self.identity
                ==list(d.directory_identity(os.fstat(self.fd))),"anchor identity")

    def _read(self,name):
        self._check()
        fp,pin=self.records[name]
        fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self.fd)
        try:
            require(old.fingerprint(os.fstat(fd))==fp and 0<fp["size"]<=CAP,
                    "anchor receipt stat")
            raw=os.pread(fd,CAP+1,0)
            require(len(raw)==fp["size"] and d.digest(raw)==pin
                    and old.fingerprint(os.fstat(fd))==fp
                    ==old.fingerprint(os.stat(name,dir_fd=self.fd,follow_symlinks=False)),
                    "anchor receipt continuity")
            return raw,pin
        finally:
            os.close(fd)

    def _append(self,value):
        self._check()
        require(len(self.records)<2*MAX_CALLS,"anchor receipt cap")
        raw=d.encoded({**value,"previous":self.chain,"anchor_identity":self.identity})
        require(0<len(raw)<=CAP,"anchor receipt bytes")
        name=f"anchor-{len(self.records):02d}.json"
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=self.fd)
        try:
            require(os.write(fd,raw)==len(raw),"anchor short write")
            os.fsync(fd)
            fp=old.fingerprint(os.fstat(fd))
        finally:
            os.close(fd)
        os.fsync(self.fd)
        pin=d.digest(raw)
        self.records[name]=(fp,pin)
        require(self._read(name)==(raw,pin),"anchor readback")
        self.chain=pin
        return name

    def _verify(self):
        chain=""
        for n in self.records:
            raw,pin=self._read(n)
            row=json.loads(raw)
            require(d.encoded(row)==raw and row["previous"]==chain
                    and row["anchor_identity"]==self.identity,"anchor chain")
            chain=pin
        require(chain==self.chain,"anchor head")
        expected=set(self.records)
        raw,pin=None,None
        if self.ack is not None:
            raw,pin=self._read(self.ack)
            if not self.cleaned:
                expected.add(json.loads(raw)["state"]["name"])
        names=set()
        with os.scandir(self.fd) as entries:
            for e in entries:
                names.add(e.name)
                require(len(names)<=len(expected),"anchor census cap")
        require(names==expected,"anchor census")
        return raw,pin

    def call(self,action):
        require(action in ("create","advance","whole","cleanup","crash-before","crash-after"),
                "fixed generated action")
        self._check()
        if self.sealed or self.cleaned:
            return {"status":"REFUSED-TERMINAL","credit":0}
        require((action=="create")== (self.ack is None),"create boundary")
        require(self.calls<MAX_CALLS and time.monotonic()<self.deadline,"anchor budget")
        self.sealed=True
        raw,pin=self._verify()
        self.calls+=1
        self._append({"kind":"intent","dispatch":self.calls,"action":action,
                      "ack_pin":pin,"reauth_reserved_bytes":previous.REAUTH_RESERVE})
        ctx=mp.get_context("spawn")
        recv,send=ctx.Pipe(duplex=False)
        p=ctx.Process(target=_child,args=(send,self.root,raw,pin,action,self.deadline))
        p.start()
        send.close()
        end=min(self.deadline,time.monotonic()+2*old.DEADLINE+10)
        result=None
        try:
            if recv.poll(max(0,end-time.monotonic())):
                try:
                    result=recv.recv()
                except EOFError:
                    pass
            p.join(max(0,end-time.monotonic()))
            require(not p.is_alive(),"coordinator timeout")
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
            self._verify()
            return {"status":"CLEANED"}
        if p.exitcode==80 and isinstance(result,dict) and "state" in result:
            require(result["state"]["calls"]==self.calls and result["report"]["terminal"] is False,
                    "ack dispatch binding")
            self.ack=self._append({"kind":"ack","dispatch":self.calls,
                                  "state":result["state"],"report":result["report"]})
            self._verify()
            self.sealed=False
            return {"status":"ACKNOWLEDGED","report":result["report"],"exit":80}
        return {"status":"RECOVERY-BLOCKED","exit":p.exitcode,"credit":0}

    def close(self):
        try:
            require(self.cleaned,"unknown outcome quarantine")
            self._verify()
            for n in self.records:
                self._read(n)
            for n in self.records:
                os.unlink(n,dir_fd=self.fd)
            os.fsync(self.fd)
            os.rmdir(self.root)
            return True
        finally:
            os.close(self.fd)
            self.closed=True


def exercise():
    a=Anchor()
    try:
        require(a.call("create")["status"]=="ACKNOWLEDGED","fresh coordinator")
        one=a.call("advance")
        require(one["report"]["confirmed_bytes"]==4096,"restored coordinator copy")
        two=a.call("whole")
        require(two["report"]["whole_verified_files"]==1,"restored coordinator whole")
        require(a.call("cleanup")["status"]=="CLEANED" and a.close(),"owned cleanup")
    finally:
        if not a.closed:
            os.close(a.fd)  # unknown outcome: preserve, never adopt/delete
            a.closed=True
    return {"schema":"E1-COORDINATOR-RECOVERY-FIXTURE/1","fixture_only":True,
            "coordinator_receipt_manager_restart_verified":True,
            "acknowledged_coordinator_exits":3,"anchor_dispatches":a.calls,
            "confirmed_generated_bytes":4096,"whole_verified_generated_files":1,
            "copy_logical_io":two["report"]["copy_logical_io"],
            "whole_hash_logical_io":two["report"]["whole_hash_logical_io"],
            "reauth_reserved_bytes":a.calls*previous.REAUTH_RESERVE,
            "owned_cleanup_confirmed":True,"anchor_restart_verified":False,
            "power_loss_verified":False,"arbitrary_kill_verified":False,
            "live_executor_implemented":False,"actual_runtime_placement_credit":0,
            "live_transfer_authorized":False,"gpu_startup_count":0,"evaluation_posts":0}


if __name__=="__main__":
    import sys
    require(len(sys.argv)==1,"no caller arguments")
    print(d.encoded(exercise()).decode(),end="")
