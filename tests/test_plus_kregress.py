"""Plan 60 R1: pytest shell of the kernel regression runner tools/plus/kregress.py.

Stage 0 (host, always):      python3 -m pytest -q tests/test_plus_kregress.py -m "not gast"
Stage 1 (guest, ~5 min):     K1520_PLUS=1 [K1520_PLUS_KERNEL=original|FILE] python3 -m pytest -q tests/test_plus_kregress.py
K1520_PLUS_KERNEL: 'original' or a kernel file; without it the kernel is built freshly in the guest (gastbau.py bauen, ~25 min).
Start guest runs in the background.
"""
import os
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
KREGRESS = PROJECT_ROOT / "tools" / "plus" / "kregress.py"
GASTBAU = PROJECT_ROOT / "tools" / "plus" / "gastbau.py"


def test_stufe0_katalog_stimmig():
    import kregress
    assert kregress.stufe0() == []


def test_stufe0_namen_eindeutig_und_alt_vollstaendig():
    import gastbau
    import kregress_katalog as kat
    k = kat.katalog()
    namen = [t["name"] for t in k]
    assert len(namen) == len(set(namen))
    alt = [t["name"] for t in k if t["gruppe"] == "ALT"]
    assert alt == [n for n, _ in gastbau.TESTS]
    assert all(t["stufe"] == 1 for t in k if t["gruppe"] == "ALT")


def test_stufe0_erkennt_fehler():
    import kregress
    import kregress_katalog as kat
    k = kat.katalog()
    assert kregress.stufe0(k + [dict(k[0])])                         # duplicate name
    schlecht = dict(k[0], soll=True)                                 # expected output required but absent
    assert any("expected output missing" in x for x in kregress.stufe0([schlecht]))
    assert any("unknown group" in x for x in kregress.stufe0([dict(k[0], gruppe="XYZ")]))
    assert any("incomplete" in x for x in kregress.stufe0([dict(k[0], fertig=("nope",))]))


def test_normalisierung():
    import kregress
    t = {"normal": ("zeit", "adressen", "laufzeit")}
    s = "Fri Dec 11 12:00:01 CET 1987  \r\n\n9A3C 1 x  0:02\n-rw-r--r--  1 root  35 Jan  1 00:00 t.c\n"
    assert kregress.normalisieren(t, s) == "<DATE>\n<ADR> 1 x  <TIME>\n-rw-r--r--  1 root  35 <MTIME> t.c\n"
    assert kregress.normalisieren({"normal": ()}, "a  \n\n b\n") == "a\n b\n"


def test_bewerten_als_uebergangsregel():
    import kregress
    import kregress_katalog as kat
    t = [x for x in kat.katalog() if x["name"] == "b3"][0]
    ok = kregress.bewerten_test(t, "original", {"b3": b"\treturn a + 1;\n"})
    assert ok[0] == "gleich"
    assert kregress.bewerten_test(t, "original", {"b3": b"x\n"})[0] == "ABWEICHUNG"
    assert kregress.bewerten_test(t, "original", {})[0] == "ABWEICHUNG"


@pytest.mark.gast
@pytest.mark.skipif(os.environ.get("K1520_PLUS") != "1", reason="long guest run (K1520_PLUS=1)")
def test_stufe1_ueber_cpa(tmp_path):
    arbeit = os.environ.get("MPLUS_ARBEIT") or str(tmp_path)
    kern = os.environ.get("K1520_PLUS_KERNEL")
    if not kern:
        r = subprocess.run([sys.executable, "-I", str(GASTBAU), "bauen", "--arbeit", os.path.join(arbeit, "bau")],
                           cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode == 77:
            pytest.skip("emulator or tool chain missing")
        assert r.returncode == 0, r.stdout.decode("latin-1")[-4000:]
        kern = os.path.join(arbeit, "bau", "mutos_1216")
    r = subprocess.run([sys.executable, "-I", str(KREGRESS), "lauf", "--stufe", "1", "--kernel", kern,
                        "--arbeit", os.path.join(arbeit, "lauf")],
                       cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("latin-1")
    if r.returncode == 77:
        pytest.skip("emulator or tool chain missing")
    assert r.returncode == 0, out[-4000:]
    assert " 0 deviation(s)" in out, out[-4000:]
    assert "FAILURE" not in out, out[-4000:]
