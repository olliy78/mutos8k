"""Generate the C files of the large V7 programs (plan 56 group A5) that come out of yacc, lex, ed and awk's own proc.

  K1520EMU=... python3 -I tools/userspace/erg_gross.py [awk neqn ratfor beautify lint1] [--pruefen]

Everything runs under m8krun (plan 72), with the MUTOS cc.  Two generator programs are built first, both as E811
(separate spaces, EM1024 memory model): yacc in its V7 size MEDIUM (the checked-in MUTOS build is SMALL: too few states
for the C grammar of lint) and the V7 lex without -DSMALL (too little core for the scanner of awk).  The results are
stored in the program folders behind a header comment; --pruefen compares instead of writing (exit 1 on a difference).
Exit 77 without the emulator project.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "plus"))

KOPF = ("/* GENERATED from %s by tools/userspace/erg_gross.py (%s under m8krun); not V7 text, not edited by hand. */\n")
V7CMD = os.path.join(WURZEL, "original", "unix-v7", "usr", "src", "cmd")


def lesen(p):
    with open(p, "rb") as f:
        return f.read()


def ordner(prog, *teile):
    return pfade.ort("userspace", "ergaenzung", prog, *teile)


def werkzeuge():
    """-> {guest path: bytes} of the generator programs yaccm and lexm with their skeletons."""
    import hostbau
    q = {}
    y = pfade.ort("userspace", "ergaenzung", "yacc")
    for f in ("y1.c", "y2.c", "y3.c", "y4.c", "dextern"):
        q["tmp/yacc/" + f] = lesen(os.path.join(y, f))
    groesse = lesen(os.path.join(y, "files"))
    assert b"\n# define SMALL\n" in groesse
    q["tmp/yacc/files"] = groesse.replace(b"\n# define SMALL\n", b"\n# define MEDIUM\n")
    lx = ordner("lex")
    for f in ("header.c", "lmain.c", "sub1.c", "sub2.c", "parser.c", "once.h"):
        q["tmp/lex/" + f] = lesen(os.path.join(lx, f))
    q["tmp/lex/ldefs.c"] = lesen(os.path.join(V7CMD, "lex", "ldefs.c"))
    # parser.c without -O: the MUTOS c2 does not terminate on large static tables
    befehle = ["cd /tmp/yacc;cc -i -s -O y1.c y2.c y3.c y4.c -o /tmp/yaccm",
               "cd /tmp/lex;for f in header lmain sub1 sub2; do cc -O -c $f.c; done",
               "cd /tmp/lex;cc -c parser.c;cc -i -s header.o lmain.o parser.o sub1.o sub2.o -o /tmp/lexm"]
    with tempfile.TemporaryDirectory(prefix="erg_gross_") as tmp:
        r = hostbau.programm_test(tmp, q, befehle, ["yaccm", "lexm"], em256=True)
    if not (r["yaccm"] and r["lexm"]):
        raise SystemExit("yaccm / lexm do not build")
    aus = {"v7/bin/yaccm": r["yaccm"], "v7/bin/lexm": r["lexm"]}
    for f in ("yacc/yaccpar", "lex/ncform"):
        aus["v7/lib/" + f.split("/")[1]] = lesen(pfade.ort("userspace", "ergaenzung", *f.split("/")))
    return aus


def lauf(wz, quellen, befehle, rueck):
    import hostbau
    q = dict(wz)
    q.update({"tmp/" + n: b for n, b in quellen.items()})
    with tempfile.TemporaryDirectory(prefix="erg_gross_") as tmp:
        r = hostbau.programm_test(tmp, q, ["PATH=/v7/bin:/bin:/usr/bin", "export PATH"] + befehle, rueck,
                                  ["v7/bin/yaccm", "v7/bin/lexm"], em256=False)
    for n in rueck:
        if not r.get(n):
            raise SystemExit("%s not generated: %r" % (n, r.get("log")))
    return r


def gen_awk(wz):
    d = ordner("awk")
    q = {f: lesen(os.path.join(d, f)) for f in ("awk.g.y", "awk.lx.l", "awk.def", "proc.c", "token.v7", "tokenscript")}
    q["token.c"] = q.pop("token.v7")     # V7 text; the makefile edits it in place with ed
    r = lauf(wz, q, ["yaccm -d awk.g.y >log 2>&1", "cat y.tab.h >awk.h", "lexm awk.lx.l >>log 2>&1",
                     "ed - <tokenscript >>log", "cc proc.c token.c -o proc", "./proc >proctab.c"],
             ["y.tab.c", "awk.h", "lex.yy.c", "proctab.c", "token.c"])
    return {"awkg.c": ("awk.g.y", "yacc", r["y.tab.c"]), "awk.h": ("awk.g.y", "yacc -d", r["awk.h"]),
            "awklx.c": ("awk.lx.l", "lex", r["lex.yy.c"]), "proctab.c": ("proc.c", "proc", r["proctab.c"]),
            "token.c": ("awk.h", "ed tokenscript", r["token.c"])}


def gen_neqn(wz):
    q = {"e.y": lesen(os.path.join(ordner("neqn"), "e.y"))}
    r = lauf(wz, q, ["yaccm -d e.y >log 2>&1"], ["y.tab.c", "y.tab.h"])
    return {"e.c": ("e.y", "yacc", r["y.tab.c"]), "e.def": ("e.y", "yacc -d", r["y.tab.h"])}


def gen_ratfor(wz):
    q = {"r.g": lesen(os.path.join(ordner("ratfor"), "r.g"))}
    r = lauf(wz, q, ["yaccm -d r.g >log 2>&1"], ["y.tab.c", "y.tab.h"])
    return {"y.tab.c": ("r.g", "yacc", r["y.tab.c"]), "y.tab.h": ("r.g", "yacc -d", r["y.tab.h"])}


def gen_beautify(wz):
    d = ordner("beautify")
    q = {f: lesen(os.path.join(d, f)) for f in ("beauty.y", "lextab.l", "b.h", "def.h")}
    r = lauf(wz, q, ["yaccm -d beauty.y >log 2>&1", "lexm lextab.l >>log 2>&1"], ["y.tab.c", "y.tab.h", "lex.yy.c"])
    return {"beauty.c": ("beauty.y", "yacc", r["y.tab.c"]), "y.tab.h": ("beauty.y", "yacc -d", r["y.tab.h"]),
            "lextab.c": ("lextab.l", "lex", r["lex.yy.c"])}


def gen_lint1(wz):
    q = {"cgram.y": lesen(os.path.join(ordner("lint1"), "cgram.y"))}
    r = lauf(wz, q, ["yaccm cgram.y >log 2>&1"], ["y.tab.c"])
    return {"cgram.c": ("cgram.y", "yacc", r["y.tab.c"])}


ALLE = {"awk": gen_awk, "neqn": gen_neqn, "ratfor": gen_ratfor, "beautify": gen_beautify, "lint1": gen_lint1}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("namen", nargs="*", default=sorted(ALLE))
    ap.add_argument("--pruefen", action="store_true")
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.join(os.path.dirname(HIER), "m8krun"))
    import m8krun
    try:
        m8krun.programm()
        wz = werkzeuge()
        rc = 0
        for n in a.namen or sorted(ALLE):
            for datei, (aus, womit, inhalt) in sorted(ALLE[n](wz).items()):
                neu = (KOPF % (aus, womit)).encode() + inhalt.replace(b"\r", b"")
                p = os.path.join(ordner(n), datei)
                if a.pruefen:
                    if not os.path.isfile(p) or lesen(p) != neu:
                        print("%s/%s: differs" % (n, datei))
                        rc = 1
                else:
                    with open(p, "wb") as f:
                        f.write(neu)
                    print("%s/%s: %d bytes" % (n, datei, len(neu)))
        return rc
    except m8krun.Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return 77


if __name__ == "__main__":
    sys.exit(main())
