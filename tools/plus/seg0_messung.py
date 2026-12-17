#!/usr/bin/env python3
"""Plan 61 M0b: measurements in kernel segment 0 under a regression load (no kernel or tool behaviour change).

  seg0_messung.py last --kernel FILE --arbeit DIR [--job s1] [--von HEX --bis HEX]   (default: BSS end of the kernel .. start of the fixed block - 1)
      Runs one guest job of the kernel regression set (plan 60, default s1 = stage 1) in this process with
        (a) a write watch on the range --von..--bis (the memory between the BSS and the fixed block, that M0b wants to keep free; every hit is a use),
        (b) a pattern fill of the stack area of `u` (FD5C..FFFF = u_fparea +15C..+3FC and the stack above it) right after `start`
            has cleared the segment (breakpoint on the `call _main` of start),
        (c) a dump of EC00..FFFF (the four u slots + the live u) after every test command (marker END<n>).
      Report: write hits, and per u image the lowest overwritten stack address and the depth in bytes.
  seg0_messung.py stapel DIR     only the evaluation of the dumps (<DIR>/dump_*.bin) of an earlier run

Exit 0 = job ran, no write hit; 1 = write hits or job failed; 77 = emulator / tool chain missing.  Stdlib only.
"""
import argparse
import glob
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))

SKIP = 77
MUSTER = 0xA5                    # fill byte of the stack area
UBASIS = 0xFC00                  # live u
SLOT0 = 0xEC00                   # slots of the other processes (4 x 1 KB)
STAPEL_AB = 0x1EC               # first stack byte that the kernel does not zero itself (see WACHE_STAPEL)
FP_AB = 0x15C                    # u_fparea: from here to the end of the u block (0x400) only the kernel stack lives
STAPEL_VON = UBASIS + FP_AB      # FD5C
# The kernel itself writes zeros into FD5C..FDEB (u_fparea +15C..+1EB, 144 bytes: measured, not stack), so the watch for the deepest stack
# writes starts above that: FDEC..FE6B (+1EC..+26B); a write of a non-pattern value there means a stack depth of more than 0x400 - 0x26C = 404 bytes.
WACHE_STAPEL = (0xFDEC, 0xFE6B)


def aufruf_von_start(kern):
    """Offset of the `call _main` in `start`: the first `ld %cell,r0` (6F00 aaaa) directly before a `call` (5F00 aaaa) behind the clear loop."""
    m = re.search(rb"\x6f\x00..\x5f\x00", kern[0x200:0x400], re.S)
    if not m:
        raise SystemExit("call _main not found in start")
    return 0x200 + m.end() - 2


def stapel_aus_bild(bild):
    """One 1 KB u image -> (lowest overwritten offset or None, depth in bytes, state).  The scan starts at +1EC: the bytes +15C..+1EB are
    zeroed by the kernel itself (measured, not stack).  State: 'frei' (no fill byte in the zone: slot unused), 'ueberlauf' (already +1EC is
    overwritten), 'ok'."""
    zone = bild[STAPEL_AB:0x400]
    if MUSTER not in zone:
        return None, 0, "frei"
    tief = next((i for i, b in enumerate(zone) if b != MUSTER), None)
    if tief is None:
        return None, 0, "ok"
    return STAPEL_AB + tief, 0x400 - (STAPEL_AB + tief), "ueberlauf" if tief == 0 else "ok"


