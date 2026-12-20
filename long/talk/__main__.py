import sys

from long.talk import Talk, analysis, opt, __doc__ as DOC


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--cut" in sys.argv:
        args.remove(opt("--cut"))
    if len(args) < 2:
        sys.exit(DOC)
    job, cmd, rest = args[0], args[1], args[2:]
    P = Talk(job, opt("--cut", "talk"))
    if cmd in ("frames", "track", "ocl", "passes"):
        getattr(analysis, cmd)(P)
    elif cmd == "plan":
        P.plan()
    elif cmd == "sheet":
        P.sheet()
    elif cmd == "base":
        P.base(*(int(x) for x in rest[:2])) if rest else P.base()
    elif cmd == "master":
        P.master()
    elif cmd == "preview":
        P.preview()
    else:
        sys.exit(DOC)


main()
