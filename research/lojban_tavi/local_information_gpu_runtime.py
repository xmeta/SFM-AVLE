"""E1 isolated official CUDA 12.8 runtime assembly and static verification.

No model load, GPU context creation, server launch, network or package install.
Only known official archive members are copied. All outputs are exclusive.
"""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import signal
import subprocess
import tarfile

from . import local_information_gpu_environment as env
from . import local_information_pilot as pilot

ENVIRONMENT = "SFM-AVLE-LOCAL-GPU-E1"
SOURCE_COMMIT = "171527522610996f5f0acf12334e185156ca8f44"
TAG = "b12774"
CUDA_ABI = "12.8"
ARCHIVES = {
    "llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz": (220356732, "0b21de91989e04e7cca05a320b1c075046ce427b59256ba51038df61e52bd5fe"),
    "cudart-llama-b12774-bin-ubuntu-cuda-12.8-x64.tar.gz": (594377009, "b8fd3ce0bf1a3f437bcd2b2df81e635828d58f3c9f0606faddbe813d56589590"),
}
CUDA_NAMES = {"libcudart.so.12", "libcublas.so.12", "libcublasLt.so.12"}
DRIVER_DIR = Path("/usr/lib/wsl/lib")
MODEL_BYTES = 2104932768
require = pilot.require


def identity(path):
    p = Path(path)
    require(p.is_file(), "regular file required")
    h = hashlib.sha256()
    n = 0
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
            n += len(chunk)
    require(n == p.stat().st_size, "file size changed")
    return {"sha256": h.hexdigest(), "bytes": n}


def write_json(path, value):
    with Path(path).open("xb") as f:
        f.write(pilot.old.encoded(value))


def run_static(argv, library_dir, timeout=30):
    return subprocess.run([str(x) for x in argv], env=process_environment(library_dir),
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=timeout, check=False)


def process_environment(library_dir):
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
            "LD_LIBRARY_PATH": str(Path(library_dir).resolve()) + ":" + str(DRIVER_DIR)}


def parent_library_pins():
    _, m = pilot.parents()
    return m["runtime_dependencies"]


def archive_selection(archive, destination, wanted, byte_limit):
    """Stream selected regular members; defer and flatten safe intra-archive aliases."""
    records, aliases = {}, {}
    total = 0
    with tarfile.open(archive, "r|gz") as f:
        for m in f:
            p = PurePosixPath(m.name)
            require(not p.is_absolute() and ".." not in p.parts, "unsafe archive path")
            name = p.name
            if name not in wanted:
                continue
            require(name not in records and name not in aliases, "duplicate selected member")
            if m.issym() or m.islnk():
                link = PurePosixPath(m.linkname)
                require(not link.is_absolute() and ".." not in link.parts and link.name in wanted,
                        "unsafe archive alias")
                aliases[name] = link.name
                continue
            require(m.isfile() and 0 < m.size <= byte_limit-total, "member size/type")
            total += m.size
            src = f.extractfile(m)
            require(src is not None, "archive member")
            with src, (destination/name).open("xb") as dst:
                shutil.copyfileobj(src, dst, 1024*1024)
            records[name] = identity(destination/name)
    while aliases:
        done = []
        for name, target in aliases.items():
            if target in records:
                total += records[target]["bytes"]
                require(total <= byte_limit, "alias budget")
                with (destination/target).open("rb") as src, (destination/name).open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1024*1024)
                records[name] = identity(destination/name)
                done.append(name)
        require(bool(done), "unresolved archive alias")
        for name in done:
            del aliases[name]
    require(set(records) == set(wanted), "archive census")
    return records


