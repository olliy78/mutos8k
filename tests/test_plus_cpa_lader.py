"""Guard for the CP/A loader M8KBOOT (plan 48 C2.3).

Fast: sources ASCII, M80 labels unique in 6 characters, checked-in m8kboot.com present and small.
Guest (`gast`, seconds each; skip without emulator/tool chain): `M8KBOOT K` on a copy of the 2-floppy GIDE-CP/A
disk (EM equals the kernel, U8001 starts at 0:027E, INT-16 counter), full operation (embedded image at 9000H), error paths.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

CPA = pfade.pfad("mutos_io", "cpa")
DBG = pfade.pfad("versuche", "plus_dbg")     # plan 66: mutos-plus/versuche/dbg
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import emu  # noqa: E402
import cpa  # noqa: E402

ICOUNT = 0x8000
IMGSRC = 0x0680             # embedded image in M8KBOOT.COM (plan 54 K7), as in m8kboot.mac
IMGLEN = 14696
KERNEL_LEN = 36352


def test_quelle_ascii_und_marken_eindeutig():
    text = (CPA / "src" / "m8kboot.mac").read_bytes().decode("ascii")
    marken = []
    for ln in text.splitlines():
        m = re.match(r"([A-Za-z_][A-Za-z0-9_]*):?[ \t]+(EQU|DEFB|DEFW|DEFM|DEFS|[A-Z]{2,4})\b", ln)
        if ln and ln[0] not in " \t;" and ":" in ln.split()[0] or (m and m.group(2) == "EQU"):
            marken.append(re.match(r"[A-Za-z_][A-Za-z0-9_]*", ln).group(0).upper())
    kurz = {}
    for n in marken:
        kurz.setdefault(n[:6], set()).add(n)
    clash = {k: v for k, v in kurz.items() if len(v) > 1}
    assert not clash, clash


def test_com_vorhanden_und_klein():
    com = (CPA / "m8kboot.com").read_bytes()
    q = (CPA / "src" / "m8kboot.mac").read_text(encoding="ascii")
    assert re.search(r"^IMGSRC\s+EQU\s+0680H", q, re.M) and re.search(r"^IMGLEN\s+EQU\s+3968H", q, re.M) and IMGLEN == 0x3968
    assert IMGSRC + IMGLEN <= 0x4000, "the embedded image ends below the EM window"
    off = IMGSRC - 0x100
    rest = com[off + IMGLEN:]                            # plan 51 P6: the countdown of `M8KBOOT WAIT` behind the image
    assert len(com) % 128 == 0 and rest.startswith(b"M8KWAIT1") and len(rest) <= 512
    assert com[:3] == b"\xc3" + (IMGSRC + IMGLEN + 8).to_bytes(2, "little"), "START jumps into the countdown code"
    assert com[off] == 0xF3, "image starts with DI (mutoscpa at 9000H)"


def test_ohne_emulator_exit_77():
    env = dict(os.environ, K1520EMU="/nonexistent")
    r = subprocess.run([sys.executable, "-I", str(CPA / "build.py"), "--check"], env=env, capture_output=True, text=True)
    assert r.returncode == 77, r.stdout + r.stderr


# ----------------------------------------------------------------------------------------------- guest

gast = pytest.mark.gast


def _need():
    if cpa.fehlt(True):
        pytest.skip("emulator / CP/M tool chain missing")


def _kernel(arbeit):
    """The original kernel mutos_1216 (36352 B, no UDOS header) from the original boot disk."""
    import gast_as
    ziel = os.path.join(arbeit, "mutos_1216")
    if not os.path.exists(ziel):
        subprocess.run([emu.binary("k1520disktool"), "get", gast_as.disk("a5120_mutos8000_boot_udos_k5601.hfe"),
                        "mutos_1216", "--to", arbeit], check=True, capture_output=True)
    return open(ziel, "rb").read()


def _com():
    return (CPA / "m8kboot.com").read_bytes()


KENN_ADR = 0x023E           # identification string of a mutos-plus kernel (plan 54c K9.3), 24 bytes, file offset == address


def kennung(kap=2, version=b"1.0"):
    """The 24 bytes of the identification string: 'MUTOS-PLUS <version> <capability digit>', NUL padded."""
    return b"MUTOS-PLUS " + version + b" " + b"%d" % kap + b"\0".ljust(24 - 11 - len(version) - 2, b"\0")


def markiert(kern, kap=2, version=b"1.0"):
    """`kern` with the identification string at 023EH.  Only for tests that stop the loader before the U8001 is released (the
    bytes there are code of the kernel; for a boot test use a real mutos-plus kernel, K1520_PLUS_KERNEL)."""
    k = bytearray(kern)
    k[KENN_ADR:KENN_ADR + 24] = kennung(kap, version)
    return bytes(k)


def _release_adr():
    """Address of 'LD A,2CH' (the OUT that releases RESET16) in m8kboot.com; the pattern must be unique."""
    d = _com()[:IMGSRC - 0x100]
    assert d.count(b"\x3e\x2c\xd3\xa9") == 1
    return 0x100 + d.find(b"\x3e\x2c\xd3\xa9")


def _lauf(arbeit, dateien, zeilen, em=True, name="lauf"):
    """Boot the 2-floppy GIDE-CP/A copy with `dateien` on it, run debugger lines; returns the log.  em=False: no --em."""
    os.makedirs(arbeit, exist_ok=True)
    plat = cpa.diskette(arbeit, "sys.hfe", cpa.GIDE_SYS, dateien)
    if em:
        return cpa.lauf_dbg(arbeit, zeilen, plat, name=name)
    # cpa.lauf_dbg always passes --em: same call without it
    z = ['gscreen "A>" 300000000'] + list(zeilen) + ["q"]
    dbg = os.path.join(arbeit, name + ".dbg")
    open(dbg, "w").write("\n".join(z) + "\n")
    platte = os.path.join(arbeit, "platte.img.gz")
    shutil.copyfile(cpa.GIDE_PLATTE, platte)
    r = subprocess.run([emu.binary("k1520dbg"), "--laderom", "ul4", "--gide=0xD0", "--gide-image", platte, plat, "-x", dbg],
                       capture_output=True, text=True, errors="replace", timeout=300, stdin=subprocess.DEVNULL)
    log = r.stdout + r.stderr
    open(os.path.join(arbeit, name + ".log"), "w").write(log)
    return log


def _skript(datei, **ers):
    t = open(DBG / datei).read()
    for k, v in ers.items():
        t = t.replace("@%s@" % k, str(v))
    return [ln for ln in t.splitlines() if ln.strip() and not ln.startswith("#")]


def _bytes_hinter(log, befehl):
    """Bytes of the (first) 'd' output that follows the debugger command line `befehl`."""
    i = log.index("(dbg) " + befehl)
    m = re.search(r"\n\s*(?:em:)?[0-9A-F]{4,5}:?\s+((?:[0-9A-F]{2} )+)", log[i:])
    return [int(x, 16) for x in m.group(1).split()]


@gast
def test_k_modus(tmp_path):
    _need()
    arbeit = str(tmp_path) if os.environ.get("MPLUS_ARBEIT") is None else os.environ["MPLUS_ARBEIT"]
    os.makedirs(arbeit, exist_ok=True)
    kern = _kernel(arbeit)
    assert len(kern) == KERNEL_LEN
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern},
                _skript("cpa_c2_3_k.dbg", ARBEIT=arbeit, RELEASE="0x%04X" % _release_adr()))
    assert open(os.path.join(arbeit, "em0.bin"), "rb").read() == kern, "EM segment 0 == mutos_1216"
    assert "KERNEL LOADED" in log
    # the U8001 starts at <<0>>%027E (reset vector of the kernel file)
    assert re.search(r"\*\* bp.*U8001.*027E|U8001 PC=<<0>>%027E", log), "U8001 did not reach <<0>>%027E"
    em = open(os.path.join(arbeit, "em.log")).read().splitlines()
    reset = [ln.split()[3] for ln in em if ln.split()[2:3] == ["RESET16"]]
    assert reset[-1] == "0" and reset[-2] == "1", reset
    assert sum("OUT PIO B-Daten=38" in ln for ln in em) == 11, "one presence test + nine 4 KB pieces + configuration table"
    n = _bytes_hinter(log, "d 0x8000 2")
    assert n[0] + 256 * n[1] >= 1, "INT-16 counter"
    w = _bytes_hinter(log, "d em:6 2")
    assert w[:2] != [0, 0] and w[:2] != [0x02, 0x7E], "EM 0006H: mailbox pointer of the kernel (not the reset PC 027EH)"


@gast
def test_ohne_em(tmp_path):
    _need()
    arbeit = str(tmp_path)
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": b"\0" * 512},
                ["keys M8KBOOT\\sK\\r", 'gscreen "NO EM" 600000000', "g 20000000", "screen"], em=False)
    t = cpa.schirm(log)
    assert "M8KBOOT: NO EM" in t
    assert re.search(r"A>\.?$", t.rstrip()), "warm boot back to the prompt: no hang"


@gast
def test_fehlerpfade(tmp_path):
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    com = _com()
    faelle = [
        ("fehlt", {"M8KBOOT.COM": com}, "MUTOS.SYS NOT FOUND"),
        ("zugross", {"M8KBOOT.COM": com, "MUTOS.SYS": b"\x55" * (65536 + 128)}, "OVER 58 KB"),
    ]
    for name, dat, text in faelle:
        a = os.path.join(arbeit, name)
        log = _lauf(a, dat, ["keys M8KBOOT\\r", 'gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"])
        t = cpa.schirm(log)
        assert text in t, (name, t)
        assert re.search(r"A>\.?$", t.rstrip()), (name, "warm boot back to the prompt", t)


@gast
def test_vollbetrieb_erreicht_9000(tmp_path):
    _need()
    import importlib.util
    spec = importlib.util.spec_from_file_location("cpa_build", str(CPA / "build.py"))
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    img = b.abbild()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern},
                _skript("cpa_c2_3_voll.dbg", ARBEIT=arbeit, IMGLEN=len(img)))
    assert open(os.path.join(arbeit, "em0.bin"), "rb").read() == kern
    assert open(os.path.join(arbeit, "io9000.bin"), "rb").read() == img, "memory 9000H.. == build.abbild()"
    assert re.search(r"bp.*PC=9000", log), "breakpoint 9000H not reached"
    em = open(os.path.join(arbeit, "em.log")).read().splitlines()
    reset = [ln.split()[3] for ln in em if ln.split()[2:3] == ["RESET16"]]
    assert reset[-1] == "1", "the U8001 stays in reset (mutoscpa starts it)"


def _bios_ende(com, ende):
    """M8KBOOT.COM whose position check compares `ende` instead of 9000H+IMGLEN (the image cannot be made longer)."""
    code, alt = com[:IMGSRC - 0x100], b"\x21" + (0x9000 + IMGLEN).to_bytes(2, "little")
    assert code.count(alt) == 1
    return code.replace(alt, b"\x21" + ende.to_bytes(2, "little")) + com[IMGSRC - 0x100:]


@gast
@pytest.mark.parametrize("ende,passt", [(0xCB00, True), (0xCB01, False)], ids=["bis_ans_bios", "ins_bios"])
def test_overbi(tmp_path, ende, passt):
    """2-floppy CP/A, BIOS at CB00H: an end equal to the BIOS start still passes, one byte more is refused."""
    _need()
    arbeit = str(tmp_path)
    zeilen = ["keys M8KBOOT\\r"]
    zeilen += ["b 0x9000", "g 80000000"] if passt else ['gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"]
    log = _lauf(arbeit, {"M8KBOOT.COM": _bios_ende(_com(), ende), "MUTOS.SYS": _kernel(arbeit)}, zeilen)
    if passt:
        assert re.search(r"bp.*PC=9000", log)
    else:
        t = cpa.schirm(log)
        assert "M8KBOOT: IMAGE REACHES INTO THE BIOS" in t, t
        assert re.search(r"A>\.?$", t.rstrip()), ("warm boot back to the prompt", t)


@gast
def test_badi_vor_dem_verschieben(tmp_path):
    """I != F7H at the check of full operation: message, A>, no jump to 9000H (BDOS still intact)."""
    _need()
    com = _com()[:IMGSRC - 0x100]
    i = com.find(b"\xed\x57\xfe\xf7\xc2")           # first LD A,I / CP 0F7H / JP NZ,BADI = full operation
    assert i >= 0
    badi = int.from_bytes(com[i + 5:i + 7], "little")
    arbeit = str(tmp_path)
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": _kernel(arbeit)},
                _skript("cpa_cpa_badi_voll.dbg", ADR="0x%04X" % (0x100 + i), BADI="0x%04X" % badi))
    t = cpa.schirm(log)
    assert "M8KBOOT: I REGISTER IS NOT F7H" in t, t
    assert re.search(r"A>\.?$", t.rstrip()), t


@gast
def test_reserviertes_abbildfeld_wird_ignoriert(tmp_path):
    """An older block that names another image file (bytes 19..29, reserved since K7) boots the embedded image."""
    _need()
    import cpa_disk

    def a(b):
        b[19:30] = b"NOSUCH  IMG"
        _neu_summe(b)
    arbeit = str(tmp_path)
    img = cpa_disk._build().abbild()
    log = _lauf(arbeit, {"M8KBOOT.COM": _mit_block(_com(), a), "MUTOS.SYS": _kernel(arbeit)},
                _skript("cpa_c2_3_voll.dbg", ARBEIT=arbeit, IMGLEN=len(img)))
    assert re.search(r"bp.*PC=9000", log)
    assert open(os.path.join(arbeit, "io9000.bin"), "rb").read() == img


# ---------------------------------------------------------------------- patch block (plan 54 K1)

def _block(com):
    i = com.find(b"M8KCFG")
    assert com.count(b"M8KCFG") == 1
    return i


def _mit_block(com, aendern):
    """Copy of m8kboot.com whose patch block is changed by aendern(bytearray 128); checksum fixed afterwards unless it sets blk[127] itself."""
    i = _block(com)
    blk = bytearray(com[i:i + 128])
    aendern(blk)
    return com[:i] + bytes(blk) + com[i + 128:]


def _neu_summe(blk):
    blk[127] = (-sum(blk[:127])) % 256


def test_patchblock_ausrichtung_und_standard():
    com = _com()
    i = _block(com)
    assert i % 128 == 0, "block on a record boundary of the .COM"
    blk = com[i:i + 128]
    assert len(blk) == 128 and sum(blk) % 256 == 0
    assert blk[6:8] == bytes([1, 51])      # plan 65 L2: used length 51 (K4: 47, K3: 40, K1: 31)
    assert blk[8:19] == b"MUTOS   SYS" and blk[19:30] == b"MUTOSIO IMG" and blk[30] == 0
    assert blk[31:40] == bytes([0xFF] * 4 + [0] + [1] * 4), "K3 defaults: unit drives 0FFH, autostart 0, disk type 1"
    assert blk[40:47] == bytes([0x41, 0x4D, 0x28, 0x01, 0x41, 0x45, 0x28]), "K4 defaults: printer 7O2, tty1 9600 7O1"
    assert blk[47:51] == bytes([0x01, 0x41, 0x45, 0x28]), "plan 65 L2 defaults: tty2 time constant (CTC 59H), 7O1"
    assert not any(blk[51:127])


@gast
def test_patchblock_falsche_summe(tmp_path):
    _need()
    com = _mit_block(_com(), lambda b: b.__setitem__(127, (b[127] + 1) % 256))
    log = _lauf(str(tmp_path), {"M8KBOOT.COM": com, "MUTOS.SYS": b"\0" * 512},
                ["keys M8KBOOT\\r", 'gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"])
    t = cpa.schirm(log)
    assert "PATCH BLOCK INVALID" in t, t
    assert re.search(r"A>\.?$", t.rstrip()), ("warm boot back to the prompt", t)


@gast
def test_patchblock_anderer_kernelname(tmp_path):
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)

    def neuer_name(b):
        b[8:19] = b"KERN2   SYS"
        _neu_summe(b)
    com = _mit_block(_com(), neuer_name)
    # only KERN2.SYS exists: the default name MUTOS.SYS would give "NOT FOUND"
    log = _lauf(arbeit, {"M8KBOOT.COM": com, "KERN2.SYS": kern},
                _skript("cpa_c2_3_k.dbg", ARBEIT=arbeit, RELEASE="0x%04X" % _release_adr()))
    assert open(os.path.join(arbeit, "em0.bin"), "rb").read() == kern, "EM segment 0 == kernel from KERN2.SYS"
    assert "KERNEL LOADED" in log


# ------------------------------------------------------------------ M8KCFG (plan 54 K2)

CFG = CPA / "m8kcfg.com"


def test_m8kcfg_vorhanden_und_ascii():
    com = CFG.read_bytes()
    assert 0 < len(com) <= 0x1000
    (CPA / "src" / "m8kcfg.mac").read_bytes().decode("ascii")


LINIEN = ["Printer data bits", "Printer parity", "Printer stop bits", "tty1 baud rate", "tty1 data bits", "tty1 parity", "tty1 handshake", "tty2 baud rate", "tty2 data bits", "tty2 parity"]
UHRFRAGE = "Use the real time clock"          # plan 50: asked after the line settings
HDFRAGEN = ["Unit %d hard disk drive" % n for n in (4, 5, 6, 7)]      # plan 51: asked after the disk types
WURZELFRAGE = "Root unit (2"                  # plan 51 P5: asked after the hard disk units


def _dialog(kern, drv, save, extra=(), units=("", "", "", ""), auto="", linie=("",) * 10, fmt=("",) * 4, uhr="", platte=("",) * 4, wurzel="",
            wurzelfehler=()):
    """Debugger lines that answer the M8KCFG prompts: each answer is typed after its prompt text shows up.

    `extra` = [(answer, text to wait for)] inserted before the kernel answer (re-asking after an invalid name).
    `units` = answers for the unit drives (K3), `auto` = answer for the autostart question, `linie` = the nine answers of
    plan 54 K4 and plan 65 L2 (printer data bits, parity, stop bits; tty1 baud, data bits, parity; tty2 baud, data bits, parity; fewer are padded with ""), `fmt` = the four formats (K6.6),
    `uhr` = answer for the real time clock question (plan 50), `platte` = the four drives of the hard disk units 4..7 (plan 51).
    `wurzel` = answer for the root unit (plan 51 P5), `wurzelfehler` = answers refused before it.
    The last wait is for the save question; `save` ('Y'/'N') ends the dialog."""
    z = []

    def schritt(antwort, warte):
        z.append("keys " + antwort.replace(" ", "\\s").replace("\r", "\\r") + "\\r")
        z.append('gscreen "%s" 300000000' % warte)
        z.append("g 3000000")
    for a, w in extra:
        schritt(a, w)
    schritt(kern, "Load drive")
    schritt(drv, "Unit 0 drive")                       # plan 54 K3: four unit drives, then autostart
    for n, u in enumerate(units):
        schritt(u, "Unit %d drive" % (n + 1) if n < 3 else "Unit 0 type")
    for n, f in enumerate(fmt):                         # plan 54a K6.6: four formats
        schritt(f, "Unit %d type" % (n + 1) if n < 3 else HDFRAGEN[0])
    for n, f in enumerate(platte):                      # plan 51: four hard disk drives
        schritt(f, HDFRAGEN[n + 1] if n < 3 else WURZELFRAGE)
    for a in wurzelfehler:                              # plan 51 P5: refused, asked again (the prompt is still on the screen)
        z.append("keys " + a + "\\r")
        z.append("g 20000000")
    schritt(wurzel, "Autostart")
    schritt(auto, LINIEN[0])
    linie = tuple(linie) + ("",) * (len(LINIEN) - len(linie))
    for n, a in enumerate(linie):
        schritt(a, LINIEN[n + 1] if n < len(LINIEN) - 1 else UHRFRAGE)
    schritt(uhr, "Save? (Y/N)")
    z.append("keys %s" % save)
    z.append('gscreen "M8KCFG: %sSAVED" 300000000' % ("NOT " if save != "Y" else ""))
    return z


def _cfg_lauf(arbeit, dateien, dialog, nach=(), b=None, rw=False, name="cfg"):
    """Boot the 2-floppy GIDE-CP/A copy with `dateien` (+ M8KCFG.COM), run M8KCFG with `dialog`, then the lines `nach`.  Returns the log."""
    os.makedirs(arbeit, exist_ok=True)
    dat = dict(dateien)
    dat.setdefault("M8KCFG.COM", CFG.read_bytes())
    plat = cpa.diskette(arbeit, "sys.hfe", cpa.GIDE_SYS, dat)
    t = open(DBG / "cpa_k2_cfg.dbg").read()
    t = t.replace("@DIALOG@", "\n".join(dialog)).replace("@NACH@", "\n".join(nach))
    z = [ln for ln in t.splitlines() if ln.strip() and not ln.startswith("#")]
    return cpa.lauf_dbg(arbeit, z, plat, b, rw=rw, name=name), plat


def _com_von(arbeit, plat):
    """M8KBOOT.COM as it is on the (rw) disk image after the run."""
    d = os.path.join(arbeit, "get")
    os.makedirs(d, exist_ok=True)
    subprocess.run([emu.binary("k1520disktool"), "get", plat, "M8KBOOT.COM", "--to", d], check=True, capture_output=True)
    return open(os.path.join(d, "M8KBOOT.COM"), "rb").read() if os.path.exists(os.path.join(d, "M8KBOOT.COM")) \
        else open(os.path.join(d, "m8kboot.com"), "rb").read()


@gast
def test_m8kcfg_kernelname_und_boot(tmp_path):
    """(a) kernel name -> KERN2.SYS, disk holds only KERN2.SYS: `M8KBOOT K` loads it."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    nach = _skript("cpa_c2_3_k.dbg", ARBEIT=arbeit, RELEASE="0x%04X" % _release_adr())
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com(), "KERN2.SYS": kern}, _dialog("kern2.sys", "", "Y"), nach)
    t = cpa.schirm(log)
    assert "Kernel file name [MUTOS.SYS]" in log and "KERN2.SYS" in log
    assert "M8KCFG: SAVED" in log, log[-2000:]
    assert open(os.path.join(arbeit, "em0.bin"), "rb").read() == kern, "EM segment 0 == kernel from KERN2.SYS"
    assert "KERNEL LOADED" in log


