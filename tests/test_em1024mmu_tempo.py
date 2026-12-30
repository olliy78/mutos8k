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
import platine  # noqa: E402
import tempo  # noqa: E402

ROH = json.loads(laufzeit.DATEN.read_text(encoding="ascii"))
LEITUNGEN = json.loads((ROOT / "em1024mmu" / "kicad" / "layout170" / "leitungen.json").read_text(encoding="ascii"))
ANGENOMMEN = {"tdC_MRfn"}                                     # not a data sheet value


def rechne(d=None, t="8", **kw):
    return {e.id: e.reserve for e in laufzeit.rechne(laufzeit.Daten(d or ROH, t), leitungen=LEITUNGEN, **kw)}


def negativ(res):
    return {i for i, r in res.items() if r < 0}


@pytest.mark.parametrize("t, tcc", [("7", 135.6), ("8", 125)])
def test_cpu_values_are_those_of_the_data_book(t, tcc):
    werte = {n: w["wert"] for n, w in ROH["tempo"][t]["u8001"].items() if n not in ANGENOMMEN}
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
@pytest.mark.parametrize("kw", [{}, {"variante": "voll4m"}, {"variante": "em256", "ram": 128}, {"variante": "em256", "ram": 512}],
                         ids=["voll", "voll4m", "em256", "em256-512"])
def test_no_negative_reserve(t, kw):
    assert negativ(rechne(t=t, **kw)) == set()


@pytest.mark.parametrize("t", ["7", "8"])
def test_protection_needs_a_minimum_delay_of_mreq(t):
    """U509 samples with CLK falling in T1: a decision with the old address must not be there yet."""
    d = copy.deepcopy(ROH)
    assert 0 <= rechne(d, t)["Z-VIOL-H"] < 1
    d["tempo"][t]["u8001"]["tdC_MRfn"]["wert"] = 0
    assert negativ(rechne(d, t)) == {"Z-VIOL-H"}


def test_em256_never_uses_the_way_over_win():
    """Z-SG-HOLD of the em256 takes WIN as constant L: the equation of the variant has only the hold term left."""
    e = platine.gal_info("segsel", "em256").outputs[23]
    pin = {"NS": 7, "NAS": 13, "WIN": 23}
    assert [dict(t) for t in e.terms] == [{pin["NS"]: False, pin["NAS"]: True, pin["WIN"]: True}]


@pytest.mark.parametrize("kw", [{}, {"variante": "voll4m"}, {"variante": "em256", "ram": 128}, {"variante": "em256", "ram": 512}])
def test_the_fast_parts_also_run_at_4_mhz(kw):
    """One set of parts for both clocks: only JP401 decides."""
    d = copy.deepcopy(ROH)
    u = {n: {"wert": w, "quelle": "Z8001", "notiz": ""} for n, w in tempo.u8001(10, 250).items()}
    d["tempo"]["4"] = {"titel": "trial", "teiler": 4, "teile": d["tempo"]["8"]["teile"], "u8001": {**d["tempo"]["8"]["u8001"], **u}}
    assert negativ(rechne(d, "4", **kw)) == set()


@pytest.mark.parametrize("ref", ["U301", "U409", "U414", "U501", "U507"])
def test_each_faster_part_is_needed(ref):
    """The original part in one socket makes a check negative (U507 with U508: the same buffer type)."""
    d = copy.deepcopy(ROH)
    for r in {"U507": ("U507", "U508")}.get(ref, (ref,)):
        del d["tempo"]["8"]["teile"][r]
    assert negativ(rechne(d))


def test_fast_mapctl_only_adds_reserve():
    """U502 is not needed at 8 MHz, but the -7 grade widens the reserve of the table buffers and of the protection, and costs nothing elsewhere."""
    d = copy.deepcopy(ROH)
    del d["tempo"]["8"]["teile"]["U502"]
    slow, fast = rechne(d), rechne()
    assert negativ(slow) == set() and all(fast[i] >= slow[i] - 0.05 for i in slow)
    assert fast["Z-OVL-TAB"] > slow["Z-OVL-TAB"] + 5 and fast["Z-VIOL"] > slow["Z-VIOL"] + 10


@pytest.mark.parametrize("kw", [{}, {"variante": "voll4m"}, {"variante": "em256", "ram": 512}])
def test_other_position_of_the_clock_jumper(kw):
    """8 MHz from a 32 MHz oscillator with JP401 on 4 MHz works too; the two positions join different nets."""
    d = copy.deepcopy(ROH)
    d["tempo"]["8"]["teiler"] = 4
    a, b = rechne(d, **kw), rechne(**kw)
    assert negativ(a) == set() and a["Z-CLK-W"] > b["Z-CLK-W"] > 0


def test_10_mhz_does_not_work():
    d = copy.deepcopy(ROH)
    d["tempo"]["10"] = {"titel": "trial", "teiler": 2, "teile": d["tempo"]["8"]["teile"],
                        "u8001": {n: {"wert": w, "quelle": "Z8001", "notiz": ""} for n, w in tempo.u8001(10, 100).items()}}
    d["tempo"]["10"]["u8001"]["tdC_MRfn"] = d["tempo"]["8"]["u8001"]["tdC_MRfn"]
    res = rechne(d, "10")
    assert {"Z-SEGT", "Z-SN-SU", "Z-OVL-BD", "Z-BACK"} <= negativ(res)
    assert min(res.values()) < -8


def test_command_line():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "em1024" / "laufzeit.py"), "--tempo", "8"], capture_output=True, text=True)
    assert r.returncode == 0 and "0 negative" in r.stdout
