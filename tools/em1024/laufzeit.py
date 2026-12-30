#!/usr/bin/env python3
"""Static timing of the EM1024/MMU board: worst case of the critical paths against the bus cycles.  Stdlib only.

  laufzeit.py [tabelle] [--daten FILE] [--pfade] [--leitungen FILE]   table of all checks; --pfade lists every path part by part
  laufzeit.py annahmen [--daten FILE]              all values that have no data sheet value of the fitted part
  laufzeit.py --tempo 8                            the U8001 side at 8 MHz with its faster parts (em1024mmu/doc/takt8.md); with any variant
  laufzeit.py --variante voll4m                    with the 4 MB RAM board (em1024mmu/doc/ram4m.md)
  laufzeit.py --variante em256 [--ram 128|512]     the fitting variant em256 (wires in U502/U504, GALs of that variant,
                                                   2 x 128K or 512K RAM); checks of parts that are not fitted are left out

Data: em1024mmu/schaltung/laufzeiten.json.  The paths are searched in the netlist and in the fuse maps of the GALs;
typed in here are only the bus cycles: who changes which signal when, which pins must be stable when, and the levels
that are fixed during such a cycle (they cut false paths).  Times are in ns.

Bus side: U8001 = data sheet of the CPU; U880 = bus standard TGL 37271/01 table 10, valid at the plug X1 of any K1520 computer.

A check has two sides: ARRIVE (latest moment something settles) and NEED (moment it must be there); reserve = NEED - ARRIVE.
Every output gets a load derating from the number of pins on its net (see "last" in the data file); a source with "pf" gives its values for that load.
With --leitungen (net lengths of a routed board, layout/laengen.py) the flat 20 pF of a trace give way to its real length: capacitance per mm,
and the signal needs its time along the whole net (upper bound: a branched net is shorter from pin to pin).
A path passes a memory, latch or register only once (a 74x245 twice: out and back) and no transparent latch after a memory.
"""
import argparse
import fnmatch
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import netzliste  # noqa: E402
import platine  # noqa: E402

DATEN = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "schaltung" / "laufzeiten.json"
KNAPP = 10.0                        # a reserve below this is reported as small
PASSIV = ("C", "CP", "R", "RN9", "F", "PWR4", "HDR2", "D", "LED", "EFS58", "DIN64B", "SJ2C", "SJ2O", "Z8001", "TP", "RAMPIN", "BAT", "OSC14")
SRAM = ("AS6C4008", "SRAM28")
# how often one path may pass a part (all others: as often as the nets differ); a path never repeats a net
ONCE = {"74x245": 2, "74x573": 1, "74x574": 1, "74x273": 1, "AS6C4008": 1, "SRAM28": 1, "74HCT646": 1, "U855": 1, "RTC72421": 1}
QUELLE_ANNAHME = "ANNAHME"


class Error(Exception):
    pass


class Daten:
    def __init__(self, data, tempo=None):
        """tempo: name of an entry of "tempo" (other CPU, clock and part types), None = the board at 4 MHz."""
        self.q, self.parts, self.bus = data["quellen"], data["bauteile"], dict(data["bus"])
        if tempo is not None and str(tempo) not in data.get("tempo", {}):
            raise Error(f"no data for tempo {tempo}")
        t = data["tempo"][str(tempo)] if tempo is not None else {"teile": {}, "teiler": 4, "u8001": self.bus["u8001"]}
        self.tempo, self.tausch, self.bus["u8001"] = tempo, t["teile"], t["u8001"]      # tausch: {ref: other part type}
        self.teiler = t["teiler"]                         # position of JP401: clock = oscillator / teiler
        for gruppe in (*self.parts.items(), *((f"bus.{k}", v) for k, v in self.bus.items())):
            for name, w in gruppe[1].items():
                if w.get("quelle") not in self.q and w.get("quelle") != QUELLE_ANNAHME:
                    raise Error(f"{gruppe[0]}.{name}: unknown source {w.get('quelle')!r}")

    def teil(self, part):
        value = self.tausch.get(part.ref, part.value)
        for k, v in self.parts.items():
            if value.startswith(k):
                return k, v
        raise Error(f"{part.ref}: no timing data for type {part.typ.name} ({value})")

    def wert(self, part, name, grenze="wert"):
        k, t = self.teil(part)
        if name not in t or grenze not in t[name]:
            raise Error(f"{k}: value {name}.{grenze} missing (needed for {part.ref})")
        return t[name][grenze]

    def last_pf(self, part):
        """Load in pF the data sheet values of a part hold for."""
        usual = self.b("last", "pf_datenblatt")
        if part.typ.name == "IDE40":                    # the disk: values from the bus table, no part of its own
            return usual
        return min((self.q[w["quelle"]].get("pf", usual) for w in self.teil(part)[1].values() if w["quelle"] in self.q),
                   default=usual)                           # assumed values say nothing about a load

    def b(self, gruppe, name):
        try:
            return self.bus[gruppe][name]["wert"]
        except KeyError:
            raise Error(f"bus value {gruppe}.{name} missing") from None

    def annahmen(self):
        """[(where, name, value, note)] of all assumed values and values taken from a sibling part."""
        out = []
        for gruppe, werte in (*sorted(self.parts.items()), *((f"bus.{k}", v) for k, v in sorted(self.bus.items()))):
            for name, w in sorted(werte.items()):
                sib = "sibling" in w.get("notiz", "").lower() or "SIBLING" in self.q.get(w["quelle"], {}).get("dokument", "")
                if w["quelle"] == QUELLE_ANNAHME or sib:
                    val = w["wert"] if "wert" in w else f"{w['min']}..{w['max']}"
                    out.append((gruppe, name, val, w.get("notiz", "") or w["quelle"]))
        return out


