"""Plan 65 L4: receive path of the serial lines (mutoscpa ring -> kernel).

Host: the rings RING1/RING2 of mutoscpa (512 bytes, aligned to 200H, 16-bit pointers) lie between the code segment BF40H and the stack (STKBOT).
Guest (`gast`, K1520_PLUS_KERNEL, emulator project): bursts of 64 / 200 / 448 characters at 9600 baud into tty1 (X6) and tty2 (X5), raw mode without echo,
read by `dd`: no character is dropped by the ring (V_VERLUST unchanged, pushed == burst).  Red with the mutoscpa of the previous state (ring of 40 slots).
"""
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))

gast = pytest.mark.gast
SRC = PROJECT_ROOT / "mutos_io" / "cpa" / "src" / "mutoscpa.mac"
VORHER = "04dab84"       # state before the L4 ring change


def _kern():
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    return open(datei, "rb").read()


def _marken():
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import importlib.util as U
    sp = U.spec_from_file_location("cpab", str(PROJECT_ROOT / "mutos_io" / "cpa" / "build.py"))
    b = U.module_from_spec(sp)
    sp.loader.exec_module(b)
    return b.marken()


def test_ringe_zwischen_code_und_stapel():
    """RING1/RING2 aligned to 200H (RP_NEXT wraps on the pointer), behind the code segment BF40H, below STKBOT; the stack below INITSP keeps >= 1 KB."""
    m = _marken()
    t = SRC.read_text(encoding="ascii")
    stk = int(re.search(r"^STKBOT\s+EQU\s+0([0-9A-F]+)H", t, re.M).group(1), 16)
    assert m["RING1"] % 0x200 == 0 and m["RING2"] == m["RING1"] + 0x200
    assert m["SEGBF40E"] <= m["RING1"] and m["SEGB936E"] <= m["SEGBF40"]
    assert m["RING2"] + 0x200 <= stk
    assert m["SEG4_BASE" if "SEG4_BASE" in m else "SEGC8B6"] - stk >= 0x400


@gast
@pytest.mark.parametrize("variante", ["neu", "alt"])
def test_buendel_ohne_verlust(tmp_path, variante):
    """Bursts of 64, 200 and 448 characters on both lines: nothing is dropped by the ring.  `alt` = the ring of 40 slots (the test must be red there)."""
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing")
    import seriell_burst as SB
    import seriell_lauf as S
    kw = {}
    if variante == "alt":
        q = tmp_path / "alt.mac"
        q.write_bytes(subprocess.run(["git", "show", "%s:mutos_io/cpa/src/mutoscpa.mac" % VORHER], cwd=str(PROJECT_ROOT), check=True, stdout=subprocess.PIPE).stdout)
        kw = dict(io_quelle=str(q), com=subprocess.run(["git", "show", "%s:mutos_io/cpa/m8kboot.com" % VORHER], cwd=str(PROJECT_ROOT), check=True, stdout=subprocess.PIPE).stdout)
    try:
        erg = SB.messen(str(tmp_path / "m"), _kern(), [64, 200, 448], [0, 1], **kw)
    except S.Fehlt as e:
        pytest.skip(str(e))
    if variante == "neu":
        for r in erg:
            assert r["dropped"] == 0 and r["pushed"] == r["n"], r
    else:
        assert any(r["dropped"] > 0 for r in erg if r["n"] >= 200), erg
