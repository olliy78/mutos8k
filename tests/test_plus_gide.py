"""Guard for plan 51 P2: the hard disk units 4..7 in the loader and its configuration (M8KBOOT patch block 52..59, the
table at EB80H with 8 entries, CFGTAB+22..25 of mutoscpa, the M8KCFG dialog).

Guest (`gast`), over CP/A.  The disk path itself (mutoscpa and kernel) is checked by test_plus_gide_platte.py.
"""
import os
import re

import pytest

from test_plus_cpa_lader import (HDFRAGEN, _block, _cfg_lauf, _com, _com_von, _dialog, _kernel, _lauf, _mit_block, _need,
                                 _neu_summe, _release_adr, cpa)

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)

gast = pytest.mark.gast
TAB = 0xEB80
SATZ = 128
HD_BLOECKE = 16000
FEHLT = 0xFF


def hd_com(platten, com=None, formate=None, laufwerke=None):
    """M8KBOOT.COM with the hard disk units 4..7 in its patch block: platten = 4 CP/A drive numbers (0 = A:) or None."""
    def a(b):
        for k, d in enumerate(platten):
            b[52 + k] = 0 if d is None else d
            b[56 + k] = 0 if d is None else 4
        if formate:
            b[36:40] = bytes(formate)
        if laufwerke:
            b[31:35] = bytes(laufwerke)
        _neu_summe(b)
    return _mit_block(com or _com(), a)


def tabelle(platten, formate=(1, 1, 1, 1), laufwerke=(FEHLT,) * 4):
    """The whole 128-byte record M8KBOOT writes (big endian)."""
    t = b"M8KC" + bytes([1, 8, 0, 0])
    for f, d in zip(formate, laufwerke):
        t += bytes([f, d]) + {1: 608, 2: 608, 3: 1440}[f].to_bytes(2, "big")
    for d in platten:
        t += bytes([0, FEHLT, 0, 0]) if d is None else bytes([4, d]) + HD_BLOECKE.to_bytes(2, "big")
    assert len(t) == 40
    return t.ljust(SATZ, b"\0")


def test_patchblock_ohne_platte():
    com = _com()
    i = _block(com)
    assert com[i + 7] == 51, "the hard disk fields are not counted in the used length"
    assert not any(com[i + 52:i + 60]), "the checked-in loader has no hard disk"


MUSTER = bytes((i * 7 + (i >> 8) + 3) % 256 for i in range(65536))
FAELLE = {
    "keine": (None, None, None, None),
    "alle": ((5, 6, 7, 8), None, None, None),
    "luecke": ((15, None, 4, None), (1, 2, 3, 1), (0xFF, 2, 0, 3), None),
}


