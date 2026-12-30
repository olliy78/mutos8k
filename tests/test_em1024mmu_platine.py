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
import platine  # noqa: E402
import tausch  # noqa: E402

LAYOUT = ROOT / "em1024mmu" / "kicad" / "layout170"
NUR_PLATINE = {"W401": {"+5V"}}      # wire bridges: on the board only, both ends on this net


def loetaugen(path):
    """{ref: {pad: net or None}} of a .kicad_pcb (KiCad 9 numbers the nets, KiCad 10 only names them)."""
    out = {}
    for block in re.split(r"\n\t\(footprint ", path.read_text(encoding="utf-8"))[1:]:
        block = block.split("\n\t)\n")[0]
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
        pads = out.setdefault(ref, {})
        for p in re.split(r"\n\t\t\(pad ", block)[1:]:
            nr, net = re.match(r'"([^"]*)"', p)[1], re.search(r'\(net (?:\d+ )?"([^"]*)"\)', p.split("\n\t\t)")[0])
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


@pytest.mark.parametrize("ram", (128, 512))
def test_timing_of_the_em256_with_wires_in_two_sockets(ram):
    """em256: wires in the sockets, GALs of the variant, its RAM; the unmapped cycles of the U8001 get earlier, none gets negative."""
    mm = json.loads((LAYOUT / "leitungen.json").read_text())
    full = {e.id: e.reserve for e in laufzeit.rechne(leitungen=mm)}
    em = {e.id: e for e in laufzeit.rechne(leitungen=mm, variante="em256", ram=ram)}
    assert not [i for i, e in em.items() if e.reserve < 0]
    assert set(em) - set(full) == {"Z-SG-OE", "Z-SG-HOLD"}
    assert set(full) - set(em) == {i for i in full if i.startswith(("Z-TAB", "I-"))} | {"Z-RD-MAP", "Z-VIOL", "Z-VIOL-E", "Z-VIOL-H", "Z-SEGT", "Z-FAULT",
                                                                                       "Z-SPW", "Z-OVL-TAB"}
    assert all(em[i].reserve >= full[i] for i in ("Z-RD", "Z-RD-DS", "Z-WR-ADR", "Z-PROT-CE"))
    assert em["Z-RD"].reserve > full["Z-RD"] + 10
    assert em["Z-SG-OE"].reserve > 10
    # the way of the enable is found: status -> STATUS -> MEMC -> output enable of SEGSEL -> pin
    assert [(ref, kind) for _, ref, kind, _ in em["Z-SG-OE"].teile] == [("U409", "pd"), ("U501", "ea")]


def test_the_em256_ram_has_its_own_data_and_a_late_enable_of_the_segment_bits_is_found():
    board = platine.bestuecke_em256(netzliste.bau(), 128)
    d = laufzeit.lade()
    assert d.teil(board.parts["U302"])[0] == "AS6C1008-55"
    assert d.teil(platine.bestuecke_em256(netzliste.bau(), 512).parts["U302"])[0] == "AS6C4008-55"
    d.parts["ATF22V10C-15"]["ea"]["max"] = 40
    slow = {e.id: e for e in laufzeit.rechne(d, board, variante="em256")}
    assert slow["Z-SG-OE"].urteil == "NEGATIVE"


def drucktexte(path):
    """{side: [text]} of the printed texts, and of the references that are still printed by KiCad itself."""
    text, out = path.read_text(encoding="utf-8"), {"F.SilkS": [], "B.SilkS": [], "B.Cu": [], "B.Mask": []}
    for m in re.finditer(r'\((?:fp_text user|gr_text) "((?:[^"\\]|\\.)*)"(.*?)\n\t+\(uuid', text, re.S):
        side = re.search(r'\(layer "([^"]+)"', m[2])
        if side and side[1] in out:
            out[side[1]].append(m[1].replace("\\n", " "))
    return out