@gast
def test_m8kcfg_alles_leer_unveraendert(tmp_path):
    """(b) all answers empty + Save Y: M8KBOOT.COM unchanged byte for byte."""
    _need()
    arbeit = str(tmp_path)
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, _dialog("", "", "Y"), rw=True)
    assert "M8KCFG: SAVED" in log, log[-2000:]
    assert _com_von(arbeit, plat) == _com()


@gast
def test_m8kcfg_ungueltiger_name_nicht_geschrieben(tmp_path):
    """(c) 'A*B' is refused and asked again; at the end N: nothing is written."""
    _need()
    arbeit = str(tmp_path)
    dlg = ["keys A*B\\r", 'gscreen "Invalid name" 300000000', "g 3000000"]
    dlg += _dialog("neu.sys", "b", "N")
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True)
    assert "Invalid name" in log
    assert "M8KCFG: NOT SAVED" in log, log[-2000:]
    assert "Image file" not in log
    assert "NEU.SYS" in log and "Load drive  : B" in log, "summary shows the accepted values"
    assert _com_von(arbeit, plat) == _com()


@gast
def test_m8kcfg_falsche_summe_nichts_geschrieben(tmp_path):
    """(d) block with a wrong checksum: M8KCFG reports and writes nothing."""
    _need()
    arbeit = str(tmp_path)
    bad = _mit_block(_com(), lambda b: b.__setitem__(127, (b[127] + 1) % 256))
    os.makedirs(arbeit, exist_ok=True)
    plat = cpa.diskette(arbeit, "sys.hfe", cpa.GIDE_SYS, {"M8KBOOT.COM": bad, "M8KCFG.COM": CFG.read_bytes()})
    log = cpa.lauf_dbg(arbeit, ["keys M8KCFG\\r", 'gscreen "NOTHING WRITTEN" 300000000', "g 20000000", "screen"], plat, rw=True)
    assert "PATCH BLOCK INVALID, NOTHING WRITTEN" in log
    assert re.search(r"A>\.?$", cpa.schirm(log).rstrip())
    assert _com_von(arbeit, plat) == bad


