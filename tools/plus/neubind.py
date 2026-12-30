#!/usr/bin/env python3
"""Plan 71 A3: the programs that had to be linked again with the delivered libc.a (tools/plus/libcbau.py).

  neubind.py ablegen --aus DIR [NAME...]   DIR/NAME (basisbau.py bauen --libc plus) -> mutos-plus/userspace/neubind/fertig/

NEUBIND = programs of the MUTOS disks (reconstructed sources, setjmp/alarm/sleep/float users), ERGAENZUNG = programs of
userspace/ergaenzung with the same reason (their builds stay in their own fertig/, the .quelle names the libc.a).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade
import pfade  # noqa: E402
import argparse
import hashlib
import shutil

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import libcbau  # noqa: E402

# name -> path on the hard disk root (None: not on that image, floppy v7erg6 only)
NEUBIND = {"sh": "bin/sh", "init": "etc/init", "login": "bin/login", "rm": "bin/rm", "ed": "bin/ed", "date": "bin/date",
           "cpp": "usr/lib/cpp", "adb": None, "tar": None}
# setjmp/sleep/alarm/times callers, directly or through execvp()/execlp() (sleep() on ETXTBSY)
ERGAENZUNG = ("find", "gkermit", "kstat", "lpd", "nice", "sleep", "time", "update", "uucico", "uucp", "uulog", "uux", "uuxqt",
              "vmake", "wall", "write", "cu")


def libc_summe():
    """sha256 of the delivered libc.a"""
    with open(libcbau.fertig("libc"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def quellhash(name):
    """sha256 over the sources and headers of a program of pipeline.PROGRAMME (mutos-plus overlay)"""
    import pipeline
    _platte, _pfad, q, koepfe = pipeline.PROGRAMME[name]
    p = pfade.ort(q, system="plus")
    dateien = [p] if os.path.isfile(p) else [os.path.join(p, n) for n in sorted(os.listdir(p)) if n.endswith((".c", ".h", ".s", ".txt"))]
    h = hashlib.sha256()
    for d in dateien + [pfade.ort(k, system="plus") for k in koepfe]:
        with open(d, "rb") as f:
            b = f.read()
        h.update(("%s %d\n" % (os.path.basename(d), len(b))).encode() + b)
    return h.hexdigest()


def datei(name, endung=".bin"):
    return pfade.ort("userspace", "neubind", "fertig", name + endung, system="plus")


def lesen(name):
    """-> bytes of the checked-in build; SystemExit when it is missing, older than its sources or linked with another libc.a"""
    p, q = datei(name), datei(name, ".quelle")
    if os.path.isfile(p) and os.path.isfile(q):
        with open(p, "rb") as f:
            b = f.read()
        with open(q) as f:
            if f.read().split() == [quellhash(name), hashlib.sha256(b).hexdigest(), "libc", libc_summe()]:
                return b
    raise SystemExit("%s: checked-in build missing or stale: basisbau.py bauen --libc plus --nur %s, then neubind.py ablegen" % (name, name))


def ablegen(aus, namen):
    os.makedirs(os.path.dirname(datei("x")), exist_ok=True)
    for n in namen:
        shutil.copyfile(os.path.join(aus, n), datei(n))
        with open(datei(n), "rb") as f:
            b = f.read()
        with open(datei(n, ".quelle"), "w") as f:
            f.write("%s %s libc %s\n" % (quellhash(n), hashlib.sha256(b).hexdigest(), libc_summe()))
        print("%s: %d B" % (n, len(b)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["ablegen"])
    ap.add_argument("namen", nargs="*")
    ap.add_argument("--aus", required=True)
    a = ap.parse_args(argv)
    ablegen(os.path.abspath(a.aus), a.namen or list(NEUBIND))
    return 0


if __name__ == "__main__":
    sys.exit(main())
