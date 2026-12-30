"""Regenerate userspace/ergaenzung/vmake/gram.c from gram.y with the MUTOS V7-yacc in the guest (plan 45, E3b).

  K1520EMU=... python3 -I tools/userspace/vmake_gram.py

Needs yacc: the checked-in build userspace/ergaenzung/yacc/fertig/yacc.bin, else a guest build (erg.bereitstellen).
Guest: cd /tmp; yacc gram.y (yaccpar from /v7/lib, see doc/userspace/erg_e6.md);
the y.tab.c that comes back is stored as gram.c behind a header comment.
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

KOPF = ("/* gram.c: GENERATED from gram.y (V7 make) by the MUTOS V7-yacc (userspace/ergaenzung/yacc, size class SMALL)\n"
        "   in the emulator guest: cd /tmp; yacc gram.y; y.tab.c -> gram.c.  Regenerate: tools/userspace/vmake_gram.py.\n"
        "   Not V7 source text, not edited by hand. */\n")


def main():
    U.HOST_ERZWUNGEN = "--host" in sys.argv[1:]      # plan 72 H3
    try:
        U.pruefe()
        import erg
        yb = erg.bereitstellen("yacc")      # checked-in build fertig/yacc.bin when current, else guest build
        q = {"bin/yacc": open(yb, "rb").read(),
             "lib/yaccpar": open(pfade.ort("userspace", "ergaenzung", "yacc", "yaccpar"), "rb").read(),
             "gram.y": open(pfade.ort("userspace", "ergaenzung", "vmake", "gram.y"), "rb").read(),
             "defs": open(pfade.ort("userspace", "ergaenzung", "vmake", "defs"), "rb").read()}
        befehle = ["cat /v7/gram.y >/tmp/gram.y;cd /tmp;PATH=/v7/bin:/bin:/usr/bin yacc gram.y >/tmp/yacc.err 2>&1;cd /v7"]
        r = U.befehle_lauf(pfade.ort("userspace", "ergaenzung", "vmake", "work", "gram"), q, befehle, ["y.tab.c", "yacc.err"],
                                 frist=3_000_000_000, ausgabe={}, ausfuehrbar=("bin/yacc",), mnt="/v7")
        err = (r.get("yacc.err") or b"").decode("latin-1")
        print("yacc messages: %r" % err)
        if not r.get("y.tab.c"):
            print("no y.tab.c")
            return 1
        txt = r["y.tab.c"].decode("latin-1").replace("\r", "")
        with open(pfade.ort("userspace", "ergaenzung", "vmake", "gram.c"), "w", encoding="latin-1") as f:
            f.write(KOPF + txt)
        print("gram.c: %d bytes" % len(txt))
        return 0
    except U.Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return U.SKIP


if __name__ == "__main__":
    sys.exit(main())