def test_the_silkscreen_names_every_part_and_the_board():
    d = json.loads((ROOT / "em1024mmu" / "schaltung" / "druck.json").read_text(encoding="utf-8"))
    parts, t = netzliste.bau().parts, drucktexte(LAYOUT / "em1024_versorgung.kicad_pcb")
    assert set(d["namen"]) | set(d["beide"]) | set(d["stifte"]) <= set(parts)
    for r in [*parts, *NUR_PLATINE]:
        want = " ".join([r, *filter(None, [d["beide"].get(r) or d["namen"].get(r)])])
        assert t["B.SilkS"].count(want) == 1, want
    for r, words in d["beide"].items():
        assert words in t["F.SilkS"], r
    for r, p in parts.items():
        assert r in d["beide"] or r in d["vorn"] or p.value in t["F.SilkS"], r
    assert all(d["platine"] in t[side] for side in ("F.SilkS", "B.Cu", "B.Mask")) and d["platine"] not in t["B.SilkS"]
    lines = [z for q in d["felder"] for z in q["zeilen"]]
    # one table only since X11: its solder joints lie where the table under X1 stood.  Test points, JP401 (4 MHz, 8 MHz) and JP601 are named at their pins.
    assert sorted(z[0] for z in lines) == sorted(r for r in parts if r.startswith("JP") and r not in ("JP110", "JP111", "JP401", "JP601"))
    assert all(word in t["B.SilkS"] for z in lines for word in z if word)
    for side in (t["F.SilkS"], t["B.SilkS"]):
        assert side.count("GND") >= 2 and "+5V" in side and "+12V" in side      # pins of X4


# holder: plus pins, distance to minus, pin width x thickness, tolerance of the distance (drawings of the makers, 2026-12-25; mm)
HALTER = {
    "Keystone 103/106": (1, 20.5, 1.27, 0.5, 0.0),              # no tolerance given, "at tip"
    "Keystone 1066": (1, 20.0, 0.58, 0.4, 0.0),
    "Goobay 56617, Reichelt KZH 20-1": (1, 20.5, 0.7, 0.5, 0.0),   # thickness assumed
    "MPD BH32T-C": (1, 20.0, 0.64, 0.6, 0.1),
    "Takachi BCR20H5": (1, 20.5, 0.7, 0.25, 0.3),
    "Renata HU2032-LF": (2, 27.2, 0.7, 0.3, 0.3),
    "MPD BU2032-1-G": (2, 26.9, 0.7, 0.3, 0.0),                 # pin as Renata (assumed), general tolerance 0.5 not counted
    "Renata HU1632-LF (CR1632)": (2, 23.0, 0.7, 0.3, 0.3),
    "MPD BU1632-JJ-1-G (CR1632)": (2, 23.0, 0.7, 0.3, 0.0),
}


def halterloecher(path):
    """[(plus?, shape, along, across, pad, drill)] of BT601 in its own axes."""
    block = next(b for b in re.split(r"\n\t\(footprint ", path.read_text(encoding="utf-8")) if '"Reference" "BT601"' in b).split("\n\t)\n")[0]
    out = []
    for p in re.split(r"\n\t\t\(pad ", block)[1:]:
        m = re.match(r'"(\d)" thru_hole (\w+)\s*\(at ([-\d.]+) ([-\d.]+)', p)
        size, drill = re.search(r"\(size ([\d.]+) ([\d.]+)\)", p), re.search(r"\(drill ([\d.]+)\)", p)
        assert ('"VBAT"' in p) == (m[1] == "1") and ('"GND"' in p) == (m[1] == "2")
        out.append((m[1] == "1", m[2], float(m[3]), float(m[4]), float(size[1]), float(drill[1])))
    return out


@pytest.mark.parametrize("halter", HALTER)
@pytest.mark.parametrize("name", ["em1024.kicad_pcb", "em1024_versorgung.kicad_pcb"])
def test_the_coin_cell_holders_fit_the_holes(name, halter):
    """The holder may move along its axis; every pin (rectangle) must stay inside its hole."""
    n, weite, breite, dicke, tol = HALTER[halter]
    loch = halterloecher(LAYOUT / name)
    plus = [q for q in loch if q[0] and (abs(q[3]) > 1) == (n == 2)]
    assert len(plus) == n and sorted(q[3] for q in plus) == ([0] if n == 1 else [-1.27, 1.27])

    def spiel(q):                                        # the pin centre may be off this far along the axis
        r = q[5] / 2
        assert r > breite / 2, halter
        return (r * r - breite * breite / 4) ** .5 - dicke / 2
    minus = [q for q in loch if not q[0]]
    assert any(abs(q[2] - plus[0][2] - weite) + tol / 2 <= spiel(plus[0]) + spiel(q) for q in minus), halter


@pytest.mark.parametrize("name", ["em1024.kicad_pcb", "em1024_versorgung.kicad_pcb"])
def test_plus_pads_are_square_and_minus_pads_round(name):
    loch = halterloecher(LAYOUT / name)
    assert [q[1] for q in loch if q[0]] == ["rect"] * 3 and [q[1] for q in loch if not q[0]] == ["circle"] * 2
    assert all((q[4] - q[5]) / 2 >= .3 for q in loch)
