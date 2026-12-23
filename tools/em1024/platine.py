#!/usr/bin/env python3
"""Things the timing calculation (laufzeit.py) and the C++ generator (cpp.py) read from the circuit.  Stdlib only."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gal  # noqa: E402
import netzliste  # noqa: E402

# IDE data pins D0..D15 of the 40 pin header
IDE_D = (17, 15, 13, 11, 9, 7, 5, 3, 4, 6, 8, 10, 12, 14, 16, 18)


def draehte(board, jp109_gekreuzt=False):
    """Pairs of nets joined by a 33 ohm resistor or by a jumper in its default position."""
    out = [(p.nets["1"], p.nets["2"]) for p in board.parts.values() if p.typ.name == "R" and p.value == "33"]
    out += [(p.nets["1"], p.nets["2"]) for p in board.parts.values()
            if p.typ.name in ("JP2", "JP3", "JP3S") and p.value not in ("IEI-IEO", "IDE pin 20")]
    for p in board.parts.values():
        if p.typ.name == "JP2x2":
            a, b = ("3", "2") if jp109_gekreuzt else ("2", "3")
            out += [(p.nets["1"], p.nets[a]), (p.nets[b], p.nets["4"])]
    return out


def vereinige(board, jp109_gekreuzt=False):
    """{net name: name of the joined net}; the name kept is the first one in natural order."""
    eltern = {}

    def finde(x):
        while eltern.get(x, x) != x:
            x = eltern[x]
        return x

    for a, b in draehte(board, jp109_gekreuzt):
        x, y = finde(a), finde(b)
        if x != y:
            x, y = sorted((x, y), key=netzliste.natural)
            eltern[y] = x
    return {n: finde(n) for n in board.nets()}


def pulls(board):
    """(net, high) of every pull resistor on the board, and of the open collector lines in the computer (X1)."""
    out = []
    for p in board.parts.values():
        if p.typ.name == "RN9":
            out += [(p.nets[str(k)], p.nets["1"] == netzliste.VCC) for k in range(2, 10) if p.nets[str(k)]]
        elif p.typ.name == "R" and p.value != "33":
            out += [(p.nets[c], p.nets[a] == netzliste.VCC) for a, c in (("1", "2"), ("2", "1"))
                    if p.nets[a] in (netzliste.VCC, netzliste.GND)]
    x1 = board.parts["X1"]
    for pin in ("C25", "C9", "C23"):                    # /RDY, /MEMDI, /INT (TGL 37271/01)
        if x1.nets.get(pin):
            out.append((x1.nets[pin], True))
    return out


class GalAusgang:
    """One used output of a GAL, read back from the fuses.  A literal is (pin, level); registered pins feed back the flip-flop."""

    def __init__(self, pin, registered, high, oe, terms):
        self.pin, self.registered, self.high, self.oe, self.terms = pin, registered, high, oe, terms


class GalInfo:
    def __init__(self, jedec):
        self.registered = {p for p in gal.TERMS if not jedec.s1[p]}
        spalten = {c: p for p, c in gal.COLS.items()}

        def term(zeile):
            lits = {}
            for c in jedec.rows[zeile]:
                p, level = spalten[c & ~1], not c & 1
                if p in self.registered:                 # the array sees /Q: literal in terms of the flip-flop
                    level = not level
                if lits.get(p, level) != level:
                    return None                          # both polarities: constant false
                lits[p] = level
            return tuple(sorted(lits.items()))

        if len(jedec.rows[gal.ROWS - 1]) != gal.WIDTH:
            raise gal.Error("synchronous preset is not supported")
        self.ar = term(0)
        self.outputs = {}
        for p, n in gal.TERMS.items():
            oe = term(gal.FIRST[p])
            terms = [t for t in (term(gal.FIRST[p] + 1 + i) for i in range(n)) if t is not None]
            if oe is not None:
                self.outputs[p] = GalAusgang(p, p in self.registered, bool(jedec.s0[p]), oe, terms)


def gal_info(name, variante="voll"):
    """The fuses a programmer would burn for GAL source `name`, read back from the .jed text."""
    return GalInfo(gal.Jedec(gal.lade(name, variante).jedec()))
