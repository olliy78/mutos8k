#!/usr/bin/env python3
"""hostc2 (W7w): the reconstructed MUTOS c2 (userspace/c2/c20.c, c21.c, c2.h, c2x_*/c2N.c) as a native i386 Linux program.

  bauen [--variante NAME]   build work/host/c2[_NAME] (NAME from c2gegen.VARIANTEN, e.g. c2x, c2xas; default: the plain c2, no defines)
  lauf [--variante NAME] [-x<letters>] IN.s OUT.s   run it like the guest c2: `c2 [-x..] IN OUT`
  vergleich [--variante NAME] [--flags -xD] [--paare .s0:.s]  run on every pair of userspace/c2/work/gegen and count equal/different

The sources are NOT changed.  The shell (tools/userspace/hostc2/): include/stdio.h (shadows <stdio.h>), shim.c (raw system calls,
stdio subset, sbrk over a zero-filled arena).  The only text edit of the sources is done on the copies in work/host/src: the
pre-K&R initialiser syntax `int conds[] {` gets an `=` (gcc does not know it).  int and pointers are 32 bit (gcc -m32, no libc),
as the sources cast pointers to int.  Run with python3 -I.
"""
import argparse
import os
import re
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import uspace as U       # noqa: E402
import c2gegen as G      # noqa: E402

C2DIR = os.path.join(U.REPO, "userspace", "c2")
HOST = os.path.join(C2DIR, "work", "host")
SCHALE = os.path.join(HIER, "hostc2")
# module per define (see c2gegen.var)
ZUSATZ = {"C2X_ED": "c2x_ed/c22.c", "C2X_CPP": "c2x_cpp/c23.c", "C2X_K": "c2x_k/c25.c", "C2X_C1": "c2x_c1/c26.c",
          "C2X_AS": "c2x_as/c27.c", "C2X_HZ": "c2x_hz/c24.c"}


def defines(variante):
    if not variante:
        return []
    return list(G.VARIANTEN[variante])


def exe(variante):
    return os.path.join(HOST, "c2" + ("_" + variante if variante else ""))


def lese(p):
    return open(p, encoding="latin-1").read()


def bauen(variante=None):
    defs = defines(variante)
    src = os.path.join(HOST, "src" + ("_" + variante if variante else ""))
    os.makedirs(src, exist_ok=True)
    mods = ["c20.c", "c21.c"] + [ZUSATZ[d] for d in defs if d in ZUSATZ]
    objs = []
    for m in mods:
        t = lese(os.path.join(C2DIR, m))
        # pre-K&R initialiser `type name[] {` -> `type name[] = {`
        t = re.sub(r"^((?:struct\s+\w+|int|char)\s+\w+\[\w*\])\s*\{", r"\1 = {", t, flags=re.M)
        # iterate() dereferences nonlab(p->ref) == NULL for the op-0 nodes (comments, `G`/`I` lines): the guest reads address 0 (harmless,
        # *Annahme*: the byte there is neither JBR nor JMP), the host would crash.  Host shell: NULL -> a zeroed node.
        t = t.replace("rp = nonlab(p->ref);", "rp = hostnl(nonlab(p->ref));")
        # retopt() runs on the chunk before the first `E` too, where there is no `call csv`: p == NULL, the guest reads low memory (*Annahme*: no
        # match, the result is 0); the host returns 0
        t = t.replace("for (q = p->forw; q->op==0 && *q->code=='!'; q = q->forw)", "if (p == 0)\n\t\treturn(0);\n\tfor (q = p->forw; q->op==0 && *q->code=='!'; q = q->forw)")
        # iterate(): `p->op<=CBR` also matches the op-0 nodes whose ref is NULL; the guest then walks `rp->back` from low memory (*Annahme*:
        # never equal to p1, no effect); the host skips the block
        t = t.replace("if (p->op<=CBR && ((p1 = p->forw)->op==JBR || p1->op==JMP) && p1->labno) {", "if (p->op<=CBR && p->ref && ((p1 = p->forw)->op==JBR || p1->op==JMP) && p1->labno) {")
        # dualop() of a jp/jr with a label (code == NULL): the guest reads the byte at address 0 (*Annahme*: 0, empty operand); the host uses ""
        t = t.replace("\tp = ap;\n\tp1 = p->code;\n\tp2 = regs[RT1];", "\tp = ap;\n\tp1 = p->code ? p->code : \"#1\";\n\tp2 = regs[RT1];")
        # equstr() of a NULL code (jump with label): the guest reads the byte at address 0 (*Annahme*: 0 = empty string)
        t = t.replace("\tp1 = ap1;\n\tp2 = ap2;\n\tif (*p1 == '#'", "\tp1 = ap1 ? ap1 : \"\";\n\tp2 = ap2 ? ap2 : \"\";\n\tif (*p1 == '#'")
        # the int table `conds` holds string addresses (pointers are int in the guest): cast them
        t = re.sub(r"(int conds\[\] = \{.*?\})", lambda m: re.sub(r'(".*?"),', r"(int)\1,", m.group(1), flags=re.S), t, count=1, flags=re.S)
        if m != "c20.c":
            # the globals of c2.h are defined once (in c20.o, in declaration order = the BSS layout of the guest): extern copy for the other modules
            h = lese(os.path.join(C2DIR, "c2.h"))
            a, e = h.index("char\tline[LSIZE];"), h.index("struct optab *ophash[OPHS];") + len("struct optab *ophash[OPHS];")
            h = h[:a] + re.sub(r"^(?=\S)", "extern ", h[a:e], flags=re.M).replace("extern #", "#") + h[e:]
            h = re.sub(r"^extern (#define.*|/\*.*)$", r"\1", h, flags=re.M)
            open(os.path.join(src, "c2.h"), "w").write(h)
        else:
            open(os.path.join(src, "c2.h"), "w").write(lese(os.path.join(C2DIR, "c2.h")))
        out = os.path.join(src, os.path.basename(m))
        open(out, "w", encoding="latin-1").write(t)
        o = out[:-2] + ".o"
        cmd = ["gcc", "-m32", "-std=gnu89", "-w", "-O0", "-g", "-fno-pic", "-fno-pie", "-fno-builtin", "-ffreestanding", "-fno-stack-protector", "-fno-common", "-fno-toplevel-reorder", "-fno-zero-initialized-in-bss",
               "-fwrapv", "-nostdinc", "-I", os.path.join(SCHALE, "include"), "-I", src, "-c", out, "-o", o] + ["-D%s=1" % d for d in defs]
        subprocess.run(cmd, check=True)
        objs.append(o)
    sh = os.path.join(src, "shim.o")
    subprocess.run(["gcc", "-m32", "-std=gnu89", "-w", "-O0", "-fno-pic", "-fno-pie", "-fno-builtin", "-ffreestanding", "-fno-stack-protector",
                    "-nostdinc", "-c", os.path.join(SCHALE, "shim.c"), "-o", sh], check=True)
    subprocess.run(["gcc", "-m32", "-static", "-nostdlib", "-no-pie", "-o", exe(variante)] + objs + [sh], check=True)
    return exe(variante)


