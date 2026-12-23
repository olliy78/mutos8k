"""EM1024/MMU: the routed board and the circuit belong together.  Reads the files directly, KiCad is not needed."""
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import gal  # noqa: E402
import laufzeit  # noqa: E402
import netzliste  # noqa: E402
import tausch  # noqa: E402

LAYOUT = ROOT / "em1024mmu" / "kicad" / "layout170"
NUR_PLATINE = {"W401": {"+5V"}}                         # wire bridge: on the board only, both ends on this net


def loetaugen(path):
    """{ref: {pad: net or None}} of a .kicad_pcb."""
    out = {}
    for block in re.split(r"\n\t\(footprint ", path.read_text(encoding="utf-8"))[1:]:
        block = block.split("\n\t)\n")[0]
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
        pads = out.setdefault(ref, {})
        for p in re.split(r"\n\t\t\(pad ", block)[1:]:
            nr, net = re.match(r'"([^"]*)"', p)[1], re.search(r'\(net \d+ "([^"]*)"\)', p.split("\n\t\t)")[0])
            if nr:
                pads[nr] = net and net[1] or None
    return out


@pytest.mark.parametrize("name", ["em1024.kicad_pcb", "em1024_versorgung.kicad_pcb"])
def test_every_pad_has_the_net_of_the_circuit(name):
    """The rule check of KiCad does not see a pad without a net; 16 tied inputs were lost that way."""
    pads, parts = loetaugen(LAYOUT / name), netzliste.bau().parts
    for ref in set(pads) - set(parts):
        assert set(pads.pop(ref).values()) == NUR_PLATINE[ref]
    assert set(pads) == set(parts)
    wrong = [(r, n, pads[r].get(n), v) for r, p in parts.items() for n, v in p.nets.items() if pads[r].get(n) != v]
    assert wrong == []


def test_the_circuit_has_the_pins_of_the_placement():
    assert tausch.berechne(json.loads((LAYOUT / "anordnung.json").read_text()))[2] == {}


def test_without_an_exchange_the_netlist_stays_byte_for_byte():
    text, sources, now = tausch.berechne({"pins": {}})
    assert text == netzliste.NETZ.read_text(encoding="ascii") and not sources and not now


def test_an_exchange_and_its_reverse_give_the_circuit_back(tmp_path, monkeypatch):
    """Two GAL inputs, two outputs and a RAM address: forward, read back, backward."""
    board = netzliste.bau()
    pairs = [("U410", "2", "3"), ("U410", "17", "23"), ("U302", "12", "11")]
    pins = {}
    for r, a, b in pairs:
        n = board.parts[r].nets
        pins.setdefault(r, {}).update({a: n[b], b: n[a]})
    for f in gal.GAL.glob("*.pld"):
        (tmp_path / f.name).write_text(f.read_text(encoding="ascii"), encoding="ascii")
    net = tmp_path / "x.net"
    text, src, now = tausch.berechne({"pins": pins})
    assert set(src) == {"mode", "mode_diag"} and set(now) == {"U410", "U302"}
    monkeypatch.setattr(gal, "GAL", tmp_path)
    monkeypatch.setattr(netzliste, "NETZ", net)
    net.write_text(text, encoding="ascii")
    for n, t in src.items():
        (tmp_path / f"{n}.pld").write_text(t, encoding="ascii")
    new = netzliste.bau()                               # checks the GAL pins against the sources
    assert all(new.parts[r].nets[k] == v for r, ch in pins.items() for k, v in ch.items())
    back, src, _ = tausch.berechne({"pins": {r: {k: board.parts[r].nets[k] for k in ch} for r, ch in pins.items()}})
    net.write_text(back, encoding="ascii")
    for n, t in src.items():
        (tmp_path / f"{n}.pld").write_text(t, encoding="ascii")
    assert {r: p.nets for r, p in netzliste.bau().parts.items()} == {r: p.nets for r, p in board.parts.items()}


def test_timing_holds_with_the_real_length_of_the_traces():
    mm = json.loads((LAYOUT / "leitungen.json").read_text())
    flat, real = laufzeit.rechne(), laufzeit.rechne(leitungen=mm)
    assert not [e.id for e in real if e.reserve < 0]
    assert any(r.reserve < f.reserve for f, r in zip(flat, real))
