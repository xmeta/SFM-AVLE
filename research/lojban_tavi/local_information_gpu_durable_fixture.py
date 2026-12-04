"""Cross-process, generated-only placement fixture.

Reuse the v10 executor's intent/commit and whole-SHA protocol. A supervisor
keeps a separately pinned, fsynced checkpoint outside the fixture root.
Only a clean exact checkpoint can reopen; no journal suffix is adopted.
Neither the CLI nor the supervisor accepts a production path or payload.
The trust boundary is a cooperating local supervisor, not a hostile UID.
"""
import copy
import json
import multiprocessing as mp
import os
from pathlib import Path
import stat
import tempfile
import time

from . import local_information_gpu_fixture_executor as old

d = old.d
require = old.require
UNIT = old.UNIT
TICKET_CAP = 65536
MAX_CHILDREN = 12
MAX_REAUTH = 2 * sum(old.SIZES) * MAX_CHILDREN


def _directory(path):
    d.reject_ancestor_links(path)
    s = path.lstat()
    require(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700,
            "owned private directory")
    return list(d.directory_identity(s))


def _lock(fd):
    import fcntl
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _names(f):
    return set(f.records) | {p+n for n in old.NAMES for p in ("src-", "dst-")}


def _census(f):
    expected = _names(f)
    found = set()
    with os.scandir(f.root_fd) as entries:
        for entry in entries:
            found.add(entry.name)
            require(len(found) <= len(expected), "restart census overflow")
    require(found == expected, "unacknowledged journal or foreign entry")
    return {n: f._stat(n) for n in sorted(expected)}


def _journal(f):
    chain = ""
    last = None
    for name, (pin, fp) in sorted(f.records.items()):
        fd = f._open(name, fp, os.O_RDONLY)
        try:
            require(0 < fp["size"] <= d.MAX_CHECKPOINT_BYTES, "journal size")
            raw = os.pread(fd, d.MAX_CHECKPOINT_BYTES+1, 0)
            rec = json.loads(raw)
            require(len(raw) == fp["size"] and d.encoded(rec) == raw
                    and d.digest(raw) == pin and rec["previous"] == chain
                    and old.fingerprint(os.fstat(fd)) == fp == f._stat(name),
                    "restart journal identity")
            chain = pin
            last = rec
        finally:
            os.close(fd)
    require(chain == f.chain, "restart journal head")
    return last


def _reauth(f, actual, deadline):
    """Fixture-only content reauthentication, separately budgeted."""
    charged = 0
    for name in old.NAMES:
        row = f.files[name]
        src, dst = "src-"+name, "dst-"+name
        data = old.synthetic_bytes(name)
        require(actual[src] == row["source"] and row["sha256"] == d.digest(data),
                "source continuity")
        require(old.inode(actual[dst]) == old.inode(row["target"])
                and actual[dst]["size"] <= len(data), "target continuity")
        for key, size in ((src, len(data)), (dst, actual[dst]["size"])):
            fd = f._open(key, actual[key], os.O_RDONLY)
            try:
                for offset in range(0, size, UNIT):
                    n = min(UNIT, size-offset)
                    require(time.monotonic() < deadline
                            and charged+n <= 2*sum(old.SIZES), "reauth budget")
                    raw = os.pread(fd, n, offset)
                    charged += len(raw)
                    require(raw == data[offset:offset+n], "generated content changed")
                require(old.fingerprint(os.fstat(fd)) == actual[key] == f._stat(key),
                        "reauth identity changed")
            finally:
                os.close(fd)
    require(len({old.inode(actual[n]) for n in actual}) == len(actual),
            "distinct owned inodes")
    return charged


