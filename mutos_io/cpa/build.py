#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
build.py  -  Bau der CP/A-Fassung von mutos_io (Plan 48 C2.1)
=============================================================

Programme = alle src/*.mac (sortiert): m8kboot, m8kcfg -> <name>.com, sonst <name>.bin.
Heute: src/mutoscpa.mac -> mutoscpa.bin (UDOS-Dateiabbild wie mutos_io/mutosio.bin).
M80 + LINKMT ueber tools/cpm_bau.py (CPA_TOOLS=<pfad>).

  python3 -I mutos_io/cpa/build.py            # baut alle Programme
  python3 -I mutos_io/cpa/build.py --out <datei> [name]
  python3 -I mutos_io/cpa/build.py --check    # 0 gleich, 1 verschieden, 77 ohne Werkzeugkette
  python3 -I mutos_io/cpa/build.py abbild [--out DATEI]
        # MUTOSIO.IMG: Speicherabbild 9000H..Ende des letzten Segments (Luecken 00H)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
IO = os.path.dirname(HIER)                      # mutos_io/
sys.path.insert(0, os.path.join(os.path.dirname(IO), 'tools'))
import emu  # noqa: E402  (tools/emu.py)
if emu.fehlt():
    print("UEBERSPRUNGEN: emulator project not found (set K1520EMU).")
    sys.exit(emu.SKIP)
cpm_bau = emu.cpm_bau()

BASIS = 0x9000
# defaults of the patch block bytes 31..46 = CFGTAB+0..15: unit drives, autostart, format ids (K3); printer WR3/WR4/WR5,
# tty1 CTC time constant and WR3/WR4/WR5 (K4)
DEFAULTS = bytes([0xFF] * 4 + [0] * 5 + [0x41, 0x4D, 0x28, 0x01, 0x41, 0x45, 0x28])


COMS = ('m8kboot', 'm8kcfg')           # CP/A programs (.com); the rest are memory images (.bin)


def _programme():
    namen = sorted(f[:-4] for f in os.listdir(os.path.join(HIER, 'src')) if f.endswith('.mac'))
    return [cpm_bau.Programm(n, HIER, endung='com' if n in COMS else 'bin') for n in namen]


PROGRAMME = _programme()


def bild(daten, segs, basis=BASIS):
    """Dateiinhalt + [(anfang, laenge)] -> Speicherabbild ab `basis` (Luecken 00H).

    Jedes Segment liegt in der Datei auf 100H aufgerundet (gemessen: 5376 B = 300H+F00H+200H+100H)."""
    ende = max(a + n for a, n in segs)
    img = bytearray(ende - basis)
    off = 0
    for a, n in segs:
        img[a - basis:a - basis + n] = daten[off:off + n]
        off += (n + 0xFF) & ~0xFF
    if off != len(daten):
        raise RuntimeError(f"Dateilaenge {len(daten)} != Summe der Segmente {off}")
    return bytes(img)


def abbild(quelle=None):
    """mutoscpa bauen -> Speicherabbild (bytes) ab 9000H; fuer C2.4."""
    sys.path.insert(0, IO)
    import ladediskette
    daten, segs = ladediskette.baue(quelle=quelle or os.path.join(HIER, 'src', 'mutoscpa.mac'))
    return bild(daten, segs)


def marken(quelle=None):
    """Symbol table of the M80 listing of mutoscpa.mac -> {NAME: address} (same listing run as ladediskette.baue)."""
    quelle = quelle or os.path.join(HIER, 'src', 'mutoscpa.mac')
    with tempfile.TemporaryDirectory(prefix='mutoscpa_lst_') as tmp:
        text = open(quelle, 'r', encoding='ascii').read().replace('\r\n', '\n').replace('\n', '\r\n')
        with open(os.path.join(tmp, 'MUTOSCPA.MAC'), 'wb') as f:
            f.write(text.encode('ascii'))
        shutil.copy2(os.path.join(cpm_bau.CPA_TOOLS, 'm80.com'), tmp)
        subprocess.run([cpm_bau._cparun(), 'm80', 'MUTOSCPA,MUTOSCPA=MUTOSCPA'], cwd=tmp, capture_output=True, timeout=120)
        prn = [f for f in os.listdir(tmp) if f.lower() == 'mutoscpa.prn']
        if not prn:
            raise RuntimeError("M80 produced no listing")
        listing = open(os.path.join(tmp, prn[0]), 'r', errors='replace').read()
    return {n: int(w, 16) for w, n in re.findall(r'([0-9A-F]{4})\s+\t?([A-Z0-9_]+)', listing)}


def pruefe_cfgtab(com_quelle=None, marke=None):
    """Plan 54 K3: EQU CFGTAB of m8kboot.mac == address of the label CFGTAB in mutoscpa.mac (M80 listing).  Error texts."""
    q = open(com_quelle or os.path.join(HIER, 'src', 'm8kboot.mac'), 'r', encoding='ascii').read()
    m = re.search(r'^CFGTAB\s+EQU\s+([0-9A-F]+)H\b', q, re.M | re.I)
    if not m:
        return ["m8kboot.mac has no 'CFGTAB EQU ...H'"]
    if marke is None:
        marke = marken().get('CFGTAB')
    if marke is None:
        return ["label CFGTAB not found in the listing of mutoscpa.mac"]
    if int(m.group(1), 16) != marke:
        return ["CFGTAB EQU in m8kboot.mac is %sH, the label in mutoscpa.mac is at %04XH (fix the EQU)" % (m.group(1), marke)]
    return []


def pruefe_patchblock(com=None):
    """Plan 54 K1: patch block of m8kboot.com: signature once, at file offset = multiple of 128, 128 bytes with sum 0
    and the default values (MUTOS.SYS, MUTOSIO.IMG, current drive, K3 and K4 fields).  Returns a list of error texts."""
    d = open(com or os.path.join(HIER, 'm8kboot.com'), 'rb').read()
    f = []
    if d.count(b'M8KCFG') != 1:
        return ["signature M8KCFG occurs %d times (expected 1)" % d.count(b'M8KCFG')]
    i = d.find(b'M8KCFG')
    if i % 128:
        f.append("patch block at file offset %d, not a multiple of 128" % i)
    blk = d[i:i + 128]
    if len(blk) != 128 or sum(blk) % 256:
        f.append("patch block: sum of 128 bytes != 0 mod 256")
    if (blk[6:8] != bytes([1, 47]) or blk[8:30] != b'MUTOS   SYSMUTOSIO IMG' or blk[30] != 0
            or blk[31:47] != DEFAULTS or any(blk[47:127])):
        f.append("patch block does not hold the default values (version 1, length 47, K3 and K4 fields)")
    return f


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--check']:
        fehler = pruefe_patchblock() + pruefe_cfgtab()
        for t in fehler:
            print("FEHLER:", t, file=sys.stderr)
        if fehler:
            sys.exit(1)
        print("OK: patch block of m8kboot.com aligned (offset mod 128 = 0), sum 0, defaults; CFGTAB EQU == label in mutoscpa.mac")
    if a[:1] == ['abbild']:
        out = a[a.index('--out') + 1] if '--out' in a else os.path.join(HIER, 'build', 'MUTOSIO.IMG')
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        try:
            img = abbild()
        except RuntimeError as e:
            print(f"FEHLER: {e}", file=sys.stderr)
            sys.exit(1)
        open(out, 'wb').write(img)
        print(f"FERTIG: {out} ({len(img)} Bytes, ab {BASIS:04X}H)")
        sys.exit(0)
    sys.exit(cpm_bau.hauptprogramm(PROGRAMME, __doc__))