def auswerten(ordner, ausgabe=print):
    """Evaluate <ordner>/dump_*.bin (EC00..FFFF, 5 KB).  -> (deepest depth, list of (dump, image name, depth, state))."""
    zeilen = []
    maxt = 0
    for f in sorted(glob.glob(os.path.join(ordner, "dump_*.bin")), key=lambda p: int(re.search(r"dump_(\d+)", p).group(1))):
        d = open(f, "rb").read()
        if len(d) != 0x1400:
            continue
        for i, name in enumerate(("slot0", "slot1", "slot2", "slot3", "u")):
            tief, tiefe, zustand = stapel_aus_bild(d[i * 0x400:(i + 1) * 0x400])
            zeilen.append((os.path.basename(f), name, tiefe, zustand))
            if zustand != "frei":
                maxt = max(maxt, tiefe)
    nutz = [z for z in zeilen if z[3] != "frei"]
    ausgabe("dumps: %d, images with pattern: %d, deepest stack: %d bytes (%d words)" % (len({z[0] for z in zeilen}), len(nutz), maxt, maxt // 2))
    tiefste = sorted(nutz, key=lambda z: -z[2])[:5]
    for z in tiefste:
        ausgabe("   %-14s %-6s depth %4d  %s" % z)
    return maxt, zeilen


def _skript_wrapper(arbeit, original, von, bis, bp, muster_datei):
    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = original(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        i = z.index('gscreen "A>" 300000000') + 1
        z[i:i] = ["wp em:%04X..%04X" % (von, bis), "cpu u8000", "b <<0>>%%%04X" % bp, "cpu zve1"]
        k = z.index("keys r") + 1
        z[k:k] = ["g 100000000", "cpu u8000", "load %s em:%04X" % (muster_datei, STAPEL_VON), "bd <<0>>%%%04X" % bp, "cpu zve1", "wp em:%04X..%04X" % WACHE_STAPEL]
        out = []
        for ln in z:
            out.append(ln)
            m = re.match(r'gscreen "END(\d+)"', ln)
            if m:
                out.append("save %s/dump_%s.bin em:%04X %d" % (arbeit, m.group(1), SLOT0, 0x1400))
        assert out[-1] == "q"
        out[-1:] = ["save %s/dump_9999.bin em:%04X %d" % (arbeit, SLOT0, 0x1400), "wl", "q"]
        return "\n".join(out) + "\n", nr
    return skript


def boot_wache(arbeit, kern, bereiche, em="em256"):
    """Boot `kern` over CP/A and run the work tests (cpa_lauf.boot) with a raw write watch (`wpa`: U8001 and U880) on each (von, bis) of `bereiche`
    from `A>` on.  -> (work tests ok, log text).  Used by tests/test_plus_seg0.py."""
    import cpa_lauf
    arbeit = os.path.abspath(arbeit)
    orig = cpa_lauf.skript

    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = orig(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        i = z.index('gscreen "A>" 300000000') + 1
        z[i:i] = ["wpa em:%04X..%04X" % b for b in bereiche]
        return "\n".join(z) + "\n", nr
    cpa_lauf.skript = skript
    try:
        ok = cpa_lauf.boot(arbeit, kern, em=em)
    finally:
        cpa_lauf.skript = orig
    return ok, open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace").read()


def treffer(log, von, bis, nur_nichtnull=False):
    """Addresses (ints) of the write hits of `log` that lie in von..bis (nur_nichtnull: only writes of a value other than 0)."""
    aus = []
    for m in re.finditer(r"^\[wp16\] .* WR .*?em:0?([0-9A-F]{4})\)?=([0-9A-F]{2})", log, re.M):
        a = int(m.group(1), 16)
        if von <= a <= bis and not (nur_nichtnull and int(m.group(2), 16) == 0):
            aus.append(a)
    return aus


def last(arbeit, kernpfad, job, von, bis):
    import cpa_lauf
    import kregress
    import kregress_lauf as L
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    kern = open(kernpfad, "rb").read()
    muster_datei = os.path.join(arbeit, "muster.bin")
    open(muster_datei, "wb").write(bytes([MUSTER]) * (0x10000 - STAPEL_VON))
    orig = cpa_lauf.skript
    cpa_lauf.skript = _skript_wrapper(arbeit, orig, von, bis, aufruf_von_start(kern), muster_datei)
    try:
        tests = [t for t in kregress.auswaehlen(3) if t["job"] == job]
        erg, dauer, haenger = L.lauf_job(job, tests, kern, arbeit, kregress.HOST)
    finally:
        cpa_lauf.skript = orig
    print("job %s: %d s, hang %s" % (job, dauer, "YES" if haenger else "no"))
    return 0 if bericht(arbeit, von, bis) and not haenger else 1


def bericht(arbeit, von, bis):
    """Evaluate <arbeit>/boot/lauf.log and the dumps of a `last` run.  -> True when no write hit in von..bis and no stack write beyond the pattern."""
    log = open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace").read()
    reserve, tief, ruck = [], [], 0
    for ln in log.splitlines():
        if not (re.match(r"\[w[pr]16\]", ln) and " WR " in ln):
            continue
        m = re.search(r"em:0?([0-9A-F]{4})", ln)
        if not m:
            continue
        a = int(m.group(1), 16)
        if von <= a <= bis:
            reserve.append(ln)
        elif WACHE_STAPEL[0] <= a <= WACHE_STAPEL[1]:
            # the watch also fires when _resume copies a u image (with the untouched pattern) into FC00: only another value is a use
            if re.search(r"\)=%02X " % MUSTER, ln):
                ruck += 1
            else:
                tief.append(ln)
    print("WATCH %04X..%04X: %d write hits; stack watch %04X..%04X: %d writes of a value other than the pattern (+ %d pattern copies)" % (
        von, bis, len(reserve), WACHE_STAPEL[0], WACHE_STAPEL[1], len(tief), ruck))
    for ln in (reserve + tief)[:10]:
        print("  ", ln)
    auswerten(arbeit)
    return not reserve and not tief


def bss_ende(kern, bss_summe=None):
    """End of the BSS of the kernel file `kern` (bytes): text + data end where the file ends minus its zero tail plus the 3 bytes behind the first
    byte of the last data object `lagepad` ({1, 0, 0, 0}, kernel/plus/daten.c; a kernel built with -DKREG_PAD=n needs --von), plus the size of the BSS
    (sum of kernel/plus/bss.s).  Checked against the build logs of plus-u3, plus-o2, plus-l1o, plus-l1kopt (tests/test_plus_seg0.py)."""
    if bss_summe is None:
        import kopt_zaehlen
        bss_summe = sum(g for _, g in kopt_zaehlen.bss_liste())
    return len(kern.rstrip(b"\0")) + 3 + bss_summe


def standardbereich(kern):
    """(von, bis) of the unused memory behind the BSS: from the BSS end to the first fixed object - 1 (follows the layout of kernel/plus/abs.s, plan 65 L1)"""
    import seg0karte
    return bss_ende(kern), seg0karte.block_start(seg0karte.schalter()) - 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("last")
    p.add_argument("--kernel", required=True)
    p.add_argument("--arbeit", required=True)
    p.add_argument("--job", default="s1")
    p.add_argument("--von", help="hex; default: end of the BSS of the kernel file (bss_ende)")
    p.add_argument("--bis", help="hex; default: start of the fixed block - 1 (seg0karte)")
    q = sp.add_parser("stapel")
    q.add_argument("ordner")
    r = sp.add_parser("bericht", help="evaluate the log and dumps of an earlier `last` run")
    r.add_argument("ordner")
    r.add_argument("--von", help="hex; mandatory here (the kernel file is not at hand)")
    r.add_argument("--bis", help="hex; default: start of the fixed block - 1")
    a = ap.parse_args(argv)
    if a.cmd == "bericht":
        if not a.von:
            ap.error("bericht needs --von")
        bis = int(a.bis, 16) if a.bis else standardbereich(b"")[1]
        return 0 if bericht(a.ordner, int(a.von, 16), bis) else 1
    if a.cmd == "stapel":
        auswerten(a.ordner)
        return 0
    import cpa
    if cpa.fehlt(werkzeug=True):
        print("emulator or tool chain missing")
        return SKIP
    von, bis = standardbereich(open(a.kernel, "rb").read())
    von = int(a.von, 16) if a.von else von
    bis = int(a.bis, 16) if a.bis else bis
    print("write watch %04X..%04X (BSS end .. fixed block - 1)" % (von, bis))
    return last(a.arbeit, a.kernel, a.job, von, bis)


if __name__ == "__main__":
    sys.exit(main())
