"""The C++ net model of the EM1024/MMU board in the emulator (core/cards/em_netz): generated files up to date, and equal
to the Python board simulation.  Skips without the emulator.  The complete proof (all board tests and more random
cycles) is `tools/em1024/gleich.py pruefen`, the error injection `gleich.py fehler`."""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
sys.path.insert(0, str(ROOT / "tools"))
import cpp  # noqa: E402
import emu  # noqa: E402
import netzliste  # noqa: E402

# nets no part of the model drives: supply behind fuse, diode or jumper, LED anodes, open chain outputs
OHNE_PEGEL = {"IDE20", "IDE5V", "IDE12V", "P12V", "VBAT", "VRTC", "LED_MMU", "LED_TEST", "LED_CASE", "NDASP", "X1_NBAO", "X2_NIEO1"}

ohne_emulator = pytest.mark.skipif(emu.fehlt() or not (cpp.standardziel() or pathlib.Path("-")).is_dir(),
                                   reason="emulator with core/cards/em_netz not available")


@ohne_emulator
def test_generated_files_are_up_to_date():
    for name, text in zip(cpp.DATEIEN, cpp.erzeuge()):
        assert (cpp.standardziel() / name).read_text(encoding="ascii") == text, f"{name}: run tools/em1024/cpp.py"


def test_every_part_needs_a_model():
    b = netzliste.bau()
    b.parts["U103"].typ = netzliste.Typ("74x999", "x", {})
    with pytest.raises(netzliste.Error, match="U103: no C\\+\\+ model for part type 74x999"):
        cpp.erzeuge(b)


def test_the_generated_model_follows_the_netlist():
    b = netzliste.bau()
    p = b.parts["U103"]
    p.nets["2"], p.nets["3"] = p.nets["3"], p.nets["2"]
    assert cpp.erzeuge(b)[1] != cpp.erzeuge()[1]


@ohne_emulator
def test_net_model_of_the_em256_equals_the_python_board_simulation(tmp_path):
    import gleich
    datei = tmp_path / "reize.txt"
    gleich.aufzeichnen(datei, nur=["test_em256", "zufall_em256"], anzahl=100)
    platinen = [z for z in datei.read_text(encoding="ascii").splitlines() if z.startswith("B ")]
    assert sorted(set(platinen)) == ["B 0 0 1 0", "B 0 0 1 1"]
    gut, zahlen, meldungen = gleich.nachspielen(gleich.werkzeug(), datei)
    assert gut, meldungen
    assert zahlen["verglichen"] > 1_000_000


@ohne_emulator
def test_net_model_equals_the_python_board_simulation(tmp_path):
    import gleich                                            # imports the board tests (slow to run, not to import)
    datei = tmp_path / "reize.txt"
    gleich.aufzeichnen(datei, nur=["test_latch_b0", "test_mode_switch", "test_status_vector_and_interrupts",
                                   "test_fault_word", "test_gide_and_rtc", "zufall"], anzahl=100)
    gut, zahlen, meldungen = gleich.nachspielen(gleich.werkzeug(), datei)
    assert gut, meldungen
    assert zahlen["verglichen"] > 1_000_000
    nie = next((m.split()[1:] for m in meldungen if m.startswith("nie_verglichen:")), [])
    assert len(nie) == zahlen["netze_nie_verglichen"] and set(nie) <= OHNE_PEGEL
