"""Read-only instantaneous WSL resource observation; never an admission."""
import json
import os
import re
import subprocess
import time

FLOORS = {"vram_free_mib": 5120, "wsl_available_mib": 4096,
          "host_available_mib": 6144}


def _uint(value):
    if not re.fullmatch(r"[0-9]{1,18}", value.strip()):
        raise ValueError("invalid numeric observation")
    return int(value)


def _command(argv, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=min(4, remaining), check=False)
    if result.returncode or len(result.stdout) > 4096:
        raise ValueError("probe failed")
    return result.stdout.decode("ascii").strip()


def observe():
    start = time.monotonic()
    deadline = start + 12
    data = {key: None for key in FLOORS}
    data.update(vram_total_mib=None, ext4_root_available_bytes=None)
    wsl = os.name == "posix" and "microsoft" in os.uname().release.lower()
    if wsl:
        try:
            with open("/proc/meminfo", encoding="ascii") as stream:
                match = re.search(r"^MemAvailable:\s+([0-9]+) kB$", stream.read(16384), re.M)
            if match:
                data["wsl_available_mib"] = _uint(match[1]) // 1024
        except (OSError, ValueError):
            pass
        try:
            raw = _command(["/usr/lib/wsl/lib/nvidia-smi",
                            "--query-gpu=memory.total,memory.free",
                            "--format=csv,noheader,nounits"], deadline)
            total, free = map(_uint, raw.split(","))
            if 0 <= free <= total and total > 0:
                data.update(vram_total_mib=total, vram_free_mib=free)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        try:
            raw = _command(["/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
                            "-NoProfile", "-NonInteractive", "-Command",
                            "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"], deadline)
            data["host_available_mib"] = _uint(raw) // 1024
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        try:
            if _command(["/usr/bin/findmnt", "-n", "-o", "FSTYPE", "-T", "/"], deadline) == "ext4":
                stat = os.statvfs("/")
                data["ext4_root_available_bytes"] = stat.f_bavail * stat.f_frsize
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    elapsed = time.monotonic() - start
    return {"schema_version": 1, "observation_kind": "instantaneous_read_only",
            "wsl_detected": wsl, "metrics": data,
            "thresholds_mib": dict(FLOORS),
            "point_threshold_met": {k: None if data[k] is None else data[k] >= v
                                    for k, v in FLOORS.items()},
            "elapsed_seconds": round(elapsed, 6),
            "within_observation_budget": elapsed <= 12,
            "vhd_backing_volume_available_bytes": None,
            "vhd_mapping_verified": False,
            "target_placement_verified": False,
            "physical_allocation_verified": False,
            "sustained_resource_stability_verified": False,
            "live_transfer_authorized": False,
            "gpu_execution_authorized": False}


def main():
    print(json.dumps(observe(), sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