def parse_ldd(stdout):
    """Extract loader-resolved paths; reject missing and unrecognized records."""
    result = {}
    for line in stdout.splitlines():
        s = line.strip()
        if not s or s.startswith("linux-vdso.so.1 "):
            continue
        require("not found" not in s, "unresolved dependency")
        m = re.fullmatch(r"(\S+) => (/\S+) \(0x[0-9a-fA-F]+\)", s)
        if m:
            name, path = m.groups()
        else:
            m = re.fullmatch(r"(/\S+) \(0x[0-9a-fA-F]+\)", s)
            require(m is not None, "unrecognized loader record")
            path = m.group(1)
            name = Path(path).name
        require(name not in result, "duplicate dependency name")
        result[name] = Path(path)
    require(bool(result), "empty loader inventory")
    return result


def static_dependencies(server, library_dir, names, evidence=None):
    """Use ldd only on the pinned official runtime, not arbitrary executables."""
    directory = Path(library_dir).resolve()
    found = {}
    hashes = {}
    def cached(p):
        p = Path(p).resolve()
        if p not in hashes:
            hashes[p] = identity(p)
        return hashes[p]
    # Dynamic backends are dlopened rather than NEEDED by the entry executable.
    # Inspect every unique bundled ELF, including optional CPU backends.
    targets = [Path(server)] + [directory/n for n in sorted(names)]
    seen = set()
    for p in targets:
        digest = cached(p)["sha256"]
        if digest in seen:
            continue
        seen.add(digest)
        r = run_static(["/usr/bin/ldd", p], directory)
        if evidence is not None:
            write_json(evidence/(p.name+".ldd.json"), {"returncode": r.returncode,
                        "stdout": r.stdout, "stderr": r.stderr})
        require(r.returncode == 0, "loader inspection failed")
        for name, path in parse_ldd(r.stdout).items():
            actual = cached(path)
            item = {"name": name, **actual,
                    "origin": "isolated" if path.resolve().parent == directory else "system"}
            if name in names:
                require(item["origin"] == "isolated" and actual == cached(directory/name),
                        "bundled dependency resolved outside isolation")
            if name in found:
                require(found[name] == item, "inconsistent dependency resolution")
            found[name] = item
    require(CUDA_NAMES | {"libcuda.so.1"} <= set(found), "CUDA closure missing")
    require(all(found[n]["origin"] == "isolated" for n in CUDA_NAMES), "CUDA libraries outside isolation")
    return [found[n] for n in sorted(found)]


def validate_manifest(m):
    require(type(m) is dict and m.get("environment") == ENVIRONMENT and m.get("status") == "STATIC-VERIFIED",
            "static manifest")
    require(m.get("source_commit") == SOURCE_COMMIT and m.get("cuda_abi") == CUDA_ABI, "source/ABI")
    require(m.get("model_sha256") == env.MODEL_PIN and m.get("model_bytes") == MODEL_BYTES
            and m.get("server_sha256") == env.CPU_SERVER_PIN, "pinned model/server")
    require(m.get("server_args") == env.build()["server_args"], "argument identity")
    require(m.get("evaluation_posts_authorized") is False and m.get("startup_authorized") is False,
            "execution gate")
    pins = parent_library_pins()
    libs = m.get("libraries")
    require(type(libs) is list and len(libs) == len(pins)+len(CUDA_NAMES), "library census")
    seen = {}
    for x in libs:
        name = x["name"]
        require(name in set(pins)|CUDA_NAMES and name not in seen, "library name")
        require(type(x["bytes"]) is int and x["bytes"] > 0 and re.fullmatch(r"[0-9a-f]{64}", x["sha256"]), "library pin")
        if name in pins:
            require(x["sha256"] == pins[name], "historical bundled library changed")
        seen[name] = x
    require(set(seen) == set(pins)|CUDA_NAMES, "library census")
    return seen


