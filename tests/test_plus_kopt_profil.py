"""Plan 62 O1: run-time profile (tools/plus/kopt_profil.py).  Host tests: evaluation of `cover report` text on a small constructed map and
on the real map of the kernel as built (needs the host c2 = gcc -m32 and disks/gebaut/mutos_1216.plus-l1o, else skipped).  The guest part
(`lauf`) is marked `gast`: it needs the emulator, exit 77 / skip without it."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import kopt_profil as P  # noqa: E402

BINAER = pfade.ort("disks", "gebaut", "mutos_1216.plus-l1o")
KARTE = [(0x0000, "_vectors", "low"), (0x0100, "_a", "m1"), (0x0120, "_b", "m1"), (0x0200, "_c", "m2")]


def roh(tmp_path, zeilen, name="r.txt"):
    p = tmp_path / name
    p.write_text("\n".join(zeilen) + "\n")
    return str(p)


def test_lesen_filtert_modus_segment_ende(tmp_path):
    p = roh(tmp_path, ["0000:0100 S 5", "0000:0102 N 9", "0001:0100 S 7", "0000:0300 S 3", "kopf", "0000:0104 S x", "0000:0104 S 2"])
    assert P.lesen([p], 0x0300) == {0x100: 5, 0x104: 2}


def test_lesen_summiert_mehrere_laeufe(tmp_path):
    a, b = roh(tmp_path, ["0000:0100 S 5"], "a"), roh(tmp_path, ["0000:0100 S 4", "0000:0200 S 1"], "b")
    assert P.lesen([a, b], 0x300) == {0x100: 9, 0x200: 1}


def test_zuordnung_und_rangliste():
    z = {0x10: 2, 0x100: 10, 0x104: 30, 0x120: 40, 0x1FE: 20, 0x200: 98}
    erg = P.je_funktion(z, KARTE, 0x300)
    assert erg == {"_vectors": [2, 1], "_a": [40, 2], "_b": [60, 2], "_c": [98, 1]}
    rl, summe = P.rangliste(erg, P.groessen(KARTE, 0x300), KARTE)
    assert summe == 200
    assert [r[1] for r in rl] == ["_c", "_b", "_a", "_vectors"]
    assert rl[0][2:5] == ("m2", 0x100, 98) and abs(rl[0][5] - 49.0) < 1e-9 and abs(rl[-1][6] - 100.0) < 1e-9


def test_groessen_und_aufrufe():
    assert P.groessen(KARTE, 0x300) == {"_vectors": 0x100, "_a": 0x20, "_b": 0xE0, "_c": 0x100}
    assert P.aufrufe({0x120: 7, 0x124: 99}, KARTE, "_b") == 7
    assert P.aufrufe({}, KARTE, "gibtsnicht") is None


def _gcc32():
    try:
        return subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True).returncode == 0
    except OSError:
        return False


@pytest.mark.skipif(not (_gcc32() and os.path.isfile(BINAER)), reason="needs gcc -m32 (host c2) and disks/gebaut/mutos_1216.plus-l1o")
def test_echte_karte_passt_zum_kernel():
    k, ende = P.karte_plus(BINAER)
    d = {n: a for a, n, _ in k}
    assert ende == 34206 and k[0][:2] == (0, "_vectors")
    assert len(k) == len({n for _, n, _ in k}) and [a for a, _, _ in k] == sorted(a for a, _, _ in k)
    # call csv / cret: the entry points are 14 B each and sit where the binary has the `ld`/`push` prologue (csv is called 208 times)
    assert d["csv"] == 0x610 and d["cret"] == 0x61E
    b = open(BINAER, "rb").read()
    assert sum(1 for i in range(0, ende - 4, 2) if b[i:i + 4] == bytes((0x5F, 0x00, 0x06, 0x10))) == 208


@pytest.mark.gast
def test_gastlauf_s1_liefert_zaehler(tmp_path):
    """stage 1 with cover (about 3 min): the report exists, csv/cret are called, the hot kernel part is plausible."""
    if not os.path.isfile(BINAER):
        pytest.skip("kernel file missing")
    r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "plus", "kopt_profil.py"), "lauf", "--last", "s1", "--kernel", BINAER,
                        "--arbeit", str(tmp_path)], capture_output=True, text=True)
    if r.returncode == 77:
        pytest.skip("emulator missing")
    roh_ = tmp_path / "cover_s1.txt"
    assert roh_.exists(), r.stdout[-2000:]
    k, ende = P.karte_plus(BINAER)
    z = P.lesen([str(roh_)], ende)
    assert sum(z.values()) > 1_000_000
    assert P.aufrufe(z, k, "csv") > 1000 and P.aufrufe(z, k, "cret") > 1000
