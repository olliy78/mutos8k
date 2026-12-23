"""EM1024/MMU: production data (Gerber, drill) against the circuit.  Needs KiCad (kicad-cli or the flatpak)."""
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import fertigung  # noqa: E402


@pytest.fixture(scope="module")
def gerber(tmp_path_factory):
    if not fertigung.kicad_cli():
        pytest.skip("KiCad missing")
    (ROOT / "out").mkdir(exist_ok=True)
    ziel = ROOT / "out" / "test_em1024mmu_fertigung"        # the flatpak does not see /tmp
    yield fertigung.exportiere(ziel)
    shutil.rmtree(ziel)


def test_exported_files_match_the_circuit(gerber):
    fehler, text = fertigung.pruefe(gerber)
    assert fehler == [] and "board 215 x 170 mm" in text


@pytest.mark.parametrize("muster, alt, neu", [
    ("*-F_Cu.gtl", "%TO.N,GND*%", "%TO.N,+5V*%"),
    ("*-B_Cu.gbl", "%TO.P,JP301,3*%", "%TO.P,JP301,9*%"),
    ("*-PTH.drl", "\nG05\nT1\n", "\nG05\nT1\nX100.0Y-100.0\n"),
])
def test_spoiled_files_are_noticed(gerber, tmp_path, muster, alt, neu):
    g = tmp_path / "g"
    shutil.copytree(gerber, g)
    f = next(g.glob(muster))
    text = f.read_text()
    assert alt in text
    f.write_text(text.replace(alt, neu, 1))
    assert fertigung.pruefe(g)[0]
