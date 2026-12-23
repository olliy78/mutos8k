"""The rough analog estimate of the EM1024/MMU board (tools/em1024/analog.py): geometry on made-up tracks, result on the routed board."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "em1024"))
import analog  # noqa: E402

VICTIM = [("V", "F.Cu", 0.0, 0.0, 100.0, 0.0, 0.25)]


@pytest.mark.parametrize("track, mm", [
    (("A", "F.Cu", 20.0, 0.5, 80.0, 0.5, 0.25), 60),       # beside it
    (("A", "F.Cu", 150.0, 0.5, 60.0, 0.5, 0.25), 40),      # drawn backwards, runs past the end
    (("A", "B.Cu", 20.0, 0.5, 80.0, 0.5, 0.25), 0),        # other layer
    (("A", "F.Cu", 20.0, 2.0, 80.0, 2.0, 0.25), 0),        # too far away
    (("A", "F.Cu", 50.0, 0.5, 50.0, 60.0, 0.25), 0),       # across
])
def test_parallel_length(track, mm):
    assert sum(analog.kopplung(VICTIM, [track]).values()) == pytest.approx(mm)


def test_the_routed_board_has_no_strobe_with_much_crosstalk():
    erg = analog.rechne()
    assert {"NRES16", "NWRA33"} <= {e["net"] for e in erg}
    assert max(e["volt"] for e in erg) < 1.2