def verify_identity(manifest, model, server, library_dir):
    """Recheck actual local bytes and loader closure; no inference or launch."""
    seen = validate_manifest(manifest)
    d = Path(library_dir).resolve()
    require(Path(server).resolve().parent == d and Path(server).name == "llama-server",
            "isolated server location")
    require(identity(model) == {"sha256": env.MODEL_PIN, "bytes": MODEL_BYTES}, "model pin")
    require(identity(server) == {"sha256": env.CPU_SERVER_PIN, "bytes": manifest["server_bytes"]}, "server pin")
    actual = {p.name for p in d.iterdir() if p.name.startswith("lib")}
    require(actual == set(seen), "extra/missing runtime library")
    for name, record in seen.items():
        p = d/name
        require(not p.is_symlink() and identity(p) == {k: record[k] for k in ("sha256","bytes")}, "library bytes")
    require(static_dependencies(server, d, seen) == manifest["resolved_dependencies"], "dependency closure changed")
    return {"status": "STATIC-IDENTITY-VERIFIED", "actual_readiness_verified": False,
            "evaluation_posts": 0}


def assemble(archive_dir, model, output):
    """Reconstruct from two verified release assets; fail closed and preserve outputs."""
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86_64 only")
    output = Path(output)
    output.mkdir(exist_ok=False)
    evidence = output/"private-static"
    evidence.mkdir()
    libs = output/"runtime"
    libs.mkdir()
    try:
        require(shutil.disk_usage(output).free >= 2*1024**3, "insufficient local disk")
        for name, (size, sha) in ARCHIVES.items():
            require(identity(Path(archive_dir)/name) == {"sha256": sha, "bytes": size}, "release archive pin")
            write_json(evidence/(name+".verified.json"), {"sha256":sha,"bytes":size})
        require(identity(model) == {"sha256": env.MODEL_PIN, "bytes": MODEL_BYTES}, "model pin")
        write_json(evidence/"model.verified.json", {"sha256":env.MODEL_PIN,"bytes":MODEL_BYTES})
        pins = parent_library_pins()
        first, second = [Path(archive_dir)/n for n in ARCHIVES]
        rec = archive_selection(first, libs, set(pins)|{"llama-server"}, 512*1024**2)
        require(rec["llama-server"]["sha256"] == env.CPU_SERVER_PIN, "server pin")
        require(all(rec[n]["sha256"] == sha for n, sha in pins.items()), "historical library pins")
        rec.update(archive_selection(second, libs, CUDA_NAMES, 1024**3))
        server = libs/"llama-server"
        server.chmod(0o755)
        dep = static_dependencies(server, libs, set(pins)|CUDA_NAMES, evidence)
        manifest = {"environment": ENVIRONMENT, "status": "STATIC-VERIFIED",
            "source_commit": SOURCE_COMMIT, "release_tag": TAG, "cuda_abi": CUDA_ABI,
            "archives": [{"name": n, "bytes": s, "sha256": h} for n,(s,h) in ARCHIVES.items()],
            "model_sha256": env.MODEL_PIN, "model_bytes": MODEL_BYTES,
            "server_sha256": rec["llama-server"]["sha256"], "server_bytes": rec["llama-server"]["bytes"],
            "libraries": [{"name": n, **rec[n]} for n in sorted(set(pins)|CUDA_NAMES)],
            "resolved_dependencies": dep, "server_args": env.build()["server_args"],
            "source_sha256": identity(__file__)["sha256"],
            "environment_policy": {"PATH": ["system-usr-bin","system-bin"], "LANG": "C.UTF-8",
                                   "LD_LIBRARY_PATH": ["isolated-runtime", "WSL-driver-directory"]},
            "build_method": "official prebuilt release assembly; no source compilation",
            "compiler": None, "build_flags": None, "actual_sm75_verified": False,
            "startup_authorized": False, "evaluation_posts_authorized": False,
            "actual_readiness_verified": False, "context_verified": False}
        validate_manifest(manifest)
        write_json(output/"static-manifest.json", manifest)
        write_json(output/"status.json", {"status": "STATIC-VERIFIED", "evaluation_posts": 0})
        return manifest
    except BaseException as exc:
        write_json(evidence/"failure.json", {"type": type(exc).__name__, "message": str(exc)})
        write_json(output/"status.json", {"status": "BLOCKED", "evaluation_posts": 0})
        raise


