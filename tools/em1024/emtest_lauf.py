#!/usr/bin/env python3
"""Run EMTEST.COM (em1024mmu/emtest) under CP/A in the emulator; stdlib only.

  emtest_lauf.py --arbeit DIR [--em em1024+mapper] [--gide] [--diag] [--vor 'emstoer dbit 3'] -- Z8001 A /N

The arguments behind `--` are the command line of EMTEST.  `--vor` lines are debugger commands executed before
EMTEST is started (emstoer, emdiag, f ...).  Prints the last screen.  `--em em1024+mapper+4m` is the board
with 4 MB; a faster U8001 is an option of the debugger, not of this script (tests: `--em-mhz`).  The emulator needs the commands `emdiag` and
`emstoer` and the diagnostic bits of B0H (branch emtest of a5120emu; set K1520EMU).
"""
import argparse
import os
import pathlib
import sys

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "plus"))
import emu  # noqa: E402
import cpa  # noqa: E402

COM = ROOT / "em1024mmu" / "emtest" / "emtest.com"
ENDE = "EMTEST beendet"


def tasten(text):
    return "keys " + text.replace(" ", "\\s") + "\\r"


def lauf(arbeit, args, em="em1024+mapper", gide=False, vor=(), schritte=None, takte=4_000_000_000, frist=1800,
         emulator_optionen=(), com=None, name="emtest"):
    """Boot CP/A, run `EMTEST args` -> (all screens as one string, last screen, debugger log).

    schritte: raw debugger lines that replace the default "wait for the end of EMTEST"."""
    with open(com or COM, "rb") as f:
        inhalt = f.read()
    quelle = cpa.GIDE_SYS if gide else cpa.CPA_SYS
    disk = cpa.diskette(str(arbeit), "sys.hfe", quelle, {"EMTEST.COM": inhalt})
    zeilen = list(vor) + list(emulator_optionen) + [tasten(("EMTEST " + " ".join(args)).strip())]
    zeilen += list(schritte) if schritte is not None else ['gscreen "%s" %d' % (ENDE, takte), "screen"]
    log = cpa.lauf_dbg(str(arbeit), zeilen, disk, em=em, gide=gide, frist=frist, name=name)
    alle = "\n".join("\n".join(b) for b in cpa.schirme(log))
    return alle, cpa.schirm(log), log


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--arbeit", required=True)
    ap.add_argument("--em", default="em1024+mapper")
    ap.add_argument("--gide", action="store_true")
    ap.add_argument("--diag", action="store_true", help="mode_diag in the socket MODE (emdiag on)")
    ap.add_argument("--vor", action="append", default=[])
    ap.add_argument("--frist", type=int, default=1800)
    ap.add_argument("args", nargs="*")
    a = ap.parse_args(argv)
    if cpa.fehlt():
        print("SKIP: emulator missing")
        return 77
    vor = (["emdiag on"] if a.diag else []) + a.vor
    _, letzter, _ = lauf(a.arbeit, a.args, em=a.em, gide=a.gide, vor=vor, frist=a.frist)
    print(letzter)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