def _snapshot(f, supervisor):
    actual = _census(f)
    value = {"schema":"E1-DURABLE-FIXTURE-TICKET/1",
             "supervisor_identity":_directory(supervisor),
             "name":f.root.name, "root_identity":list(f.root_identity),
             "files":f.files, "records":f.records, "created":f.created,
             "chain":f.chain, "sequence":f._sequence, "pending":f.pending,
             "terminal":f.terminal, "io":f.io, "whole_io":f.whole_io,
             "actual":actual}
    raw = d.encoded(value)
    require(len(raw) <= TICKET_CAP, "checkpoint cap")
    return raw


def _restore(supervisor, raw, pin, *, cleanup_only=False):
    """Private supervisor API: exact external ticket, no suffix adoption."""
    require(type(raw) is bytes and 0 < len(raw) <= TICKET_CAP
            and d.digest(raw) == pin, "external checkpoint pin")
    t = json.loads(raw)
    require(d.encoded(t) == raw and t["schema"] == "E1-DURABLE-FIXTURE-TICKET/1"
            and t["supervisor_identity"] == _directory(supervisor),
            "supervisor identity")
    name = t["name"]
    require(type(name) is str and name.startswith("e1-fixture-")
            and Path(name).name == name and len(name) <= 64, "generated root name")
    root = supervisor/name
    require(_directory(root) == t["root_identity"], "fixture root changed")
    require(t["terminal"] is False or cleanup_only, "terminal checkpoint: no retry")
    f = old.Fixture.__new__(old.Fixture)
    f.root = root
    f.root_fd = os.open(root, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    f.closed = False
    try:
        _lock(f.root_fd)
        f.root_identity = tuple(t["root_identity"])
        f.files = copy.deepcopy(t["files"])
        f.records = t["records"]
        f.created = t["created"]
        f.chain = t["chain"]
        f._sequence = t["sequence"]
        f.pending = t["pending"]
        f.terminal = t["terminal"]
        f.io = t["io"]
        f.whole_io = t["whole_io"]
        require(set(f.files) == set(old.NAMES) and 1 <= f._sequence <= old.MAX_RECORDS
                and len(f.records) == f._sequence, "checkpoint census")
        actual = _census(f)
        require(actual == t["actual"], "checkpoint stat changed")
        last = _journal(f)
        if not f.terminal:
            f._verify(f.chain)
        else:
            # Only an acknowledged interrupted generated range may be cleaned.
            # No terminal checkpoint can be used to advance or claim credit.
            require(cleanup_only and f.pending is not None
                    and f.pending["name"] in old.NAMES and last["kind"]=="intent",
                    "terminal cleanup receipt")
            row = f.files[f.pending["name"]]
            n = min(UNIT, row["bytes"]-row["confirmed"])
            require(f.pending=={"name":f.pending["name"],"offset":row["confirmed"],"bytes":n}
                    and n>0 and last["value"]=={**f.pending,"source":row["source"],
                        "target":row["target"],"reserved_logical_io":4*n}
                    and actual["dst-"+f.pending["name"]]["size"]==row["confirmed"]+n,
                    "terminal intent binding")
            for name in old.NAMES:
                if name!=f.pending["name"]:
                    require(actual["dst-"+name]==f.files[name]["target"],
                            "unrelated target changed")
        charged = _reauth(f, actual, time.monotonic()+old.DEADLINE)
        return f, charged
    except BaseException:
        os.close(f.root_fd)
        f.closed = True
        raise


def _child(conn, supervisor, raw, pin, action, name):
    f = None
    try:
        if action == "create":
            require(raw is None and pin is None, "fresh create only")
            _directory(supervisor)
            # This fresh process alone changes its tempfile default.
            tempfile.tempdir = str(supervisor)
            f = old.Fixture()
            _lock(f.root_fd)
            charged = 0
        else:
            f, charged = _restore(supervisor, raw, pin, cleanup_only=action=="cleanup")
        if action == "advance":
            f.advance(f.chain, name)
        elif action == "whole":
            f.verify_whole(f.chain, name)
        elif action == "interrupt":
            f.advance(f.chain, name, interrupt=True)
        elif action == "cleanup":
            result = f.close()
            conn.send({"clean":result,"reauth_bytes":charged})
            return
        elif action == "probe":
            conn.send({"refused":False,"reauth_bytes":charged})
            return
        elif action != "create":
            raise ValueError("fixed action")
        ticket = _snapshot(f, supervisor)
        result = f.report()
        conn.send({"ticket":ticket,"report":result,"reauth_bytes":charged})
        if action == "interrupt":
            # Actual abrupt process exit after fsynced intent/write and receipt.
            os._exit(77)
    except (OSError, ValueError, TypeError, KeyError, ImportError):
        conn.send({"refused":True})
    finally:
        if f is not None and not f.closed:
            os.close(f.root_fd)
        conn.close()


class Supervisor:
    """No public path/payload argument; private root and exact ticket files."""
    def __init__(self):
        require(os.name == "posix", "Linux generated fixture only")
        self.root = Path(tempfile.mkdtemp(prefix="e1-durable-supervisor-"))
        self.identity = _directory(self.root)
        self.fd = os.open(self.root, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        self.ticket = None
        self.pin = None
        self.records = {}
        self.calls = 0
        self.reauth_bytes = 0
        self.finished = False
        self.sealed = False
        self.deadline = time.monotonic()+180

    def _check(self):
        require(not self.finished and _directory(self.root) == self.identity
                and list(d.directory_identity(os.fstat(self.fd))) == self.identity,
                "supervisor continuity")

    def _read(self, name, pin):
        self._check()
        expected = self.records[name]
        fd = os.open(name, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK, dir_fd=self.fd)
        try:
            require(old.fingerprint(os.fstat(fd)) == expected
                    and expected["size"] <= TICKET_CAP, "ticket stat")
            raw = os.pread(fd, TICKET_CAP+1, 0)
            require(len(raw) == expected["size"] and d.digest(raw) == pin
                    and old.fingerprint(os.fstat(fd)) == expected
                    == old.fingerprint(os.stat(name, dir_fd=self.fd, follow_symlinks=False)),
                    "ticket continuity")
            return raw
        finally:
            os.close(fd)

    def _save(self, raw):
        self._check()
        require(type(raw) is bytes and 0 < len(raw) <= TICKET_CAP, "ticket bound")
        name = f"ticket-{len(self.records):02d}.json"
        fd = os.open(name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,
                     0o600, dir_fd=self.fd)
        try:
            require(os.write(fd, raw) == len(raw), "ticket short write")
            os.fsync(fd)
            self.records[name] = old.fingerprint(os.fstat(fd))
        finally:
            os.close(fd)
        os.fsync(self.fd)
        pin = d.digest(raw)
        require(self._read(name, pin) == raw, "ticket readback")
        self.ticket, self.pin = name, pin

    def call(self, action, name=None, *, prior=None):
        self._check()
        require(self.calls < MAX_CHILDREN and time.monotonic() < self.deadline,
                "supervisor call budget")
        require(action in ("create","advance","whole","interrupt","cleanup","probe")
                and (name in old.NAMES if action in ("advance","whole","interrupt")
                     else name is None), "fixed generated operation")
        require(prior is None or action=="probe", "historical ticket is read-only")
        require((action == "create") == (self.ticket is None), "create boundary")
        if self.sealed and action not in ("probe","cleanup"):
            return {"refused":True}
        # Seal before dispatch. Only an acknowledged clean commit may unseal.
        if action not in ("probe","cleanup"):
            self.sealed = True
        self.calls += 1
        ticket, pin = prior or (self.ticket, self.pin)
        raw = None if ticket is None else self._read(ticket, pin)
        ctx = mp.get_context("spawn")
        recv, send = ctx.Pipe(duplex=False)
        p = ctx.Process(target=_child, args=(send,self.root,raw,pin,action,name))
        p.start()
        send.close()
        deadline = min(self.deadline, time.monotonic()+old.DEADLINE)
        try:
            require(recv.poll(max(0,deadline-time.monotonic())), "child timeout")
            result = recv.recv()
            p.join(max(0,deadline-time.monotonic()))
            require(not p.is_alive(), "child exit timeout")
            require(p.exitcode == (77 if action=="interrupt" and "ticket" in result else 0),
                    "child failed")
        finally:
            recv.close()
            if p.is_alive():
                p.terminate()
                p.join(2)
                if p.is_alive():
                    p.kill()
                    p.join(2)
        self.reauth_bytes += result.get("reauth_bytes",0)
        require(self.reauth_bytes <= MAX_REAUTH, "aggregate reauth bound")
        if "ticket" in result:
            self._save(result.pop("ticket"))
            self.sealed = result["report"]["terminal"] is not False
        return result

    def close(self):
        """Only remove exact owned ticket files after fixture cleanup."""
        self._check()
        found = set()
        try:
            with os.scandir(self.fd) as entries:
                for e in entries:
                    found.add(e.name)
                    require(len(found) <= len(self.records), "quarantine: extra entry")
            require(found == set(self.records), "supervisor cleanup census")
            for name, fp in self.records.items():
                require(old.fingerprint(os.stat(name,dir_fd=self.fd,
                        follow_symlinks=False)) == fp, "ticket cleanup identity")
            for name in self.records:
                os.unlink(name,dir_fd=self.fd)
            os.fsync(self.fd)
            self._check()
            os.rmdir(self.root)
            return True
        except (OSError, ValueError):
            return False
        finally:
            os.close(self.fd)
            self.finished = True


def exercise():
    s = Supervisor()
    clean = False
    try:
        s.call("create")
        first = s.call("advance",old.NAMES[0])["report"]
        require(first["confirmed_bytes"] == UNIT, "first checkpoint")
        s.call("advance",old.NAMES[0])
        for name in old.NAMES[1:]:
            s.call("advance",name)
        for name in old.NAMES:
            completed = s.call("whole",name)["report"]
        require(completed["whole_verified_files"] == 3, "whole fixture completion")
        clean = s.call("cleanup")["clean"]
        count, reauth = s.calls, s.reauth_bytes
    finally:
        root_clean = s.close()
    require(clean and root_clean, "clean fixture cleanup")
    q = Supervisor()
    clean = False
    try:
        q.call("create")
        prior = (q.ticket,q.pin)
        interrupted = q.call("interrupt",old.NAMES[0])["report"]
        refused = q.call("probe",prior=prior).get("refused") is True
        terminal_refused = (q.call("probe").get("refused") is True
                            and q.call("advance",old.NAMES[0]).get("refused") is True)
        require(refused and terminal_refused and interrupted["terminal"]
                and interrupted["confirmed_bytes"] == 0
                and interrupted["unconfirmed_reserved_bytes"] == UNIT,
                "unacknowledged suffix and terminal refusal")
        clean = q.call("cleanup")["clean"]
        interrupted_calls, interrupted_reauth = q.calls,q.reauth_bytes
    finally:
        root_clean = q.close()
    require(clean and root_clean, "interrupted fixture cleanup")
    return {"schema":"E1-DURABLE-GENERATED-FIXTURE/1","fixture_only":True,
            "completed":completed,"interrupted":interrupted,
            "clean_process_calls":count,"interrupted_process_calls":interrupted_calls,
            "reauth_bytes":reauth+interrupted_reauth,
            "prior_checkpoint_suffix_refused":refused,"terminal_retry_refused":terminal_refused,
            "owned_cleanup_confirmed":True,"child_process_restart_verified":True,
            "supervisor_restart_verified":False,"power_loss_verified":False,
            "actual_runtime_placement_credit":0,"live_transfer_authorized":False,
            "live_executor_implemented":False,"gpu_startup_count":0,"evaluation_posts":0}


if __name__ == "__main__":
    # No command-line path, payload or production mode.
    import sys
    require(len(sys.argv)==1, "no caller arguments")
    print(d.encoded(exercise()).decode(),end="")
