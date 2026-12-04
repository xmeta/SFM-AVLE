"""Bounded metadata-only Windows observation of the registered VHD file.

No WSL execution, disk-image open/mount, VHD contents, caller-supplied path,
process control or transfer. FILE_READ_ATTRIBUTES alone permits filesystem
metadata queries, not FILE_READ_DATA. Host RAM is bracketed around a native
single-GPU NVML CLI query; no WSL RAM or simultaneous stability claim.
"""
import ctypes
import json
import ntpath
import os
import re
import subprocess
import sys
import time

from . import local_information_gpu_vhd_binding_point as binding

LIMIT = 18
FLOORS = {"vram_free_mib": 5120, "host_available_mib": 6144,
          "wsl_available_mib": 4096}
STATES = {"observed", "unsupported", "mapping-unknown", "metadata-unknown",
          "changed", "probe-failed"}


def _uint(value):
    return type(value) is int and 0 <= value < 2**63


def _metadata(path):
    from ctypes import wintypes as w
    class Standard(ctypes.Structure):
        _fields_ = [("allocation", ctypes.c_longlong), ("eof", ctypes.c_longlong),
                    ("links", w.DWORD), ("delete_pending", ctypes.c_ubyte),
                    ("directory", ctypes.c_ubyte)]
    class FileId(ctypes.Structure):
        _fields_ = [("volume", ctypes.c_ulonglong), ("id", ctypes.c_ubyte * 16)]
    class Tag(ctypes.Structure):
        _fields_ = [("attributes", w.DWORD), ("tag", w.DWORD)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    create = k.CreateFileW
    create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p,
                       w.DWORD, w.DWORD, w.HANDLE]
    create.restype = w.HANDLE
    info = k.GetFileInformationByHandleEx
    info.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    info.restype = w.BOOL
    close = k.CloseHandle
    close.argtypes = [w.HANDLE]
    close.restype = w.BOOL
    # FILE_READ_ATTRIBUTES, all share flags, OPEN_EXISTING, OPEN_REPARSE_POINT.
    h = create(path, 0x80, 7, None, 3, 0x00200000, None)
    if h in (None, ctypes.c_void_p(-1).value):
        raise OSError("metadata handle unavailable")
    try:
        s, f, tag = Standard(), FileId(), Tag()
        for cls, value in ((1, s), (18, f), (9, tag)):
            if not info(h, cls, ctypes.byref(value), ctypes.sizeof(value)):
                raise OSError("file information unavailable")
        if (s.directory or s.delete_pending or s.links != 1
                or tag.attributes & 0x400 or not f.volume or not any(f.id)
                or not _uint(s.allocation) or not _uint(s.eof) or s.eof == 0):
            raise ValueError("file metadata rejected")
        return (f.volume, bytes(f.id), tag.attributes, s.eof, s.allocation)
    finally:
        close(h)


def _backing():
    running = binding.prior._running()
    default, rows = binding._registry()
    status, scope, chosen = binding._select(running, default, rows)
    if chosen is None:
        return ["mapping-unknown", None, None, None, None]
    _, path = chosen
    try:
        # Existing local-volume and ancestor-reparse checks, followed by two
        # independent metadata handles; a changing allocation is not a point.
        before_free = binding.prior._volume(path)
        if before_free is None:
            return ["metadata-unknown", None, None, None, None]
        before = _metadata(path)
        after = _metadata(path)
        after_free = binding.prior._volume(path)
    except (OSError, ValueError, AttributeError):
        return ["metadata-unknown", None, None, None, None]
    if after_free is None:
        return ["metadata-unknown", None, None, None, None]
    new_default, new_rows = binding._registry()
    if (before != after or running != binding.prior._running()
            or (default, rows) != (new_default, new_rows)
            or binding._select(running, new_default, new_rows) != (status, scope, chosen)):
        return ["changed", None, None, None, None]
    # Only existing filesystem allocation metadata, not guest physical-block
    # independence, actual attachment or guaranteed allocatable future bytes.
    return ["observed", scope, before[3], before[4], min(before_free, after_free)]


def _native_gpu():
    candidates = (ntpath.join(os.environ["SystemRoot"], "System32", "nvidia-smi.exe"),
                  ntpath.join(os.environ["ProgramFiles"], "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe"))
    exe = next((p for p in candidates if os.path.isfile(p)), None)
    if exe is None:
        return None, None
    result = subprocess.run([exe, "--query-gpu=memory.total,memory.free",
                             "--format=csv,noheader,nounits"],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=3)
    if result.returncode != 0 or len(result.stdout) > 128:
        return None, None
    match = re.fullmatch(rb"\s*([0-9]{1,8}),\s*([0-9]{1,8})\s*", result.stdout)
    if match is None:
        return None, None
    total, free = map(int, match.groups())
    return (total, free) if 0 <= free <= total and total > 0 else (None, None)