def lauf(variante, ein, aus, flags=()):
    p = exe(variante)
    if not os.path.exists(p):
        bauen(variante)
    r = subprocess.run([p] + list(flags) + [ein, aus], capture_output=True)
    return r.returncode, r.stderr


def paare(ext0=".s0", ext1=".s"):
    g = G.WORK
    res = []
    for d, _, fs in os.walk(g):
        if os.sep + "sess_" in d + os.sep:
            continue
        for f in sorted(fs):
            if f.endswith(ext0) and os.path.exists(os.path.join(d, f[:-len(ext0)] + ext1)):
                res.append((os.path.join(d, f), os.path.join(d, f[:-len(ext0)] + ext1)))
    return sorted(res)


def vergleich(variante, flags=(), ext1=".s", gegen=None):
    """gegen=NAME: the reference is the output of the host build NAME ("" = plain c2) instead of the file MOD<ext1>."""
    gleich, versch = 0, []
    tmp = os.path.join(HOST, "tmp.s")
    for a, b in paare(".s0", ".s"):
        if gegen is not None:
            lauf(gegen or None, a, tmp + "2")
            b = tmp + "2"
        elif ext1 != ".s":
            b = a[:-3] + ext1
            if not os.path.exists(b):
                continue
        rc, err = lauf(variante, a, tmp, flags)
        if rc == 0 and open(tmp, "rb").read() == open(b, "rb").read():
            gleich += 1
        else:
            versch.append((os.path.relpath(a, G.WORK), rc))
    return gleich, versch


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("bauen")
    b.add_argument("--variante")
    l = sp.add_parser("lauf")
    l.add_argument("--variante")
    l.add_argument("rest", nargs="+", help="[-x<letters>] IN.s OUT.s")
    v = sp.add_parser("vergleich")
    v.add_argument("--variante")
    v.add_argument("--flags", default="")
    v.add_argument("--ext", default=".s", help="extension of the reference file (.s shipped c2, .sn c2x output)")
    v.add_argument("--gegen", help="compare with the output of the host build NAME (plain for the plain c2) instead of the files")
    a = ap.parse_args()
    os.makedirs(HOST, exist_ok=True)
    if a.cmd == "bauen":
        print(bauen(a.variante))
    elif a.cmd == "lauf":
        fl, ein, aus = a.rest[:-2], a.rest[-2], a.rest[-1]
        rc, err = lauf(a.variante, ein, aus, fl)
        sys.stderr.write(err.decode("latin-1"))
        sys.exit(rc)
    else:
        g, vs = vergleich(a.variante, a.flags.split(), a.ext, None if a.gegen is None else ("" if a.gegen == "plain" else a.gegen))
        print("equal %d  different %d" % (g, len(vs)))
        for n, rc in vs:
            print("  ", n, "rc=%d" % rc)
        sys.exit(1 if vs else 0)


if __name__ == "__main__":
    main()
