"""Plan 53 B2: host parts of tools/plus/basisbau.py (program list, summary lines, header reading).  No guest run."""
import os
import struct
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import basisbau as B   # noqa: E402
import pipeline as P   # noqa: E402


def test_programmliste_ist_pipeline_programme_und_hat_quellen():
    namen = B.programme()
    assert sorted(namen) == sorted(P.PROGRAMME)
    assert len(namen) == 55 and "nroff" not in namen          # nroff has no source
    for n in namen:
        assert B.quellgroesse(n) > 0, n


def test_grosse_quellen_zuerst_und_nur():
    namen = B.programme()
    assert namen[0] == "c1"                                    # largest source
    assert B.programme(["echo", "cat", "wc"]) == ["wc", "cat", "echo"]
    with pytest.raises(SystemExit):
        B.programme(["gibtesnicht"])


def test_programmnamen_passen_zum_laufprobe_katalog():
    import laufprobe
    for n in laufprobe.KATALOG:
        assert n in P.PROGRAMME or n == "nroff", n       # DIR/NAME of the probe tool is the PROGRAMME key


def _kopf(text, daten, bss):
    return struct.pack(">8H", 0xE807, text, daten, bss, 0, 0, 0, 1) + b"\0" * (text + daten)


def test_kopf_und_zeilen():
    b = _kopf(100, 20, 30)
    k = B.kopf_von(b)
    assert B.kopf_text(k) == "100/20/30"
    assert B.kopf_von(b"nonsense, no header") is None
    z = B.zeile("wc", k, k, 12)
    assert z.startswith("wc ") and " ok " in z and "same size" in z and "(12 s)" in z
    k2 = B.kopf_von(_kopf(110, 20, 30))
    assert "DIFFERS" in B.zeile("wc", k2, k, 5)
    assert "FAIL" in B.zeile("wc", None, k, 5, "Undefined: _x")


def test_ohne_emulator_exit_77(monkeypatch, tmp_path):
    monkeypatch.setenv("K1520EMU", str(tmp_path / "gibt_es_nicht"))
    import importlib
    import emu
    importlib.reload(emu)
    assert B.main(["bauen", "--nur", "echo", "--arbeit", str(tmp_path)]) == 77
