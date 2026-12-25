"""The 4 MB RAM board of the EM1024 (tools/em1024/ram4m.py, em1024mmu/schaltung/ram4m.json, em1024mmu/kicad/ram4m/)."""
import copy
import math
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import platine  # noqa: E402
import netzliste  # noqa: E402
import ram4m  # noqa: E402


def test_circuit_schematic_and_board_agree():
    assert ram4m.pruefen() == []


@pytest.mark.parametrize("ref, pin, net, text", [
    ("X2", "17", "BD12", "main board U302.17"), ("U1", "6", "NCEH", "/CE"), ("U2", "9", "BD0", "DQ pins"), ("U1", "16", "MA19", "A pins"),
    ("U2", "40", "GND", "CE2"), ("U1", "7", "GND", "NC"), ("R1", "2", "+5V", "pull-down")])
def test_a_wrong_wire_is_found(ref, pin, net, text):
    d = copy.deepcopy(ram4m.lade())
    d["parts"][ref]["nets"][pin] = net
    assert any(text in f for f in ram4m.schaltung_pruefen(d))
    assert ram4m.platine_pruefen(d)


def test_a_moved_plug_is_found():
    d = copy.deepcopy(ram4m.lade())
    d["parts"]["X3"]["at"][0] += 0.1
    assert ram4m.schaltung_pruefen(d) and ram4m.platine_pruefen(d)


def test_the_simulated_assembly_has_the_same_lines():
    """platine.bestuecke_4m (simulation, timing) and the RAM board: the same nets at address, data and control of each RAM."""
    b, d = platine.bestuecke_4m(netzliste.bau()), ram4m.lade()
    for ref, u in (("U303", "U1"), ("U302", "U2")):
        assert set(b.parts[ref].nets.values()) == set(d["parts"][u]["nets"].values())


def test_no_tall_part_under_the_board():
    """The board lies about 7 mm above the main board: U408 (in a socket) and the upright capacitors at the lower edge have to stay outside."""
    d = ram4m.lade()
    e = [(x + d["origin"][0], y + d["origin"][1]) for x, y in d["outline"]]

    def innen(x, y):
        n = 0
        for (x0, y0), (x1, y1) in zip(e, e[1:] + e[:1]):
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                n += 1
        return n % 2
    # courtyards on the main board: U408, C720, C713
    for x0, y0, x1, y1 in ((102.5, 101.1, 128.6, 111.9), (90.8, 147.3, 98.0, 150.4), (83.4, 147.3, 90.6, 150.4)):
        assert not any(innen(x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * k / 20) for i in range(21) for k in range(21))
    assert all(math.dist(p, q) > 1 for p, q in zip(e, e[1:]))
    # the outline drawn on the board is this one
    t = (ram4m.ZIEL / "ram4m.kicad_pcb").read_text(encoding="utf-8")
    kante = {tuple(round(float(v), 2) for v in m) for m in re.findall(r'\(gr_line\s*\(start (\S+) (\S+)\)\s*\(end (\S+) (\S+)\)(?:(?!gr_line)[\s\S])*?"Edge\.Cuts"', t)}
    o = d["outline"]
    assert kante == {tuple(round(float(v), 2) for v in (*p, *q)) for p, q in zip(o, o[1:] + o[:1])}
