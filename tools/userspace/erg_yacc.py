"""Generate NAME.c from NAME.y with the MUTOS V7-yacc in the guest (plan 45, E3c: expr, egrep, bc).

  K1520EMU=... python3 -I tools/userspace/erg_yacc.py NAME [NAME...]     (NAME = DIR/NAME for a grammar whose name differs from the folder, e.g. m4/m4y;
  DIR = userspace/PROG for a program outside ergaenzung/, e.g. userspace/cpp/cpy)

Needs yacc: the checked-in build userspace/ergaenzung/yacc/fertig/yacc.bin, else a guest build (erg.bereitstellen).
For every NAME the file userspace/ergaenzung/NAME/NAME.y (V7 text, unchanged) is run through yacc in one guest session
(cd /tmp; yacc NAME.y with /v7/lib/yaccpar; y.tab.c -> NAME.c); NAME.c is stored behind a header comment.
Same method as tools/userspace/vmake_gram.py (doc/userspace/erg_e3b.md), which handles gram.y of vmake.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import uspace as U   # noqa: E402

KOPF = ("/* %s.c: GENERATED from %s.y (V7 text, unchanged) by the MUTOS V7-yacc (userspace/ergaenzung/yacc, size class SMALL)\n"
        "   in the emulator guest: cd /tmp; yacc %s.y; y.tab.c -> %s.c.  Regenerate: tools/userspace/erg_yacc.py %s.\n"
        "   Not V7 source text, not edited by hand. */\n")


def verz(d):
    """DIR below userspace/ergaenzung, or a repository path given as userspace/PROG (e.g. userspace/cpp/cpy for plan 52 W2)."""
    return pfade.ort(d) if d.startswith("userspace/") else pfade.ort("userspace", "ergaenzung", d)


def main(namen):
    U.HOST_ERZWUNGEN = "--host" in namen      # plan 72 H3 (default for MUTOS-plus; MUTOS_GASTBAU=1 forces the guest)
    namen = [n for n in namen if n != "--host"]
    # "DIR/NAME" names a grammar NAME.y inside the program folder DIR (m4: m4/m4y); plain NAME means DIR = NAME
    ziele = {}
    for z in namen:
        d, _, n = z.rpartition("/")
        ziele[n] = d or n
    namen = [z.rpartition("/")[2] for z in namen]
    try:
        U.pruefe()
        import erg
        yb = erg.bereitstellen("yacc")      # checked-in build fertig/yacc.bin when current, else guest build
        q = {"bin/yacc": open(yb, "rb").read(), "lib/yaccpar": open(pfade.ort("userspace", "ergaenzung", "yacc", "yaccpar"), "rb").read()}
        befehle = ["cd /v7"]
        rueck = []
        for n in namen:
            q[n + ".y"] = open(os.path.join(verz(ziele[n]), n + ".y"), "rb").read()
            befehle.append("cat /v7/%s.y >/tmp/%s.y;cd /tmp;PATH=/v7/bin:/bin:/usr/bin yacc %s.y >/tmp/%s.yerr 2>&1;cat y.tab.c >/tmp/%s.c;cd /v7"
                           % (n, n, n, n, n))
            rueck += [n + ".c", n + ".yerr"]
        r = U.befehle_lauf(os.path.join(verz(ziele[namen[0]]), "work", "yacc"), q, befehle, rueck,
                           frist=3_000_000_000, ausgabe={}, ausfuehrbar=("bin/yacc",), mnt="/v7")
        rc = 0
        for n in namen:
            err = (r.get(n + ".yerr") or b"").decode("latin-1").replace("\r", "")
            print("%s: yacc messages: %r" % (n, err))
            if not r.get(n + ".c"):
                print("%s: no y.tab.c" % n)
                rc = 1
                continue
            txt = r[n + ".c"].decode("latin-1").replace("\r", "")
            with open(os.path.join(verz(ziele[n]), n + ".c"), "w", encoding="latin-1") as f:
                f.write(KOPF % (n, n, n, n, ziele[n] + "/" + n if ziele[n] != n else n) + txt)
            print("%s.c: %d bytes" % (n, len(txt)))
        return rc
    except U.Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return U.SKIP


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
