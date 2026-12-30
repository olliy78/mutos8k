#!/usr/bin/env python3
"""Things the timing calculation (laufzeit.py) and the C++ generator (cpp.py) read from the circuit.  Stdlib only."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gal  # noqa: E402
import netzliste  # noqa: E402

# IDE data pins D0..D15 of the 40 pin header
IDE_D = (17, 15, 13, 11, 9, 7, 5, 3, 4, 6, 8, 10, 12, 14, 16, 18)


# The fitting variant em256 (em1024mmu/doc/em256.md): parts that stay empty, and the wires in the sockets of U502 and U504
EM256_OHNE = ([r for r in ("U502 U503 U504 U505 U506 U507 U508 U509 U510 U511 U601 U602 U603 U604 X3 X4 X5 F601 F602 JP601 BT601 "
                           "C601 C602 D601 D602 R707 D707 R709 D709 R303 R304").split()]
              + [f"R{k}" for k in range(601, 622)] + [f"C{k}" for k in (*range(736, 746), 747, 748, 749, 750)])
EM256_DRAHT = [("U502", "19", "22")] + [("U504", str(p), str(20 - p)) for p in range(2, 10)]


def bestuecke_em256(board, ram=128, jp301=None):
    """Turn a freshly read netlist model into the em256 assembly (in place, returns it).  ram = 128 (AS6C1008-55) or 512
    (AS6C4008-55); jp301 = "1-2" or "2-3", default "2-3" for 128K and "1-2" for 512K."""
    if ram not in (128, 512):
        raise netzliste.Error(f"em256: RAM must be 128 or 512, not {ram}")
    board.bruecken = [(board.parts[r].nets[p], board.parts[r].nets[q]) for r, p, q in EM256_DRAHT]
    board.jp301 = jp301 or ("2-3" if ram == 128 else "1-2")
    for ref in EM256_OHNE:
        board.parts.pop(ref)
        board.gals.pop(ref, None)
    board.variante, board.ram = "em256", ram
    if ram == 128:
        for ref in ("U302", "U303"):
            board.parts[ref].value = "AS6C1008-55PCN"
    return board


RAM4M_VALUE = "LY62W20488ML-55LLI"


def bestuecke_4m(board):
    """Turn a freshly read netlist model into the assembly with the 4 MB RAM board (in place, returns it): two 2M x 8 RAMs in the place of U302/U303.
    Address bits 19 and 20 of the RAMs come over TP301/TP302 from bits 3 and 4 of the protection table (nets PD3, PD4); MAPCTL of the variant voll4m.
    While that table is off, port B0H bits 3 and 4 set them through R303/R304 (folger)."""
    pin = {k: next(iter(board.parts[r].nets.values())) for k, r in (("A19", "TP301"), ("A20", "TP302"))}
    for ref in ("U302", "U303"):
        p = board.parts[ref]
        t = p.typ
        p.typ = netzliste.Typ(t.name, t.fp, {**t.pins, **{k: (k, "input") for k in pin}}, t.kicad, t.desc)
        p.nets.update(pin)
        p.value = RAM4M_VALUE
    board.variante, board.ram = "voll4m", 2048
    return board


def draehte(board, jp109_gekreuzt=False, teiler=4):
    """Pairs of nets joined by a 33 ohm resistor or by a jumper in its default position.  teiler: position of JP401, the clock of the
    U8001 is the oscillator divided by 4 (caps on 1-3 and 2-4) or by 2 (3-5 and 4-6)."""
    out = [(p.nets["1"], p.nets["2"]) for p in board.parts.values() if p.typ.name == "R" and p.value == "33"]
    jp301 = getattr(board, "jp301", "1-2")
    for p in board.parts.values():
        if p.typ.name in ("JP2", "JP3", "JP3S", "SJ2C") and p.value not in ("IEI-IEO", "IDE pin 20"):
            a, b = ("2", "3") if p.ref == "JP301" and jp301 == "2-3" else ("1", "2")
            out.append((p.nets[a], p.nets[b]))
    out += getattr(board, "bruecken", [])                  # wires in empty sockets
    for p in board.parts.values():
        if p.typ.name == "JP2x3":
            out += [(p.nets[a], p.nets[b]) for a, b in {4: ("13", "24"), 2: ("35", "46")}[teiler]]
        if p.typ.name == "JP2x2":
            a, b = ("3", "2") if jp109_gekreuzt else ("2", "3")
            out += [(p.nets["1"], p.nets[a]), (p.nets[b], p.nets["4"])]
    return out


def vereinige(board, jp109_gekreuzt=False, teiler=4):
    """{net name: name of the joined net}; the name kept is the first one in natural order."""
    eltern = {}

    def finde(x):
        while eltern.get(x, x) != x:
            x = eltern[x]
        return x

    for a, b in draehte(board, jp109_gekreuzt, teiler):
        x, y = finde(a), finde(b)
        if x != y:
            x, y = sorted((x, y), key=netzliste.natural)
            eltern[y] = x
    return {n: finde(n) for n in board.nets()}


def folger(board):
    """[(part, source net, target net, ohms)]: resistors that pass the level of an output on to a net other parts drive at times (R303, R304:
    SG4P, SG5P -> MA20, MA21).  Pin 1 is the source."""
    out = []
    for ref in ("R303", "R304"):
        if ref in board.parts:
            p = board.parts[ref]
            out.append((ref, p.nets["1"], p.nets["2"], float(p.value[:-1]) * 1000 if p.value.endswith("k") else float(p.value)))
    return out


def pulls(board):
    """(net, high) of every pull resistor on the board, and of the open collector lines in the computer (X1)."""
    out = list(getattr(board, "ziehen", []))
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
