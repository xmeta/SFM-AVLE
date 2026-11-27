"""Negative checks only on temporary copies of fixed evidence."""
import argparse
from pathlib import Path
import shutil
import tempfile

import audit_composition_archives as a
from test_archive_audit import reject


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--parent",type=Path,required=True)
    p.add_argument("--supplement",type=Path,required=True)
    p.add_argument("--reference-checkout",type=Path,required=True)
    p.add_argument("--diagnostics-checkout",type=Path,required=True)
    x=p.parse_args()
    ref=x.reference_checkout.resolve()
    diag=x.diagnostics_checkout.resolve()
    a.verify_checkout(ref,a.REFERENCE)
    a.verify_checkout(diag,a.DIAGNOSTICS)
    reject(lambda:a.verify_checkout(ref,a.DIAGNOSTICS),"wrong reference revision")
    reject(lambda:a.verify_checkout(diag,a.REFERENCE),"wrong reference revision")
    for source,kind,targets in (
        (x.parent,a.PARENT,("or-comp-pilot-001.results/en-report.json","or-comp-pilot-001-diagnostics.json")),
        (x.supplement,a.SUPPLEMENT,("en-supplement-runner.py","summary.json"))):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/kind
            shutil.copytree(source,root)
            before=a.capture_archive(root,kind)
            for name in targets+("archive-index.json",):
                path=root/name
                raw=path.read_bytes()
                path.write_bytes(raw+b"\n")
                reject(lambda:a.capture_archive(root,kind),
                       "archive index digest mismatch" if name=="archive-index.json" else "archive digest mismatch")
                path.write_bytes(raw)
            extra=root/"extra"
            extra.mkdir()
            reject(lambda:a.capture_archive(root,kind),"archive file set mismatch")
            extra.rmdir()
            path=root/targets[0]
            path.unlink()
            reject(lambda:a.capture_archive(root,kind),"archive file set mismatch")
            path.symlink_to(source.resolve()/targets[0])
            reject(lambda:a.capture_archive(root,kind),"archive symlink")
            path.unlink()
            path.write_bytes(before[targets[0]])
            assert a.capture_archive(root,kind)==before
    print("Composition archive negative checks passed")


if __name__=="__main__":
    main()