def _resources():
    start = time.monotonic()
    def host():
        try:
            value = binding.prior._host_memory_bytes()
            return value // (1024**2) if _uint(value) else None
        except (OSError, ValueError, AttributeError):
            return None
    before = host()
    try:
        total, free = _native_gpu()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        total, free = None, None
    after = host()
    return [before, total, free, after, round(time.monotonic()-start, 6)]


def _sample():
    resources = _resources()
    try:
        backing = _backing()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        backing = ["probe-failed", None, None, None, None]
    return [backing, resources]


def _validate(raw):
    if type(raw) is not list or len(raw) != 2:
        raise ValueError("probe shape")
    b, r = raw
    if type(b) is not list or len(b) != 5 or type(r) is not list or len(r) != 5:
        raise ValueError("probe shape")
    state, scope, eof, alloc, capacity = b
    if state not in STATES:
        raise ValueError("probe state")
    if state == "observed":
        if (scope not in ("sole-running", "registered-running-default")
                or not all(_uint(v) for v in (eof, alloc, capacity)) or eof == 0):
            raise ValueError("metadata result")
    elif any(v is not None for v in b[1:]):
        raise ValueError("unexpected evidence")
    before, total, free, after, elapsed = r
    if (any(v is not None and not _uint(v) for v in r[:4])
            or (total is None) != (free is None)
            or (total is not None and not 0 <= free <= total)
            or (total is not None and total == 0)
            or type(elapsed) not in (int, float) or not 0 <= elapsed <= LIMIT):
        raise ValueError("resource result")
    return b, r


def observe():
    start = time.monotonic()
    b = ["unsupported", None, None, None, None]
    r = [None, None, None, None, 0]
    if os.name == "nt":
        try:
            result = subprocess.run([sys.executable, "-B", "-m",
                "research.lojban_tavi.local_information_gpu_allocation_point", "--internal-probe"],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=LIMIT-1, check=True)
            if len(result.stdout) > 512:
                raise ValueError("probe output limit")
            b, r = _validate(json.loads(result.stdout))
        except (OSError, ValueError, TypeError, subprocess.SubprocessError):
            b, r = ["probe-failed", None, None, None, None], [None, None, None, None, 0]
    elapsed = time.monotonic()-start
    if elapsed > LIMIT:
        b, r = ["probe-failed", None, None, None, None], [None, None, None, None, 0]
    state, scope, eof, alloc, capacity = b
    before, total, free, after, resource_elapsed = r
    return {"schema":"E1-REGISTERED-ALLOCATION-POINT/1", "status":state, "scope":scope,
            "registered_file_metadata_verified":state=="observed",
            "registered_file_eof_bytes":eof, "registered_file_allocation_bytes":alloc,
            "registered_volume_min_observed_free_bytes":capacity,
            "host_before_gpu_mib":before, "host_after_gpu_mib":after,
            "native_vram_total_mib":total, "native_vram_free_mib":free,
            "host_endpoints_meet_floor":None if before is None or after is None else min(before,after)>=FLOORS["host_available_mib"],
            "native_vram_point_meets_floor":None if free is None else free>=FLOORS["vram_free_mib"],
            "wsl_available_mib":None, "thresholds_mib":FLOORS,
            "resource_interval_seconds":resource_elapsed, "elapsed_seconds":round(elapsed,6),
            "within_observation_budget":elapsed<=LIMIT,
            "actual_attached_file_verified":False, "prior_experiment_target_identity_verified":False,
            "future_physical_allocation_verified":False, "joint_resource_admission":False,
            "sustained_io_verified":False, "ready_trials_verified":0,
            "vhd_content_read_bytes":0, "live_transfer_authorized":False,
            "gpu_startup_count":0, "evaluation_posts":0}


if __name__ == "__main__":
    if sys.argv[1:] == ["--internal-probe"] and os.name == "nt":
        try:
            print(json.dumps(_sample(), separators=(",",":"), allow_nan=False))
        except Exception:
            print(json.dumps([["probe-failed",None,None,None,None],[None,None,None,None,0]]))
    elif len(sys.argv) == 1:
        print(json.dumps(observe(), sort_keys=True, separators=(",",":"), allow_nan=False))
    else:
        raise SystemExit(2)
