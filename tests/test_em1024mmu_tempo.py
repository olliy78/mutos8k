"""U8001 side of the EM1024/MMU board at 7.3728 and 8 MHz (em1024mmu/doc/takt8.md): data, static timing, counter-proofs."""
import copy
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import laufzeit  # noqa: E402
import tempo  # noqa: E402

ROH = json.loads(laufzeit.DATEN.read_text(encoding="ascii"))
LEITUNGEN = json.loads((ROOT / "em1024mmu" / "kicad" / "layout170" / "leitungen.json").read_text(encoding="ascii"))
BEDINGUNG = {"twchMax"}                                       # a demand on the build, not a data sheet value


def rechne(d=None, t="8", **kw):
    return {e.id: e.reserve for e in laufzeit.rechne(laufzeit.Daten(d or ROH, t), leitungen=LEITUNGEN, **kw)}


def negativ(res):
    return {i for i, r in res.items() if r < 0}


@pytest.mark.parametrize("t, tcc", [("7", 135.6), ("8", 125)])
def test_cpu_values_are_those_of_the_data_book(t, tcc):
    werte = {n: w["wert"] for n, w in ROH["tempo"][t]["u8001"].items() if n not in BEDINGUNG}
    buch = tempo.u8001(10, tcc)
    assert set(werte) == set(buch)
    for n, w in werte.items():
        assert w == pytest.approx(buch[n], abs=0.051), n


def test_a_grade_is_not_used_beyond_its_clock():
    with pytest.raises(ValueError):
        tempo.u8001(6, 125)
    with pytest.raises(ValueError):
        tempo.u8001(10, 90)


@pytest.mark.parametrize("t", ["7", "8"])
@pytest.mark.parametrize("kw", [{}, {"variante": "voll4m"}, {"variante": "em256", "ram": 128}],
                         ids=["voll", "voll4m", "em256"])
def test_no_negative_reserve(t, kw):
    assert negativ(rechne(t=t, **kw)) == set()


def test_em256_with_the_512k_rams_is_only_released_for_7_mhz():
    """The larger RAMs load SG0..SG3 more: at 8 MHz the latch closes 0.5 ns too late in the worst case."""
    assert negativ(rechne(t="7", variante="em256", ram=512)) == set()
    res = rechne(t="8", variante="em256", ram=512)
    assert negativ(res) == {"Z-SG-HOLD"} and res["Z-SG-HOLD"] > -1


def test_without_the_limit_of_the_high_time_8_mhz_is_not_proven():
    d = copy.deepcopy(ROH)
    del d["tempo"]["8"]["u8001"]["twchMax"]
    assert negativ(rechne(d)) == {"Z-VIOL", "Z-VIOL-E"}


@pytest.mark.parametrize("ref", ["U204", "U301", "U407", "U409", "U414", "U501", "U502", "U507"])
def test_each_faster_part_is_needed(ref):
    """The original part in one socket makes a check negative (U407 with U408 and U507 with U508: the same buffer type)."""
    d = copy.deepcopy(ROH)
    for r in {"U407": ("U407", "U408"), "U507": ("U507", "U508")}.get(ref, (ref,)):
        del d["tempo"]["8"]["teile"][r]
    assert negativ(rechne(d))


def test_10_mhz_does_not_work():
    d = copy.deepcopy(ROH)
    d["tempo"]["10"] = {"titel": "trial", "teile": d["tempo"]["8"]["teile"],
                        "u8001": {n: {"wert": w, "quelle": "Z8001", "notiz": ""} for n, w in tempo.u8001(10, 100).items()}}
    res = rechne(d, "10")
    assert {"Z-VIOL", "Z-FAULT", "Z-SN-SU", "Z-OVL-BD", "Z-BACK"} <= negativ(res)
    assert min(res.values()) < -15


def test_command_line():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "em1024" / "laufzeit.py"), "--tempo", "8"], capture_output=True, text=True)
    assert r.returncode == 0 and "0 negative" in r.stdout
