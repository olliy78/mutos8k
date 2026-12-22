"""M8KBOOT refuses a kernel that is too new for the embedded mutoscpa (owner decision 2026-12-22, doc/naechste_schritte.md 3).

Identification string at 023EH of the kernel file ("MUTOS-PLUS <version> <capability digit>", NUL):
  no prefix "MUTOS-PLUS "                        original kernel (capability 0), as before
  digit 1..MAXCAP                                mutos-plus kernel, as before
  digit above MAXCAP, '0', other character,
  no NUL within the 24 bytes                     "M8KBOOT: KERNEL TOO NEW", back to CP/A, the U8001 stays in reset
"""
import re

import pytest

import pfade
from test_plus_cpa_lader import (KENN_ADR, _com, _kernel, _lauf, _mit_block, _need, _neu_summe, _release_adr, cpa, kennung,
                                 markiert)

gast = pytest.mark.gast
MELDUNG = "M8KBOOT: KERNEL TOO NEW"


def _maxcap():
    q = pfade.pfad("mutos_io", "cpa", "src", "m8kboot.mac", system="plus").read_text(encoding="ascii")
    return int(re.search(r"^MAXCAP\s+EQU\s+(\d+)", q, re.M).group(1))


def _ziffer_des_kernels():
    """Capability digit in the identification string of kernel/plus/low.s."""
    low = pfade.pfad("kernel", "plus", "low.s", system="plus").read_text(encoding="ascii")
    zeilen = low.partition("\nLid:\n")[2].split("L023E:")[0]
    b = bytes(int(x, 16) for x in re.findall(r"BV\s+%([0-9A-Fa-f]{2})", zeilen))
    return int(re.fullmatch(rb"MUTOS-PLUS [0-9.]+ ([0-9])\0*", b).group(1))


def test_lader_kennt_die_ziffer_des_kernels():
    """Raising the digit of the kernel without the loader (and the mutoscpa it carries) makes M8KBOOT refuse its own kernel."""
    assert 1 <= _ziffer_des_kernels() <= _maxcap() <= 9


# file name -> the 24 bytes (or fewer) at 023EH
ZU_NEU = {
    "ziffer_5": kennung(5),
    "ziffer_9": kennung(9),
    "buchstabe": b"MUTOS-PLUS 1.0 x\0",
    "ziffer_0": kennung(0),
    "ohne_nul": kennung(4)[:16] + b"x" * 8,
    "nur_name": b"MUTOS-PLUS \0",
}


def _datei(muster, laenge=3 * 0x1000):
    d = bytearray(b"\x55" * laenge)
    d[KENN_ADR:KENN_ADR + len(muster)] = muster
    return bytes(d)


@gast
@pytest.mark.parametrize("modus", ["voll", "K"])
def test_zu_neu_abgelehnt(tmp_path, modus):
    """All cases in one CP/A session: P<n>.COM loads K<n>.SYS; every one comes back with the message, neither the start of
    mutoscpa (9000H) nor the release of the U8001 is reached, and a CP/A command typed afterwards works."""
    _need()
    dateien, zeilen = {}, ["b 0x%04X" % _release_adr(), "b 0x9000"]
    namen = sorted(ZU_NEU)
    for n, fall in enumerate(namen):
        def a(b, n=n):
            b[8:19] = b"K%d      SYS" % n
            _neu_summe(b)
        dateien["P%d.COM" % n] = _mit_block(_com(), a)
        dateien["K%d.SYS" % n] = _datei(ZU_NEU[fall])
        zeilen += ["keys P%d%s\\r" % (n, "\\sK" if modus == "K" else ""), "g 100000000", "screen",
                   "keys DIR\\sP%d.COM\\r" % n, "g 40000000", "screen"]
    log = _lauf(str(tmp_path), dateien, zeilen)
    assert not re.search(r"\*\* bp", log), "a kernel that is too new was accepted:\n" + cpa.schirm(log)
    schirme = cpa.schirme(log)
    assert len(schirme) == 2 * len(namen)
    for n, fall in enumerate(namen):
        t = "\n".join(schirme[2 * n]).rstrip()
        nach = t[t.rfind("A>P%d" % n):]
        assert nach.startswith("A>P%d" % n) and MELDUNG in nach and re.search(r"A>\.?$", nach), (fall, t)
        t = "\n".join(schirme[2 * n + 1]).rstrip()
        nach = t[t.rfind("A>DIR P%d.COM" % n):]
        assert re.search(r"P%d\s+COM" % n, nach.split("\n", 1)[-1]) and re.search(r"A>\.?$", nach), (fall, t)


@gast
@pytest.mark.parametrize("modus", ["voll", "K"])
@pytest.mark.parametrize("kap", [None, 4], ids=["original", "ziffer_4"])
def test_bekannte_werden_geladen(tmp_path, kap, modus):
    """The original kernel and the highest known digit go on: full mode to the start of mutoscpa, K mode to the release."""
    _need()
    kern = _kernel(str(tmp_path))
    if kap is not None:
        assert kap == _maxcap()
        kern = markiert(kern, kap)
    halt = _release_adr() if modus == "K" else 0x9000
    log = _lauf(str(tmp_path), {"M8KBOOT.COM": _com(), "MUTOS.SYS": kern},
                ["keys M8KBOOT%s\\r" % ("\\sK" if modus == "K" else ""), "b 0x%04X" % halt, "g 80000000", "screen"])
    assert re.search(r"bp.*PC=%04X" % halt, log, re.I), cpa.schirm(log)
    assert MELDUNG not in cpa.schirm(log)
