#!/usr/bin/env python3
"""Plan 71 A3: the libc.a, libm.a and c1 that mutos-plus delivers, built in one chain and checked in.

  libcbau.py kette   [--arbeit DIR]   guest, about 1 h (every step is skipped when its result exists):
      1  basisbau.py libc         shipped libc.a with the changed assembler members (sbrk, csv, setjmp, stubs ...) and nlist.o
      2  ffltpr.py archiv         fltpr before doprnt, ffltpr stub
      3  c1 stage 1               userspace/c1 with the shipped c1
      4  libm.py, ecvtfix.py      libm.a; modf frexp ldexp ecvt gcvt -> the final libc.a
      5  ffltpr.py c1             c1 stages 2 and 3 against the final libc.a; stage 2 == stage 3 is the fixpoint
  libcbau.py ablegen [--arbeit DIR]   host: the results -> userspace/{libc,libm,c1}/fertig/ with the hashes of their sources

Exit 77 without emulator/disks.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade
os.environ["MUTOS_SYSTEM"] = "plus"
import pfade  # noqa: E402
import argparse
import functools
import hashlib
import shutil

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
for _p in (HIER, os.path.join(os.path.dirname(HIER), "userspace"), os.path.join(os.path.dirname(HIER), "kernel")):
    sys.path.insert(0, _p)

SKIP = 77
# component -> (checked-in file, source suffixes)
TEILE = {"libc": ("libc.a", (".c", ".s")), "libm": ("libm.a", (".c", ".h")), "c1": ("c1.bin", (".c", ".h", ".s", ".txt"))}


def quellhash(teil):
    """sha256 over the sources of userspace/<teil> of mutos-plus"""
    d = pfade.ort("userspace", teil)
    h = hashlib.sha256()
    namen = os.listdir(d)
    if teil == "libc":      # include/: the headers of libc (signal.h, jobctl.h), delivered with it
        namen += ["include/" + n for n in os.listdir(os.path.join(d, "include"))]
    for n in sorted(namen):
        p = os.path.join(d, n)
        if os.path.isfile(p) and n.endswith(TEILE[teil][1]):
            with open(p, "rb") as f:
                b = f.read()
            h.update(("%s %d\n" % (n, len(b))).encode() + b)
    return h.hexdigest()


def fertig(teil, system="plus"):
    return pfade.ort("userspace", teil, "fertig", TEILE[teil][0], system=system)


def fertig_pfad(teil):
    """the checked-in file; SystemExit when it is missing or older than its sources"""
    p = fertig(teil)
    q = os.path.splitext(p)[0] + ".quelle"
    if not (os.path.isfile(p) and os.path.isfile(q)):
        raise SystemExit("%s missing: tools/plus/libcbau.py kette, ablegen" % p)
    with open(q) as f:
        soll, summe = f.read().split()[:2]
    with open(p, "rb") as f:
        ist = hashlib.sha256(f.read()).hexdigest()
    if soll != quellhash(teil) or summe != ist:
        raise SystemExit("%s: stale: tools/plus/libcbau.py kette, ablegen" % p)
    return p


def kopie(a, b):
    os.makedirs(os.path.dirname(b), exist_ok=True)
    shutil.copyfile(a, b)


def nlist_einsetzen(w):
    """nlist.c of mutos-plus (E810/E831) compiled in the guest and put into libc_sbrk.a"""
    import basisbau as B
    import uspace as U
    q = {"nlist.c": open(pfade.ort("userspace", "libc", "nlist.c"), "rb").read()}
    r = U.befehle_lauf(os.path.join(w, "libc", "nlist"), q, ["cd /tmp;cc -c -O /mnt/nlist.c >nlist.err 2>&1;cd /mnt"],
                             ["nlist.o", "nlist.err"], frist=6_000_000_000)
    obj, err = r.get("nlist.o"), (r.get("nlist.err") or b"").decode("latin-1").strip()
    if not obj or err:
        raise SystemExit("nlist.c: %s" % (err or "no object"))
    with open(os.path.join(w, "libc", "libc_sbrk.a"), "rb") as f:
        neu = B.libc_ersetzen(f.read(), b"nlist.o", obj)
    with open(os.path.join(w, "libc", "libc_n.a"), "wb") as f:
        f.write(neu)


def kette(w, kernel):
    import basisbau as B
    import ecvtfix as E
    import ffltpr as FF
    import fpanw as F
    import libm as L
    import pipeline as P
    import uspace as U
    U.pruefe()
    U.emu.build()
    da = os.path.isfile
    libc_n = os.path.join(w, "libc", "libc_n.a")
    if not da(libc_n):
        if B.main(["libc", "--arbeit", w]):
            return 1
        nlist_einsetzen(w)
    c1d = os.path.join(w, "c1")
    ffl = os.path.join(c1d, "libc_ffltpr.a")
    if not da(ffl) and FF.main(["archiv", "--basis", libc_n, "--arbeit", c1d]):
        return 1
    s1 = os.path.join(c1d, "stage1.bin")
    if not da(s1):
        P.main(["bau", "c1", "--arbeit", os.path.join(c1d, "w1"), "--parallel", "1", "--variante", "c1s1"])
        kopie(os.path.join(c1d, "w1", "bau", "c1s1.bin"), s1)
    print("c1 stage 1 done", flush=True)
    F.gast = functools.partial(F.gast, kernel=kernel)
    F.C1_FLTUSED, F.LIBC_FFLTPR = s1, ffl
    u6 = os.path.join(w, "libm", "libc_u6.a")
    if not da(u6) and L.main(["bauen", "--arbeit", os.path.dirname(u6)]):
        return 1
    E.LIBC_U6 = u6
    fertig_libc = os.path.join(w, "ecvt", "libc_ecvt.a")
    if not da(fertig_libc) and E.main(["bauen", "--arbeit", os.path.dirname(fertig_libc)]):
        return 1
    fix = os.path.join(w, "fix")
    if not da(os.path.join(fix, "c1", "libc_ffltpr.a")):
        kopie(fertig_libc, os.path.join(fix, "c1", "libc_ffltpr.a"))
        kopie(s1, os.path.join(fix, "c1", "stage1.bin"))
    if FF.main(["c1", "--arbeit", fix]):
        return 1
    with open(os.path.join(fix, "c1", "stage2.bin"), "rb") as f, open(os.path.join(fix, "c1", "stage3.bin"), "rb") as g:
        return 0 if f.read() == g.read() else 1


def ablegen(w):
    quellen = {"libc": os.path.join(w, "ecvt", "libc_ecvt.a"), "libm": os.path.join(w, "libm", "libm.a"),
               "c1": os.path.join(w, "fix", "c1", "stage3.bin")}
    with open(os.path.join(w, "fix", "c1", "stage2.bin"), "rb") as f, open(quellen["c1"], "rb") as g:
        if f.read() != g.read():
            raise SystemExit("c1 stage 2 != stage 3")
    for teil, q in quellen.items():
        p = fertig(teil)
        kopie(q, p)
        with open(p, "rb") as f:
            summe = hashlib.sha256(f.read()).hexdigest()
        with open(os.path.splitext(p)[0] + ".quelle", "w") as f:
            f.write("%s %s\n" % (quellhash(teil), summe))
        print("%s: %d B sha256 %s -> %s" % (teil, os.path.getsize(p), summe[:16], os.path.relpath(p, WURZEL)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["kette", "ablegen"])
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "plan71", "a3", "libc"))
    a = ap.parse_args(argv)
    w = os.path.abspath(a.arbeit)
    if a.cmd == "ablegen":
        return ablegen(w)
    import uspace as U
    try:
        return kette(w, os.environ.get("K1520_PLUS_KERNEL") or pfade.ort("disks", "gebaut", "mutos_1216.plus-p7"))
    except U.Fehlt as e:
        print("skipped: %s missing" % e)
        return SKIP


if __name__ == "__main__":
    sys.exit(main())
