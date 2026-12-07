"""Function-level comparison of an original program and our build (used for W6n c1 and W7v as).

  fnvergleich.py sizes PROG              function sizes (entries = `call csv`) that differ, original vs. build
  fnvergleich.py diff  PROG OADDR BADDR  instruction diff of one function (hex entry addresses from `sizes`)
  fnvergleich.py relist PROG LO HI      re-disassemble the build with a code entry at every DW gap in [LO, HI) (hex), until none is
                                         left: unoptimized code (W7w: encode of as) has unreachable blocks after jumps that the
                                         generated map misses.  Writes neu_x.lst.relist next to neu_x.lst; sizes/diff use it if present
                                         (it is stale after the next `vergleich`: run relist again).
  fnvergleich.py snip  PROG DIR [--xcc|--noopt]  (--xcc: xcc with the c2x letters of PROG instead of the shipped c2; --noopt: c1 output)
                                                 compile DIR/*.c in the guest with the shipped `cc -O -S` (headers of userspace/PROG);
                                         writes DIR/NAME.s.  Use a fresh DIR for every experiment.

Listings: userspace/PROG/work/PROG.lst (original) and work/bau/neu_x_a/neu_x.lst (build, written by `pipeline.py vergleich PROG --ist neu_x`).
Operands that look like addresses are masked (>= 0x4800 for as; adjust LIMIT for other programs).
"""
import difflib
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIMIT = {"as": 0x4800, "c1": 0x7000}          # first value treated as an address
LINE = re.compile(r"^([0-9A-F]{4})  ([0-9A-F ]+?)  +(\S.*)$")


def listing(path):
    return [(int(m.group(1), 16), m.group(3)) for m in (LINE.match(l.rstrip()) for l in open(path, errors="replace")) if m]


def paths(prog):
    w = os.path.join(ROOT, "userspace", prog, "work")
    b = os.path.join(w, "bau", "neu_x_a", "neu_x.lst")
    if os.path.exists(b + ".relist") and os.path.getmtime(b + ".relist") >= os.path.getmtime(b):
        b += ".relist"
    return os.path.join(w, prog + ".lst"), b


def relist(prog, lo, hi):
    sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
    import uspace
    d = os.path.join(ROOT, "userspace", prog, "work", "bau", "neu_x_a")
    k = open(os.path.join(d, "neu_x.k")).read()
    kp = os.path.join(d, "neu_x.k.relist")
    for _ in range(50):
        open(kp, "w").write(k)
        o, _ = uspace.listing(os.path.join(d, "neu_x.raw"), kp)
        new = [a for a in (int(m.group(1), 16) for m in re.finditer(r"^([0-9A-F]{4})  [0-9A-F ]+?\s+DW\s", o, re.M)) if lo <= a < hi]
        if not new:
            break
        k += "".join("code %04X\n" % a for a in new)
    open(os.path.join(d, "neu_x.lst.relist"), "w").write(o)
    print("gaps left in range:", len(new))


def functions(ins):
    """[(entry, size)]; the last entry runs to the end of the listing and is not meaningful."""
    st = [a for a, t in ins if re.match(r"CALL\s+csv$", t)]
    return [(a, b - a) for a, b in zip(st, st[1:])]


def key(text, limit):
    mn, _, ops = text.partition(" ")
    if mn in ("JR", "JP", "CALL", "DJNZ", "DBJNZ"):
        p = ops.strip().split(",")
        return ("J " if mn in ("JR", "JP") else mn + " ") + (p[0] + ",L" if len(p) > 1 else "L")

    def mask(m):
        v = int(m.group(1), 16)
        return "ADDR" if v >= limit and v < 0xF000 else m.group(0)

    # `L69A8` has no word boundary between L and the digits: the prefix is an alternative of its own (W7w)
    return mn + " " + re.sub(r"(?:\bL|%|\b)([0-9A-F]{4})\b", mask, ops.strip())


def main(argv):
    cmd, prog = argv[1], argv[2]
    if cmd == "relist":
        relist(prog, int(argv[3], 16), int(argv[4], 16))
        return 0
    if cmd == "snip":
        sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
        import uspace
        d = argv[3]
        src = {os.path.basename(f)[:-2]: open(f, encoding="latin-1").read() for f in sorted(glob.glob(os.path.join(d, "*.c")))}
        hdr = {os.path.basename(f): open(f, "rb").read() for f in glob.glob(os.path.join(ROOT, "userspace", prog, "*.h"))}
        xa = None
        if "--xcc" in argv:       # W7w: compile with xcc and the program's c2x letters (as the modules of `bau PROG --xcc` with rule sites)
            import pipeline
            xa = pipeline.xcc_einstellung(prog, src)
        fl = "-s" if "--noopt" in argv else "-O -s"     # W7w: --noopt = the c1 output (no c2), to see what c2 starts from
        for n, r in uspace.gast_bauen(os.path.join(d, "w"), src, hdr, flags=fl, asm=True, parallel=2, xcc=xa).items():
            open(os.path.join(d, n + ".s"), "w", encoding="latin-1").write(r["s"] or "")
            print(n, len(r["s"] or ""), r["err"][:200])
        return 0
    o, b = (listing(p) for p in paths(prog))
    fo, fb = functions(o), functions(b)
    if cmd == "sizes":
        sm = difflib.SequenceMatcher(None, [s for _, s in fo], [s for _, s in fb], autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                print(tag, "orig", ["%04X:%d" % x for x in fo[i1:i2]], "built", ["%04X:%d" % x for x in fb[j1:j2]])
        return 0
    parts = []
    for ins, fns, addr in ((o, fo, int(argv[3], 16)), (b, fb, int(argv[4], 16))):
        size = dict(fns)[addr]
        parts.append([(a, t) for a, t in ins if addr <= a < addr + size])
    lim = LIMIT.get(prog, 0x4800)
    sm = difflib.SequenceMatcher(None, [key(t, lim) for _, t in parts[0]], [key(t, lim) for _, t in parts[1]], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        print("==", tag)
        for a, t in parts[0][max(i1 - 2, 0):i1]:
            print("    . %04X %s" % (a, t))
        for a, t in parts[0][i1:i2][:20]:
            print("  O %04X %s" % (a, t))
        for a, t in parts[1][j1:j2][:20]:
            print("  B %04X %s" % (a, t))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