@gast
def test_m8kcfg_ladelaufwerk_b(tmp_path):
    """(e) load drive B: kernel only on B:, M8KBOOT K loads it from there."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    nach = _skript("cpa_c2_3_k.dbg", ARBEIT=arbeit, RELEASE="0x%04X" % _release_adr())
    bdisk = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS, {"MUTOS.SYS": kern})
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, _dialog("", "B", "Y"), nach, b=bdisk)
    assert "M8KCFG: SAVED" in log and "Load drive  : B" in log
    assert open(os.path.join(arbeit, "em0.bin"), "rb").read() == kern, "EM segment 0 == kernel from B:MUTOS.SYS"
    assert "KERNEL LOADED" in log


@gast
def test_m8kcfg_uhr(tmp_path):
    """Plan 50 R3: the question for the real time clock sets bit 0 of byte 51 of the patch block (invalid answers ask again, Return
    keeps), and M8KBOOT hands it to the kernel in mc_res of its table (EB80+6)."""
    _need()
    kern = _kernel(str(tmp_path))
    an = _dialog("", "", "Y", uhr="x")
    i = next(n for n, ln in enumerate(an) if ln.startswith("keys x"))
    an[i + 1] = 'gscreen "Invalid answer (use Y or N)" 300000000'
    an[i + 3:i + 3] = ["keys y\\r", 'gscreen "Save? (Y/N)" 300000000', "g 3000000"]
    nach = _skript("cpa_c2_3_k.dbg", ARBEIT=str(tmp_path / "ja"), RELEASE="0x%04X" % _release_adr())
    nach.insert(next(n for n, ln in enumerate(nach) if ln.startswith("save ")),
                "save %s em:0xEB80 8" % (tmp_path / "ja" / "tab.bin"))                  # the table of M8KBOOT
    log, plat = _cfg_lauf(str(tmp_path / "ja"), {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern}, an, nach, rw=True)
    assert "M8KCFG: SAVED" in log and "RTC clock   : Yes" in log
    com = _com_von(str(tmp_path / "ja"), plat)
    b = _block(com)
    assert com[b + 51] == 1 and sum(com[b:b + 128]) % 256 == 0
    tab = open(str(tmp_path / "ja" / "tab.bin"), "rb").read()
    assert tab[:4] == b"M8KC" and tab[6:8] == b"\x00\x01", tab

    log, plat = _cfg_lauf(str(tmp_path / "bleibt"), {"M8KBOOT.COM": com}, _dialog("", "", "Y"), rw=True)
    assert "RTC clock   : Yes" in log and _com_von(str(tmp_path / "bleibt"), plat)[b + 51] == 1
    log, plat = _cfg_lauf(str(tmp_path / "nein"), {"M8KBOOT.COM": com}, _dialog("", "", "Y", uhr="n"), rw=True)
    assert "RTC clock   : No" in log and _com_von(str(tmp_path / "nein"), plat)[b + 51] == 0
