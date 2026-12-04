"""Offline E1 diagnostic boundary. No live driver, socket or subprocess."""
import argparse
import hashlib
import math
import os
import signal
import subprocess
import time
from pathlib import Path
import secrets
from . import local_information_gpu_environment as e1


def proc_starttime(pid, proc_root=Path("/proc")):
    """Read Linux stat field 22; comm can contain whitespace and parentheses."""
    if type(pid) is not int or pid <= 0:
        raise ValueError("invalid process identity")
    raw = (Path(proc_root) / str(pid) / "stat").read_bytes()
    left = raw.find(b" (")
    right = raw.rfind(b") ")
    if left <= 0 or right <= left or int(raw[:left]) != pid:
        raise ValueError("invalid stat identity")
    fields = raw[right + 2:].split()
    if len(fields) < 20 or len(fields[0]) != 1:
        raise ValueError("invalid stat fields")
    value = int(fields[19])
    if value < 0:
        raise ValueError("invalid starttime")
    return value


class OwnedLeader:
    """Private ownership evidence for a caller-owned Popen, never a bare PID.

    Linux pidfd pins the kernel process object across PID reuse. No process
    group signaling and no fallback to numeric PID signaling. Creation of
    this helper is not permission to launch a process or run GPU diagnostics.
    Caller must exclusively own the handle and its lifecycle.
    """
    def __init__(self, handle, *, read_starttime=proc_starttime,
                 open_pidfd=None, send_pidfd=None, close_pidfd=os.close):
        if not isinstance(handle, subprocess.Popen):
            raise ValueError("owned Popen required")
        self._handle = handle
        self._pid = handle.pid
        self._read = read_starttime
        self._send = send_pidfd if send_pidfd is not None else getattr(signal, "pidfd_send_signal", None)
        self._close = close_pidfd
        self._fd = None
        opener = open_pidfd if open_pidfd is not None else getattr(os, "pidfd_open", None)
        if opener is None or self._send is None or handle.poll() is not None:
            raise ValueError("live owned pidfd unavailable")
        self._start = self._read(self._pid)
        fd = opener(self._pid, 0)
        try:
            if handle.pid != self._pid or handle.poll() is not None or self._read(self._pid) != self._start:
                raise ValueError("ownership changed")
        except BaseException:
            self._close(fd)
            raise
        self._fd = fd

    def close(self):
        if self._fd is not None:
            fd, self._fd = self._fd, None
            self._close(fd)

    def ownership(self):
        """Return redacted status only, never raw stat/PID/starttime."""
        if self._fd is None or self._handle.pid != self._pid:
            return "UNCONFIRMED"
        try:
            if self._handle.poll() is not None:
                return "REAPED"
            return "OWNED" if self._read(self._pid) == self._start else "UNCONFIRMED"
        except (OSError, ValueError):
            return "UNCONFIRMED"

    def cleanup(self, seconds=10):
        """Bounded TERM then KILL of the pinned leader only; no group kill.

        A successful Popen wait proves leader exit, not descendant cleanup.
        All return values are safe for public status records.
        """
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0 < seconds <= e1.CLEANUP_SECONDS:
            raise ValueError("cleanup deadline")
        deadline = time.monotonic() + seconds
        try:
            # Linux signal numbers; Windows can exercise injected mocks only.
            for sig, fraction in ((signal.SIGTERM, .5), (getattr(signal, "SIGKILL", 9), 1)):
                status = self.ownership()
                if status == "REAPED":
                    return "OWNED-EXIT-CONFIRMED"
                remaining = deadline - time.monotonic()
                if status != "OWNED" or remaining <= 0:
                    return "UNCONFIRMED"
                try:
                    self._send(self._fd, sig, None, 0)
                except ProcessLookupError:
                    pass
                try:
                    self._handle.wait(timeout=max(0, min(remaining * fraction, deadline - time.monotonic())))
                    return "OWNED-EXIT-CONFIRMED"
                except subprocess.TimeoutExpired:
                    continue
            return "OWNED-EXIT-CONFIRMED" if self.ownership() == "REAPED" else "UNCONFIRMED"
        except (OSError, ValueError):
            return "UNCONFIRMED"
        finally:
            self.close()


