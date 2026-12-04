"""Windows-only, bounded registry/volume observation; no WSL launch or VHD read."""
import ctypes
import json
import ntpath
import os
import re
import subprocess
import sys
import time

LIMIT = 12
STATES = {"unsupported", "ambiguous", "mapping_unknown", "volume_unknown",
          "observed", "probe_failed"}


def _decode_running(raw):
    if len(raw) > 8192:
        raise ValueError
    if raw.startswith(b"\xff\xfe"):
        value = raw.decode("utf-16")
    elif b"\x00" in raw:
        value = raw.decode("utf-16-le")
    else:
        value = raw.decode("utf-8-sig")
    names = [line for line in value.splitlines() if line]
    if any(len(name) > 256 or not name.isprintable() or name != name.strip()
           for name in names):
        raise ValueError
    return names


def _candidate(names, records):
    if len(names) != 1:
        return "ambiguous", None
    matches = [r for r in records if r[0].casefold() == names[0].casefold()]
    if len(matches) != 1:
        return "ambiguous", None
    _, version, base, filename = matches[0]
    if type(version) is not int or version != 2:
        return "unsupported", None
    if not isinstance(base, str) or not isinstance(filename, str):
        return "mapping_unknown", None
    # Only an ordinary absolute local path, no UNC/device syntax, streams or traversal.
    if base.startswith("\\\\?\\"):
        base = base[4:]
    if not re.fullmatch(r"[A-Za-z]:\\[^:/?*\"<>|]+", base) or any(
        part in ("", ".", "..") or part.endswith((" ", "."))
        for part in base[3:].split("\\")
    ):
        return "mapping_unknown", None
    if not re.fullmatch(r"[^\\/:*?\"<>|]+\.vhdx", filename, re.I):
        return "mapping_unknown", None
    return "observed", ntpath.join(base, filename)


def _registry():
    import winreg
    records = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\Windows\CurrentVersion\Lxss") as root:
        count = winreg.QueryInfoKey(root)[0]
        if count > 128:
            raise ValueError
        for index in range(count):
            with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                name, _ = winreg.QueryValueEx(key, "DistributionName")
                version, _ = winreg.QueryValueEx(key, "Version")
                base, _ = winreg.QueryValueEx(key, "BasePath")
                try:
                    filename, _ = winreg.QueryValueEx(key, "VhdFileName")
                except FileNotFoundError:
                    # Do not guess which VHD a registration without an explicit
                    # filename uses (including imported/in-place registrations).
                    filename = None
                if not isinstance(name, str) or len(name) > 256:
                    raise ValueError
                records.append((name, version, base, filename))
    return records


def _volume(path):
    # Metadata only. Reject reparse points at every path component.
    import stat
    current = path
    first = True
    while True:
        info = os.lstat(current)
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return None
        if first and not stat.S_ISREG(info.st_mode):
            return None
        if not first and not stat.S_ISDIR(info.st_mode):
            return None
        first = False
        parent = ntpath.dirname(current)
        if parent == current:
            break
        current = parent
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    from ctypes import wintypes
    volume = ctypes.create_unicode_buffer(32768)
    getpath = kernel.GetVolumePathNameW
    getpath.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    getpath.restype = wintypes.BOOL
    if not getpath(path, volume, len(volume)):
        return None
    if volume.value.casefold() != (ntpath.splitdrive(path)[0] + "\\").casefold():
        return None
    drive_type = kernel.GetDriveTypeW
    drive_type.argtypes = [wintypes.LPCWSTR]
    drive_type.restype = wintypes.UINT
    if drive_type(volume.value) != 3:  # DRIVE_FIXED
        return None
    device = ctypes.create_unicode_buffer(32768)
    query_device = kernel.QueryDosDeviceW
    query_device.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    query_device.restype = wintypes.DWORD
    if not query_device(ntpath.splitdrive(path)[0], device, len(device)):
        return None
    if not re.fullmatch(r"\\Device\\HarddiskVolume[0-9]+", device.value, re.I):
        return None
    free = ctypes.c_ulonglong()
    total = ctypes.c_ulonglong()
    totalfree = ctypes.c_ulonglong()
    diskfree = kernel.GetDiskFreeSpaceExW
    diskfree.argtypes = [wintypes.LPCWSTR] + [ctypes.POINTER(ctypes.c_ulonglong)] * 3
    diskfree.restype = wintypes.BOOL
    if not diskfree(volume.value, ctypes.byref(free), ctypes.byref(total), ctypes.byref(totalfree)):
        return None
    if not 0 <= free.value <= totalfree.value <= total.value:
        return None
    return free.value


