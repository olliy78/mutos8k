#!/usr/bin/env python3
"""hostc2 (W7w): the reconstructed MUTOS c2 (userspace/c2/c20.c, c21.c, c2.h, c2x_*/c2N.c) as a native i386 Linux program.
Reference: doc/werkzeugkette/hostc2.md.

  bauen [--variante NAME]   build work/host/c2[_NAME] (NAME from c2gegen.VARIANTEN, e.g. c2x, c2xas; default: the plain c2, no defines)
  lauf [--variante NAME] [-x<letters>] IN.s OUT.s   run it like the guest c2: `c2 [-x..] IN OUT` (rebuilds a stale binary first)
  vergleich [--variante NAME] [--flags -xD] [--ext .sn] [--gegen plain|NAME] [--quelle korpus|gegen]
                            run on every pair MOD.s0 (c1 output) -> MOD.s (shipped guest c2) and count equal/different;
                            exit 1 only on a difference that is not in BEKANNT
  korpus [--sichern]        unpack the committed corpus tests/data/hostc2/korpus.tar.gz to work/host/korpus (default),
                            or --sichern: pack it anew from the guest measurements userspace/c2/work/gegen (c2gegen.py lauf)

The sources are NOT changed (c2gegen.py tokcheck).  The shell (tools/userspace/hostc2/): include/stdio.h (shadows <stdio.h>), shim.c
(raw system calls, stdio subset, sbrk over a zero-filled arena).  Text edits are made only on the copies in work/host/src*: the
pre-K&R initialiser `int conds[] {` gets an `=` and int casts, and four places where the guest reads address 0 get a NULL guard
(see bauen()).  int and pointers are 32 bit (gcc -m32, no libc), as the sources cast pointers to int.  Run with python3 -I.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import contextlib
import fcntl
import os
import re
import subprocess
import sys
import tarfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import uspace as U       # noqa: E402
import c2gegen as G      # noqa: E402

C2DIR = pfade.ort("userspace", "c2")
HOST = os.path.join(C2DIR, "work", "host")
SCHALE = os.path.join(HIER, "hostc2")
# module per define (see c2gegen.var)
ZUSATZ = {"C2X_ED": "c2x_ed/c22.c", "C2X_CPP": "c2x_cpp/c23.c", "C2X_K": "c2x_k/c25.c", "C2X_C1": "c2x_c1/c26.c",
          "C2X_AS": "c2x_as/c27.c", "C2X_HZ": "c2x_hz/c24.c", "C2X_KOPT": "c2x_kopt/c28.c"}


KORPUS = os.path.join(U.REPO, "tests", "data", "hostc2", "korpus.tar.gz")
KORPUS_DIR = os.path.join(HOST, "korpus")
# pairs where the host c2 is known to differ from the shipped guest c2 (doc/werkzeugkette/hostc2.md): unexplained (sh/fault, F6, is equal since B1a)
BEKANNT = {"cpp/cpy"}
# plan 66: the ORIGINAL c2 sources (mutos8000/userspace/c2, without the fixes F1/F2/F6 of plan 53 B1a) are built with the host
# patches of plan 52 (see bauen()); then sh/fault differs as well (F6 heap rest, doc/werkzeugkette/hostc2.md)
BEKANNT_ORIGINAL = {"sh/fault", "cpp/cpy"}


def original_quellen():
    """True when C2DIR holds the shipped c2 without the fixes of plan 53 B1a (no C2_UNFIXED switches): the MUTOS 8000 sources."""
    return "C2_UNFIXED" not in "".join(open(os.path.join(C2DIR, m), encoding="latin-1").read() for m in ("c20.c", "c21.c"))


if os.path.isfile(os.path.join(C2DIR, "c20.c")) and original_quellen():
    BEKANNT = BEKANNT_ORIGINAL
# inputs without a shipped-c2 reference that the corpus keeps as well (W7w: as modules for the c2xas rules, c2x output of as_lex)
EXTRA = ("as/as_lex.sn", "as/as_dir.s0", "as/as_misc.s0")


def defines(variante):
    if not variante:
        return []
    return list(G.VARIANTEN[variante])


def _roh(roh):
    roh = tuple(roh) if not isinstance(roh, bool) else (("all",) if roh else ())
    return ("F1", "F2", "F6") if "all" in roh else roh


def _sfx(roh):
    r = _roh(roh)
    return "_roh" + "".join(f[1:] for f in r) if r else ""


@contextlib.contextmanager
def sperre():
    """Exclusive lock on work/host: sources, objects and executables have fixed names there, so two test runs at the same time (parallel
    sessions in one worktree) would overwrite each other's files.  Hold it from bauen() until the last use of the executable."""
    os.makedirs(HOST, exist_ok=True)
    with open(os.path.join(HOST, ".sperre"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def exe(variante, roh=()):
    return os.path.join(HOST, "c2" + ("_" + variante if variante else "") + _sfx(roh))


def lese(p):
    return open(p, encoding="latin-1").read()


def _host_flicken(t):
    """Plan 52 host patches for the ORIGINAL c2 sources (MUTOS 8000; plus has the fixes in the source, plan 53 B1a)."""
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
    return t


def bauen(variante=None, roh=()):
    """roh (Plan 53 B1a): tuple of the fixes to switch OFF again for the tests that show the errors, among "F1" "F2" "F6" (-DC2_UNFIXED_Fn); "all"
    = all three.  Without F2 the host crashes where the guest reads address 0.  Default: the sources as they are, all fixes in."""
    roh = tuple(roh) if not isinstance(roh, bool) else (("all",) if roh else ())
    defs = defines(variante)
    src = os.path.join(HOST, "src" + ("_" + variante if variante else "") + _sfx(roh))
    os.makedirs(src, exist_ok=True)
    mods = ["c20.c", "c21.c"] + [ZUSATZ[d] for d in defs if d in ZUSATZ]
    objs = []
    for m in mods:
        t = lese(os.path.join(C2DIR, m))
        # pre-K&R initialiser `type name[] {` -> `type name[] = {`
        t = re.sub(r"^((?:struct\s+\w+|int|char)\s+\w+\[\w*\])\s*\{", r"\1 = {", t, flags=re.M)
        if original_quellen():
            t = _host_flicken(t)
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
        cmd += ["-DC2_UNFIXED_%s=1" % f for f in _roh(roh)]
        subprocess.run(cmd, check=True)
        objs.append(o)
    sh = os.path.join(src, "shim.o")
    subprocess.run(["gcc", "-m32", "-std=gnu89", "-w", "-O0", "-fno-pic", "-fno-pie", "-fno-builtin", "-ffreestanding", "-fno-stack-protector",
                    "-nostdinc", "-c", os.path.join(SCHALE, "shim.c"), "-o", sh], check=True)
    subprocess.run(["gcc", "-m32", "-static", "-nostdlib", "-no-pie", "-o", exe(variante, roh)] + objs + [sh], check=True)
    return exe(variante, roh)


def sonde(variante=None, roh=False, quelle=None):
    """Plan 53 B1a: link the probe program QUELLE (default tests/data/hostc2/f1_probe.c, its own main) with the modules of the host build of VARIANTE
    (the main of c20.c is renamed); returns the path of the executable.  bauen() must have run."""
    quelle = quelle or os.path.join(U.REPO, "tests", "data", "hostc2", "f1_probe.c")
    src = os.path.join(HOST, "src" + ("_" + variante if variante else "") + _sfx(roh))
    objs = []
    for m in ["c20.c", "c21.c"] + [ZUSATZ[d] for d in defines(variante) if d in ZUSATZ]:
        o = os.path.join(src, os.path.basename(m)[:-2] + ".o")
        if m == "c20.c":
            o2 = o[:-2] + "_s.o"
            subprocess.run(["objcopy", "--redefine-sym", "main=c2_main", o, o2], check=True)
            o = o2
        objs.append(o)
    po = os.path.join(src, "sonde.o")
    subprocess.run(["gcc", "-m32", "-std=gnu89", "-w", "-O0", "-fno-pic", "-fno-pie", "-fno-builtin", "-ffreestanding", "-fno-stack-protector", "-nostdinc",
                    "-I", os.path.join(SCHALE, "include"), "-I", src, "-c", quelle, "-o", po], check=True)
    out = os.path.join(src, "sonde")
    subprocess.run(["gcc", "-m32", "-static", "-nostdlib", "-no-pie", "-o", out] + objs + [po, os.path.join(src, "shim.o")], check=True)
    return out


def quellen(variante):
    """every file the binary of VARIANTE is built from (for the staleness check)"""
    fs = [os.path.join(C2DIR, m) for m in ("c20.c", "c21.c", "c2.h")]
    fs += [os.path.join(C2DIR, ZUSATZ[d]) for d in defines(variante) if d in ZUSATZ]
    fs += [os.path.join(SCHALE, "shim.c"), os.path.join(SCHALE, "include", "stdio.h"), os.path.abspath(__file__)]
    return fs


def veraltet(variante):
    p = exe(variante)
    if not os.path.exists(p):
        return True
    t = os.path.getmtime(p)
    return any(os.path.getmtime(f) > t for f in quellen(variante))


def lauf(variante, ein, aus, flags=()):
    p = exe(variante)
    if veraltet(variante):
        bauen(variante)
    r = subprocess.run([p] + list(flags) + [ein, aus], capture_output=True)
    return r.returncode, r.stderr


def korpus(sichern=False):
    """directory with the pairs: the committed corpus (unpacked to work/host/korpus when the archive is newer), or with sichern=True
    pack the archive anew from userspace/c2/work/gegen (every MOD.s0 with a MOD.s outside sess_*, plus EXTRA)"""
    if sichern:
        namen = [os.path.relpath(x, G.WORK) for p in paare(quelle=G.WORK) for x in p]
        namen += [e for e in EXTRA if os.path.isfile(os.path.join(G.WORK, e))]
        os.makedirs(os.path.dirname(KORPUS), exist_ok=True)
        with tarfile.open(KORPUS, "w:gz") as t:
            for n in sorted(namen):
                ti = t.gettarinfo(os.path.join(G.WORK, n), n)
                ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname, ti.mode = 0, 0, 0, "", "", 0o644
                with open(os.path.join(G.WORK, n), "rb") as f:
                    t.addfile(ti, f)
        return KORPUS
    stempel = os.path.join(KORPUS_DIR, ".stempel")
    if not os.path.exists(stempel) or os.path.getmtime(stempel) < os.path.getmtime(KORPUS):
        with tarfile.open(KORPUS) as t:
            t.extractall(KORPUS_DIR, filter="data")
        open(stempel, "w").close()
    return KORPUS_DIR


def paare(ext0=".s0", ext1=".s", quelle=None):
    """sorted (MOD.s0, MOD.s) pairs under quelle (default: the corpus, see korpus())"""
    g = quelle or korpus()
    res = []
    for d, _, fs in os.walk(g):
        if os.sep + "sess_" in d + os.sep:
            continue
        for f in sorted(fs):
            if f.endswith(ext0) and os.path.exists(os.path.join(d, f[:-len(ext0)] + ext1)):
                res.append((os.path.join(d, f), os.path.join(d, f[:-len(ext0)] + ext1)))
    return sorted(res)


def vergleich(variante, flags=(), ext1=".s", gegen=None, quelle=None):
    """gegen=NAME: the reference is the output of the host build NAME ("" = plain c2) instead of the file MOD<ext1>."""
    gleich, versch = 0, []
    tmp = os.path.join(HOST, "tmp.s")
    g = quelle or korpus()
    for a, b in paare(".s0", ".s", g):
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
            versch.append((os.path.relpath(a, g)[:-3], rc))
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
    v.add_argument("--quelle", choices=("korpus", "gegen"), default="korpus", help="pairs from the committed corpus or from work/gegen")
    k = sp.add_parser("korpus")
    k.add_argument("--sichern", action="store_true", help="pack tests/data/hostc2/korpus.tar.gz anew from userspace/c2/work/gegen")
    a = ap.parse_args()
    os.makedirs(HOST, exist_ok=True)
    if a.cmd == "bauen":
        print(bauen(a.variante))
    elif a.cmd == "lauf":
        fl, ein, aus = a.rest[:-2], a.rest[-2], a.rest[-1]
        rc, err = lauf(a.variante, ein, aus, fl)
        sys.stderr.write(err.decode("latin-1"))
        sys.exit(rc)
    elif a.cmd == "korpus":
        print(korpus(a.sichern))
    else:
        q = G.WORK if a.quelle == "gegen" else None
        g, vs = vergleich(a.variante, a.flags.split(), a.ext, None if a.gegen is None else ("" if a.gegen == "plain" else a.gegen), q)
        print("equal %d  different %d" % (g, len(vs)))
        for n, rc in vs:
            print("  ", n, "rc=%d" % rc, "(known, doc/werkzeugkette/hostc2.md)" if n in BEKANNT and a.gegen is None else "")
        neu = [n for n, _ in vs if not (n in BEKANNT and a.gegen is None)]
        sys.exit(1 if neu else 0)


if __name__ == "__main__":
    main()
