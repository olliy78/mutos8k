#!/usr/bin/env python3
"""Plan 64 U6: libm.a (V7 usr/src/libm for the IEEE double of MUTOS) and the three repaired libc members modf, frexp, ldexp.

  libm.py bauen [--arbeit DIR]     guest: `cc -c` of userspace/libm/*.c (-I. for the local math.h/errno.h) and of userspace/libc/{modf,frexp,ldexp}.c with
                                   the c1 and libc.a of plan 63/64 (work/ffltpr/c1, read only); host: DIR/libm.a (members in dependency order: ld reads an archive
                                   without __.SYMDEF in ONE pass, so a member must stand behind every member that needs it) and DIR/libc_u6.a (the libc.a of plan 63 with the
                                   three members replaced, order and headers kept) -> exit 0.  Nothing is put on a delivery disk: the tests link /mnt/libm.a by path.
  libm.py ordnung                  the dependency order of the members (needs DIR/*.o, host)

Without optimisation (`cc -c`, no -O): V7 compall uses -O, the shipped c2 is not trusted with the floating point code here.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import objformat as O  # noqa: E402

SKIP = 77
LIBM_DIR = pfade.ort("userspace", "libm")
LIBC_DIR = pfade.ort("userspace", "libc")
LIBM = ["asin", "atan", "exp", "fabs", "floor", "hypot", "j0", "j1", "jn", "log", "pow", "sin", "sinh", "sqrt", "tan", "tanh"]
LIBC_NEU = ["modf", "frexp", "ldexp"]
HEADER = ["errno.h", "math.h"]
DATUM = 0                         # archive header: no time stamp (reproducible)


def symbole(obj):
    """(defined external names, undefined external names) of an object (bytes)"""
    o = O.Objekt.lesen(obj)
    d = {s.name for s in o.syms if s.ext and s.basistyp != O.N_UNDF}
    u = {s.name for s in o.syms if s.ext and s.basistyp == O.N_UNDF}
    return d, u


def ordnung(objekte):
    """member names in an order that a one-pass ld can use: a member stands BEHIND every member that refers to one of its symbols (dependents first).
    objekte {name: bytes}.  A cycle (two members that need each other) is reported with ValueError: with one pass only one of the two entry points would work."""
    d = {n: symbole(b) for n, b in objekte.items()}
    wer = {s: n for n, (defs, _u) in d.items() for s in defs}
    vor = {n: set() for n in objekte}          # n must stand before these members' ... : edges n -> m means m defines something n needs: n before m
    for n, (_defs, uses) in d.items():
        for s in uses:
            m = wer.get(s)
            if m and m != n:
                vor[n].add(m)
    folge, fertig, aktiv = [], set(), set()

    def besuche(n):
        if n in fertig:
            return
        if n in aktiv:
            raise ValueError("cycle through %s" % n)
        aktiv.add(n)
        for m in sorted(vor[n]):
            besuche(m)
        aktiv.discard(n)
        fertig.add(n)
        folge.append(n)
    for n in sorted(objekte):
        besuche(n)
    return folge[::-1]          # the DFS post order lists dependencies first; reversed: dependents first


def archiv_schreiben(objekte, reihe):
    ms = [O.Mitglied((n + ".o").encode(), DATUM, 0, 0, 0o644, objekte[n], b"\0" if len(objekte[n]) & 1 else b"") for n in reihe]
    return O.Archiv(ms).schreiben()


def ohne_fltused(obj):
    """object bytes without the `X fltused` reference c1 emits for floating point code.  The five float members of libc.a
    stand behind fltpr.o: with it, a program without floating point that reaches them (scanf -> atof -> ldexp) does not link
    (`Undefined: fltused`, plan 71 A3).  Programs that do use floating point refer to fltused themselves."""
    o = O.Objekt.lesen(obj)
    weg = [i for i, s in enumerate(o.syms) if s.name == b"fltused"]
    if not weg:
        return obj
    k = weg[0]
    for liste in (o.rtext, o.rdata):
        for j, w in enumerate(liste):
            if (w >> 1) & 7 == O.R_EXT:
                if w >> 4 == k:
                    raise ValueError("fltused is referenced by the code")
                if w >> 4 > k:
                    liste[j] = w - 16
    del o.syms[k]
    return o.schreiben()


def libc_ersetzen(archiv, neu):
    """libc archive with the members {name.o: bytes} replaced in place (order, headers kept)"""
    ar = O.Archiv.lesen(archiv)
    gesehen = set()
    ms = []
    for m in ar.mitglieder:
        n = m.name.decode()
        if n in neu:
            gesehen.add(n)
            m = O.Mitglied(m.name, m.datum, m.uid, m.gid, m.mode, neu[n], b"\0" if len(neu[n]) & 1 else b"")
        ms.append(m)
    if gesehen != set(neu):
        raise ValueError("members not found: %s" % sorted(set(neu) - gesehen))
    return O.Archiv(ms).schreiben()


def cmd_bauen(a):
    import fpanw as F
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt as e:
        print("skipped: %s missing" % e)
        return SKIP
    arbeit = os.path.abspath(a.arbeit)
    os.makedirs(arbeit, exist_ok=True)
    quellen, bef, rueck = {}, [], []
    for n in LIBM:
        quellen[n + ".c"] = open(os.path.join(LIBM_DIR, n + ".c"), "rb").read()
        bef.append("cc -c -I. %s.c >/tmp/%s.err 2>&1; cat %s.o >/tmp/%s.o" % (n, n, n, n))
        rueck += [n + ".err", n + ".o"]
    for n in HEADER:
        quellen[n] = open(os.path.join(LIBM_DIR, n), "rb").read()
    for n in LIBC_NEU:
        quellen["c_" + n + ".c"] = open(os.path.join(LIBC_DIR, n + ".c"), "rb").read()
        bef.append("cc -c c_%s.c >/tmp/c_%s.err 2>&1; cat c_%s.o >/tmp/c_%s.o" % (n, n, n, n))
        rueck += ["c_" + n + ".err", "c_" + n + ".o"]
    aus = {}
    r = F.bauen(os.path.join(arbeit, "gast"), quellen, bef, rueck, c1=F.C1_FLTUSED, libc=F.LIBC_FFLTPR, frist=2_000_000_000, ausgabe=aus)
    fehl = [n for n in rueck if n.endswith(".err") and (r.get(n) or b"").strip()]
    for n in fehl:
        print("%s: %s" % (n, r[n].decode("latin-1").strip()[:300]))
    objs = {n: r.get(n + ".o") for n in LIBM}
    cobjs = {n + ".o": r.get("c_" + n + ".o") for n in LIBC_NEU}
    if fehl or not all(objs.values()) or not all(cobjs.values()):
        print("libm: build failed")
        return 1
    for n, b in objs.items():
        open(os.path.join(arbeit, n + ".o"), "wb").write(b)
    folge = ordnung(objs)
    open(os.path.join(arbeit, "libm.a"), "wb").write(archiv_schreiben(objs, folge))
    base = open(F.LIBC_FFLTPR, "rb").read()
    neu = libc_ersetzen(base, {n: ohne_fltused(b) for n, b in cobjs.items()})
    open(os.path.join(arbeit, "libc_u6.a"), "wb").write(neu)
    print("libm.a: %d members %s, %d B; libc_u6.a %d B (base %d B); %s" % (len(folge), " ".join(folge), os.path.getsize(os.path.join(arbeit, "libm.a")), len(neu), len(base),
                                                                       ", ".join("%s %d B" % (k, len(v)) for k, v in sorted(cobjs.items()))))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["bauen"])
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "u6"))
    a = ap.parse_args(argv)
    return {"bauen": cmd_bauen}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
