"""Static timing of the EM1024/MMU board (tools/em1024/laufzeit.py, data em1024mmu/schaltung/laufzeiten.json)."""
import copy
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import laufzeit  # noqa: E402

TEXT = laufzeit.DATEN.read_text(encoding="ascii")


def daten(change=None):
    d = copy.deepcopy(json.loads(TEXT))
    if change:
        change(d)
    return laufzeit.Daten(d)


@pytest.fixture(scope="module")
def ergebnisse():
    return {e.id: e for e in laufzeit.rechne(daten())}


# worked out by hand from the netlist and the data sheet values (no load derating on these short nets unless noted)
@pytest.mark.parametrize("ident, arrive, need, kette", [
    # CLK rising -> U404 flip-flop 2 -> /WAIT: 8.6; CLK falling is at 125, less the edge difference of the divider, set-up 50.
    # Difference: 6.1 + load (6 pins of 8 pF, 2 jumper pins of 3 pF, trace 20 pF, less 50 pF) 24 pF x 0.1 = 8.5
    ("Z-WAIT", 8.6, 66.5, ["U404"]),
    # /AS rising -> inverter U204 (AHCT240: 9.5 + load) -> LE of the address latch, hold 5; address stays 70 + 1
    ("Z-AS-HOLD", 14.5, 71.0, ["U204"]),
    # /DS rising -> STATUS GAL 15 -> mapper register clock; data stays 75 + 1
    ("Z-SPW", 15.0, 76.0, ["U409"]),
    # CLK falling in T2 (375) + 6.1 between the outputs of the divider -> request flip-flop 8.6 (+ load 1.0); SEGT set-up 70 before T3 (500)
    ("Z-SEGT", 390.7, 430.0, ["U509"]),
    # /DS rising -> RAMCTL 15 -> /OE, tOHZ 20; the CPU drives AD again after 80, + 1 buffer
    ("Z-OVL-BD", 35.0, 81.0, ["U301"]),
    # /RD rising -> PIO off after 170 (wired directly); next data at T1 falling: 407 - 180, + 1 buffer
    ("K-OVL-PIO", 170.0, 228.0, []),
    # address -> page latch 12 -> attribute SRAM 15 -> KCTL (-10) 10; standard: 95 - 30
    ("K-MEMDI", 37.0, 65.0, ["U202", "U203", "U102"]),
])
def test_hand_calculated_paths(ergebnisse, ident, arrive, need, kette):
    e = ergebnisse[ident]
    assert e.arrive == pytest.approx(arrive, abs=0.25)
    assert e.need == pytest.approx(need, abs=0.05)
    assert [ref for _, ref, _, _ in e.teile] == kette


def test_every_check_has_a_result_and_names_its_path(ergebnisse):
    assert len(ergebnisse) >= 45
    for e in ergebnisse.values():
        assert e.reserve == pytest.approx(e.need - e.arrive) and e.weg and e.grund
    for ident in ("Z-RD-MAP", "Z-PROT", "Z-VIOL", "Z-WAIT", "Z-VI", "K-RD", "K-WR-DW", "K-IO-RD", "K-INTA", "I-RD", "I-WR-DH", "I-RTC-RD"):
        assert ident in ergebnisse


def test_the_io_read_passes_three_gals_before_the_data_driver_turns():
    d = daten()
    b = laufzeit.Board(d)
    t, weg, _ = b.suche({b.net("U102", "NRD"): 0}, [b.net("U102", "DIR11")],
                        {"NIORQ": False, "NM1": True, "NGIDERD": True, "NIEI": True})
    assert [ref for _, ref, _, _ in weg] == ["U102", "U101", "U102"] and t == pytest.approx(35, abs=1)


@pytest.mark.parametrize("change, message", [
    (lambda d: d["bauteile"].pop("74HCT573"), "no timing data for type 74x573"),
    (lambda d: d["bauteile"]["74ACT74"].pop("co"), "value co"),
    (lambda d: d["bus"]["u8001"].pop("tsSEGT"), "u8001.tsSEGT"),
    (lambda d: d["bauteile"]["74ABT245"]["pd"].update(quelle="guess"), "unknown source"),
])
def test_missing_data_is_an_error(change, message):
    with pytest.raises(laufzeit.Error, match=message):
        laufzeit.rechne(daten(change))