def stage_existing(server_dir, cuda_dir, output):
    """Separate partial route after a full assembly deadline.

    Copy only the pinned existing server/dependencies and the three official
    CUDA SONAME candidates. Neither current model nor archived provenance of
    these three copies is established by this route. Never accepted by
    validate_manifest() or by the real diagnostic gate.
    """
    require(platform.system()=="Linux" and platform.machine()=="x86_64","Linux x86_64 only")
    output=Path(output)
    output.mkdir(exist_ok=False)
    evidence=output/"private-static"
    evidence.mkdir()
    libs=output/"runtime"
    libs.mkdir()
    try:
        require(shutil.disk_usage(output).free>=2*1024**3,"insufficient local disk")
        pins=parent_library_pins()
        records={}
        for name in sorted(set(pins)|CUDA_NAMES|{"llama-server"}):
            src=(Path(cuda_dir) if name in CUDA_NAMES else Path(server_dir))/name
            require(src.is_file(),"candidate file missing")
            dst=libs/name
            with src.open("rb") as f, dst.open("xb") as g:
                shutil.copyfileobj(f,g,1024*1024)
            rec=identity(dst)
            if name in pins:
                require(rec["sha256"]==pins[name],"historical library pin")
            elif name=="llama-server":
                require(rec["sha256"]==env.CPU_SERVER_PIN,"historical server pin")
            records[name]=rec
            write_json(evidence/(name+".staged.json"),rec)
        (libs/"llama-server").chmod(0o755)
        deps=static_dependencies(libs/"llama-server",libs,set(pins)|CUDA_NAMES,evidence)
        m={"environment":ENVIRONMENT,"status":"STAGED-LOADER-VERIFIED-MODEL-UNVERIFIED",
           "source_commit":SOURCE_COMMIT,"cuda_abi":CUDA_ABI,"server_sha256":records["llama-server"]["sha256"],
           "server_bytes":records["llama-server"]["bytes"],"model_expected_sha256":env.MODEL_PIN,
           "model_verified_in_this_route":False,"archive_to_cuda_member_provenance_verified":False,
           "libraries":[{"name":n,**records[n]} for n in sorted(set(pins)|CUDA_NAMES)],
           "resolved_dependencies":deps,"server_args":env.build()["server_args"],
           "environment_policy":{"PATH":["system-usr-bin","system-bin"],"LANG":"C.UTF-8",
                                  "LD_LIBRARY_PATH":["isolated-runtime","WSL-driver-directory"]},
           "source_sha256":identity(__file__)["sha256"],"actual_readiness_verified":False,
           "startup_authorized":False,"evaluation_posts_authorized":False}
        write_json(output/"partial-manifest.json",m)
        write_json(output/"status.json",{"status":m["status"],"evaluation_posts":0})
        return m
    except BaseException as exc:
        write_json(evidence/"failure.json",{"type":type(exc).__name__,"message":str(exc)})
        write_json(output/"status.json",{"status":"BLOCKED","evaluation_posts":0})
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive-dir", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--stage-server-dir",type=Path)
    p.add_argument("--stage-cuda-dir",type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    def interrupted(_signum,_frame):
        raise TimeoutError("assembly supervisor deadline")
    previous=signal.signal(signal.SIGTERM,interrupted)
    try:
        if a.stage_server_dir is not None or a.stage_cuda_dir is not None:
            require(a.stage_server_dir is not None and a.stage_cuda_dir is not None and a.archive_dir is None and a.model is None,"partial staging arguments")
            m=stage_existing(a.stage_server_dir,a.stage_cuda_dir,a.output)
        else:
            require(a.archive_dir is not None and a.model is not None,"full assembly arguments")
            m=assemble(a.archive_dir, a.model, a.output)
    finally:
        signal.signal(signal.SIGTERM,previous)
    print(pilot.old.digest(pilot.old.encoded(m)))


if __name__ == "__main__":
    main()
