#!/usr/bin/env python3
"""w9c_zaehlen: count disks, disk changes and machine time of a `w9c.py alles` run (plan 52 W9c, doc/from_scratch/).

  python3 -I tools/userspace/w9c_zaehlen.py WORKDIR [--csv FILE]

Reads every WORKDIR/lauf_*/lauf.dbg (the debugger script of one guest boot) and lauf.log (its output):
  * disk changes = `eject X` lines (each one is: take a disk out of drive X, put another in); the first change of every boot
    (boot disk out of A, usr in) is counted too;
  * disks of a boot = the images it mounts; boot.hfe, usr.hfe and root.hfe are the SAME three physical disks in every boot,
    xcc.hfe / var.hfe / w1.hfe are result disks of EARLIER jobs (same physical disk again), every other image (work.hfe,
    srcN.hfe, ...) is a disk of its own;
  * machine time = the last `c-cyc=` value of lauf.log (cycles of the machine clock, A5120 = 2457600 Hz,
    a5120emu core/machines/machine.h k6022TaktHz) -- emulated time, independent of the host's speed.
"""
import argparse
import os
import re
import sys

TAKT_HZ = 2457600
GEMEINSAM = {"boot.hfe", "usr.hfe", "root.hfe"}        # the three disks every boot uses
FREMD = {"xcc.hfe", "var.hfe", "w1.hfe"}               # result disks of earlier jobs


def boot_werte(d):
    dbg = open(os.path.join(d, "lauf.dbg")).read()
    log = open(os.path.join(d, "lauf.log"), errors="replace").read() if os.path.isfile(os.path.join(d, "lauf.log")) else ""
    wechsel = len(re.findall(r"^eject [A-D]\s*$", dbg, re.M))
    bilder = sorted({os.path.basename(m) for m in re.findall(r"^mount [A-D] (\S+)", dbg, re.M)})
    eigen = [b for b in bilder if b not in GEMEINSAM | FREMD]
    cyc = [int(x) for x in re.findall(r"c-cyc=(\d+)", log)]
    return wechsel, eigen, bilder, (cyc[-1] if cyc else None)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--csv")
    a = ap.parse_args(argv)
    laeufe = sorted(e for e in os.listdir(a.work) if e.startswith("lauf_") and os.path.isfile(os.path.join(a.work, e, "lauf.dbg")))
    if not laeufe:
        print("no lauf_*/lauf.dbg under %s" % a.work, file=sys.stderr)
        return 1
    zeilen = []
    for n in laeufe:
        w, eigen, bilder, cyc = boot_werte(os.path.join(a.work, n))
        zeilen.append((n, w, eigen, cyc))
    disks = 3 + sum(len(z[2]) for z in zeilen)
    wechsel = sum(z[1] for z in zeilen)
    cyc = sum(z[3] or 0 for z in zeilen)
    fehlt = [z[0] for z in zeilen if z[3] is None]
    print("%-28s %6s %5s %10s  %s" % ("boot", "chg", "disks", "machine s", "own disks"))
    for n, w, eigen, c in zeilen:
        print("%-28s %6d %5d %10s  %s" % (n, w, len(eigen), "%.0f" % (c / TAKT_HZ) if c else "?", " ".join(eigen)))
    print("boots %d, physical disks %d (3 shared: boot, usr, root), disk changes %d, machine time %.0f s = %.1f h%s" % (
        len(zeilen), disks, wechsel, cyc / TAKT_HZ, cyc / TAKT_HZ / 3600, "" if not fehlt else ", NO c-cyc in: " + " ".join(fehlt)))
    if a.csv:
        with open(a.csv, "w") as f:
            f.write("boot;changes;own_disks;machine_s\n")
            for n, w, eigen, c in zeilen:
                f.write("%s;%d;%d;%s\n" % (n, w, len(eigen), "%.0f" % (c / TAKT_HZ) if c else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
