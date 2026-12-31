#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
build.py  -  Bau der CP/A-Fassung von mutos_io (Plan 48 C2.1)
=============================================================

Programme = alle src/*.mac (sortiert): m8kboot, m8kcfg -> <name>.com, sonst <name>.bin.
m8kboot.com = Code (M80/LINKMT) + 00H bis Adresse IMGSRC + abbild() von mutoscpa + Warte-Teil (`M8KBOOT WAIT`, Plan 51 P6:
der Block .PHASE am Ende der Quelle, im LINKMT-Ergebnis hinter dem Code, erkannt an WMARKE), auf 128 B aufgefuellt (Plan 54 K7;
IMGSRC, IMGLEN, IMGDST stehen als EQU in src/m8kboot.mac und werden von hier gelesen und geprueft).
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
IO = os.path.dirname(HIER)                      # mutos-plus/ (plan 66; before: mutos_io/)
sys.path.insert(0, os.path.join(os.path.dirname(IO), 'tools'))
import emu  # noqa: E402  (tools/emu.py)
import pfade  # noqa: E402  (tools/pfade.py, plan 66)
if emu.fehlt():
    print("UEBERSPRUNGEN: emulator project not found (set K1520EMU).")
    sys.exit(emu.SKIP)
cpm_bau = emu.cpm_bau()

BASIS = 0x9000
# defaults of the patch block bytes 31..50 (CFGTAB+0..15 and, from block byte 47, CFGTAB+18..21): unit drives, autostart, disk types (K3, plan 54c: 1 = 26x128); printer WR3/WR4/WR5,
# tty1 CTC time constant and WR3/WR4/WR5 (K4)
DEFAULTS = bytes([0xFF] * 4 + [0] + [1] * 4 + [0x41, 0x4D, 0x28, 0x01, 0x41, 0x45, 0x28] + [0x01, 0x41, 0x45, 0x28])     # + tty2 (plan 65 L2)


COMS = ('m8kboot', 'm8kcfg')           # CP/A programs (.com); the rest are memory images (.bin)


def _programme():
    namen = sorted(f[:-4] for f in os.listdir(os.path.join(HIER, 'src')) if f.endswith('.mac'))
    return [cpm_bau.Programm(n, HIER, endung='com' if n in COMS else 'bin') for n in namen]


PROGRAMME = _programme()

RECSIZ = 128
WMARKE = b'M8KWAIT1'                    # start of the countdown code (plan 51 P6), placed behind the image
FENSTER = 0x4000                        # start of the EM window of m8kboot: the embedded image must end below


def equ(name, quelle=None):
    """Value of `name EQU <hex>H` in m8kboot.mac."""
    q = open(quelle or os.path.join(HIER, 'src', 'm8kboot.mac'), 'r', encoding='ascii').read()
    m = re.search(r'^%s\s+EQU\s+([0-9A-F]+)H\b' % name, q, re.M | re.I)
    if not m:
        raise RuntimeError("m8kboot.mac has no '%s EQU ...H'" % name)
    return int(m.group(1), 16)


def teile(code):
    """(code in front of the image, countdown code behind it) of a LINKMT result or of a complete M8KBOOT.COM."""
    platz, laenge = equ('IMGSRC') - 0x100, equ('IMGLEN')
    if code[platz + laenge:platz + laenge + len(WMARKE)] == WMARKE:            # complete M8KBOOT.COM
        return code[:platz], code[platz + laenge:]
    i = code.find(WMARKE)
    if i >= 0:                                                                 # LINKMT result
        return code[:i], code[i:]
    if len(code) == _gross(platz + laenge):                                    # M8KBOOT.COM of before plan 51 P6
        return code[:platz], b''
    return code, b''


def einbetten(code, img):
    """M8KBOOT.COM = `code` (LINKMT result, or an existing M8KBOOT.COM whose image is replaced) + `img` at IMGSRC.

    RuntimeError when the code does not end below IMGSRC, the image length is not IMGLEN or the image would reach the
    window or overlap its destination."""
    src, laenge, dst = equ('IMGSRC'), equ('IMGLEN'), equ('IMGDST')
    platz = src - 0x100
    code, rest = teile(code)
    if len(code) > platz:
        raise RuntimeError("m8kboot code is %d bytes, IMGSRC = %04XH leaves %d" % (len(code), src, platz))
    if src % RECSIZ:
        raise RuntimeError("IMGSRC %04XH is not on a 128-byte boundary" % src)
    if len(img) != laenge:
        raise RuntimeError("image is %d bytes, IMGLEN in m8kboot.mac is %04XH = %d (fix the EQU)" % (len(img), laenge, laenge))
    if src + laenge > FENSTER or src + laenge > dst:
        raise RuntimeError("image %04XH..%04XH reaches the window %04XH or its destination" % (src, src + laenge - 1, FENSTER))
    com = code.ljust(platz, b'\0') + img + rest
    return com.ljust(_gross(len(com)), b'\0')


def _gross(n):
    return (n + RECSIZ - 1) // RECSIZ * RECSIZ


def pruefe_einbettung(com=None, img=None):
    """Plan 54 K7: the checked-in m8kboot.com holds abbild() byte for byte at IMGSRC, and its move instructions use the
    same source, destination and length.  Returns a list of error texts."""
    d = open(com or os.path.join(HIER, 'm8kboot.com'), 'rb').read()
    img = abbild() if img is None else img
    src, laenge, dst = equ('IMGSRC'), equ('IMGLEN'), equ('IMGDST')
    off = src - 0x100
    try:
        einbetten(b'', img)                     # length, alignment, window and overlap rules
    except RuntimeError as e:
        return [str(e)]
    f = []
    if d[off:off + laenge] != img:
        f.append("m8kboot.com does not hold abbild() at file offset %d (rebuild)" % off)
    rest = d[off + laenge:]
    if len(d) % RECSIZ or not rest.startswith(WMARKE) or len(rest) > 512:
        f.append("m8kboot.com: length %d or countdown code behind the image wrong" % len(d))
    ziel = src + laenge + len(WMARKE)
    if d[:3] != b'\xc3' + ziel.to_bytes(2, 'little'):
        f.append("m8kboot.com does not start with JP %04XH (the countdown code)" % ziel)
    w = lambda v: v.to_bytes(2, 'little')
    zug = b'\x21' + w(src) + b'\x11' + w(dst) + b'\x01' + w(laenge) + b'\xed\xb0'     # LD HL / LD DE / LD BC / LDIR
    if d[:off].count(zug) != 1:
        f.append("move sequence LD HL,%04XH / LD DE,%04XH / LD BC,%04XH / LDIR not found once in the code" % (src, dst, laenge))
    if d[:off].count(b'\x21' + w(dst + laenge)) != 1:
        f.append("BIOS position check LD HL,%04XH not found once in the code" % (dst + laenge))
    return f


_bau_roh = cpm_bau.baue


def _bau(p, build_dir, ziel):
    """cpm_bau.baue, plus the embedded image for our m8kboot (so that build, --out and --check all get it)."""
    _bau_roh(p, build_dir, ziel)
    if p.name == 'm8kboot' and os.path.abspath(p.ordner) == HIER:
        with open(ziel, 'rb') as f:
            code = f.read()
        if WMARKE not in code:
            raise RuntimeError("m8kboot: the countdown code (%s) is missing in the LINKMT result" % WMARKE.decode())
        com = einbetten(code, abbild())
        with open(ziel, 'wb') as f:
            f.write(com)
        print("embedded image: %s (%d Bytes)" % (ziel, len(com)))


cpm_bau.baue = _bau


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


_ABBILD = {}


def abbild(quelle=None):
    """mutoscpa bauen -> Speicherabbild (bytes) ab 9000H; fuer C2.4 (je Quelle einmal pro Prozess)."""
    quelle = os.path.abspath(quelle or os.path.join(HIER, 'src', 'mutoscpa.mac'))
    stand = (quelle, open(quelle, 'rb').read())
    if stand not in _ABBILD:
        _ABBILD[stand] = _abbild(quelle)
    return _ABBILD[stand]


def _abbild(quelle):
    sys.path.insert(0, pfade.ort('mutos_io', system='mutos8000'))      # ladediskette.py of the original mutos_io (plan 66)
    import ladediskette
    daten, segs = ladediskette.baue(quelle=quelle)
    return bild(daten, segs)


def marken(quelle=None):
    """Symbol table of the M80 listing of mutoscpa.mac -> {NAME: address} (same listing run as ladediskette.baue)."""
    quelle = quelle or os.path.join(HIER, 'src', 'mutoscpa.mac')
    with tempfile.TemporaryDirectory(prefix='mutoscpa_lst_') as tmp:
        text = open(quelle, 'r', encoding='ascii').read().replace('\r\n', '\n').replace('\n', '\r\n')
        with open(os.path.join(tmp, 'MUTOSCPA.MAC'), 'wb') as f:
            f.write(text.encode('ascii'))
        shutil.copy2(os.path.join(cpm_bau.CPA_TOOLS, 'm80.com'), tmp)
        subprocess.run([cpm_bau._cparun(), 'm80', 'MUTOSCPA,MUTOSCPA=MUTOSCPA'], cwd=tmp, capture_output=True, timeout=900)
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


def pruefe_lader_anordnung():
    """The code in front of the patch block of m8kboot.mac must end at or below it: M80 takes `DEFS 128-($-START)` with a negative
    count as a step back and the block would overwrite the end of the code without an error message.  Error texts."""
    quelle = os.path.join(HIER, 'src', 'm8kboot.mac')
    with tempfile.TemporaryDirectory(prefix='m8kboot_lst_') as tmp:
        text = open(quelle, 'r', encoding='ascii').read().replace('\r\n', '\n').replace('\n', '\r\n')
        with open(os.path.join(tmp, 'M8KBOOT.MAC'), 'wb') as f:
            f.write(text.encode('ascii'))
        shutil.copy2(os.path.join(cpm_bau.CPA_TOOLS, 'm80.com'), tmp)
        subprocess.run([cpm_bau._cparun(), 'm80', 'M8KBOOT,M8KBOOT=M8KBOOT'], cwd=tmp, capture_output=True, timeout=900)
        prn = [f for f in os.listdir(tmp) if f.lower() == 'm8kboot.prn']
        if not prn:
            return ["M80 produced no listing of m8kboot.mac"]
        listing = open(os.path.join(tmp, prn[0]), 'r', errors='replace').read()
    m = re.search(r"^\s*([0-9A-F]{4})'\s+DEFS\s+128-\(\$-START\)", listing, re.M) or re.search(r"^\s*([0-9A-F]{4})'\s+\t?DEFS\s+128-", listing, re.M)
    if not m:
        return ["m8kboot listing: the DEFS line in front of the patch block was not found"]
    if int(m.group(1), 16) > 0x80:
        return ["m8kboot.mac: the code in front of the patch block ends at %04XH, beyond 0080H (relative): the block would be overlaid"
                % int(m.group(1), 16)]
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
    if (blk[6:8] != bytes([1, 51]) or blk[8:30] != b'MUTOS   SYSMUTOSIO IMG' or blk[30] != 0
            or blk[31:51] != DEFAULTS or any(blk[51:127])):
        f.append("patch block does not hold the default values (version 1, length 51, K3, K4 and plan 65 L2 fields)")
    return f


def pruefe_kennung(kernel=None):
    """Plan 54c K9.3: the identification string of the mutos-plus kernel.  KENNAD EQU of m8kboot.mac == M8KID of kernel/h/m8kc.h ==
    offset of the string in kernel/plus/low.s (2 bytes per WV in front of it); the string there is 24 bytes "MUTOS-PLUS <version> <digit>"
    + NUL; the kernel file `kernel` (optional, e.g. K1520_PLUS_KERNEL) holds the same bytes at that address.  Error texts."""
    import pfade
    f = []
    adr = equ('KENNAD')
    h = open(pfade.ort('kernel', 'h', 'm8kc.h', system='plus'), encoding='ascii').read()
    m = re.search(r'#define\s+M8KID\s+\(\(char \*\)(0x[0-9A-Fa-f]+)\)', h)
    if not m or int(m.group(1), 16) != adr:
        f.append("M8KID in kernel/h/m8kc.h is not %04XH (KENNAD in m8kboot.mac)" % adr)
    low = open(pfade.ort('kernel', 'plus', 'low.s'), encoding='ascii').read()
    kopf, sep, rest = low.partition('\nLid:\n')
    if not sep:
        return f + ["kernel/plus/low.s has no label Lid:"]
    kopf = re.sub(r'![^!]*!', '', kopf)
    if 2 * len(re.findall(r'\bWV\b[^;\n]*', kopf.split('L0000:', 1)[1])) + 0 != adr:
        n = 2 * len(re.findall(r'\bWV\b[^;\n]*', kopf.split('L0000:', 1)[1]))
        f.append("kernel/plus/low.s: the string lies at %04XH, KENNAD is %04XH" % (n, adr))
    zeilen = rest.split('L023E:')[0]
    b = bytes(int(x, 16) for x in re.findall(r'BV\s+%([0-9A-Fa-f]{2})', zeilen))
    if len(b) != 24 or not re.fullmatch(rb'MUTOS-PLUS [0-9.]+ [1-9]\x00*', b):
        f.append("kernel/plus/low.s: identification string %r is not 24 bytes 'MUTOS-PLUS <version> <digit>' + NUL" % b)
    if kernel:
        k = open(kernel, 'rb').read()
        if k[adr:adr + 24] != b:
            f.append("kernel file %s: bytes at %04XH are %r, low.s has %r" % (kernel, adr, k[adr:adr + 24], b))
    return f


def pruefe_formatsegment():
    """Plan 57 F2: the track writer block of mutoscpa.mac is the text of versuche/plus_cpa/fmtrk.inc (the test program FMTTEST uses the
    same text), and the segment B936H ends below STKBOT (the stack area is painted from STKBOT).  Error texts."""
    f = []
    q = open(os.path.join(HIER, 'src', 'mutoscpa.mac'), 'r', encoding='ascii').read()
    inc = open(pfade.ort('versuche', 'plus_cpa', 'fmtrk.inc', system='plus'), 'r', encoding='ascii').read()
    a, e = '; ==== FMTRK BEGIN', '; ==== FMTRK END ===='
    try:
        blk_q = q[q.index(a):q.index(e)]
        blk_i = inc[inc.index(a):inc.index(e)]
    except ValueError:
        return ["FMTRK BEGIN/END markers missing in mutoscpa.mac or versuche/plus_cpa/fmtrk.inc"]
    if blk_q != blk_i:
        f.append("the FMTRK block of mutoscpa.mac differs from versuche/plus_cpa/fmtrk.inc")
    m = marken()
    stk = re.search(r'^STKBOT\s+EQU\s+0([0-9A-F]+)H', q, re.M)
    if 'SEGB936E' not in m or not stk:
        f.append("SEGB936E or STKBOT not found")
    elif m['SEGB936E'] > int(stk.group(1), 16):
        f.append("segment B936H ends at %04XH, above STKBOT %sH" % (m['SEGB936E'], stk.group(1)))
    return f


def pruefe_speicherangabe(marke=None):
    """Plan 61 M2 / 71 C3: MC_NSEG, MC_NMB of mutoscpa.mac are the addresses of mc_nseg, mc_nmb of kernel/h/m8kc.h (TABADR of m8kboot.mac + 8 + 8 units x 4);
    the segments of mutoscpa.mac end below what follows them (M80 .PHASE overlaps them silently).  Error texts."""
    f = []
    m = marken() if marke is None else marke
    h = open(pfade.ort('kernel', 'h', 'm8kc.h', system='plus'), encoding='ascii').read()
    s = re.search(r'struct m8kc \{(.*?)\n\};', h, re.S)
    feld = [x for x in re.findall(r'^\t(?:struct m8kcu|char|unsigned|int)\s+(\w+)', s.group(1) if s else '', re.M)]
    if feld[-3:] != ['mc_u', 'mc_nseg', 'mc_nmb']:
        return ["struct m8kc of m8kc.h does not end with mc_u, mc_nseg, mc_nmb"]
    soll = equ('TABADR') + 8 + 8 * 4
    if m.get('MC_NSEG') != soll:
        f.append("MC_NSEG of mutoscpa.mac is %r, mc_nseg of m8kc.h lies at %04XH" % (m.get('MC_NSEG'), soll))
    if m.get('MC_NMB') != soll + 2:
        f.append("MC_NMB of mutoscpa.mac is %r, mc_nmb of m8kc.h lies at %04XH" % (m.get('MC_NMB'), soll + 2))
    q = open(os.path.join(HIER, 'src', 'mutoscpa.mac'), 'r', encoding='ascii').read()
    wert = lambda n: int(re.search(r'^%s\s+EQU\s+0?([0-9A-F]+)H' % n, q, re.M).group(1), 16)
    grenzen = {'SEG9000E': wert('SEG2_BASE'), 'SEG9400E': wert('SEG3_BASE'), 'SEGA400E': wert('V_NACHR'),
               'SEGB936E': wert('SEG6_BASE'), 'SEGBF40E': wert('RING1')}
    for name, grenze in grenzen.items():
        if name not in m or m[name] > grenze:
            f.append("segment end %s = %r reaches beyond %04XH" % (name, m.get(name), grenze))
    return f


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--check']:
        if not cpm_bau.werkzeugkette_da():
            sys.exit(cpm_bau.hauptprogramm(PROGRAMME, __doc__))    # prints the skip message, exit 77
        fehler = pruefe_lader_anordnung() + pruefe_patchblock() + pruefe_cfgtab() + pruefe_einbettung() + pruefe_formatsegment() + pruefe_speicherangabe() + pruefe_kennung(os.environ.get('K1520_PLUS_KERNEL'))
        for t in fehler:
            print("FEHLER:", t, file=sys.stderr)
        if fehler:
            sys.exit(1)
        print("OK: patch block of m8kboot.com aligned (offset mod 128 = 0), sum 0, defaults; CFGTAB EQU == label in mutoscpa.mac; "
              "embedded image == abbild(), move source/destination/length == EQUs; identification string: KENNAD == M8KID == low.s"
              + (" == kernel file" if os.environ.get('K1520_PLUS_KERNEL') else ""))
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
