"""EM1024/MMU: the exchange rules of the placement search.  Exchanged pins must never change the function of the board."""
import json
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "em1024"))
import bestueckung  # noqa: E402
import gal  # noqa: E402
import netzliste  # noqa: E402

BOARD = netzliste.bau()
GROUPS = bestueckung.gruppen(BOARD)


def test_every_pin_is_in_one_group_only():
    pins = [q for _, slots in GROUPS for _, _, ps in slots for q in ps]
    assert len(pins) == len(set(pins))


def test_only_pins_of_the_same_kind_are_exchanged():
    """In every position of a slot the pins have the same type, and the same name apart from numbers."""
    for text, slots in GROUPS:
        if text.startswith("GAL_"):
            continue
        for ps in zip(*(s[2] for s in slots)):
            kinds = {(BOARD.parts[r].typ.name, re.sub(r"\d", "", BOARD.parts[r].typ.pins[n][0]), BOARD.parts[r].typ.pins[n][1]) for r, n in ps}
            assert len(kinds) == 1, text


def test_control_and_supply_pins_stay():
    pins = {q for _, slots in GROUPS for _, _, ps in slots for q in ps}
    fixed = {"/OE", "/1OE", "/2OE", "DIR", "LE", "CLK", "/MR", "/CE", "/WE", "A14/NC", "A13/CS2", "COM", "VCC", "GND"}
    assert not [(r, n) for r, n in pins if BOARD.parts[r].typ.pins[n][0] in fixed and r not in BOARD.gals]
    for r in BOARD.gals:
        assert not {(r, "12"), (r, "24")} & pins


def test_channels_of_two_parts_are_exchanged_only_with_equal_control_nets():
    for text, slots in GROUPS:
        parts = {r for _, _, ps in slots for r, _ in ps}
        if len(parts) > 1 and not text.startswith(("RN9", "74x24")) or text.startswith("74x245"):
            ctl = {tuple(v for n, v in BOARD.parts[r].nets.items() if not re.fullmatch(r"[ABDQ]\d", BOARD.parts[r].typ.pins[n][0])) for r in parts}
            assert len(ctl) == 1, text


@pytest.mark.parametrize("ref", sorted(BOARD.gals))
def test_gal_outputs_fit_and_the_clock_pin_stays(ref):
    g = gal.lade(BOARD.gals[ref])
    out = next(s for t, s in GROUPS if t.endswith(f"{ref} output"))
    assert all(need <= cap == gal.TERMS[int(ps[0][1])] for need, cap, ps in out)
    if any(k == "R" for k, _, _ in g.out.values()):
        assert (ref, "1") not in {ps[0] for t, s in GROUPS if t.endswith(f"{ref} input") for _, _, ps in s}


def test_every_ic_has_its_capacitors():
    caps = bestueckung.abblock(BOARD)
    assert all(len(c) == (2 if BOARD.parts[r].typ.name in ("AS6C4008", "Z8001") else 1) for r, c in caps.items())
    assert sum(map(len, caps.values())) == 50


def test_silent_gal_outputs_move_to_an_open_pin_with_enough_terms():
    """MODE has five registers without a wire; a wired output that takes the place of one must not leave it without terms."""
    board = netzliste.bau()
    slots = next(s for t, s in GROUPS if t.endswith("U410 output"))
    old = {"U410": dict(board.parts["U410"].nets)}
    nets = board.parts["U410"].nets
    name = {n: k for k, n in enumerate(gal.lade("mode").pins, 1)}

    def tausche(a, b):
        nets[a], nets[b] = nets[b], nets[a]
    wait, cnt = str(name["NWAITD"]), str(name["CNT"])
    tausche(wait, cnt)                                  # 1 term and 2 terms
    new = bestueckung.mitgenommen(slots, old, board)
    assert sorted(n for n, _, _ in new) == sorted(n for n, _, _ in slots) and all(n <= c for n, c, _ in new)
    tausche(wait, cnt)
    tausche(str(name["NNVI"]), next(p for p in ("14", "23") if nets[p] and p != str(name["NNVI"])))      # NNVI needs 9 terms, these pins have 8
    with pytest.raises(netzliste.Error, match="do not fit"):
        bestueckung.mitgenommen(slots, old, board)


@pytest.mark.parametrize("name", bestueckung.GROUPS)
def test_groups_name_every_part_once(name):
    refs = [w.lstrip("-=") for g in bestueckung.GROUPS[name] for w in g.split() if w[0] != "@"]
    assert len(refs) == len(set(refs)) and set(refs) <= set(BOARD.parts)


def test_soft_groups_name_known_parts():
    assert {w.lstrip("@") for g in bestueckung.SOFT for w in g.split()} <= set(BOARD.parts)


def test_open_ends_take_room_from_their_cell_and_its_neighbours():
    drc = {"unconnected_items": [{"items": [{"description": "PTH pad 1 [A] of U1", "pos": {"x": 5.0, "y": 25.0}},
                                            {"description": "Zone [GND] on F.Cu", "pos": {"x": 100.0, "y": 100.0}}]}]}
    room = {int(z.split()[1]): float(z.split()[2]) for z in bestueckung.raum(drc, 200, 20)}
    assert room == {c: 70.0 if c == 44 else 80.0 for c in (22, 23, 44, 45, 66, 67)}


def test_rear_parts_stand_out_but_their_pads_stay_on_the_board():
    """Pad row nearest to the edge: 2.54 mm behind pin 1 for the two rows of X3, pin 1 itself for the others.  0.5 mm copper to edge, pads up to 1.8 mm wide."""
    near = {r: y - (2.54 if r == "X3" else 0.0) for r, (_, y) in bestueckung.REAR_Y.items()}
    assert all(y >= 0.5 + 0.9 for y in near.values())


def test_tied_inputs_keep_their_level_when_they_are_exchanged():
    """The search knows supply pins only as "no net"; 16 inputs of the first 170 mm board were left open that way."""
    board = netzliste.bau()
    slots = [ps for t, s in GROUPS if t.startswith("74x574") for _, _, ps in s if ps[0][0] == "U511"]
    tied = next(ps for ps in slots if board.parts["U511"].nets[ps[0][1]] == "+5V")
    other = next(ps for ps in slots if board.parts["U511"].nets[ps[0][1]] not in bestueckung.POWER)
    old = {r: dict(p.nets) for r, p in board.parts.items()}
    bare = {"U511": {}}
    for (_, x), (_, y) in zip(tied, other):             # as the search writes it: the level is lost
        bare["U511"][x], bare["U511"][y] = (None if old["U511"][k] in bestueckung.POWER else old["U511"][k] for k in (y, x))
    full = bestueckung.vollstaendig(bare, board)["U511"]
    assert full[other[0][1]] == "+5V" and full[tied[0][1]] == old["U511"][other[0][1]]


@pytest.mark.parametrize("layout", ["layout170", "layout200"])
def test_a_placement_leaves_no_input_open(layout):
    board, best = netzliste.bau(), json.loads((bestueckung.KICAD / layout / "anordnung.json").read_text())
    before = {(r, n) for r, p in board.parts.items() for n, (_, ty) in p.typ.pins.items() if ty == "input" and p.nets[n] is None}
    for r, ch in best["pins"].items():
        board.parts[r].nets.update(ch)
    assert {(r, n) for r, p in board.parts.items() for n, (_, ty) in p.typ.pins.items() if ty == "input" and p.nets[n] is None and r[0] == "U"} == before