class InvalidSnapshot(ValueError):
    pass


class ReadinessDeadline(ValueError):
    pass


def resource_snapshot(raw):
    """Copy only the fixed E1 schema; reject untrusted data without echoing it."""
    numbers = ("vram_total_mib", "vram_free_mib", "wsl_available_mib",
               "host_available_mib")
    enums = {"gpu_name": "NVIDIA GeForce RTX 2070 SUPER",
             "compute_capability": "7.5", "model_filesystem": "ext4"}
    keys = set(numbers) | set(enums) | {"dxg_present"}
    if type(raw) is not dict or set(raw) != keys:
        raise InvalidSnapshot("resource schema")
    if not all(type(raw[k]) is int and 0 <= raw[k] <= 2**63 - 1 for k in numbers):
        raise InvalidSnapshot("resource numeric type or range")
    if not all(type(raw[k]) is str and raw[k] == v for k, v in enums.items()):
        raise InvalidSnapshot("resource enum")
    if type(raw["dxg_present"]) is not bool:
        raise InvalidSnapshot("resource boolean")
    return {k: raw[k] for k in (*numbers, *enums, "dxg_present")}


def simulate(driver, output):
    """Synthetic driver only. Identity is an opaque launch token, not a PID."""
    if getattr(driver, "synthetic_only", False) is not True:
        raise ValueError("synthetic driver required")
    contract = e1.build()
    plan = e1.pilot.build()
    encode = e1.pilot.old.encoded
    if len(plan["requests"]) != 180 or [q["wire_sha256"] for q in plan["requests"]] != contract["wire_sha256_order"]:
        raise ValueError("wire identity")
    if e1.pilot.old.digest(encode(plan)) != contract["draft_plan_sha256"]:
        raise ValueError("plan identity")
    output = Path(output)
    output.mkdir(exist_ok=False)
    inventory = {}

    def save(name, value):
        raw = encode(value)
        with (output / name).open("xb") as f:
            f.write(raw)
        inventory[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    save("contract.json", contract)
    trials = []
    for i in range(1, e1.ATTEMPTS + 1):
        token = secrets.token_hex(16)
        row = dict(trial=i, status="STARTUP-ERROR", ready_seconds=None,
                   evaluation_posts=0, cleanup="NOT-STARTED", alias=None,
                   full_offload_verified=False, http=[], resources=[], reason=None)
        launched = False
        try:
            baseline = resource_snapshot(driver.snapshot())
            row["resources"].append(baseline)
            if e1.assess_resources(baseline)["status"] != "RESOURCE-PREFLIGHT-PASS":
                row.update(status="RESOURCE-STOP", reason="initial-resources")
            else:
                launched = True
                driver.launch(i, token)
                row["status"] = "TIMEOUT"
                last = -1
                def read_elapsed():
                    nonlocal last
                    elapsed = driver.elapsed()
                    if (type(elapsed) not in (int, float)
                            or not 0 <= elapsed < float("inf") or elapsed < last):
                        raise ValueError("clock")
                    if elapsed > e1.READY_DEADLINE_SECONDS:
                        raise ReadinessDeadline("readiness deadline")
                    last = elapsed
                    return elapsed
                for _ in range(e1.READY_DEADLINE_SECONDS // e1.POLL_SECONDS + 1):
                    elapsed = read_elapsed()
                    if elapsed >= e1.READY_DEADLINE_SECONDS:
                        break
                    if driver.identity() != token:
                        raise ValueError("ownership")
                    sample = resource_snapshot(driver.snapshot())
                    row["resources"].append(sample)
                    if e1.assess_resources(sample, baseline)["status"] != "RESOURCE-PREFLIGHT-PASS":
                        row.update(status="RESOURCE-STOP", reason="running-resources")
                        break
                    def probe(path):
                        if driver.identity() != token:
                            raise ValueError("ownership")
                        remaining = e1.READY_DEADLINE_SECONDS - read_elapsed()
                        if remaining <= 0:
                            raise ReadinessDeadline("readiness deadline")
                        row["http"].append(["GET", path])
                        code, body = driver.get(path, remaining)
                        if driver.identity() != token:
                            raise ValueError("ownership")
                        read_elapsed()
                        return code, body
                    code, body = probe("/health")
                    if code == 200 and body == {"status": "ok"}:
                        code, body = probe("/v1/models")
                        if code != 200 or not isinstance(body, dict) or body.get("data") is None or [x.get("id") for x in body["data"]] != [e1.ALIAS] or driver.full_offload() is not True:
                            raise ValueError("alias-or-offload")
                        sample = resource_snapshot(driver.snapshot())
                        row["resources"].append(sample)
                        if driver.identity() != token:
                            raise ValueError("ownership")
                        elapsed = read_elapsed()
                        if e1.assess_resources(sample, baseline)["status"] != "RESOURCE-PREFLIGHT-PASS":
                            row.update(status="RESOURCE-STOP", reason="final-resources")
                        else:
                            row.update(status="READY", ready_seconds=elapsed, alias=e1.ALIAS, full_offload_verified=True)
                        break
                    if code not in (503, None):
                        raise ValueError("health")
                    driver.advance(e1.POLL_SECONDS)
        except InvalidSnapshot:
            row.update(status="RESOURCE-STOP", ready_seconds=None, reason="invalid-resource-schema")
        except ReadinessDeadline:
            row.update(status="TIMEOUT", ready_seconds=None, reason="readiness-deadline")
        except Exception:
            row.update(status="STARTUP-ERROR", ready_seconds=None, reason="driver-or-ownership")
        finally:
            if launched:
                confirmed = False
                try:
                    # Never invoke cleanup on a foreign or unknown identity.
                    if driver.identity() == token:
                        confirmed = driver.cleanup(token, e1.CLEANUP_SECONDS) is True and driver.exited(token) is True
                except Exception:
                    pass
                row["cleanup"] = "OWNED-EXIT-CONFIRMED" if confirmed else "UNCONFIRMED"
                if not confirmed:
                    row.update(status="CLEANUP-ERROR", ready_seconds=None, reason="owned-exit-unconfirmed")
        trials.append(row)
        save(f"trial-{i}.json", row)
        if row["status"] != "READY":
            break
    result = dict(evidence_kind="SYNTHETIC-ONLY", actual_stability_verified=False,
                  startup_authorized=False, evaluation_posts=0, trials=trials,
                  classification=e1.classify_trials(trials), inventory=dict(inventory))
    save("summary.json", result)
    return result


class SyntheticReady:
    synthetic_only = True

    def snapshot(self):
        return dict(vram_total_mib=8192, vram_free_mib=6144,
                    wsl_available_mib=8192, host_available_mib=8192,
                    gpu_name="NVIDIA GeForce RTX 2070 SUPER",
                    compute_capability="7.5", dxg_present=True, model_filesystem="ext4")

    def launch(self, trial, token):
        self.token, self.time = token, 0

    def identity(self):
        return self.token

    def elapsed(self):
        return self.time

    def get(self, path, remaining):
        return (200, {"status": "ok"}) if path == "/health" else (200, {"data": [{"id": e1.ALIAS}]})

    def full_offload(self):
        return True

    def advance(self, seconds):
        self.time += seconds

    def cleanup(self, token, seconds):
        if token != self.token:
            return False
        self.token = None
        self.closed = token
        return True

    def exited(self, token):
        return self.closed == token and self.token is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--synthetic-ready", action="store_true")
    group.add_argument("--live", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.live:
        parser.error("live adapter prohibited: approval/runtime/loader/context gates pending")
    simulate(SyntheticReady(), args.output)


if __name__ == "__main__":
    main()
