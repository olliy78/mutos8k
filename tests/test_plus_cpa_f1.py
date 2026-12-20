"""Guard for plan 57 F1: the track writer of `versuche/plus_cpa/fmtrk.inc` through the CP/A test program FMTTEST.

Fast: the source assembles (needs the tool chain), the parameters of the formats.
Guest (`gast`): MFM 9 x 512 on two cylinders (rest untouched), MFM 26 x 128 on all 77 cylinders: `disk verify` without CRC error,
`measure` shows the new geometry, the other cylinders keep their format.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import cpa  # noqa: E402
import cpa_format  # noqa: E402

gast = pytest.mark.gast


def _need():
    if cpa.fehlt(True) or not (cpa.CPA_SYS and os.path.isfile(cpa.CPA_SYS)):
        pytest.skip("emulator / CP/M tool chain / plain CP/A disk missing")


def test_block_gleich_mutoscpa():
    """The track writer of the test program is the block FMTRK of mutoscpa.mac (build.py --check checks the same)."""
    q = (pfade.pfad("mutos_io", "cpa", "src", "mutoscpa.mac")).read_text(encoding="ascii")
    i = (pfade.pfad("versuche", "plus_cpa", "fmtrk.inc")).read_text(encoding="ascii")
    a, e = "; ==== FMTRK BEGIN", "; ==== FMTRK END ===="
    assert q[q.index(a):q.index(e)] == i[i.index(a):i.index(e)]


def test_quelle_uebersetzt(tmp_path):
    _need()
    meld = []
    c = cpa_format.com(meld, str(tmp_path))
    assert any("No Fatal error" in m for m in meld)
    assert len(c) > 1000


@gast
def test_mfm_9x512_zwei_zylinder(tmp_path):
    _need()
    schirm, b = cpa_format.lauf(str(tmp_path), [1, 0, 9, 2, 70, 0, 1, 1, 0xE5], fs="mutos8k_ss77_8x512")
    assert "FMT DONE" in schirm, schirm
    v = cpa_format.verify(b, str(tmp_path / "sys.hfe"))
    assert re.search(r"77 Spuren, 618 Sektoren, 0 CRC-Fehler, 0 Problem-Spuren, 0 leer", v), v
    m = cpa_format.measure(b)
    assert "c0h0..c1h0 : 9 Sektoren a 512 B, IDs 1-9, mfm" in m, m
    assert "c2h0..c76h0 : 8 Sektoren a 512 B, IDs 1-8, mfm" in m, m


@gast
def test_mfm_26x128_ganze_diskette(tmp_path):
    _need()
    schirm, b = cpa_format.lauf(str(tmp_path), [1, 0, 26, 0, 40, 0, 76, 1, 0xE5], fs="mutos8k_ss77_8x512")
    assert "FMT DONE" in schirm, schirm
    v = cpa_format.verify(b, str(tmp_path / "sys.hfe"))
    assert "77 Spuren, 2002 Sektoren, 0 CRC-Fehler" in v, v
    assert "c0h0..c76h0 : 26 Sektoren a 128 B, IDs 1-26, mfm" in cpa_format.measure(b)
