"""Plan 53 B2: pytest shell of the differential smoke probes tools/plus/laufprobe.py (doc/plus/laufprobe.md).

Stage 0 (host, always):  python3 -m pytest -q tests/test_plus_laufprobe.py -m "not gast"
Guest (~5 min):          K1520_PLUS=1 [K1520_PLUS_BIN=DIR] python3 -m pytest -q tests/test_plus_laufprobe.py
K1520_PLUS_BIN: folder with candidates NAME or NAME.bin (without it the originals are checked against the recorded output).
Start guest runs in the background.
"""
import os
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import laufprobe as L  # noqa: E402

WERKZEUG = PROJECT_ROOT / "tools" / "plus" / "laufprobe.py"


def test_stufe0_katalog_und_ordner_stimmen():
    ordner = sorted(n for n in os.listdir(L.PROBEN) if n != "eingabe")
    assert ordner == sorted(L.KATALOG)
    for n, (_platte, _pfad, norm) in L.KATALOG.items():
        assert len(n) <= 9, n                       # NAME.aus and w_NAME must fit 14 characters
        assert set(norm) <= set(L.NORM), n
        skript = open(L.pfad(n, "befehle.sh"), encoding="ascii").read()
        assert "$P" in skript, n
        assert not any(z.lstrip().startswith("#") for z in skript.splitlines()), n     # V7 sh has no comments


def test_stufe0_soll_vollstaendig():
    for n in L.KATALOG:
        soll = L.soll_lesen(n)
        assert soll.endswith(L.END + "\n"), n
        assert soll == L.normalisieren(n, soll), n
        if n != "sync":                             # sync has no error case (doc/plus/laufprobe.md)
            assert any(w in soll for w in ("r=1", "r=2", "r=4", "r=255", "cannot", "can't", "not found", "no name list", "usage:", "File exists",
                                          "\n?\n",            # ed answers every error with a lone "?"
                                          "unknown mode")), n  # stty: the original exits 0 even then


def test_stufe0_einteilen(monkeypatch):
    """Sessions: order kept, limits on count and blocks, adb only at the start of a session (its output depends on the process number)."""
    monkeypatch.setattr(L, "dateien", lambda namen, binaer, wz: ({n: b"x" * 5120 for n in namen}, []))     # 10 blocks each
    assert L.einteilen(["cat", "ls", "adb", "date"], {}, "", je=10, platz=440) == [["cat", "ls"], ["adb", "date"]]
    assert L.einteilen(["cat", "ls", "cp"], {}, "", je=2, platz=440) == [["cat", "ls"], ["cp"]]
    assert L.einteilen(["cat", "ls", "cp"], {}, "", je=10, platz=20) == [["cat", "ls"], ["cp"]]


def test_stufe0_normalisierung():
    assert L.normalisieren("chmod", "-rw- 1 root 6 Dec 12 21:05 f\r\n") == "-rw- 1 root 6 <ZEIT> f\n"
    assert L.normalisieren("kill", "x.sh: 43 Terminated\n9999: No such process\n") == "x.sh: <PID> Terminated\n9999: No such process\n"
    assert L.normalisieren("who", "root     console Dec 12 21:02\nroot     fixtty0 Jan  1 00:00\n") == \
        "root     console <ZEIT>\nroot     fixtty0 Jan  1 00:00\n"
    assert L.normalisieren("date", "Sat Dec 12 21:26:53 GMT 2026\nMon Jun 15 12:30:07 GMT 1987\n") == \
        "<DATUM>\nMon Jun 15 12:30:SS GMT 1987\n"
    assert L.normalisieren("wc", "Dec 12 21:05 77\n") == "Dec 12 21:05 77\n"       # no normalisation for wc


def test_stufe0_kandidaten(tmp_path):
    (tmp_path / "wc").write_bytes(b"a")
    (tmp_path / "od.bin").write_bytes(b"b")
    assert L.kandidaten(str(tmp_path), ["wc", "od", "ar"]) == {"wc": b"a", "od": b"b"}


@pytest.mark.gast
def test_gast_proben():
    if os.environ.get("K1520_PLUS") != "1":
        pytest.skip("set K1520_PLUS=1 to run the guest probes")
    args = [sys.executable, "-I", str(WERKZEUG), "pruefen"]
    if os.environ.get("K1520_PLUS_BIN"):
        args += ["--bin", os.path.abspath(os.environ["K1520_PLUS_BIN"])]
    r = subprocess.run(args, capture_output=True, text=True, timeout=3600)
    if r.returncode == 77:
        pytest.skip(r.stderr.strip())
    assert r.returncode == 0, r.stdout[-8000:] + r.stderr[-2000:]
