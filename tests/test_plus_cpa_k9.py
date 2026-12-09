"""Guard for plan 54c K9.1/K9.2: disk types 1/2/3 in the loader, and the measured addresses of the kernel image.

Fast: the source of the loader and of mutoscpa know the types 1..3 only; the patch block defaults are type 1.
Guest (`gast`), over CP/A:
 - K9.1 (b): after `M8KBOOT K` EM segment 0 holds the kernel file byte for byte, so file offset == address; swplo/nswap of the
   original kernel are at 8884H/8888H (250, 244), those of a mutos-plus kernel (K1520_PLUS_KERNEL) at the offset of its pattern;
 - K9.2: which marker a type needs (type 2 or 3 on the root unit: M8KCFG2; type 3 on a data unit: M8KCFG1; type 2 on a data
   unit: none); the types 0 and 4 and up are refused (test_plus_cpa_k5.py::test_unbekannter_typ).
"""
import os
import re

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k66 import MELDUNG, STUECK, _datei
from test_plus_cpa_lader import CPA, _com, _kernel, _lauf, _need, _release_adr, cpa

gast = pytest.mark.gast
SWAP_MUSTER = bytes.fromhex("000000FA00F4")         # swplo 250 (long), nswap 244 in the data of the kernel


def test_quelle_typen():
    boot = (CPA / "src" / "m8kboot.mac").read_text(encoding="ascii")
    cfg = (CPA / "src" / "m8kcfg.mac").read_text(encoding="ascii")
    scpa = (CPA / "src" / "mutoscpa.mac").read_text(encoding="ascii")
    assert "CB\t1\t\t; 36..39: disk type per unit (1 = 26x128)" in boot
    assert "DEFB\t0FFH,0FFH,0FFH,0FFH,0,1,1,1,1" in cfg
    assert re.search(r"^CFGTAB:\n\tDB\t0FFH,0FFH,0FFH,0FFH\n\tDB\t00H\n\tDB\t01H,01H,01H,01H", scpa, re.M)
    for n in (1, 2, 3):
        assert "PL_FMTID" in scpa and re.search(r"^SWPLO%d\s+EQU" % n, scpa, re.M)


def test_patchblock_standard_typ1():
    com = _com()
    i = com.index(b"M8KCFG")
    assert list(com[i + 36:i + 40]) == [1, 1, 1, 1]


# -------------------------------------------------------------------------- K9.1: address == file offset

def _plus():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    with open(datei, "rb") as f:
        return f.read()


@gast
@pytest.mark.parametrize("welcher", ["original", "plus"])
def test_adresse_gleich_dateioffset(tmp_path, welcher):
    """K9.1 (b): EM segment 0 after the load == the file; swplo/nswap sit at the address of the file offset."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit) if welcher == "original" else _plus()
    log = _lauf(arbeit, {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern},
                ["keys M8KBOOT\\sK\\r", "b 0x%04X" % _release_adr(), "g 80000000",
                 "save %s/em0.bin em:0 %d" % (arbeit, len(kern)), "screen"])
    assert re.search(r"bp.*PC=%04X" % _release_adr(), log, re.I), cpa.schirm(log)
    with open(os.path.join(arbeit, "em0.bin"), "rb") as f:
        em = f.read()
    assert em == kern
    assert kern.count(SWAP_MUSTER) == 1
    adr = kern.index(SWAP_MUSTER)
    if welcher == "original":
        assert adr == 0x8884, hex(adr)          # swplo 8884H, nswap 8888H (tools/disks/mutos_patch.py)
    print("%s: swplo at %04XH, nswap at %04XH (file offset == EM address)" % (welcher, adr, adr + 4))


# -------------------------------------------------------------------------- K9.2: marker per type

def _versuche(tmp_path, typen, kerneldatei, angenommen):
    arbeit = str(tmp_path)
    halt = _release_adr()
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(typen, (0xFF,) * 4), "MUTOS.SYS": kerneldatei},
                ["b 0x%04X" % halt, "keys M8KBOOT\\sK\\r", "g 100000000", "screen"])
    erreicht = re.search(r"bp.*PC=%04X" % halt, log, re.I) is not None
    assert erreicht == angenommen, cpa.schirm(log)
    assert angenommen or MELDUNG in cpa.schirm(log)


@gast
@pytest.mark.parametrize("marken,angenommen", [(b"M8KCFG2\0", True), (b"M8KCFG1\0M8KCFG2\0", True),
                                               (b"M8KCFG1\0", False), (b"", False)], ids=["nur2", "beide", "nur1", "keine"])
def test_marke_typ2_wurzel(tmp_path, marken, angenommen):
    """Type 2 on the root unit needs the kernel that moves the swap area (marker M8KCFG2)."""
    _need()
    _versuche(tmp_path, (1, 1, 2, 1), _datei(marken, STUECK - 5), angenommen)


@gast
@pytest.mark.parametrize("typen,marken,angenommen", [((1, 1, 1, 2), b"", True), ((1, 2, 1, 1), b"", True),
                                                     ((1, 1, 1, 3), b"M8KCFG1\0", True), ((1, 1, 1, 3), b"", False)],
                         ids=["typ2_einheit3_ohne", "typ2_einheit1_ohne", "typ3_mit_marke1", "typ3_ohne"])
def test_marke_dateneinheit(tmp_path, typen, marken, angenommen):
    """A data unit: type 2 needs no marker (the original kernel reads it), type 3 needs M8KCFG1."""
    _need()
    _versuche(tmp_path, typen, _datei(marken, STUECK - 5), angenommen)