class Board:
    """The netlist with joined wires, and the delay arcs of its parts under a set of fixed levels."""

    def __init__(self, daten, board=None, jp109=False, leitungen=None):
        """leitungen = {net: length in mm} of a routed board, None = no layout yet."""
        self.d, self.b = daten, board or netzliste.bau()
        self.root = platine.vereinige(self.b, jp109, daten.teiler)
        self.mm = None if leitungen is None else {}
        for n, x in (leitungen or {}).items():
            if n in self.root:                          # nets joined by a small resistor or a jumper count as one
                self.mm[self.root[n]] = self.mm.get(self.root[n], 0.0) + x
        self.variante = getattr(self.b, "variante", "voll")
        self.gals = {r: platine.gal_info(n, self.variante) for r, n in self.b.gals.items()}
        self.last, self.stifte = {}, {}                 # joined net -> number of pins, of them pins of jumpers
        for n, pins in self.b.nets().items():
            r = self.root[n]
            self.last[r] = self.last.get(r, 0) + len(pins)
            self.stifte[r] = self.stifte.get(r, 0) + sum(self.b.parts[ref].typ.name.startswith("JP") for ref, _ in pins)
        for r, p in self.b.parts.items():                # every part that could switch needs data, used or not
            if p.typ.name not in PASSIV + ("IDE40",) and not p.typ.name.startswith("JP"):
                daten.teil(p)

    def net(self, part, pin):
        """Joined net at a pin given by name or number; a GAL output without wire gets a private net."""
        p = self.b.parts[part]
        num = p.typ.num.get(pin) or str(pin)
        n = p.nets.get(num)
        return self.root[n] if n else f"{part}.{num}"

    def nets(self, muster):
        """Nets named by a pattern: 'AD*' (net names) or 'U401.AD*' (pins of a part)."""
        if "." in muster:
            ref, pat = muster.split(".", 1)
            p = self.b.parts[ref]
            out = [self.net(ref, num) for num, (name, _) in p.typ.pins.items() if fnmatch.fnmatchcase(name, pat)]
        else:
            out = [r for n, r in self.root.items() if fnmatch.fnmatchcase(n, muster)]
        if not out:
            raise Error(f"no net matches {muster!r}")
        return sorted(set(out))

    def pf(self, net):
        """Load of a net in pF without its driving pin."""
        s = self.stifte.get(net, 0)
        n = max(self.last.get(net, 1) - 1 - s, 0)
        return n * self.d.b("last", "pf_je_pin") + s * self.d.b("last", "pf_je_stift") + self.leiter(net)

    def derating(self, net, part):
        d, pf = self.d, self.pf(net)
        return max(0.0, pf - d.last_pf(part)) * d.b("last", "ns_je_pf") + self.weg(net)

    def leiter(self, net):
        """Capacitance of the trace in pF."""
        return self.d.b("last", "pf_leiter") if self.mm is None else self.mm.get(net, 0.0) * self.d.b("last", "pf_je_mm")

    def weg(self, net):
        """Time along the trace in ns."""
        return 0.0 if self.mm is None else self.mm.get(net, 0.0) * self.d.b("last", "ns_je_mm")

    # ------------------------------------------------------------------ arcs
    def arcs(self, fest):
        """{source net: [(destination net, ref, kind, min, max)]} under the fixed levels `fest`."""
        adj = {}
        for ref, p in self.b.parts.items():
            t = p.typ.name
            if t in PASSIV or t.startswith("JP"):
                continue
            for src, dst, kind, lo, hi in self._part(ref, p, fest):
                if src == dst or src in fest or dst in fest or src in ("+5V", "GND"):
                    continue
                adj.setdefault(src, []).append((dst, ref, kind, lo, hi + self.derating(dst, p)))
        if self.variante == "voll4m":                       # with 1 MB nothing listens to these two nets
            for ref, src, dst, _ in platine.folger(self.b):
                adj.setdefault(self.root[src], []).append((self.root[dst], ref, "rc", 0.0, self.rc(ref)))
        return adj

    def rc(self, ref):
        """ns until a net behind a resistor (platine.folger) is valid: 2.2 RC, from 5 V down to 0.55 V, below VIL of the RAMs.  The driver is
        behind the resistor, so every pin of the net is load."""
        _, _, dst, ohm = next(x for x in platine.folger(self.b) if x[0] == ref)
        n = self.root[dst]
        return 2.2 * ohm * (self.pf(n) + self.d.b("last", "pf_je_pin")) / 1000 + self.weg(n)

    def _part(self, ref, p, fest):
        t = p.typ.name

        def n(name):
            return self.net(ref, name)

        def lv(name):
            net = n(name)
            return True if net == "+5V" else False if net == "GND" else fest.get(net)

        def arc(src, dst, kind):
            if t == "IDE40":
                x = self.d.b("ata", "data_after_iord")
                return (n(src), n(dst), kind, 0, x)
            return (n(src), n(dst), kind, self.d.wert(p, kind, "min"), self.d.wert(p, kind, "max"))

        if t == "74x245":
            if lv("/OE") is True:
                return
            richtung = lv("DIR")
            for a, c in (("A", "B"), ("B", "A")):
                if richtung is not None and richtung != (a == "A"):
                    continue
                for k in range(8):
                    yield arc(f"{a}{k}", f"{c}{k}", "pd")
                    yield arc("/OE", f"{c}{k}", "ea")
                    yield arc("DIR", f"{c}{k}", "ea")
        elif t in ("74x244", "74x240"):
            for h in "12":
                if lv(f"/{h}OE") is True:
                    continue
                for k in range(4):
                    yield arc(f"{h}A{k}", f"{h}Y{k}", "pd")
                    yield arc(f"/{h}OE", f"{h}Y{k}", "ea")
        elif t == "74x573":
            if lv("/OE") is True:
                return
            for k in range(8):
                if lv("LE") is not False:
                    yield arc(f"D{k}", f"Q{k}", "pd")
                if n("LE") != "NMREQ":                  # page latch: the /MREQ edges of a cycle only close it
                    yield arc("LE", f"Q{k}", "le")
                yield arc("/OE", f"Q{k}", "ea")
        elif t in ("74x574", "74x273"):
            for k in range(8):
                if t == "74x574" and lv("/OE") is True:
                    break
                yield arc("CLK", f"Q{k}", "co")
                yield arc("/OE" if t == "74x574" else "/MR", f"Q{k}", "ea" if t == "74x574" else "mr")
        elif t == "74x74":
            for k in "12":
                for q in (f"{k}Q", f"/{k}Q"):
                    yield arc(f"{k}C", q, "co")
                    yield arc(f"/{k}S", q, "sr")
                    yield arc(f"/{k}R", q, "sr")
        elif t == "74HCT646":
            if lv("/OE") is True:
                return
            for a, c, sel, clk in (("A", "B", "SAB", "CPAB"), ("B", "A", "SBA", "CPBA")):
                if lv("DIR") is not None and lv("DIR") != (a == "A"):
                    continue
                for k in range(8):
                    if lv(sel) is not True:
                        yield arc(f"{a}{k}", f"{c}{k}", "pd")
                    if lv(sel) is not False:
                        yield arc(clk, f"{c}{k}", "co")
                    yield arc(sel, f"{c}{k}", "sel")
                    yield arc("/OE", f"{c}{k}", "ea")
                    yield arc("DIR", f"{c}{k}", "ea")
        elif t in SRAM:
            if lv("/CE") is True or lv("/WE") is False or lv("/OE") is True:
                return
            adr = [name for name, _ in p.typ.pins.values() if name[0] == "A" and name[1:2].isdigit()]
            if p.value.startswith("AS6C1008"):           # same footprint: pin 1 open, pin 30 = CE2 (tied high by JP301)
                adr = [a for a in adr if a not in ("A17", "A18")]
            for k in range(8):
                for a in adr:
                    yield arc(a, f"DQ{k}", "aa")
                yield arc("/CE", f"DQ{k}", "ace")
                yield arc("/OE", f"DQ{k}", "oe")
        elif t == "RTC72421":
            if lv("/RD") is True or lv("/CS0") is True:
                return
            for k in range(4):
                for s in ("/CS0", "/RD", "A0", "A1", "A2", "A3"):
                    yield arc(s, f"D{k}", "rd")
        elif t == "U855":
            quittung = lv("/M1") is False
            if lv("/IORQ") is not True and (lv("/CE") is not True or quittung):
                for k in range(8):
                    for s in (("/IORQ",) if quittung else ("/CE", "/IORQ", "/RD", "B/A", "C/D")):
                        yield arc(s, f"D{k}", "inta" if quittung else "rd")
            for k in range(7):
                yield arc("/IORQ", f"PB{k}", "pd")
            yield arc("/M1", "IEO", "m1_ieo")
            yield arc("IEI", "IEO", "iei_ieo")
        elif t == "IDE40":
            if lv("25") is True:
                return
            for pin in platine.IDE_D:
                yield arc("25", str(pin), "ata_data")
        elif t.startswith("GAL_"):
            yield from self._gal(ref, p, fest)
        else:
            raise Error(f"{ref}: no timing model for part type {t}")

    def _gal(self, ref, p, fest):
        g = self.gals[ref]
        net = {k: self.net(ref, str(k)) for k in range(1, 24) if k != 12}

        def level(k):
            return True if net[k] == "+5V" else False if net[k] == "GND" else fest.get(net[k])

        def quellen(terms):
            """Signals that can change the value of this sum of products, or None if it is constant."""
            aus = set()
            for term in terms:
                if any(k not in g.registered and level(k) is not None and level(k) != lv for k, lv in term):
                    continue                             # dead under the fixed levels
                offen = {k for k, _ in term if k not in g.registered and level(k) is None}
                if not offen and not any(k in g.registered for k, _ in term):
                    return None                          # constant true
                aus |= offen
            return aus

        for o in g.outputs.values():
            aktiv = quellen([o.oe])
            if aktiv is None:
                aktiv = set()
            elif not aktiv and not all(level(k) is None or level(k) == lv for k, lv in o.oe):
                continue                                 # never enabled
            for k in aktiv:
                yield (net[k], net[o.pin], "ea", self.d.wert(p, "ea", "min"), self.d.wert(p, "ea", "max"))
            if o.registered:
                yield (net[1], net[o.pin], "co", self.d.wert(p, "co", "min"), self.d.wert(p, "co", "max"))
            else:
                for k in quellen(o.terms) or ():
                    yield (net[k], net[o.pin], "pd", self.d.wert(p, "pd", "min"), self.d.wert(p, "pd", "max"))

    # ------------------------------------------------------------------ search
    def suche(self, starts, ends, fest, frueh=False):
        """Latest (or, frueh, earliest) arrival at one of the end nets: (time, [(net, ref, kind, delay)], start net)."""
        adj = self.arcs(fest)
        ziel = set(ends)
        best, bester, schritte = {}, None, [0]
        besser = (lambda a, b: a < b) if frueh else (lambda a, b: a > b)

        def lauf(net, zeit, pfad, teile, speicher, start):
            nonlocal bester
            schritte[0] += 1
            if schritte[0] > 3_000_000:
                raise Error(f"path search too large ({sorted(starts)} -> {sorted(ziel)[:4]})")
            for dst, ref, kind, lo, hi in adj.get(net, ()):
                t = self.b.parts[ref].typ.name
                anzahl = teile.get(ref, 0)
                if anzahl >= ONCE.get(t, 99) or (speicher and t == "74x573"):
                    continue
                if any(dst == x[0] for x in pfad) or dst == start:
                    continue
                neu = zeit + (lo if frueh else hi)
                weg = pfad + [(dst, ref, kind, lo if frueh else hi)]
                if dst in ziel and (bester is None or besser(neu, bester[0])):
                    bester = (neu, weg, start)
                key = (dst, speicher or t in SRAM, ref, teile.get("U405", 0), teile.get("U406", 0))
                if key in best and not besser(neu, best[key]):
                    continue
                best[key] = neu
                lauf(dst, neu, weg, {**teile, ref: anzahl + 1}, speicher or t in SRAM, start)

        for net, t0 in sorted(starts.items(), key=lambda x: (x[1], x[0]), reverse=not frueh):
            if net in ziel and (bester is None or besser(t0, bester[0])):
                bester = (t0, [], net)
            if not frueh and self.mm is not None:       # drivers outside of the model (CPU, bus): only what the trace adds
                t0 += max(0.0, self.leiter(net) - self.d.b("last", "pf_leiter")) * self.d.b("last", "ns_je_pf") + self.weg(net)
            lauf(net, t0, [], {}, False, net)
        if bester is None:
            raise Error(f"no path from {sorted(starts)} to {sorted(ziel)}")
        return bester


