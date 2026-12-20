"""Plan 61 M0: measurement helper tools/plus/em1024_m0.py.  Host part: parsing and the expected values; guest part (`gast`): the mirror test
of the U880 window (versuche/plus_em1024/spiegel.mac) on em256 and em1024 (about 1 minute each)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import sys

import pytest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools", "plus"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools"))
import cpa  # noqa: E402
import em1024_m0 as m0  # noqa: E402

gast = pytest.mark.gast


def test_mem_zeilen():
    assert m0.mem_zeilen("x\nmem = 196608 MUTOS-PLUS 1.1 2\nmem = 917504\n") == [196608, 917504]
    assert m0.mem_zeilen("nothing") == []


def test_erwartete_spiegelwerte_unterscheiden_die_karten():
    a, b = m0.ERWARTET_SPIEGEL["em256"], m0.ERWARTET_SPIEGEL["em1024"]
    assert set(a) == set(b) == {0, 1, 2, 3, 4, 5, 6, 7}
    assert a[2] == 0x55 and b[2] == 0xAA        # segment 0 after the write to the latch: mirror (EM256) or untouched (EM1024)
    assert a[3] == 0xFF and b[3] == 0xFC        # IN A,(B0H): open bus vs. FCH | latch


def test_quelle_vorhanden():
    assert os.path.isfile(pfade.ort("versuche", "plus_em1024", "spiegel.mac"))


@gast
@pytest.mark.parametrize("em", ["em256", "em1024"])
def test_spiegeltest(tmp_path, em):
    if cpa.fehlt(werkzeug=True):
        pytest.skip("emulator or tool chain missing")
    werte, log = m0.spiegel(str(tmp_path), em)
    assert {i: werte.get(i) for i in m0.ERWARTET_SPIEGEL[em]} == m0.ERWARTET_SPIEGEL[em], log[-2000:]