@gast
@pytest.mark.parametrize("modus", ["K", "voll"])
@pytest.mark.parametrize("fall", sorted(FAELLE))
def test_tabelle_und_uebergabe(tmp_path, fall, modus):
    """EM segment 0: the kernel and the 8-entry table, nothing else; in full mode mutoscpa gets the drives (CFGTAB+22..25)."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    platten, formate, laufwerke, _ = FAELLE[fall]
    platten = platten or (None,) * 4
    if formate:     # disk types 3 and 2 need a kernel with the identification string
        from test_plus_cpa_lader import markiert
        kern = markiert(kern, 2)
    com = hd_com(platten, formate=formate, laufwerke=laufwerke) if fall != "keine" else _com()
    soll = tabelle(platten, formate or (1, 1, 1, 1), laufwerke or (FEHLT,) * 4)
    muster = os.path.join(arbeit, "muster.bin")
    open(muster, "wb").write(MUSTER)
    halt = "0x%04X" % _release_adr() if modus == "K" else "0x9000"
    zeilen = ["load %s em:0" % muster, "keys M8KBOOT\\sK\\r" if modus == "K" else "keys M8KBOOT\\r",
              "b " + halt, "g 80000000", "save %s/em.bin em:0 65536" % arbeit]
    if modus == "voll":
        cfgtab = cpa_disk._build().marken()["CFGTAB"]
        zeilen.append("save %s/cfg.bin 0x%04X 4" % (arbeit, cfgtab + 22))
    log = _lauf(arbeit, {"M8KBOOT.COM": com, "MUTOS.SYS": kern}, zeilen)
    assert re.search(r"bp.*PC=%s" % halt[2:], log, re.I), log[-2000:]
    em = open(os.path.join(arbeit, "em.bin"), "rb").read()
    assert em[TAB:TAB + SATZ] == soll, em[TAB:TAB + SATZ].hex(" ")
    erwartet = bytearray(MUSTER)
    erwartet[:len(kern)] = kern
    erwartet[TAB:TAB + SATZ] = soll
    anders = [i for i in range(65536) if em[i] != erwartet[i]]
    assert not anders, "other bytes of EM segment 0 changed: %d, first %04X" % (len(anders), anders[0])
    if modus == "voll":
        assert open(os.path.join(arbeit, "cfg.bin"), "rb").read() == bytes(FEHLT if d is None else d for d in platten)


@gast
@pytest.mark.parametrize("typen", [(1, 0, 0, 0), (0, 4, 5, 0), (0, 0, 0, 255), (3, 0, 0, 0)], ids=["typ1", "typ5", "typ255", "typ3"])
def test_unbekannter_typ_platte(tmp_path, typen):
    """Units 4..7 know only type 0 (no unit) and 4; everything else is refused before the first file access."""
    _need()

    def a(b):
        b[56:60] = bytes(typen)
        _neu_summe(b)
    log = _lauf(str(tmp_path), {"M8KBOOT.COM": _mit_block(_com(), a), "MUTOS.SYS": _kernel(str(tmp_path))},
                ["keys M8KBOOT\\r", 'gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"])
    t = cpa.schirm(log)
    assert "UNKNOWN DISK TYPE" in t, t
    assert re.search(r"A>\.?$", t.rstrip()), ("warm boot back to the prompt", t)


@gast
def test_m8kcfg_platte(tmp_path):
    """The dialog: units 4..7, invalid answer asked again, a drive used twice (against unit 0..3 and among 4..7) refused,
    '-' removes a unit, Return keeps; M8KBOOT of that file builds the table."""
    _need()
    arbeit = str(tmp_path / "a")
    dlg = []                                            # cpa_k2_cfg.dbg starts M8KCFG and waits for the first prompt

    def schritt(antwort, warte=None):
        """warte = a text that is not on the screen yet; a repeated prompt is waited for with a fixed run (it is still on it)."""
        dlg.append("keys " + antwort + "\\r")
        if warte:
            dlg.append('gscreen "%s" 300000000' % warte)
        dlg.append("g 20000000")
    schritt("", "Load drive")
    schritt("", "Unit 0 drive")
    schritt("b", "Unit 1 drive")                        # unit 0 -> B:
    for w in ["Unit 2 drive", "Unit 3 drive", "Unit 0 type", "Unit 1 type", "Unit 2 type", "Unit 3 type", HDFRAGEN[0]]:
        schritt("", w)
    schritt("q", "Invalid drive")                       # Q: is beyond P:
    schritt("f", HDFRAGEN[1])
    schritt("f", HDFRAGEN[2])
    schritt("", HDFRAGEN[3])
    schritt("", "asked again")                          # unit 4 and 5 both F:
    for w in ("b", "-", "", ""):                        # unit 4 = B:, the drive of unit 0: refused again
        schritt(w)
    for w in ("f:", "G", "-"):
        schritt(w)
    from test_plus_cpa_lader import WURZELFRAGE
    schritt("p", WURZELFRAGE)             # plan 51 P5: root unit, Return keeps
    schritt("", "Autostart")
    schritt("", "Printer data bits")
    from test_plus_cpa_lader import LINIEN, UHRFRAGE
    for w in LINIEN[1:] + [UHRFRAGE, "Save? (Y/N)"]:
        schritt("", w)
    dlg += ["screen", "keys Y", 'gscreen "M8KCFG: SAVED" 300000000']
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True)
    assert "M8KCFG: SAVED" in log, log[-3000:]
    assert log.count("A drive may serve only one unit") >= 2
    for z in ("Unit 4 drive  : F  type: 4", "Unit 5 drive  : G  type: 4", "Unit 6 drive  : -", "Unit 7 drive  : P  type: 4"):
        assert z in log, z
    com = _com_von(arbeit, plat)
    i = _block(com)
    assert com[i + 52:i + 60] == bytes([5, 6, 0, 15, 4, 4, 0, 4]), com[i + 52:i + 60].hex()
    assert com[i + 7] == 51 and sum(com[i:i + 128]) % 256 == 0

    # second pass: Return keeps (the prompts show the values), '-' removes unit 7
    arbeit = str(tmp_path / "b")
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": com}, _dialog("", "", "Y", platte=("", "", "", "-")), rw=True)
    for z in ("hard disk drive (A-P, - = none) [F]", "(A-P, - = none) [G]", "(A-P, - = none) [-]", "(A-P, - = none) [P]"):
        assert z in log, z
    neu = _com_von(arbeit, plat)
    assert neu[i + 52:i + 60] == bytes([5, 6, 0, 0, 4, 4, 0, 0]), neu[i + 52:i + 60].hex()

    # and the loader turns it into the table
    arbeit = str(tmp_path / "c")
    kern = _kernel(str(tmp_path))
    os.makedirs(arbeit, exist_ok=True)
    log = _lauf(arbeit, {"M8KBOOT.COM": neu, "MUTOS.SYS": kern},
                ["keys M8KBOOT\\sK\\r", "b 0x%04X" % _release_adr(), "g 80000000", "save %s/tab.bin em:0xEB80 128" % arbeit])
    tab = open(os.path.join(arbeit, "tab.bin"), "rb").read()
    assert tab == tabelle((5, 6, None, None), laufwerke=(1, FEHLT, FEHLT, FEHLT)), tab.hex(" ")


@gast
def test_m8kcfg_alter_block_hat_keine_platte(tmp_path):
    """A block of used length 31 (plan 54 K1): no hard disk, the dialog shows '-' and writes zeros."""
    _need()
    from test_plus_cpa_k3 import _alter_block
    arbeit = str(tmp_path)
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _alter_block()}, _dialog("", "", "Y"), rw=True)
    assert "M8KCFG: SAVED" in log, log[-2000:]
    for n in (4, 5, 6, 7):
        assert "Unit %d hard disk drive (A-P, - = none) [-]" % n in log, n
    com = _com_von(arbeit, plat)
    i = _block(com)
    assert not any(com[i + 52:i + 60])
