#!/usr/bin/env python3
"""Plan 62 seg0 study, part B: highest occupancy of the kernel tables (proc, inode, file, text, coremap, swapmap) under a load.

  tabellen_last.py last {s1|sw|bau} --kernel FILE --arbeit DIR [--zahl N --takt CYC]   run a load and dump the tables repeatedly
  tabellen_last.py auswerten DIR --kernel FILE                                          maxima over the dumps of DIR

The debugger script of the load (stage 1 / swap load of the kernel regression set, or the kernel self-build) gets, in front of every end marker `gscreen "END<n>"`,
N times `g <takt>` followed by `save` of the table memory (EM segment 0).  The addresses come from the kernel image: the nlist table behind the word at 023C
(proc, file, inode, text = cf_a464) and the BSS order of kernel/plus/bss.s (coremap, swapmap).  Measurement only.  Exit 77 without emulator."""
import argparse
import glob
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(HIER)))   # plan 66: mutos-plus/versuche/seg0 -> repo
for p in ("tools/plus", "tools/kernel", "tools"):
    sys.path.insert(0, os.path.join(WURZEL, p))

NLIST = {"proc": 0, "file": 1, "inode": 18, "text": 17}
GROESSE = {"proc": 30 * 28, "file": 50 * 8, "inode": 50 * 74, "text": 15 * 12, "coremap": 64, "swapmap": 64}


def adressen(kern):
    """{table: address} from the kernel image (nlist, BSS order)."""
    import basis
    w = lambda a: int.from_bytes(kern[a:a + 2], "big")
    x = w(0x23C)
    a = {n: w(x + 2 + 2 * i) for n, i in NLIST.items()}
    # BSS start = end of text + data = the size of the file without the zero padding is unknown; take it from the BSS order: _inode is at a["inode"]
    bss = open(os.path.join(WURZEL, "mutos-plus", "kernel", "asm", "bss.s")).read()
    pos, off = None, {}
    gr = basis.bss_groessen(bss)
    p = 0
    for n, g in gr:
        off[n] = p
        p += g
    start = a["inode"] - off["_inode"]
    a["coremap"] = start + off["_coremap"]
    a["swapmap"] = start + off["_swapmap"]
    a["bss_start"] = start
    return a


def wrap(arbeit, adr, zahl, takt):
    import gastlauf
    orig = gastlauf.skript
    zaehler = [0]

    def skript(*a, **kw):
        t, nr = orig(*a, **kw)
        out = []
        for ln in t.splitlines():
            if re.match(r'gscreen "END\d+"', ln):
                for _ in range(zahl):
                    zaehler[0] += 1
                    out.append("g %d" % takt)
                    for n in GROESSE:
                        out.append("save %s/t_%s_%05d.bin em:%04X %d" % (arbeit, n, zaehler[0], adr[n], GROESSE[n]))
            out.append(ln)
        return "\n".join(out) + "\n", nr
    gastlauf.skript = skript
    return orig


def auswerten(ordner, ausgabe=print):
    mx = {n: 0 for n in GROESSE}
    anzahl = 0
    for f in sorted(glob.glob(os.path.join(ordner, "t_proc_*.bin"))):
        k = re.search(r"_(\d+)\.bin", f).group(1)
        d = {n: open(os.path.join(ordner, "t_%s_%s.bin" % (n, k)), "rb").read() for n in GROESSE}
        if any(len(d[n]) != GROESSE[n] for n in GROESSE):
            continue
        anzahl += 1
        proc = sum(1 for i in range(30) if d["proc"][i * 28] != 0)
        ino = sum(1 for i in range(50) if d["inode"][i * 74 + 1] != 0)
        fil = sum(1 for i in range(50) if d["file"][i * 8 + 1] != 0)
        txt = sum(1 for i in range(15) if d["text"][i * 12 + 6:i * 12 + 8] != b"\0\0")
        # map: struct map { int m_size; int m_addr; } terminated by m_size == 0; entry 0 is the header (map size)
        cm = sum(1 for i in range(1, 16) if d["coremap"][i * 4:i * 4 + 2] != b"\0\0")
        sm = sum(1 for i in range(1, 16) if d["swapmap"][i * 4:i * 4 + 2] != b"\0\0")
        for n, v in (("proc", proc), ("inode", ino), ("file", fil), ("text", txt), ("coremap", cm), ("swapmap", sm)):
            mx[n] = max(mx[n], v)
    ausgabe("dumps: %d; maxima: %s" % (anzahl, ", ".join("%s %d" % kv for kv in mx.items())))
    return mx


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("last")
    p.add_argument("last", choices=("s1", "sw", "bau"))
    p.add_argument("--kernel", required=True)
    p.add_argument("--arbeit", required=True)
    p.add_argument("--zahl", type=int)
    p.add_argument("--takt", type=int)
    q = sp.add_parser("auswerten")
    q.add_argument("ordner")
    a = ap.parse_args(argv)
    if a.cmd == "auswerten":
        auswerten(a.ordner)
        return 0
    import cpa
    if cpa.fehlt(werkzeug=True):
        print("emulator or tool chain missing")
        return 77
    arbeit = os.path.abspath(a.arbeit)
    os.makedirs(arbeit, exist_ok=True)
    kern = open(a.kernel, "rb").read()
    adr = adressen(kern)
    print("addresses", {k: "%04X" % v for k, v in adr.items()})
    zahl, takt = (a.zahl or (70 if a.last == "bau" else 6)), (a.takt or (150_000_000 if a.last == "bau" else 15_000_000))
    orig = wrap(arbeit, adr, zahl, takt)
    import gastlauf
    try:
        if a.last == "bau":
            import gastbau
            import gast_as
            lade = gastbau.G.ladediskette(os.path.join(arbeit, "lade"), kern)
            gast_as.pruefe_hilfsmittel()
            erg = gastbau.bauen(os.path.join(arbeit, "bau"), boot_hfe=lade, frist=40_000_000_000)
            f = gastbau.pruefen(erg)
            print("build failures:", f)
        else:
            import kregress
            job = a.last
            tests = [t for t in kregress.auswaehlen(3) if t["job"] == job]
            import kregress_lauf as L
            L.lauf_job(job, tests, kern, os.path.join(arbeit, "job"), kregress.HOST)
    finally:
        gastlauf.skript = orig
    auswerten(arbeit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