class Const:
    def __init__(self, t, text):
        self.t, self.text = t, text

    def rechne(self, board, fest):
        return self.t, self.text, []


class Pfad:
    """Arrival along the netlist: starts {pattern: time}, ends [patterns], add = fixed time after the end (e.g. a set-up)."""

    def __init__(self, starts, ends, add=0, frueh=False, text=""):
        self.starts, self.ends, self.add, self.frueh, self.text = starts, ends, add, frueh, text

    def rechne(self, board, fest):
        starts = {}
        for muster, t in self.starts.items():
            for n in board.nets(muster):
                starts[n] = t
        ends = [n for muster in self.ends for n in board.nets(muster)]
        t, weg, start = board.suche(starts, ends, fest, self.frueh)
        kette = f"{start}@{starts[start]:.0f}" + "".join(f" -[{ref} {kind} {dt:.1f}]-> {net}" for net, ref, kind, dt in weg)
        if self.add:
            kette += f" {'+' if self.add > 0 else '-'}{abs(self.add):.1f} {self.text}"
        return t + self.add, kette, weg


class Freigabe:
    """Arrival at a three state output through its enable only: path to the enable signal, then `ea` of the chip and the
    load of the net it drives."""

    def __init__(self, starts, signal, ref, pins):
        self.weg, self.signal, self.ref, self.pins = Pfad(starts, [signal]), signal, ref, pins

    def rechne(self, board, fest):
        t, kette, weg = self.weg.rechne(board, fest)
        part = board.b.parts[self.ref]
        ea = board.d.wert(part, "ea", "max")
        net, dt = max(((board.net(self.ref, p), ea + board.derating(board.net(self.ref, p), part)) for p in self.pins),
                      key=lambda x: x[1])
        return t + dt, f"{kette} -[{self.ref} ea {dt:.1f}]-> {net}", weg + [(net, self.ref, "ea", dt)]


