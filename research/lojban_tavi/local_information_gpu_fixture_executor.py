"""Actual bounded file-I/O prototype, exclusively for generated fixtures.

No caller-supplied path, payload, inventory, or live transfer switch. The
temporary root and all files are created by this process. An external
supervisor is still needed to bound blocked OS calls. A pause can resume
within the same owned session, not across a process restart. Nothing
here authorizes a live E1 placement or provides physical isolation proof.
"""
import hashlib
import os
from pathlib import Path
import stat
import tempfile
import time
from . import local_information_gpu_digest as d
from . import local_information_gpu_placement_contract as plan

UNIT = plan.UNIT
LIMIT = 2 * UNIT
NAMES = ("fixture-core", "fixture-alias", "fixture-model")
SIZES = (UNIT + 17, 4096, 4096)
DEADLINE = plan.DEADLINE
MAX_RECORDS = 1+2*(sum((n+UNIT-1)//UNIT for n in SIZES)+len(SIZES))
require = d.require


def synthetic_bytes(name):
    require(name in NAMES, "generated fixture name")
    n = SIZES[NAMES.index(name)]
    seed = hashlib.sha256(b"E1 synthetic payload only").digest()
    return (seed * ((n+31)//32))[:n]


def fingerprint(s):
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1
            and s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o600,
            "fixture ownership/mode/link")
    return {k: getattr(s, "st_"+k) for k in
            ("dev","ino","size","mode","uid","nlink","mtime_ns","ctime_ns")}


def inode(fp):
    return (fp["dev"], fp["ino"])


class Fixture:
    """Single process, exclusive fresh root, exact external chain pin.

    The object owns its descriptors and a fixed census. No reopen API.
    Invalid invocations never create an intent. Failure after an intent
    seals the session; the uncommitted range receives no completion credit.
    """
    def __init__(self):
        require(os.name == "posix" and hasattr(os, "pread") and hasattr(os, "pwrite"),
                "Linux fixture required")
        require(sum(SIZES) <= LIMIT, "fixture aggregate bound")
        self.root = Path(tempfile.mkdtemp(prefix="e1-fixture-"))
        self.root_fd = os.open(self.root, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        self.root_identity = d.directory_identity(os.fstat(self.root_fd))
        self.files = {}
        self.records = {}
        self.created = {}
        self.chain = ""
        self.pending = None
        self.terminal = False
        self.closed = False
        self.io = 0
        self.whole_io = 0
        self._sequence = 0
        try:
            for name in NAMES:
                source, target = "src-"+name, "dst-"+name
                payload = synthetic_bytes(name)
                self._create(source, payload)
                self._create(target, b"")
                self.files[name] = {
                    "source": self._stat(source), "target": self._stat(target),
                    "sha256": d.digest(payload), "bytes": len(payload),
                    "confirmed": 0, "whole_verified": False}
            all_inodes = [inode(row[k]) for row in self.files.values() for k in ("source","target")]
            require(len(set(all_inodes)) == len(all_inodes), "distinct fixture inodes")
            self._record("initial", {"schema":"E1-FIXTURE-EXECUTOR/1",
                                    "files": self.files, "fixture_only":True})
        except BaseException:
            self.close()
            raise

    def _root_check(self):
        require(not self.closed, "closed fixture")
        d.reject_ancestor_links(self.root)
        a, b = self.root.lstat(), os.fstat(self.root_fd)
        require(d.directory_identity(a)==d.directory_identity(b)==self.root_identity
                and a.st_uid==b.st_uid==os.geteuid()
                and stat.S_IMODE(a.st_mode)==stat.S_IMODE(b.st_mode)==0o700,
                "fixture root identity")

    def _stat(self, name):
        self._root_check()
        return fingerprint(os.stat(name, dir_fd=self.root_fd, follow_symlinks=False))

    def _create(self, name, payload):
        self._root_check()
        fd = os.open(name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600,
                     dir_fd=self.root_fd)
        try:
            self.created[name]=fingerprint(os.fstat(fd))
            require(os.write(fd, payload)==len(payload), "fixture creation short write")
            os.fsync(fd)
            require(fingerprint(os.fstat(fd))==self._stat(name), "fixture create identity")
        finally:
            os.close(fd)
        os.fsync(self.root_fd)

    def _record(self, kind, value):
        require(self._sequence<MAX_RECORDS,"fixture journal census bound")
        name = f"{self._sequence:03d}-{kind}.json"
        record = {"previous":self.chain, "kind":kind, "value":value}
        d.exclusive_record(self.root_fd, name, record)
        pin = d.digest(d.encoded(record))
        self.records[name] = (pin,self._stat(name))
        self.created[name]=self.records[name][1]
        self.chain = pin
        self._sequence += 1

    def _open(self, name, expected, flags):
        require(self._stat(name)==expected, "fixture stat changed")
        fd = os.open(name, flags|os.O_NOFOLLOW|os.O_NONBLOCK, dir_fd=self.root_fd)
        try:
            require(fingerprint(os.fstat(fd))==expected==self._stat(name),
                    "fixture descriptor changed")
            return fd
        except BaseException:
            os.close(fd)
            raise

    def _verify(self, pin):
        require(not self.terminal and self.pending is None, "terminal fixture")
        require(type(pin) is str and pin==self.chain, "external chain mismatch")
        try:
            self._verify_integrity()
        except BaseException:
            self.terminal=True
            raise

    def _verify_integrity(self):
        self._root_check()
        require(1<=len(self.records)<=MAX_RECORDS and self._sequence==len(self.records),
                "fixture journal census bound")
        expected = set(self.records)|{prefix+name for name in NAMES for prefix in ("src-","dst-")}
        # Bounded enumeration: no unrelated names may be adopted.
        found=set()
        with os.scandir(self.root_fd) as entries:
            for entry in entries:
                found.add(entry.name)
                require(len(found)<=len(expected), "fixture census")
        require(found==expected, "fixture census")
        chain = ""
        journal=[]
        for name,(pin,fp) in self.records.items():
            fd=self._open(name,fp,os.O_RDONLY)
            try:
                require(fp["size"]<=d.MAX_CHECKPOINT_BYTES, "fixture record cap")
                raw=os.pread(fd,d.MAX_CHECKPOINT_BYTES+1,0)
                import json
                rec=json.loads(raw)
                require(len(raw)==fp["size"] and d.encoded(rec)==raw
                        and d.digest(raw)==pin and rec["previous"]==chain
                        and fingerprint(os.fstat(fd))==fp==self._stat(name),
                        "fixture journal integrity")
            finally:
                os.close(fd)
            chain=pin
            journal.append(rec)
        require(chain==self.chain, "fixture journal head")
        self._replay(journal)
        for name,row in self.files.items():
            require(self._stat("src-"+name)==row["source"]
                    and self._stat("dst-"+name)==row["target"]
                    and row["target"]["size"]==row["confirmed"], "fixture source/target continuity")

    def _replay(self, journal):
        """Reconstruct the clean checkpoint from the authenticated ledger."""
        require(bool(journal) and journal[0]["kind"]=="initial","fixture initial record")
        initial=journal[0]["value"]
        require(initial["schema"]=="E1-FIXTURE-EXECUTOR/1" and initial["fixture_only"] is True
                and set(initial["files"])==set(NAMES),"fixture initial binding")
        rows=initial["files"]
        io=whole=0
        pending=None
        for name,row in rows.items():
            require(row["confirmed"]==0 and row["whole_verified"] is False
                    and row["bytes"]==SIZES[NAMES.index(name)]
                    and row["sha256"]==d.digest(synthetic_bytes(name))
                    and row["source"]["size"]==row["bytes"] and row["target"]["size"]==0,
                    "fixture initial census")
        for record in journal[1:]:
            kind,value=record["kind"],record["value"]
            if kind=="intent":
                require(pending is None,"fixture overlapping intent")
                row=rows[value["name"]]
                n=min(UNIT,row["bytes"]-row["confirmed"])
                require(n>0 and value=={"name":value["name"],"offset":row["confirmed"],
                        "bytes":n,"source":row["source"],"target":row["target"],
                        "reserved_logical_io":4*n},"fixture intent replay")
                pending=(kind,value,d.digest(d.encoded(record)))
            elif kind=="commit":
                require(pending is not None and pending[0]=="intent","fixture orphan commit")
                _,intent,pin=pending
                row=rows[intent["name"]]
                n=intent["bytes"]
                after=value["target"]
                require(value["intent"]==pin and value["end"]==row["confirmed"]+n
                        and value["logical_io"]==4*n and after["size"]==value["end"]
                        and all(after[k]==row["target"][k] for k in ("dev","ino","uid","mode","nlink"))
                        and value["range_sha256"]==d.digest(synthetic_bytes(intent["name"])[row["confirmed"]:value["end"]]),
                        "fixture commit replay")
                row["confirmed"]=value["end"]
                row["target"]=after
                io+=4*n
                pending=None
            elif kind=="hash-intent":
                require(pending is None,"fixture overlapping hash")
                row=rows[value["name"]]
                require(row["confirmed"]==row["bytes"] and not row["whole_verified"]
                        and value=={"name":value["name"],"logical_io":2*row["bytes"]},
                        "fixture hash intent replay")
                pending=(kind,value,d.digest(d.encoded(record)))
            elif kind=="whole":
                require(pending is not None and pending[0]=="hash-intent","fixture orphan hash")
                _,intent,pin=pending
                row=rows[intent["name"]]
                require(value=={"name":intent["name"],"sha256":row["sha256"],
                                "logical_io":2*row["bytes"],"intent":pin},
                        "fixture whole replay")
                row["whole_verified"]=True
                whole+=2*row["bytes"]
                pending=None
            else:
                raise ValueError("fixture journal kind")
        require(pending is None and rows==self.files and io==self.io
                and whole==self.whole_io,"fixture replay state")

    def advance(self, expected_chain, name, *, payload_limit=UNIT,
                logical_io_limit=4*UNIT, seconds=DEADLINE, interrupt=False):
        require(name in NAMES and type(interrupt) is bool, "fixture invocation")
        require(type(payload_limit) is int and 0<payload_limit<=UNIT
                and type(logical_io_limit) is int and 0<logical_io_limit<=4*UNIT
                and type(seconds) is int and 0<seconds<=DEADLINE, "fixture budget")
        deadline=time.monotonic()+seconds
        self._verify(expected_chain)
        row=self.files[name]
        at=row["confirmed"]
        n=min(UNIT,row["bytes"]-at)
        require(0<n<=payload_limit and 4*n<=logical_io_limit
                and self.io+4*n<=4*sum(SIZES), "fixture transfer budget")
        # Capacity point is necessary, not sustained I/O or VHD evidence.
        space=os.fstatvfs(self.root_fd)
        require(space.f_bavail*space.f_frsize>=n+UNIT, "fixture capacity")
        require(time.monotonic()<deadline, "fixture deadline")
        source,target="src-"+name,"dst-"+name
        self.pending={"name":name,"offset":at,"bytes":n}
        self.terminal=True
        self._record("intent", {**self.pending,"source":row["source"],"target":row["target"],
                                "reserved_logical_io":4*n})
        s=t=None
        try:
            s=self._open(source,row["source"],os.O_RDONLY)
            t=self._open(target,row["target"],os.O_RDWR)
            require(inode(row["source"])!=inode(row["target"]), "fixture inode independence")
            require(time.monotonic()<deadline, "fixture deadline")
            data=os.pread(s,n,at)
            self.io+=len(data)
            require(len(data)==n, "fixture source short read")
            written=os.pwrite(t,data,at)
            self.io+=written
            require(written==n, "fixture short write")
            os.fsync(t)
            if interrupt:
                return self.report()
            require(time.monotonic()<deadline, "fixture deadline")
            a,b=os.pread(s,n,at),os.pread(t,n,at)
            self.io+=len(a)+len(b)
            after=fingerprint(os.fstat(t))
            require(a==b==data and len(b)==n and after["size"]==at+n
                    and inode(after)==inode(row["target"])
                    and after==self._stat(target)
                    and fingerprint(os.fstat(s))==row["source"]==self._stat(source)
                    and time.monotonic()<deadline, "fixture readback/stat/deadline")
            self._record("commit", {"intent":self.chain,"end":at+n,
                                    "range_sha256":d.digest(b),"target":after,"logical_io":4*n})
            row["target"]=after
            row["confirmed"]=at+n
            self.pending=None
            self.terminal=False
            return self.report()
        finally:
            if s is not None: os.close(s)
            if t is not None: os.close(t)

    def verify_whole(self, expected_chain, name, *, logical_io_limit=4*UNIT,
                     seconds=DEADLINE):
        require(name in NAMES and type(logical_io_limit) is int
                and 0<logical_io_limit<=4*UNIT and type(seconds) is int
                and 0<seconds<=DEADLINE,"fixture hash budget")
        deadline=time.monotonic()+seconds
        self._verify(expected_chain)
        row=self.files[name]
        require(row["confirmed"]==row["bytes"] and not row["whole_verified"]
                and 2*row["bytes"]<=logical_io_limit
                and self.whole_io+2*row["bytes"]<=2*sum(SIZES),"fixture hash phase")
        self.terminal=True
        self._record("hash-intent",{"name":name,"logical_io":2*row["bytes"]})
        hash_intent=self.chain
        hashes=[]
        for prefix,key in (("src-","source"),("dst-","target")):
            fname=prefix+name
            fd=self._open(fname,row[key],os.O_RDONLY)
            try:
                h=hashlib.sha256()
                for at in range(0,row["bytes"],UNIT):
                    require(time.monotonic()<deadline,"fixture hash deadline")
                    n=min(UNIT,row["bytes"]-at)
                    raw=os.pread(fd,n,at)
                    self.whole_io+=len(raw)
                    require(len(raw)==n,"fixture hash short read")
                    h.update(raw)
                require(fingerprint(os.fstat(fd))==row[key]==self._stat(fname),
                        "fixture hash continuity")
                hashes.append(h.hexdigest())
            finally:
                os.close(fd)
        require(hashes==[row["sha256"]]*2 and time.monotonic()<deadline
                and self._stat("src-"+name)==row["source"]
                and self._stat("dst-"+name)==row["target"],
                "fixture whole digest mismatch")
        self._record("whole",{"name":name,"sha256":hashes[0],"logical_io":2*row["bytes"],
                              "intent":hash_intent})
        row["whole_verified"]=True
        self.terminal=False
        return self.report()

    def report(self):
        return {"schema":"E1-FIXTURE-EXECUTOR-RESULT/1","fixture_only":True,
                "chain":self.chain,"confirmed_bytes":sum(x["confirmed"] for x in self.files.values()),
                "whole_verified_files":sum(x["whole_verified"] for x in self.files.values()),
                "fixture_files":len(self.files),"fixture_payload_bytes":sum(SIZES),
                "unconfirmed_reserved_bytes":0 if self.pending is None else self.pending["bytes"],
                "terminal":self.terminal,"copy_logical_io":self.io,"whole_hash_logical_io":self.whole_io,
                "actual_runtime_placement_credit":0,"real_transfer_authorized":False,
                "physical_block_independence_verified":False,"startup_authorized":False,
                "evaluation_posts":0}

    def close(self):
        """Unlink only known owned fixture entries via our original dirfd.

        Unknown/replaced/linked entries are not deleted. A contaminated root
        remains quarantined rather than recursively deleting foreign files.
        """
        if self.closed:
            return False
        clean=False
        try:
            self._root_check()
            expected=dict(self.created)
            for name,row in self.files.items():
                for prefix,key in (("src-","source"),("dst-","target")):
                    expected[prefix+name]=row[key]
            with os.scandir(self.root_fd) as entries:
                found=set()
                for ent in entries:
                    found.add(ent.name)
                    require(len(found)<=len(expected),"fixture cleanup census")
            require(found==set(expected),"fixture cleanup census")
            for name,fp in expected.items():
                # Interrupted target may have changed size/timestamps but
                # must retain its owned, single-link, nonexec inode.
                current=self._stat(name)
                require(inode(current)==inode(fp),"fixture cleanup inode")
            for name,fp in expected.items():
                require(inode(self._stat(name))==inode(fp),"fixture cleanup race")
                os.unlink(name,dir_fd=self.root_fd)
            self._root_check()
            os.rmdir(self.root)
            clean=True
        except (OSError, ValueError):
            clean=False
        finally:
            os.close(self.root_fd)
            self.closed=True
        return clean


def exercise():
    """Finite demonstration using generated bytes only, with owned cleanup."""
    f=Fixture()
    try:
        initial=f.chain
        first=f.advance(initial,NAMES[0])
        require(first["confirmed_bytes"]==UNIT,"fixture first checkpoint")
        f.advance(first["chain"],NAMES[0])
        for name in NAMES[1:]:
            f.advance(f.chain,name)
        for name in NAMES:
            f.verify_whole(f.chain,name)
        f._verify(f.chain)
        result=f.report()
        require(result["whole_verified_files"]==len(NAMES),"fixture completion")
    finally:
        cleaned=f.close()
    require(cleaned,"fixture cleanup incomplete")
    q=Fixture()
    try:
        stop=q.advance(q.chain,NAMES[0],interrupt=True)
        refused=False
        try:
            q.advance(q.chain,NAMES[0])
        except ValueError:
            refused=True
        require(refused and stop["terminal"] and stop["confirmed_bytes"]==0
                and stop["unconfirmed_reserved_bytes"]==UNIT,"interruption isolation")
    finally:
        cleaned=q.close()
    require(cleaned,"interrupted fixture cleanup incomplete")
    return {"completed":result,"interrupted":stop,"retry_refused":refused,
            "owned_cleanup_confirmed":True,"fixture_only":True,
            "real_transfer_authorized":False}
