"""K1 (host only): R102 of cpp in the order of c2x -xP.  The model of c2gegen xpush applies R102 to the OUTPUT of the shipped c2; c2x applies it
BEFORE the optimiser (xqpre), which changes loop windows (codemove).  Here: s0 -> `ldk rT,#k ; ldb DST,rlT` (text) -> host c2 plain -> model rules
(uspace.c2_cpp_s with pre=True) and compare with the c2x output MOD.sn.  Result 2026-12-10: cpy equal, cpp.cpp one block (L81 loop, depends on R1/R4/R5 node counts).
Usage: python3 -I tools/userspace/cpp102.py DIR MOD [d]   (DIR holds MOD.s0 and MOD.sn; host c2 built by hostc2.py bauen)"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import sys, os, re, subprocess, difflib, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c2gegen as g, uspace as U, xcc
n = "cpp"; d = sys.argv[1].rstrip("/") + "/"; m = sys.argv[2]
s0 = open(d + m + ".s0", encoding="latin-1").read()
sn = open(d + m + ".sn", encoding="latin-1").read()


def pre(t):
    out = []
    for a in t.split("\n"):
        k = re.match(r"ldb\t([^,]+),#%([0-9A-F]+)$", a)
        if k:
            tt = "3" if "r2" in k.group(1) else "2"
            v = int(k.group(2), 16)
            out.append(("ldk\tr%s,#%%%s" if v <= 15 else "ld\tr%s,#%%%s") % (tt, k.group(2)))
            out.append("ldb\t%s,rl%s" % (k.group(1), tt))
        else:
            out.append(a)
    return "\n".join(out)


tmp = tempfile.mkdtemp()
open(tmp + "/pre.s0", "w", encoding="latin-1").write(pre(s0))
subprocess.run([pfade.ort("userspace", "c2", "work", "host", "c2"), tmp + "/pre.s0", tmp + "/pre.s"], check=True)
s = open(tmp + "/pre.s", encoding="latin-1").read()
_t, cnt = U.c2_emu_s("", (), False); alle = set(cnt)
akt = g.regelsatz(n, xcc.REGELN, ("R3", "R33", "R39"))
y, c = U.c2_emu_s(s, (alle - akt), False, False, False, False, False)
y, _ = U.c2_cpp_s(y, False, True); y, _ = U.c2_cpp_hz(y)
if len(sys.argv) > 3:
    for l in difflib.unified_diff(y.split("\n"), sn.split("\n"), "model", "c2x", n=4, lineterm=""):
        print(l)
else:
    print(m, "EQUAL" if y == sn else "DIFFERS")