def test_a_slower_part_turns_a_reserve_negative(ergebnisse):
    assert ergebnisse["Z-VIOL"].reserve > 0
    slow = {e.id: e for e in laufzeit.rechne(daten(lambda d: d["bauteile"]["ATF22V10C-15"]["pd"].update(max=150)))}
    assert slow["Z-VIOL"].reserve < 0 and slow["Z-VIOL"].urteil == "NEGATIVE"
    assert slow["Z-VIOL"].reserve <= ergebnisse["Z-VIOL"].reserve - 35


def test_no_check_is_negative(ergebnisse):
    assert not [i for i, e in ergebnisse.items() if e.reserve < 0]


def test_the_page_latch_must_be_a_fast_type():
    """With a 74HCT573 as U202 /MEMDI comes later than the bus standard allows."""
    d = daten()
    b = laufzeit.netzliste.bau()
    b.parts["U202"].value = "74HCT573"
    assert next(e for e in laufzeit.rechne(d, b) if e.id == "K-MEMDI").urteil == "NEGATIVE"


def test_the_table_buffers_are_74hct245():
    """U507/U508: slower edges than the 74ABT245 on purpose (long ground paths); only the table window pays for it."""
    def rechne(typ):
        b = laufzeit.netzliste.bau()
        assert {b.parts[ref].value for ref in ("U507", "U508")} == {"74HCT245"}
        for ref in ("U507", "U508"):
            b.parts[ref].value = typ
        return {e.id: e for e in laufzeit.rechne(daten(), b)}
    abt, hct = rechne("74ABT245"), rechne("74HCT245")
    assert min(e.reserve for i, e in hct.items() if i != "Z-VIOL-H") > 4          # Z-SN-SU 4.8, only if the segment mode is not 2
    assert {i for i in abt if abs(abt[i].reserve - hct[i].reserve) > 0.05} == {"Z-TAB-RD", "Z-TAB-RD-DS", "Z-TAB-WR-DW", "Z-OVL-TAB"}


def test_a_driver_that_stays_on_until_new_data_arrives_is_found():
    slow = {e.id: e for e in laufzeit.rechne(daten(lambda d: (d["bauteile"]["UA855D"]["rdz"].update(max=230),
                                                              d["bauteile"]["AS6C4008-55"]["ohz"].update(max=70))))}
    assert slow["K-OVL-PIO"].urteil == slow["Z-OVL-BD"].urteil == "NEGATIVE"


def test_the_pio_values_hold_for_the_load_of_its_own_data_sheet():
    """U855D: CL = 100 pF, all others 50 pF.  With 50 pF for the PIO a loaded net costs up to 5 ns more."""
    mm = {"KD0": 1000.0}
    good = {e.id: e for e in laufzeit.rechne(daten(), leitungen=mm)}["K-INTA"]
    bad = {e.id: e for e in laufzeit.rechne(daten(lambda d: d["quellen"]["PIO"].pop("pf")), leitungen=mm)}["K-INTA"]
    assert bad.arrive - good.arrive == pytest.approx(5.0)


def test_assumptions_are_listed():
    namen = {(g, n) for g, n, _, _ in daten().annahmen()}
    assert {("RTC72421", "ar"), ("bus.last", "pf_je_pin"), ("bus.last", "pf_leiter")} <= namen
    assert not any(g == "bus.bus880" for g, _ in namen)          # the U880 side comes from the bus standard


def test_4m_board_in_time():
    """LY62W20488 in the place of the RAMs, two more address wires from the protection table: nothing negative, and the wires are looked at."""
    base = {e.id: e for e in laufzeit.rechne(daten(), variante="voll4m")}
    assert not [e.id for e in base.values() if e.urteil == "NEGATIVE"]
    mm = json.loads((ROOT / "em1024mmu/kicad/layout170/leitungen.json").read_text())
    real = {e.id: e for e in laufzeit.rechne(daten(), variante="voll4m", leitungen=mm)}["K-MA20"]
    assert base["K-MA20"].reserve > 0 and real.reserve > 15 and "rc" in real.weg     # resistor R304 against the load of MA21; flat and with the real tracks
    long = {"PD4": 5000.0}
    slow = {e.id: e for e in laufzeit.rechne(daten(), variante="voll4m", leitungen=long)}
    std = {e.id: e for e in laufzeit.rechne(daten(), leitungen=long)}
    for ident in ("Z-RD-MAP", "Z-WR-ADR"):
        assert slow[ident].arrive > std[ident].arrive + 20 and "PD4" in slow[ident].weg, ident


def test_command_line():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/em1024/laufzeit.py")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert "Z-RD" in r.stdout and "checks," in r.stdout