class Pruefung:
    def __init__(self, ident, titel, arrive, need, fest=None):
        self.id, self.titel, self.arrive, self.need, self.fest = ident, titel, arrive, need, fest or {}


class Ergebnis:
    def __init__(self, p, board):
        fest = {board.root.get(k, k): v for k, v in p.fest.items()}
        unknown = [k for k in fest if k not in board.last]
        if unknown:
            raise Error(f"{p.id}: fixed level on unknown net {unknown}")
        self.id, self.titel = p.id, p.titel
        self.arrive, self.weg, self.teile = p.arrive.rechne(board, fest)   # weg: text, teile: [(net, ref, kind, ns)]
        self.need, self.grund, _ = p.need.rechne(board, fest)
        self.reserve = self.need - self.arrive
        self.urteil = "NEGATIVE" if self.reserve < 0 else "small" if self.reserve < KNAPP else "ok"


def pruefungen(d, board):
    """The bus cycles.  U8001: t = 0 at the rising CLK edge of T1.  U880: t = 0 at the rising clock edge of T1."""
    z = lambda n: d.b("u8001", n)                         # noqa: E731
    u = lambda n: d.b("bus880", n)                        # noqa: E731
    a = lambda n: d.b("ata", n)                           # noqa: E731
    em256 = board.variante == "em256"
    ma = ["MA*"] + (["PD3", "PD4"] if board.variante == "voll4m" else [])      # address wires of the memory

    def w(ref, n, g="wert"):
        if em256 and ref not in board.b.parts:           # only used by checks that are left out below
            return 0.0
        return d.wert(board.b.parts[ref], n, g)
    # Falling CLK edge: half a cycle after the rising one, plus or minus the difference of the two edges of the divider (U403):
    # max - min of the data sheet, the load of the net counted for one of them only (pessimistic, as in the net model)
    tcc, schiefe = z("tcc"), w("U403", "co", "max") - w("U403", "co", "min") + board.derating(board.net("R401", "1"), board.b.parts["U403"])
    half, spaet = z("tcc") / 2 - schiefe, z("tcc") / 2 + schiefe          # earliest, latest
    if "twchMax" in d.bus["u8001"]:                       # a tempo may demand a measured limit of the high time
        spaet = min(spaet, z("twchMax"))
    out = []

    def p(*args, **kw):
        out.append(Pruefung(*args, **kw))

    # ---- U8001 -----------------------------------------------------------------------------------------------------
    # strobes of the card that stay inactive in a cycle are fixed; a check frees (None) the ones its cycle exercises
    ruhe = {n: True for n in ("NRD22", "NWR22", "NRDB0", "NWRB0", "NRD35", "NWR34", "NWR36", "NWRA33", "NRDA36", "NVIACK", "NINTCL",
                              "NSPW", "NSPR", "NSEGCL", "NRES16", "NRST", "NIOSTB", "NRTCCS", "NIORD", "NIOWR", "NG1", "NG2", "NGIDERD")}
    ruhe.update(RESET16=False, CARDIO=False)
    ruhe.update({n: True for n in ("SG0P", "SG1P", "NSTOP", "NTRQ8")})   # PIO outputs: static during a cycle

    def lage(*maps, frei=(), **mehr):
        out = {}
        for m in (*maps, mehr):
            out.update(m)
        for n in frei:
            out.pop(n, None)
        return out

    adr = {"AD*": z("tdC_A"), "ST*": z("tdC_S"), "NS": z("tdC_S"), "BW": z("tdC_S"),
           "SN*": z("tdC_SN") - tcc, "NAS": z("tdC_ASf")}
    cpu = lage(ruhe, M8=False, NM8=True, NMREQ8=True, NRD=True, NWR=True, NM1=True, NMREQ=True, NIORQ=True, NDS=False,
               NOEDH=True, NOEDL=True, DIR11=True)
    mem = lage(cpu, WIN=False, NE245M=True, NE245P=True)
    unmapped, mapped = lage(mem, MAPEN=False), lage(mem, MAPEN=True, PROTEN=True)
    if em256:                                            # no mapper: every memory cycle is the unmapped one
        mapped = unmapped
    rd_need = min(z("tdC_A") + z("tdA_DR"), 2 * tcc + half - z("tsDR"))
    need = Const(rd_need, "address valid + tdA(DR), and T3 falling - tsDR")
    p("Z-RD", "U8001 memory read / instruction fetch, unmapped: address -> data", Pfad(adr, ["U401.AD*"]), need, unmapped)
    p("Z-RD-MAP", "U8001 memory read / instruction fetch, mapped and protected: address -> data", Pfad(adr, ["U401.AD*"]), need, mapped)
    ds_rd = 1 * tcc + z("tdC_DSRf")                        # read: /DS falls after the rising edge of T2
    need_ds = Const(min(ds_rd + z("tdDSR_DR"), 2 * tcc + half - z("tsDR")), "/DS low + tdDSR(DR)")
    p("Z-RD-DS", "U8001 memory read: /DS -> data (memory /OE and buffer direction)", Pfad({"NDS": ds_rd}, ["U401.AD*"]), need_ds,
      lage(unmapped, frei=["NDS"], AS=False, RW=True))
    win = lage(cpu, SEL16=False)
    p("Z-TAB-RD", "U8001 table window read: address and status -> data (table buffers enabled)", Pfad(adr, ["U401.AD*"]), need,
      lage(win, NE245M=False, NE245P=False, NOEMAP=False, NOEPRO=False, NCEH=True, NCEL=True, NOEM=True))   # main memory off: SEL16 = L
    p("Z-TAB-RD-DS", "U8001 table window read: /DS -> data", Pfad({"NDS": ds_rd}, ["U401.AD*"]), need_ds, lage(win, frei=["NDS"], AS=False, RW=True))
    ds_wr = tcc + half                                    # write: /DS falls after the falling edge of T2, earliest
    p("Z-PROT", "U8001 write: protection decision (SEL16) before the earliest /DS of a write", Pfad(adr, ["SEL16"]),
      Const(ds_wr, "T2 falling (earliest /DS of a write)"), mapped)
    p("Z-PROT-CE", "U8001 write: /CE of the memory settled before the earliest /DS", Pfad(adr, ["NCEH", "NCEL"]),
      Const(ds_wr + w("U301", "pd", "min"), "earliest /DS + min GAL delay"), mapped)
    p("Z-WR-ADR", "U8001 write: memory address before /WE (tAS = 0)", Pfad(adr, ma, add=w("U302", "as"), text="tAS"),
      Const(ds_wr + w("U301", "pd", "min"), "earliest /DS + min GAL delay"), mapped)
    p("Z-TAB-WR-ADR", "U8001 table window write: table index before the table /WE", Pfad(adr, ["U505.A*", "U506.A*"]),
      Const(ds_wr + w("U502", "pd", "min"), "earliest /DS + min GAL delay"), lage(win, NDS=True, NE245M=True, NE245P=True))
    tabwr = lage(win, frei=["NDS"], AS=False, RW=False, NCEH=True, NCEL=True, NOEM=True, NOEMAP=True, NOEPRO=True)
    p("Z-TAB-WR-DW", "U8001 table window write: /DS -> data at the table SRAM tDW before the end of /WE (t = 0 at /DS falling)",
      Pfad({"NDS": 0}, ["U505.DQ*", "U506.DQ*"], add=w("U505", "dw"), text="tDW"),
      Const(z("tWDSW") + w("U502", "pd", "min"), "width of /DS + min GAL delay"), tabwr)
    p("Z-TAB-WR-DH", "U8001 table window write: data held after the table /WE (t = 0 at /DS rising)",
      Pfad({"NDS": 0}, ["NWEMAP", "NWEPRO"], add=w("U505", "dh"), text="tDH"),
      Const(z("tdDS_DW") + w("U405", "pd", "min"), "tdDS(DW) + min buffer"), tabwr)
    mreq = lage(adr, NMREQ16=spaet + z("tdC_MRf"))
    # both flip-flops of U509 sample with NCLK rising = CLK falling (the other output of the divider stage JP401 selects: same edge, own load)
    clk, nclk = board.net("R401", "1"), board.net("U509", "1C") if not em256 else None
    dfrueh = tcc / 2 - schiefe - board.weg(clk)
    dspaet = tcc / 2 + w("U403", "co", "max") - w("U403", "co", "min") + (0.0 if em256 else board.derating(nclk, board.b.parts["U403"]) + board.weg(nclk))
    p("Z-VIOL", "protection: VIOLM stable at U509 before NCLK rising in T2", Pfad(mreq, ["VIOLM"], add=w("U509", "su"), text="tsu"),
      Const(tcc + dfrueh, "CLK falling in T2, earliest"), lage(mapped, NDS=True))
    p("Z-VIOL-E", "protection: VIOLM gone at VT before NCLK rising in the next T1", Pfad({"NMREQ16": 2 * tcc + spaet + z("tdC_MRr")}, ["VIOLM"],
      add=w("U509", "su"), text="tsu"), Const(3 * tcc + dfrueh, "CLK falling in the next T1, earliest"), lage(mapped, NDS=True))
    p("Z-VIOL-H", "protection: no decision of the new cycle at U509 before NCLK rising in T1 (t = 0 at CLK falling)",
      Const(dspaet - tcc / 2 + w("U509", "h"), "max - min tco of the divider, load, th"),
      Const(z("tdC_MRfn") + 2 * w("U502", "pd", "min"), "earliest /MREQ (ASSUMED) + min GAL delay, twice (VIOLA, VIOLM)"))
    p("Z-SEGT", "SEGT: request flip-flop -> /SEGT before T3 rising", Pfad({nclk: tcc + dspaet}, ["NSEGT"]),
      Const(2 * tcc - z("tsSEGT"), "T3 rising - tsSEGT"), lage(mapped, NDS=True))
    p("Z-FAULT", "fault latch: its inputs stable before the edge of VT", Pfad(mreq, ["U510.D*", "U511.D*"], add=w("U510", "su"), text="tsu"),
      Const(tcc + dfrueh + w("U509", "co", "min"), "CLK falling in T2 + min tco of VT"), lage(mapped, NDS=True))
    p("Z-WAIT", "/WAIT: WAIT flip-flop (CLK rising) -> /WAIT before CLK falling (step mode)", Pfad({"CLK": 0}, ["NWAIT16"]),
      Const(half - z("tsWAIT"), "CLK falling - tsW"), cpu)
    # clock: ripple divider of two flip-flops, JP401 takes the first or the second, then the inputs the CPU samples with it
    p("Z-OSC", "clock divider: feedback of the first flip-flop within one period of the oscillator",
      Pfad({"OSC16": 0}, ["DIVA"], add=w("U403", "su"), text="tsu"), Const(tcc / d.teiler, "period of the oscillator"))
    p("Z-CLK-W", "clock of the U8001: high and low time, difference of the two edges of the divider",
      Const(schiefe, "max - min tco of the divider, load"),
      Const(tcc / 2 - z("twch"), "half a cycle - shortest TwCh, TwCl"))
    p("Z-RES", "/RESET of the U8001: its flip-flop before the next CLK rising", Pfad({"CLK": 0}, ["NRESCPU"], add=z("tsRES"), text="tsR"),
      Const(tcc, "next CLK rising"), cpu)
    p("Z-NVI", "single step: counter clocked by /DS rising -> /NVI before CLK rising of T3 in the following cycle",
      Pfad({"NDS": 2 * tcc + spaet + z("tdC_DSr")}, ["NNVI"], add=z("tsNVI"), text="tsNVI"), Const(5 * tcc, "T3 rising of the next cycle"),
      lage(cpu, frei=["NDS"]))
    # The U8001 takes the bus back: /BUSACK rises after CLK rising, its next cycle starts one clock later at the earliest (ASSUMED).
    p("Z-BACK", "bus back to the U8001: /BUSACK -> M8 -> U880 address drivers off, before the U8001 drives its address",
      Pfad({"NBUSAK": z("tdC_BAKr")}, ["NM8"], add=w("U306", "er", "max"), text="tdis"), Const(tcc + z("tdC_A"), "next T1 + tdC(A)"),
      {k: v for k, v in cpu.items() if k not in ("M8", "NM8", "NTRQ8")})
    addr_phase = lage(mem, NDS=True, DIRAD=True, NCEH=True, NCEL=True, NOEM=True, SEL16=False)
    p("Z-AS-SU", "address latch: address before /AS closes it (t = 0 at /AS rising)",
      Pfad({"AD*": -z("tdA_AS")}, ["U407.D*", "U408.D*"], add=w("U407", "su"), text="tsu"),
      Const(w("U204", "pd", "min"), "/AS rising + min inverter delay"), addr_phase)
    p("Z-AS-HOLD", "address latch: address held after the latch closes (t = 0 at /AS rising)",
      Pfad({"NAS": 0}, ["U407.LE"], add=w("U407", "h"), text="th"),
      Const(z("tdAS_A") + w("U406", "pd", "min"), "tdAS(A) + min buffer"), addr_phase)
    # SEGSEL is a transparent latch for everything that depends on SN (open while /AS = L, feedback inside the GAL)
    p("Z-SN-HOLD", "segment latch in SEGSEL: closed before SN0..SN6 become invalid in T2",
      Pfad({"NAS": spaet + z("tdC_ASr")}, ["WIN", "MAPACT"]), Const(tcc + z("tdC_SNn") + w("U501", "pd", "min"), "tdC(SNn) + min GAL delay"),
      lage(cpu, frei=["WIN", "MAPACT"], MAPEN=True))
    p("Z-SN-SU", "segment latch in SEGSEL: outputs settled before /AS closes it (t = 0 at /AS rising)",
      Pfad({"ST*": -z("tdS_AS"), "NS": -z("tdS_AS")}, ["WIN", "MAPACT", "SG0", "SG1", "SG2", "SG3"]), Const(0, "/AS rising"),
      lage(cpu, frei=["WIN", "MAPACT"], MAPEN=True, NAS=False))
    if em256:
        # SG0..3 are driven only while MEMC (GAL of the variant), and the latch feeds back from the pin: the output must be on
        # and settled before /AS closes it, else the level another driver left there is stored.
        sg = ["SG0", "SG1", "SG2", "SG3"]
        p("Z-SG-OE", "SEGSEL: status -> MEMC -> output enable -> SG at the pin before /AS closes the latch (t = 0 at /AS rising)",
          Freigabe({"ST*": -z("tdS_AS"), "NS": -z("tdS_AS")}, "MEMC", "U501", sg), Const(0, "/AS rising"),
          lage(cpu, frei=["WIN"], NAS=False))
        # The output keeps its level here, so the load of its net delays nothing: only the way through the array counts.
        # (WIN of this variant has no term that sets it, it is always L.)
        p("Z-SG-HOLD", "SEGSEL: SG0..3 closed before SN0..SN3 become invalid in T2",
          Const(spaet + z("tdC_ASr") + board.weg(board.net("U401", "/AS")) + w("U501", "pd", "max"), "/AS rising + max GAL delay, output unchanged"),
          Const(tcc + z("tdC_SNn") + w("U501", "pd", "min"), "tdC(SNn) + min GAL delay"))
    io16 = lage(cpu, SEL16=False, WIN=False, NE245M=True, NE245P=True, MAPACT=False, NDS=False, AS=False)
    p("Z-VI", "interrupt acknowledge: /DS -> vector and status-8", Pfad({"NDS": 0}, ["U401.AD*"]), Const(z("tdDSA_DR"), "tdDSA(DR)"),
      lage(io16, frei=["NDS", "NVIACK", "NRDA36"]))
    p("Z-IO-RD", "U8001 I/O and special I/O read (status, fault word): /DS -> data", Pfad({"NDS": 0}, ["U401.AD*"]),
      Const(z("tdDSI_DR"), "tdDSI(DR)"), lage(io16, frei=["NDS", "NSPR", "NRDA36"]))
    for ident, clk, ref in (("Z-IO-WR", "NWRA33", "U413"), ("Z-SPW", "NSPW", "U503")):
        p(ident, f"U8001 I/O write: data held over the register clock {clk} (t = 0 at /DS rising)",
          Pfad({"NDS": 0}, [clk], add=w(ref, "h"), text="th"),
          Const(z("tdDS_DW") + w("U405", "pd", "min"), "tdDS(DW) + min buffer"), lage(io16, frei=["NDS", clk]))
    p("Z-TURN", "U8001 read: card releases AD before the CPU drives again (t = 0 at /DS rising)",
      Pfad({"NDS": 0}, ["DIRAD"], add=w("U406", "er", "max"), text="buffer disable"), Const(z("tdDS_A"), "tdDS(A)"),
      lage(unmapped, frei=["NDS"], RW=True, AS=False))
    # The buffers turn round before the memory or register is off.  Until somebody drives the far side of the buffer, that side keeps
    # the value just read and the buffer drives the same level.  So the old driver must be off before new data can arrive there.
    neu16 = Const(z("tdDS_A") + w("U405", "pd", "min"), "tdDS(A): the CPU drives AD again + min buffer")
    p("Z-OVL-BD", "U8001 read: memory releases BD before new data arrives through the buffer (t = 0 at /DS rising)",
      Pfad({"NDS": 0}, ["NOEM"], add=w("U302", "ohz", "max"), text="tOHZ"), neu16, lage(unmapped, frei=["NDS"], RW=True, AS=False))
    p("Z-OVL-TAB", "U8001 table window read: table buffers release BD before new data arrives (t = 0 at /DS rising)",
      Pfad({"NDS": 0}, ["NE245M", "NE245P"], add=max(w("U507", "er", "max"), w("U508", "er", "max")), text="tdis"), neu16,
      lage(win, frei=["NDS"], RW=True, AS=False))
    p("Z-OVL-IO", "U8001 I/O read: register releases BD before new data arrives through the buffer (t = 0 at /DS rising)",
      Pfad({"NDS": 0}, ["NRDA36", "NSPR"], add=w("U414", "er", "max"), text="tdis"), neu16,
      lage(io16, frei=["NDS", "NSPR", "NRDA36"], RW=True))

    # ---- U880 --------------------------------------------------------------------------------------------------------
    # All times are those of the bus standard at the plug X1, not of the CPU chip.
    tc = u("tcp")
    ab = u("tD_AD")
    mr, rd = tc / 2 + u("tMRf_f"), tc / 2 + u("tRDf_f")
    io, wr_mem = tc + u("tIOf_r"), 1.5 * tc + u("tWRf_f")
    u8 = lage(ruhe, M8=True, NM8=False, NRAMEN=False, NMDI=True, NRFSH=True, NSTOP=True, WIN=False, MAPACT=False, SEL16=False,
              NE245M=True, NE245P=True, NOEMAP=True, NOEBYP=True)
    win880 = lage(u8, NIORQ=True, NM1=True, NCSPIO=True)
    s_rd = {"AB*": ab, "NMREQ": mr, "NRD": rd}
    p("K-RD", "U880 memory window, data read: address, /MREQ, /RD -> data", Pfad(s_rd, ["DB*"]),
      Const(2.5 * tc - u("tscp_f"), "T3 falling - tscp(D)"), lage(win880, DIR11=False))
    p("K-M1", "U880 memory window, opcode fetch: -> data", Pfad(s_rd, ["DB*"]),
      Const(2 * tc - u("tscp_r"), "T3 rising - tscp(D)"), lage(win880, NM1=False, DIR11=False))
    p("K-MEMDI", "U880 memory window: /MEMDI after the address (t = 0 at address valid)", Pfad({"AB*": 0}, ["X1.C9"]),
      Const(u("tam") - u("tsMEMDI"), "tam - ts(MEMDI); needed only if the memory or RDY circuit of the computer asks for it"), win880)
    p("K-RDY", "U880 memory window: /RDY before the WAIT sample", Pfad({"AB*": ab, "NMREQ": mr}, ["NRDY"]),
      Const(1.5 * tc - u("tsRDY"), "T2 falling - ts(RDY)"), win880)
    wr = lage(win880, NRD=True, NWR=False, DIR11=True)
    p("K-WR-DEC", "U880 memory write: write decision (address, attribute) before /WR", Pfad({"AB*": ab}, ["NWR8", "NWEM"]),
      Const(1.5 * tc, "T2 falling (earliest /WR)"), wr)
    p("K-WR-ADR", "U880 memory write: memory address before /WE", Pfad({"AB*": ab}, ["MA*"], add=w("U302", "as"), text="tAS"),
      Const(1.5 * tc, "T2 falling (earliest /WR)"), wr)
    wr_end = 2.5 * tc                             # /WR rises after the falling edge of T3, earliest
    p("K-WR-DW", "U880 memory write: data at the memory tDW before the end of /WE",
      Pfad({"DB*": wr_mem - u("tdm")}, ["BD*"], add=w("U302", "dw"), text="tDW"),
      Const(wr_end, "earliest /WR rising"), wr)
    p("K-WR-DH", "U880 memory write: data held over the end of /WE (t = 0 at /WR rising)",
      Pfad({"NWR": 0}, ["NWEM"], add=w("U302", "dh"), text="tDH"),
      Const(u("tdWR") + w("U304", "pd", "min"), "data stable after /WR + min buffer"), lage(wr, frei=["NWR"]))
    p("K-WR-PW", "U880 memory write: /WE pulse width", Const(w("U302", "wp"), "tWP"), Const(u("tW_WR"), "width of /WR"), wr)
    io_in = {"AB*": ab, "NIORQ": io, "NRD": tc + u("tRDf_r")}
    io_need = Const(3.5 * tc - u("tscp_f"), "T3 falling after the automatic wait state - tscp(D)")
    iofix = lage(u8, NM1=True, NMREQ=True, NWR=True)
    card_rd = ["NIOSTB", "CARDIO"]
    p("K-IO-RD", "U880 I/O read of the card registers (DIR11 through KCTL, IODEC, KCTL)", Pfad(io_in, ["DB*"]), io_need,
      lage(iofix, NCSPIO=True, frei=[*card_rd, "NRD22", "NRD35", "NRDB0"]))
    p("K-IO-PIO", "U880 I/O read of the PIO", Pfad(io_in, ["DB*"]), io_need, lage(iofix, frei=card_rd))
    p("K-IO-RDY", "U880 I/O: /RDY before the WAIT sample of the wait state", Pfad(io_in, ["NRDY"]),
      Const(2.5 * tc - u("tsRDY"), "TW falling - ts(RDY)"), lage(iofix, frei=card_rd, NRAMEN=True))
    p("K-PIO-CS", "U880 PIO access: chip select and register select before CLK rising of TW",
      Pfad({"AB*": ab}, ["U201./CE", "U201.B/A", "U201.C/D"], add=w("U201", "cs_su"), text="tsc(CS)"), Const(2 * tc, "TW rising"), iofix)
    p("K-PIO-IORQ", "U880 PIO access: /IORQ before CLK rising of TW",
      Pfad({"NIORQ": io}, ["U201./IORQ"], add=w("U201", "iorq_su"), text="tsc(IR)"), Const(2 * tc, "TW rising"), iofix)
    p("K-PIO-RD", "U880 PIO read: /RD before CLK rising of TW",
      Pfad({"NRD": tc + u("tRDf_r")}, ["U201./RD"], add=w("U201", "rd_su"), text="tsc(RD)"), Const(2 * tc, "TW rising"), iofix)
    hold = {"NIORQ": 0, "NWR": 0}
    held = Const(u("tdWR") + w("U103", "pd", "min"), "data stable after /WR + min buffer")
    iowr = lage(u8, NM1=True, NMREQ=True, NRD=True, NCSPIO=True)
    p("K-IO-WR", "U880 I/O write: data held over the register clocks (t = 0 at /IORQ, /WR rising)",
      Pfad(hold, ["NWR34", "NWR36", "NWRB0"], add=w("U414", "h"), text="th"), held, lage(iowr, frei=["NIOSTB", "NWR34", "NWR36", "NWRB0"]))
    if board.variante == "voll4m":
        p("K-MA20", "U880 write to port B0H: MA20, MA21 valid before /MREQ of the next cycle (t = 0 at /IORQ rising)", Pfad({"NIORQ": 0}, ["PD3", "PD4"]),
          Const(tc - u("tRDr_f"), "latest /IORQ rising after T3 falling -> T1 falling"), lage(iowr, frei=["NIOSTB", "NWRB0"]))
    p("K-ATT-WR", "U880 attribute write: data held over the end of the SRAM /WE",
      Pfad(hold, ["NWR22"], add=w("U203", "dh"), text="tDH"), held, lage(iowr, frei=["NIOSTB", "NWR22"]))
    intd = lage(u8, NM1=False, NPIOM1=False, NMREQ=True, NWR=True, NRD=True, NCSPIO=True)
    iorq_i = 2.5 * tc + u("tIOf_f")
    p("K-INTA", "interrupt acknowledge: /IORQ -> vector at the computer", Pfad({"NIORQ": iorq_i}, ["DB*"]),
      Const(4 * tc - u("tscp_r"), "T3 rising after two wait states - tscp(D)"), intd)
    letzter = Const(2.5 * tc - u("tsIEI"), "earliest /IORQ of the acknowledge - ts(IEI) of the last card")
    p("K-IEI", "interrupt chain, own interrupt: /M1 -> /IEO at the last card", Pfad({"NM1": u("tM1f")}, ["NIEO"]),
      letzter, lage(intd, frei=["NM1", "NPIOM1"]))
    p("K-IEI-THRU", "interrupt chain, interrupt of the card before: /M1 -> its /IEO -> through this card -> /IEI at the last card",
      Pfad({"NIEI": u("tM1f") + u("tDM1")}, ["NIEO"]), letzter, intd)
    ide = lage(iofix, NCSPIO=True, frei=["NIOSTB", "NIORD", "NG1", "NG2", "NGIDERD"])
    p("I-RD", "GIDE read: /IORQ -> disk /IORD -> data through the 646", Pfad(io_in, ["DB*"]), io_need, ide)
    p("I-RD-SU", "GIDE read: chip selects and address before /IORD (ATA t1; t = 0 at address valid)",
      Pfad({"AB*": 0}, ["X3.37", "X3.38"], add=a("t1"), text="t1"), Const(u("taIO") + w("U102", "pd", "min"), "taIO + min GAL delay"), ide)
    p("I-WR-DS", "GIDE write: data at the disk t3 before /IOWR rises",
      Pfad({"DB*": tc + u("tWRf_r") - u("tdIO")}, ["X3.3", "X3.4", "X3.5", "X3.6", "X3.17", "X3.18"], add=a("t3"), text="t3"),
      Const(3.5 * tc, "earliest /IORQ rising"), lage(iowr, frei=["NIOSTB", "NIOWR", "NG1", "NG2"], DIR11=True))
    p("I-WR-DH", "GIDE write: data held t4 after /IOWR (t = 0 at /IORQ, /WR rising)", Pfad(hold, ["NIOWR"], add=a("t4"), text="t4"),
      held, lage(iowr, frei=["NIOSTB", "NIOWR"]))
    p("I-WR-PW", "GIDE: width of /IORD, /IOWR (register transfer)", Const(a("t2_reg"), "t2 register"),
      Const(2.5 * tc - u("tIOf_r"), "shortest /IORQ, /WR"))
    rtc = lage(iofix, NCSPIO=True, frei=["NIOSTB", "NRTCCS"])
    p("I-RTC-RD", "RTC read: /IORQ -> chip select -> data", Pfad(io_in, ["DB*"]), io_need, rtc)
    p("I-RTC-ADR", "RTC: register number before /RD (tAR; t = 0 at address valid)", Pfad({"AB*": 0}, ["U604.A*"], add=w("U604", "ar"), text="tAR"),
      Const(u("taIO"), "taIO"), rtc)
    p("I-RTC-WR", "RTC write: data held after the end of the write (t = 0 at /IORQ, /WR rising)",
      Pfad(hold, ["U604./CS0", "U604./WR"], add=w("U604", "dh"), text="tDH"), held, lage(iowr, frei=["NIOSTB", "NRTCCS"]))
    neu8 = tc - u("tRDr_f")                               # /RD rises after T3 falling, new data not before the next falling edge
    p("K-TURN", "U880 memory read: card releases the data bus (t = 0 at /MREQ, /RD rising)",
      Pfad({"NMREQ": 0, "NRD": 0}, ["NOEDH", "NOEDL"], add=w("U304", "er", "max"), text="buffer disable"),
      Const(neu8, "T1 falling of the next cycle: earliest new data on the bus"), win880)
    neu = Const(neu8 + w("U103", "pd", "min"), "T1 falling of the next cycle: earliest new data on the bus + min buffer")
    ende = {"NIORQ": 0, "NRD": 0}
    ovl = "U880 I/O read: %s releases KD before new data arrives through A11 (t = 0 at /IORQ, /RD rising)"
    p("K-OVL-REG", ovl % "HCT244 read back", Pfad(ende, ["NRDB0", "NRD22"], add=w("U205", "er", "max"), text="tdis"), neu,
      lage(iofix, NCSPIO=True, frei=[*card_rd, "NRD22", "NRDB0"]))
    p("K-OVL-PIO", ovl % "PIO", Pfad(ende, ["U201./IORQ", "U201./RD"], add=w("U201", "rdz", "max"), text="tF(D)"), neu, iofix)
    p("K-OVL-BD", "U880 memory read: memory releases BD before new data arrives through A11x (t = 0 at /RD rising)",
      Pfad({"NRD": 0, "NMREQ": 0}, ["NOEM"], add=w("U302", "ohz", "max"), text="tOHZ"), neu, win880)
    if em256:
        weg = ("Z-RD-MAP", "Z-TAB", "Z-VIOL", "Z-SEGT", "Z-FAULT", "Z-SPW", "Z-OVL-TAB", "I-")
        out = [x for x in out if not x.id.startswith(weg)]
        for x in out:                                    # nets that only went to parts that are not fitted
            x.fest = {k: v for k, v in x.fest.items() if board.root.get(k, k) in board.last}
    return out


