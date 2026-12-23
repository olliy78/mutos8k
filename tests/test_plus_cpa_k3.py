"""Plan 54 K3: units -> CP/A drives, autostart (M8KBOOT patch block 31..39, CFGTAB in mutoscpa, M8KCFG dialog).

Fast: block layout of the checked-in m8kboot.com, CFGTAB in the source.
Guest (`gast`; each run 1-3 minutes, skip without emulator/tool chain):
  (a) default values: kstart, probe, boot as before;  (b) unit 2 (root) fixed to D: with the root disk in D: -> login: and /mnt works;
  (c) autostart = 1 -> login: without the key `r`;  (d) block of used length 31 (K1): M8KBOOT boots as before, M8KCFG reads it and writes length 40;
  (e) M8KCFG dialog for the K3 values (including the refused duplicate drive).
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import shutil
import sys

import pytest

from conftest import PROJECT_ROOT

CPA = pfade.pfad("mutos_io", "cpa")
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import cpa  # noqa: E402
from test_plus_cpa_lader import HDFRAGEN, WURZELFRAGE, LINIEN, UHRFRAGE, _block, _cfg_lauf, _com, _com_von, _dialog, _need, _neu_summe  # noqa: E402

gast = pytest.mark.gast
DEFAULTS = bytes([0xFF] * 4 + [0] + [1] * 4)


def _k3_com(units=(0xFF,) * 4, auto=0, fmt=(1,) * 4, laenge=51):
    """m8kboot.com with changed K3 fields (checksum fixed)."""
    com = _com()
    i = _block(com)
    blk = bytearray(com[i:i + 128])
    blk[7] = laenge
    blk[31:35] = bytes(units)
    blk[35] = auto
    blk[36:40] = bytes(fmt)
    _neu_summe(blk)
    return com[:i] + bytes(blk) + com[i + 128:]


def _alter_block():
    """Block of plan 54 K1: used length 31, bytes 31..126 zero."""
    com = _com()
    i = _block(com)
    blk = bytearray(com[i:i + 128])
    blk[7] = 31
    blk[31:127] = bytes(96)
    _neu_summe(blk)
    return com[:i] + bytes(blk) + com[i + 128:]


# ------------------------------------------------------------------------------------------ fast

def test_quelle_cfgtab_und_ascii():
    q = (CPA / "src" / "mutoscpa.mac").read_text(encoding="ascii")
    assert re.search(r"^CFGTAB:", q, re.M)
    assert re.search(r"^CFGTAB\s+EQU\s+0[0-9A-F]{4}H", (CPA / "src" / "m8kboot.mac").read_text(), re.M)


def test_com_k3_standard_unveraendert_zu_checkin():
    com = _com()
    i = _block(com)
    assert com[i + 31:i + 40] == DEFAULTS and com[i + 7] == 51       # plan 65 L2: used length 51
    assert _k3_com() == com, "helper with default values reproduces the checked-in file"


@gast
def test_cfgtab_equ_gleich_marke():
    _need()
    sys.path.insert(0, str(CPA))
    import importlib
    b = importlib.import_module("build")
    assert b.pruefe_cfgtab() == []
    # an EQU that differs must be reported
    assert b.pruefe_cfgtab(marke=0x1234)


# ------------------------------------------------------------------------------------ (a) default

@gast
def test_a_standardwerte(tmp_path):
    """kstart, probe and boot (work tests) as before the change."""
    _need()
    import cpa_disk
    import cpa_lauf
    arbeit = os.environ.get("MPLUS_ARBEIT") or str(tmp_path)
    ok, rep = cpa_disk.kstart(os.path.join(arbeit, "ks"))
    assert ok, "\n".join(rep)
    assert cpa_lauf.probe(os.path.join(arbeit, "probe")) == 0
    kern = cpa_disk.original_kernel(os.path.join(arbeit, "boot"))
    assert cpa_lauf.boot(os.path.join(arbeit, "boot"), kern)


# --------------------------------------------------------------------- (b) swapped assignment

@gast
def test_b_einheit2_laufwerk_d(tmp_path, monkeypatch):
    """Unit 2 (root) fixed to D:; the others are asked (proposal A, B, C for units 0, 1, 3).  Root disk in D:, /mnt (unit 3) in C:."""
    _need()
    import cpa_disk
    import cpa_lauf
    arbeit = str(tmp_path)

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in (("A", "tmp"), ("B", "usr"), ("C", "d0"), ("D", "root")):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        return z + ["keys r", 'gscreen "login:" 600000000', "g 3000000"]
    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    boot = cpa_disk.bootdiskette(arbeit, com=_k3_com(units=(0xFF, 0xFF, 3, 0xFF)))
    ausg = {}
    erg = cpa_lauf.lauf(arbeit, [{"a.txt": "AAA\n"}], ["cat a.txt >/tmp/a", "ls /mnt >/tmp/l"], ["a", "l"], boot_hfe=boot, ausgabe=ausg)
    assert erg["a"] == b"AAA\n", erg
    assert "a.txt" in (erg["l"] or b"").decode("latin-1").split()
    log = open(ausg["log"], errors="replace").read()
    assert re.search(r"rk\.+:\s+0\s+1\s+3\s+2", log), "mask shows rk 0 1 3 2 on the drives A B C D"


# (fixed units, keys typed in the mask, disks in A..D, rk digits the mask shows afterwards)
MASKEN = [
    # unit 0 fixed to C:; the proposal for A, B, D is rk 1, 2, 3 (not the identity), accepted with three Returns
    ((2, 0xFF, 0xFF, 0xFF), ["\\r"] * 3, ("usr", "root", "tmp", "d0"), "1203"),
    # default values: units 0 and 1 swapped by typing digits, the rest accepted
    ((0xFF,) * 4, ["1", "0", "\\r", "\\r"], ("usr", "tmp", "root", "d0"), "1023"),
]


@gast
@pytest.mark.parametrize("units,tasten,platten,rk", MASKEN, ids=["fest_return", "standard_ziffern"])
def test_b_maske_eingabe(tmp_path, monkeypatch, units, tasten, platten, rk):
    _need()
    import cpa_disk
    import cpa_lauf
    arbeit = str(tmp_path)

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in zip("ABCD", platten):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        for t in tasten:
            z += ["keys " + t, "g 10000000"]
        return z + ["screen", "keys r", 'gscreen "login:" 600000000', "g 3000000"]
    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    boot = cpa_disk.bootdiskette(arbeit, com=_k3_com(units=units))
    ausg = {}
    erg = cpa_lauf.lauf(arbeit, [{"a.txt": "AAA\n"}], ["cat a.txt >/tmp/a", "ls /mnt >/tmp/l"], ["a", "l"], boot_hfe=boot, ausgabe=ausg)
    log = open(ausg["log"], errors="replace").read()
    assert "* * error" not in log, "entering the assignment must not give an error"
    bild = cpa.schirme(log)[0]                      # the screen before `r`
    zeilen = [ln for ln in bild if "mutos  - rk" in ln]
    assert zeilen and "".join(zeilen[-1].split(":", 1)[1].split()) == rk, zeilen
    assert erg["a"] == b"AAA\n", erg
    assert "a.txt" in (erg["l"] or b"").decode("latin-1").split()


# ------------------------------------------------------------------------------ (c) autostart

@gast
def test_c_autostart(tmp_path):
    """Autostart = 1: M8KBOOT -> login: without the mask and without a key (drive A keeps the boot disk)."""
    _need()
    import cpa_disk
    import gast_as
    arbeit = str(tmp_path)
    boot = cpa_disk.bootdiskette(arbeit, com=_k3_com(auto=1))
    for n, q in (("usr", "usr.hfe"), ("root", "root.hfe")):
        shutil.copyfile(gast_as.disk(gast_as.PLATTEN[q]), os.path.join(arbeit, n + ".hfe"))
    d = cpa.diskette(arbeit, "d.hfe", cpa.GIDE_SYS)
    zeilen = ['keys M8KBOOT\\r', 'gscreen "login:" 600000000', "g 3000000", "screen"]
    log = cpa.lauf_dbg(arbeit, zeilen, boot, os.path.join(arbeit, "usr.hfe"), os.path.join(arbeit, "root.hfe"), d,
                       laufwerke=cpa_disk.LAUFWERKE, name="auto")
    t = cpa.schirm(log)
    assert "login:" in t, t
    assert "ready (r)" not in t, "no operator mask"


# --------------------------------------------------------------------------------- (d) old block

@gast
def test_d_alter_block_bootet(tmp_path):
    """Block of the used length 31: M8KBOOT starts as before (mask, r, login:, disk work)."""
    _need()
    import cpa_disk
    import cpa_lauf
    arbeit = str(tmp_path)
    boot = cpa_disk.bootdiskette(arbeit, com=_alter_block())
    erg = cpa_lauf.lauf(arbeit, [{"a.txt": "AAA\n"}], ["cat a.txt >/tmp/a", "ls /mnt >/tmp/l"], ["a", "l"], boot_hfe=boot)
    assert erg["a"] == b"AAA\n"
    assert "a.txt" in (erg["l"] or b"").decode("latin-1").split()


@gast
def test_d_m8kcfg_liest_alten_block_schreibt_laenge_51(tmp_path):
    _need()
    arbeit = str(tmp_path)
    alt = _alter_block()
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": alt}, _dialog("", "", "Y"), rw=True)
    assert "M8KCFG: SAVED" in log, log[-2000:]
    neu = _com_von(arbeit, plat)
    i = _block(neu)
    blk = neu[i:i + 128]
    assert blk[7] == 51 and blk[31:40] == DEFAULTS and blk[40:51] == _com()[i + 40:i + 51] and not any(blk[51:127])
    assert sum(blk) % 256 == 0
    assert blk[:7] == alt[i:i + 7] and blk[8:31] == alt[i + 8:i + 31], "the older fields are unchanged"
    assert neu[:i] == alt[:i] and neu[i + 128:] == alt[i + 128:], "nothing outside the block is touched"


# ------------------------------------------------------------------------------------ (e) dialog

@gast
def test_e_m8kcfg_k3_dialog(tmp_path):
    """Unit drives d,*,c,b (letters in lower case) and autostart y -> bytes 31..35; type bytes stay 1; a drive twice is refused."""
    _need()
    arbeit = str(tmp_path)
    dlg = []

    def schritt(antwort, warte=None):
        dlg.append("keys " + antwort + "\\r")
        if warte:
            dlg.append('gscreen "%s" 300000000' % warte)
        dlg.append("g 6000000")
    schritt("", "Load drive")
    schritt("", "Unit 0 drive")
    schritt("a")                    # unit 0 -> A:
    schritt("a")                    # unit 1 -> A: (twice)
    schritt("*")
    schritt("*", "asked again")     # all four answered: refused as a whole, asked again from unit 0
    schritt("d")                    # unit 0 -> D:
    schritt("")                     # unit 1 keeps A:
    schritt("c:")                   # unit 2 -> C:
    schritt("*", "Unit 0 type")   # unit 3 -> not fixed; the format questions show up (the second pass is over)
    for w in ["Unit 1 type", "Unit 2 type", "Unit 3 type"] + HDFRAGEN + [WURZELFRAGE, "Autostart"]:        # K6.6, plan 51: Return keeps
        schritt("", w)
    dlg += ["keys y\\r", 'gscreen "Printer data bits" 300000000', "g 3000000"]
    for w in LINIEN[1:] + [UHRFRAGE, "Save? (Y/N)"]:        # K4 questions: Return keeps
        dlg += ["keys \\r", 'gscreen "%s" 300000000' % w, "g 3000000"]
    dlg += ["keys Y", 'gscreen "M8KCFG: SAVED" 300000000']
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True)
    assert "A drive may serve only one unit" in log
    assert "M8KCFG: SAVED" in log, log[-2500:]
    neu = _com_von(arbeit, plat)
    i = _block(neu)
    blk = neu[i:i + 128]
    assert list(blk[31:40]) == [3, 0, 2, 0xFF, 1, 1, 1, 1, 1], list(blk[31:40])
    assert blk[7] == 51 and sum(blk) % 256 == 0
