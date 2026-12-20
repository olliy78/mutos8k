#!/usr/bin/env python3
"""Plan 61 M0 measurement helper (no kernel or tool behaviour change): boot a kernel over CP/A on em256 or em1024, run the work tests
(gastbau.TESTS) and report the `mem = ` boot message.

  em1024_m0.py boot    --em em256|em1024 --kernel FILE --arbeit DIR
  em1024_m0.py watch   --em em256|em1024 --kernel FILE --arbeit DIR [--von D8A0 --bis EB7F]   write watch on EM segment 0 during boot + work tests
  em1024_m0.py spiegel --em em256|em1024 --arbeit DIR     mirror test of the U880 window (versuche/plus_em1024/spiegel.mac)
Exit 0 = work tests without failure, 1 = failure, 77 = emulator / tool chain missing.  Stdlib only.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import cpa  # noqa: E402
import cpa_lauf  # noqa: E402

SKIP = 77


def mem_zeilen(text):
    """All `mem = <bytes>` messages of a debugger log / screen text -> list of ints."""
    return [int(m) for m in re.findall(r"mem = (\d+)", text)]


ERWARTET_SPIEGEL = {       # RES+0..2,4..7 of spiegel.mac per board (RES+3 = IN A,(B0H): FCH on EM1024, FFH = open bus on EM256)
    "em1024": {0: 0xAA, 1: 0x55, 2: 0xAA, 3: 0xFC, 4: 0x77, 5: 0xAA, 6: 0x55, 7: 0xE5},
    "em256": {0: 0xAA, 1: 0x55, 2: 0x55, 3: 0xFF, 4: 0x77, 5: 0x55, 6: 0x55, 7: 0xE5},
}


def spiegel(arbeit, em):
    """Run spiegel.COM under GIDE-CP/A on board `em`; returns ({offset: value}, debugger log)."""
    arbeit = os.path.abspath(arbeit)
    com = cpa.com("spiegel", pfade.ort("versuche", "plus_em1024"))
    sysd = cpa.diskette(arbeit, "sys.hfe", cpa.GIDE_SYS, {"SPIEGEL.COM": com})
    z = ["keys SPIEGEL\\r", "g 60000000", "d 0x1000 8", "d em:0100 1"]
    if em == "em1024":
        z += ["d em:40100 1", "d em:F0100 1", "dev em"]
    log = cpa.lauf_dbg(arbeit, z, sysd, em=em, name="spiegel")
    m = re.search(r"^\s*1000:?\s+((?:[0-9A-F]{2}\s+){8})", log, re.M | re.I)
    werte = {i: int(b, 16) for i, b in enumerate(m.group(1).split())} if m else {}
    return werte, log


def _mit_wache(arbeit, original, von, bis):
    """cpa_lauf.skript plus: raw write watch on em:von..bis from `A>` on (before M8KBOOT), dumps at the mask (`ready (r)`) and at the end."""
    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = original(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        i = z.index('gscreen "A>" 300000000') + 1
        z[i:i] = ["wp em:%04X..%04X" % (von, bis)]
        i = z.index('gscreen "ready (r)" 300000000') + 1
        z[i:i] = ["save %s/vor.bin em:%04X %d" % (arbeit, von, bis - von + 1)]
        assert z[-1] == "q"
        z[-1:] = ["save %s/nach.bin em:%04X %d" % (arbeit, von, bis - von + 1), "wl", "q"]
        return "\n".join(z) + "\n", nr
    return skript


def watch(arbeit, kern, em, von, bis):
    """Boot + work tests with a write watch.  -> (work tests ok, [watch lines with WR], vor.bin, nach.bin)"""
    arbeit = os.path.abspath(arbeit)
    orig = cpa_lauf.skript
    cpa_lauf.skript = _mit_wache(arbeit, orig, von, bis)
    try:
        ok = cpa_lauf.boot(arbeit, kern, em=em)
    finally:
        cpa_lauf.skript = orig
    log = open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace").read()
    wr = [ln for ln in log.splitlines() if re.match(r"\[w[pr]16\]", ln) and " WR " in ln]
    return ok, wr, open(os.path.join(arbeit, "vor.bin"), "rb").read(), open(os.path.join(arbeit, "nach.bin"), "rb").read()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("boot", "spiegel", "watch"))
    ap.add_argument("--em", choices=("em256", "em1024"), default="em256")
    ap.add_argument("--kernel")
    ap.add_argument("--arbeit", required=True)
    ap.add_argument("--von", default="D8A0")
    ap.add_argument("--bis", default="EB7F")
    a = ap.parse_args(argv)
    if cpa.fehlt(werkzeug=True):
        print("emulator or tool chain missing")
        return SKIP
    if a.cmd == "spiegel":
        werte, log = spiegel(a.arbeit, a.em)
        print("SPIEGEL %s %s" % (a.em, " ".join("%02X" % werte.get(i, 0) for i in range(8))))
        soll = ERWARTET_SPIEGEL[a.em]
        ok = all(werte.get(i) == v for i, v in soll.items())
        print("ERWARTET", "ja" if ok else "NEIN")
        return 0 if ok else 1
    if not a.kernel:
        ap.error("boot needs --kernel")
    kern = open(a.kernel, "rb").read()
    if a.cmd == "watch":
        von, bis = int(a.von, 16), int(a.bis, 16)
        ok, wr, vor, nach = watch(a.arbeit, kern, a.em, von, bis)
        print("WATCH %s %04X..%04X: %d write hits; work tests %s" % (a.em, von, bis, len(wr), "ok" if ok else "FAILED"))
        for ln in wr[:10]:
            print("  ", ln)
        print("DUMP before (at ready): %d B, distinct byte values %s; after: distinct %s; identical %s" % (
            len(vor), sorted(set(vor)), sorted(set(nach)), vor == nach))
        return 0 if ok and not wr else 1
    ok = cpa_lauf.boot(a.arbeit, kern, em=a.em)
    log = os.path.join(os.path.abspath(a.arbeit), "boot", "lauf.log")
    mem = mem_zeilen(open(log, errors="replace").read()) if os.path.isfile(log) else []
    print("MEM %s %s" % (a.em, mem))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
