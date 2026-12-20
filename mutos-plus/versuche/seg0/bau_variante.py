#!/usr/bin/env python3
"""Plan 62 seg0 study, part A: build the plus kernel of a committed state, optionally WITHOUT dev0 (the raw floppy driver), in the guest, from a copy of the
sources (git archive of REV; the working tree is not touched, other agents edit kernel/ at the same time).

  bau_variante.py base|nodev0 --rev REV --arbeit DIR      result: DIR/mutos_1216, DIR/lk, build log on stdout
Variant nodev0 = measurement only (not a proposal for the tree): dev0.c shrinks to the empty interrupt routine `fdintr` (the vector 1A of low.s still points to it),
bdevsw[0] and cdevsw[10] of conf.c become `nodev` rows, `_fdtab`/`_rfdbuf` leave bss.s, the conf rule gets `-Dcf_ceac=cf_8c94`.  `_fdbuf/_fdmbx/_fdu` stay in abs.s
(they are 54 bytes of the fixed block: the gain is counted by hand).  Exit 77 without emulator."""
import argparse
import os
import re
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(HIER)))   # plan 66: mutos-plus/versuche/seg0 -> repo
for p in ("tools/plus", "tools/kernel", "tools"):
    sys.path.insert(0, os.path.join(WURZEL, p))


def aendern(pfad, paare):
    s = open(pfad, encoding="latin-1").read()
    for a, b in paare:
        if a not in s:
            raise SystemExit("pattern not found in %s: %r" % (pfad, a))
        s = s.replace(a, b)
    open(pfad, "w", encoding="latin-1").write(s)


def nodev0(src):
    open(os.path.join(src, "kernel", "c", "dev0.c"), "w").write(
        '#include "param.h"\n/* measurement variant: dev0 without the driver, only the interrupt routine the vector table of low.s refers to */\nfdintr()\n{\n}\n')
    conf = os.path.join(src, "kernel", "conf", "conf.c")
    aendern(conf, [("\t{ fdopen,  fdclose,  fdstrategy, &fdtab },\t/* 0 = fd */", "\t{ nodev,   nodev,    nodev,      0 },\t/* 0 = fd (removed) */"),
                   ("\t{ fdopen,  fdclose,  fdread,  fdwrite, FDIOCTL, nulldev, 0 },\t/* 10 = fd raw */", "\t{ nodev,   nodev,    nodev,   nodev,   nodev,   nulldev, 0 },\t/* 10 = fd raw (removed) */"),
                   ("extern struct devtab fdtab, rktab;", "extern struct devtab rktab;")])
    bss = os.path.join(src, "kernel", "plus", "bss.s")
    aendern(bss, [("G\t_fdtab\tA[%6 B]\n", ""), ("G\t_rfdbuf\tA[%18 B]\n", "")])
    for f in ("Makefile",):
        aendern(os.path.join(src, "kernel", "plus", f), [("-Dcf_ceac=rfdbuf", "-Dcf_ceac=cf_8c94")])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("variante", choices=("base", "nodev0"))
    ap.add_argument("--rev", required=True)
    ap.add_argument("--arbeit", required=True)
    ap.add_argument("--kernel", default=os.path.join(WURZEL, "mutos-plus", "disks", "gebaut", "mutos_1216.plus-u3"), help="kernel that runs the build in the guest")
    a = ap.parse_args(argv)
    import cpa
    if cpa.fehlt(werkzeug=True):
        print("emulator or tool chain missing")
        return 77
    arbeit = os.path.abspath(a.arbeit)
    src = os.path.join(arbeit, "src")
    os.makedirs(src, exist_ok=True)
    # plan 66: revisions before the move have kernel/{c,h,conf,plus}; this experiment is a record of that time (vor-umbau-plus)
    tar = subprocess.run(["git", "-C", WURZEL, "archive", a.rev, "kernel/c", "kernel/h", "kernel/conf", "kernel/plus"], check=True, stdout=subprocess.PIPE).stdout
    subprocess.run(["tar", "-x", "-C", src], input=tar, check=True)
    if a.variante == "nodev0":
        nodev0(src)
    import gesamtbau as G
    import gastbau
    import gast_as
    G.CQUELLEN = os.path.join(src, "kernel", "c")
    G.HQUELLEN = os.path.join(src, "kernel", "h")
    G.KONF = os.path.join(src, "kernel", "conf")
    gastbau.PLUS = os.path.join(src, "kernel", "plus")
    lade = G.ladediskette(os.path.join(arbeit, "lade"), open(a.kernel, "rb").read())
    gast_as.pruefe_hilfsmittel()
    erg = gastbau.bauen(os.path.join(arbeit, "bau"), boot_hfe=lade, frist=20_000_000_000)
    f = gastbau.pruefen(erg)
    for x in f:
        print("FAILURE:", x)
    if erg.get("mutos_1216"):
        open(os.path.join(arbeit, "mutos_1216"), "wb").write(erg["mutos_1216"])
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
