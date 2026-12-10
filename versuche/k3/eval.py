"""K3 eval: run host c2 on a snippet c1 output and score every function against the reference (c2 with the rule ON = original code).
usage: eval.py PROG(ed|cpp) SNIP.s  [--flags F] [--noc]
Score = number of differing lines (difflib, labels normalised, R4 pairs `ld r0,X ; cp r0,Y` -> `cp X,Y` if --noc)."""
import re, sys, subprocess, difflib, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
HOST = ROOT + "/userspace/c2/work/host/"
K = "/tmp/claude-1000/k3/"
prog, snip = sys.argv[1], sys.argv[2]
cfg = {"ed": ("c2_c2xed", "pcmzkwWs73tr56andgoquv", "E", K + "ed_E.s", {"xa": "address", "xs": "setall", "xd": "dosub", "xn": "substitu", "xm": "main", "xc": "compile", "xv": "move"}),
       "cpy": ("c2_c2xcpp", "pcmkwWs73tr56eandgoquv", "P", K + "cpy_P.s", {"yq": "yyparse"}),
       "cpp": ("c2_c2xcpp", "pcmkwWs73tr56eandgoquv", "P", K + "cpp_P.s", {"ys": "strdex", "yb": "subst", "yp": "main"})}[prog]
binname, base, rule, refs, mp = cfg
noc = "--noc" in sys.argv
flags = base.replace("c", "") if noc else base
ref_on = "-x" + base + rule
tmp = K + "tmp_" + os.path.basename(snip)
subprocess.run([HOST + binname, "-x" + flags, snip, tmp + ".off.s"], check=True)
subprocess.run([HOST + binname, "-x" + flags + rule, snip, tmp + ".on.s"], check=True)


def blocks(path):
    t = open(path, encoding="latin-1").read()
    d = {}
    for m in re.finditer(r"^~~(\w+):\n(.*?)^end ", t, re.S | re.M):
        d[m.group(1)] = m.group(2)
    return d


def norm(t):
    t = re.sub(r"\bL\d+\b", "L", t)
    ls = [l.strip() for l in t.split("\n") if l.strip() and not l.startswith("~")]
    if noc:
        o = []
        i = 0
        while i < len(ls):
            m = re.match(r"ld\tr0,(.*)$", ls[i])
            if m and i + 1 < len(ls) and re.match(r"cp\tr0,", ls[i + 1]):
                o.append("cp\t%s,%s" % (m.group(1), ls[i + 1].split(",", 1)[1]))
                i += 2
                continue
            o.append(ls[i])
            i += 1
        ls = o
    return ls


ref = blocks(refs)
off, on = blocks(tmp + ".off.s"), blocks(tmp + ".on.s")
for n in sorted(off):
    m = re.match(r"^([xy][a-z])\w*$", n)
    if not m or m.group(1) not in mp or n in mp.values():
        continue
    if n in ref:
        continue
    f = mp[m.group(1)]
    r = norm(ref[f])
    for tag, src in (("off", off[n]), ("on", on[n])):
        c = norm(src)
        sm = difflib.SequenceMatcher(None, r, c, autojunk=False)
        d = sum((i2 - i1) + (j2 - j1) for t, i1, i2, j1, j2 in sm.get_opcodes() if t != "equal")
        print("%-5s %-9s %-3s diff=%d" % (n, f, tag, d))
# base forms
for f in set(mp.values()):
    if f in off and f in ref:
        r = norm(ref[f])
        for tag, src in (("off", off[f]), ("on", on[f])):
            c = norm(src)
            sm = difflib.SequenceMatcher(None, r, c, autojunk=False)
            d = sum((i2 - i1) + (j2 - j1) for t, i1, i2, j1, j2 in sm.get_opcodes() if t != "equal")
            print("%-5s %-9s %-3s diff=%d   (base form)" % ("-", f, tag, d))
