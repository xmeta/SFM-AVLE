"""Bounded Windows default-running registration/volume point, never target proof.

No WSL execution, directory scans, VHD content reads, or caller selection.
An explicit registry filename is mandatory. Private registration identities
exist only in the child process and are not included in the result.
"""
import json
import ntpath
import os
import subprocess
import sys
import time
import uuid

from . import local_information_gpu_backing_point as prior

LIMIT=12
STATES={"unsupported","running-ambiguous","default-unavailable",
        "registration-conflict","mapping-unknown","volume-unknown",
        "changed","observed","probe-failed"}


def _guid(value):
    if type(value) is not str or len(value)>40:
        raise ValueError("registration identifier")
    return uuid.UUID(value)


def _registry():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Lxss",
                        0,winreg.KEY_READ) as root:
        try:
            default=_guid(winreg.QueryValueEx(root,"DefaultDistribution")[0])
        except (FileNotFoundError,ValueError):
            default=None
        count=winreg.QueryInfoKey(root)[0]
        if count>128:
            raise ValueError("registration census")
        rows=[]
        for index in range(count):
            name=winreg.EnumKey(root,index)
            with winreg.OpenKey(root,name,0,winreg.KEY_READ) as key:
                ident=_guid(name)
                values=[winreg.QueryValueEx(key,k)[0] for k in
                        ("DistributionName","Version","BasePath")]
                try:
                    filename=winreg.QueryValueEx(key,"VhdFileName")[0]
                except FileNotFoundError:
                    filename=None
                if type(values[0]) is not str or not 0<len(values[0])<=256:
                    raise ValueError("registration name")
                rows.append((ident,*values,filename))
        return default,rows


def _select(running,default,rows):
    if not running or len(running)!=len({n.casefold() for n in running}):
        return "running-ambiguous",None,None
    if len(rows)!=len({r[0] for r in rows}):
        return "registration-conflict",None,None
    matches=[]
    for name in running:
        found=[r for r in rows if r[1].casefold()==name.casefold()]
        if len(found)!=1:
            return "registration-conflict",None,None
        matches.append(found[0])
    if len(matches)==1:
        chosen=matches[0]
        scope="sole-running"
    else:
        found=[r for r in matches if r[0]==default]
        if len(found)!=1:
            return "default-unavailable",None,None
        chosen=found[0]
        scope="registered-running-default"
    _,name,version,base,filename=chosen
    status,path=prior._candidate([name],[(name,version,base,filename)])
    if path is None:
        return ("unsupported" if status=="unsupported" else "mapping-unknown"),None,None
    # Reject an explicit conflicting registration of the same file.
    for row in rows:
        if row[0]==chosen[0]:
            continue
        _,n,v,b,f=row
        _,other=prior._candidate([n],[(n,v,b,f)])
        if other is not None and ntpath.normcase(other)==ntpath.normcase(path):
            return "registration-conflict",None,None
        # An unresolvable registration sharing the directory is ambiguous too.
        if other is None and type(b) is str and ntpath.normcase(b.removeprefix("\\\\?\\"))==ntpath.normcase(ntpath.dirname(path)):
            return "registration-conflict",None,None
    return "observed",scope,(chosen[0],path)


def _identity(path):
    s=os.lstat(path)
    if not s.st_dev or not s.st_ino:
        raise ValueError("file identity unavailable")
    return (s.st_dev,s.st_ino,s.st_mode,s.st_file_attributes)


def _sample():
    running=prior._running()
    default,rows=_registry()
    status,scope,selected=_select(running,default,rows)
    if selected is None:
        return [status,None,None]
    _,path=selected
    try:
        before=_identity(path)
        free=prior._volume(path)
        after=_identity(path)
    except (OSError,ValueError,AttributeError):
        return ["volume-unknown",None,None]
    if free is None:
        return ["volume-unknown",None,None]
    new_default,new_rows=_registry()
    if (before!=after or default!=new_default or rows!=new_rows
            or running!=prior._running()
            or _select(running,new_default,new_rows)!=(status,scope,selected)):
        return ["changed",None,None]
    return ["observed",scope,free]


def observe():
    start=time.monotonic()
    status,scope,free="unsupported",None,None
    if os.name=="nt":
        try:
            result=subprocess.run([sys.executable,"-B","-m",__name__,"--internal-probe"],
                                  stdin=subprocess.DEVNULL,capture_output=True,
                                  timeout=LIMIT-1,check=True)
            if len(result.stdout)>256:
                raise ValueError("probe output bound")
            status,scope,free=json.loads(result.stdout)
            if (status not in STATES or
                (status=="observed" and (scope not in ("sole-running","registered-running-default")
                                         or type(free) is not int or not 0<=free<2**64)) or
                (status!="observed" and (scope is not None or free is not None))):
                raise ValueError("probe schema")
        except (OSError,ValueError,TypeError,subprocess.SubprocessError):
            status,scope,free="probe-failed",None,None
    elapsed=time.monotonic()-start
    if elapsed>LIMIT:
        status,scope,free="probe-failed",None,None
    return {"schema":"E1-VHD-BINDING-POINT/1","status":status,
            "scope":scope,"registered_running_volume_point_verified":status=="observed",
            "available_bytes":free,"elapsed_seconds":round(elapsed,6),
            "within_observation_budget":elapsed<=LIMIT,
            "prior_experiment_target_identity_verified":False,
            "physical_allocation_verified":False,"joint_resource_admission":False,
            "sustained_io_verified":False,"live_transfer_authorized":False}


if __name__=="__main__":
    if sys.argv[1:]==["--internal-probe"]:
        try:
            print(json.dumps(_sample(),separators=(",",":")))
        except Exception:
            print(json.dumps(["probe-failed",None,None]))
    elif len(sys.argv)==1:
        # A module launched with -m has __name__ == "__main__"; use the
        # imported module name for the internal bounded subprocess.
        from .local_information_gpu_vhd_binding_point import observe
        print(json.dumps(observe(),sort_keys=True,separators=(",",":")))
    else:
        raise SystemExit(2)
