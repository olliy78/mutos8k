"""Load em1024mmu/schaltung/anordnung.json: where the parts stand on the sheets and how the symbols look.  Read by schaltplan.py.

The meaning of the entries is described in the "_comment" of the file.
"""
import json
import pathlib

DATEI = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "schaltung" / "anordnung.json"
_D = json.loads(DATEI.read_text(encoding="ascii"))
SHEETS, PLUG, PINS, TEXT, SYMBOLS, PINORDER = (_D[k] for k in ("SHEETS", "PLUG", "PINS", "TEXT", "SYMBOLS", "PINORDER"))


def _sides(t):
    """Pin numbers per side; default for types without entry (GALs): lower numbers left, supply top and bottom."""
    if t.name in SYMBOLS:
        return SYMBOLS[t.name]
    rest = [n for n, (_, ty) in t.pins.items() if ty != "power_in"]
    half = len(t.pins) // 2 + 1
    return {"left": [n for n in rest if int(n) < half + 1], "right": [n for n in rest if int(n) > half],
            "top": [n for n, p in t.pins.items() if p == ("VCC", "power_in")],
            "bottom": [n for n, p in t.pins.items() if p == ("GND", "power_in")]}


def gestalten(board):
    """Add the graphical data to the types and put the pins of the plugs in their order.  Returns the board."""
    for t in {p.typ.name: p.typ for p in board.parts.values()}.values():
        s = _sides(t)
        placed = [n for k in ("left", "right", "top", "bottom") for n in s.get(k, ()) if n is not None]
        if sorted(placed) != sorted(t.pins):
            wrong = sorted(set(placed) ^ set(t.pins)) or sorted({n for n in placed if placed.count(n) > 1})
            raise ValueError(f"anordnung.json, symbol {t.name}: every pin exactly once, wrong: {wrong}")
        t.shape = s.get("shape", "box")
        for k in ("left", "right", "top", "bottom"):
            setattr(t, k, [None if n is None else (n, *t.pins[n]) for n in s.get(k, ())])
    for ref, order in PINORDER.items():
        p = board.parts.get(ref)
        if p is None or set(order) - set(p.nets):
            raise ValueError(f"anordnung.json, PINORDER {ref}: unknown part or pin")
        rank = {n: i for i, n in enumerate(order)}
        p.nets = {n: p.nets[n] for n in sorted(p.nets, key=lambda n: rank.get(n, len(rank)))}
    return board
