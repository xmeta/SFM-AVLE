"""Negative archive tests; no original evidence mutation or model calls."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import audit_decider_archive as a
from audit_composition_archives import materialize


def reject(fn,message):
    try:
        fn()
    except ValueError as exc:
        if message not in str(exc):
            raise AssertionError(str(exc)) from exc
    else:
        raise AssertionError("unexpected acceptance: "+message)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--reference-checkout",type=Path,required=True)
    p.add_argument("--wrong-reference",type=Path,required=True)
    args=p.parse_args()
    data=a.capture(args.archive)
    ref=args.reference_checkout.resolve()
    with TemporaryDirectory() as tmp:
        root=Path(tmp)/"archive"
        materialize(root,data)
        reject(lambda:a.audit(root,args.wrong_reference.resolve()),"wrong reference revision")
        reject(lambda:a.audit(root,root),"archive and checkout must be separate")
        for name,msg in [
            ("archive-index.json","index digest mismatch"),
            (a.PLAN,"archive digest mismatch"),
            (a.RESULTS+"/000-observation.json","archive digest mismatch"),
            (a.PROBE+"/response.json","archive digest mismatch"),
            ("descriptive-diagnostics.json","archive digest mismatch"),
            ("offline-audit.json","archive digest mismatch"),
        ]:
            f=root/name
            f.write_bytes(data[name]+b" ")
            reject(lambda:a.capture(root),msg)
            f.write_bytes(data[name])
        f=root/(a.RESULTS+"/035-attempt.json")
        f.unlink()
        reject(lambda:a.capture(root),"file set mismatch")
        f.write_bytes(data[a.RESULTS+"/035-attempt.json"])
        extra=root/"extra"
        extra.mkdir()
        reject(lambda:a.capture(root),"file set mismatch")
        extra.rmdir()
        extra.write_bytes(b"x")
        reject(lambda:a.capture(root),"file set mismatch")
        extra.unlink()
        f.unlink()
        f.symlink_to(args.archive.resolve()/a.RESULTS/"035-attempt.json")
        reject(lambda:a.capture(root),"archive symlink")
        f.unlink()
        f.write_bytes(data[a.RESULTS+"/035-attempt.json"])
        assert a.capture(root)==data
    print("Decider archive negative tests passed")


if __name__=="__main__":
    main()