def _running():
    executable = ntpath.join(os.environ["SystemRoot"], "System32", "wsl.exe")
    result = subprocess.run([executable, "--list", "--running", "--quiet"],
                            stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=3, check=True)
    return _decode_running(result.stdout)


def _sample():
    names = _running()
    records = _registry()
    state, path = _candidate(names, records)
    if path is None:
        return state, None
    try:
        free = _volume(path)
    except OSError:
        return "volume_unknown", None
    if free is None:
        return "volume_unknown", None
    # Recheck registration and running-list continuity, without exposing identities.
    if _running() != names or _candidate(names, _registry()) != (state, path):
        return "ambiguous", None
    return "observed", free


def _host_memory_bytes():
    class MemoryStatus(ctypes.Structure):
        _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[
            (name,ctypes.c_ulonglong) for name in ("total","available","page_total",
                "page_available","virtual_total","virtual_available","extended_available")]
    data=MemoryStatus()
    data.length=ctypes.sizeof(data)
    query=ctypes.WinDLL("kernel32",use_last_error=True).GlobalMemoryStatusEx
    query.argtypes=[ctypes.POINTER(MemoryStatus)]
    query.restype=ctypes.c_int
    if not query(ctypes.byref(data)):
        return None
    if not 0<=data.available<=data.total or data.total==0:
        return None
    return int(data.available)


def observe_host_memory():
    """Independent Windows point; never fill a historical simultaneous sample."""
    start=time.monotonic()
    free=None
    if os.name=="nt":
        try:
            free=_host_memory_bytes()
        except (OSError,ValueError,AttributeError):
            pass
    elapsed=time.monotonic()-start
    if elapsed>LIMIT:
        free=None
    mib=None if free is None else free//(1024**2)
    return {"schema":"E1-WINDOWS-MEMORY-POINT/1","available_mib":mib,
            "required_mib":6144,"point_pass":None if mib is None else mib>=6144,
            "elapsed_seconds":round(elapsed,6),"within_observation_budget":elapsed<=LIMIT,
            "joint_resource_admission":False,"stability_verified":False}


def observe():
    start = time.monotonic()
    state, free = "unsupported", None
    if os.name == "nt":
        try:
            # Child output consists only of a finite status and a numeric value.
            result = subprocess.run([sys.executable, "-B", __file__, "--internal-probe"],
                                    stdin=subprocess.DEVNULL, capture_output=True,
                                    timeout=LIMIT - 1, check=True)
            if len(result.stdout) > 256:
                raise ValueError
            state, free = json.loads(result.stdout)
            if state not in STATES or (state == "observed" and
                (type(free) is not int or not 0 <= free < 2**64)) or (
                    state != "observed" and free is not None):
                raise ValueError
        except (OSError, ValueError, TypeError, subprocess.SubprocessError):
            state, free = "probe_failed", None
    elapsed = time.monotonic() - start
    if elapsed > LIMIT:
        state, free = "probe_failed", None
    return {"schema_version": 1, "observation_kind": "windows_registry_volume_point",
            "status": state, "elapsed_seconds": round(elapsed, 6),
            "within_observation_budget": elapsed <= LIMIT,
            "vhd_mapping_verified": state == "observed",
            "vhd_backing_volume_available_bytes": free,
            "target_placement_verified": False, "physical_allocation_verified": False,
            "sustained_resource_stability_verified": False,
            "live_transfer_authorized": False, "gpu_execution_authorized": False}


if __name__ == "__main__":
    if sys.argv[1:] == ["--internal-probe"]:
        try:
            print(json.dumps(_sample()))
        except Exception:
            print(json.dumps(["probe_failed", None]))
    else:
        print(json.dumps(observe(), sort_keys=True, separators=(",", ":"), allow_nan=False))
