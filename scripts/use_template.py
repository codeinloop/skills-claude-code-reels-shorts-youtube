#!/usr/bin/env python3
"""Copy an editing template into a job.

usage: use_template.py <job> short [--force]   templates/social/{build_social.py,template.html} → projects/<job>/social/
       use_template.py <job> long  [--force]   templates/long/plan_cuts.py → projects/<job>/transcript/

Never overwrites an edited copy without --force.
"""
import pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SETS = {"short": ("social", ["social/build_social.py", "social/template.html"]),
        "long": ("transcript", ["long/plan_cuts.py"])}

if len(sys.argv) < 3 or sys.argv[2] not in SETS:
    sys.exit(__doc__)
job, kind, force = sys.argv[1], sys.argv[2], "--force" in sys.argv
jdir = ROOT / "projects" / job
if not jdir.is_dir():
    sys.exit(f"no job folder {jdir} — run scripts/new_job.sh first")
sub, files = SETS[kind]
dst = jdir / sub
dst.mkdir(exist_ok=True)
for f in files:
    src, out = ROOT / "templates" / f, dst / pathlib.Path(f).name
    if out.exists() and not force:
        print(f"kept (exists): {out}  — use --force to overwrite")
        continue
    shutil.copy(src, out)
    print(f"copied -> {out}")