def rechne(daten=None, board=None, data_file=None, leitungen=None, variante="voll", ram=128, tempo=None):
    """[Ergebnis] of all checks.  daten: a Daten object; board: a netlist model; leitungen: {net: mm}; variante "voll4m" or "em256"
    (the latter with ram = 128 or 512; tempo: see Daten) assembles the board that way, unless the given one already is."""
    d = daten or lade(data_file, tempo)
    if variante == "em256" and getattr(board, "variante", None) != "em256":
        board = platine.bestuecke_em256(board or netzliste.bau(), ram)
    if variante == "voll4m" and getattr(board, "variante", None) != "voll4m":
        board = platine.bestuecke_4m(board or netzliste.bau())
    b = Board(d, board, leitungen=leitungen)
    return [Ergebnis(p, b) for p in pruefungen(d, b)]


def lade(path=None, tempo=None):
    try:
        return Daten(json.loads(pathlib.Path(path or DATEN).read_text(encoding="ascii")), tempo)
    except (OSError, ValueError, KeyError) as e:
        raise Error(f"{path or DATEN}: {e}") from None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("befehl", nargs="?", choices=("tabelle", "annahmen"), default="tabelle")
    ap.add_argument("--daten")
    ap.add_argument("--pfade", action="store_true")
    ap.add_argument("--variante", choices=("voll", "voll4m", "em256"), default="voll")
    ap.add_argument("--ram", type=int, choices=(128, 512), default=128, help="RAM of the variant em256 in K x 8")
    ap.add_argument("--tempo", help="name of an entry of \"tempo\" in the data file, e.g. 8 = U8001 side at 8 MHz")
    ap.add_argument("--leitungen", help="net lengths in mm (json) of a routed board")
    a = ap.parse_args()
    d = lade(a.daten, a.tempo)
    mm = a.leitungen and json.loads(pathlib.Path(a.leitungen).read_text())
    if a.befehl == "annahmen":
        for x in d.annahmen():
            print("%-16s %-18s %-10s %s" % x)
        return 0
    erg = rechne(d, leitungen=mm, variante=a.variante, ram=a.ram)
    b = d.bus["last"]
    print(f"Load: {b['pf_je_pin']['wert']} pF per pin, {b['pf_je_stift']['wert']} pF per jumper pin + " + (f"{b['pf_je_mm']['wert']} pF and {b['ns_je_mm']['wert']} ns per mm of trace" if mm else f"{b['pf_leiter']['wert']} pF trace") + f", data sheet values up to "
          f"{b['pf_datenblatt']['wert']} pF, +{b['ns_je_pf']['wert']} ns/pF above (ANNAHME)")
    print(f"{'check':13s} {'arrive':>7s} {'need':>7s} {'reserve':>8s}  what")
    for e in erg:
        mark = "" if e.urteil == "ok" else f"  <-- {e.urteil}"
        print(f"{e.id:13s} {e.arrive:7.1f} {e.need:7.1f} {e.reserve:8.1f}  {e.titel}{mark}")
        if a.pfade or e.urteil != "ok":
            print(f"      path: {e.weg}\n      need: {e.grund}")
    print(f"{len(erg)} checks, {sum(e.urteil == 'NEGATIVE' for e in erg)} negative, "
          f"{sum(e.urteil == 'small' for e in erg)} below {KNAPP:.0f} ns; {len(d.annahmen())} assumed values (laufzeit.py annahmen)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Error, netzliste.Error) as e:
        sys.exit(f"laufzeit.py: {e}")
    except BrokenPipeError:
        pass
