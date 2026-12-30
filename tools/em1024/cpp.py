#!/usr/bin/env python3
"""Generate the C++ net model of the EM1024/MMU board for the emulator (core/cards/em_netz).  Stdlib only.

  cpp.py [--netz FILE] [--ziel DIR]   write em1024_netz.gen.{h,cpp} and em1024_zeiten.gen.{h,cpp}
                                      (default DIR: emulator core/cards/em_netz)
  cpp.py --pruefen                    compare with the files there; exit 1 if they differ, 77 without the emulator

Sources: em1024mmu/schaltung/em1024mmu.net and em1024mmu/gal/*.pld (the fuses are generated and read back); for the
timing table (structures of zeitdaten.h) also em1024mmu/schaltung/laufzeiten.json and the trace lengths of the routed
board, em1024mmu/kicad/layout170/leitungen.json, with the load rules of laufzeit.py (JP109 straight).

The model holds three assemblies (emnetz::Optionen): full board, em256 with 128K and em256 with 512K RAM
(em1024mmu/doc/em256.md, platine.bestuecke_em256): parts left out, wires in the sockets, GAL programs of the variant.
"""
import argparse
import hashlib
import itertools
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import emu  # noqa: E402
import gal  # noqa: E402
import laufzeit  # noqa: E402
import netzliste  # noqa: E402
import platine  # noqa: E402

DATEIEN = ("em1024_netz.gen.h", "em1024_netz.gen.cpp", "em1024_zeiten.gen.h", "em1024_zeiten.gen.cpp")
LEITUNGEN = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "kicad" / "layout170" / "leitungen.json"
# chips of the model without timing data: the oscillator and the dummy of the disk (its values are the bus group "ata")
OHNE_ZEITEN = ("OSC14", "IDE40")

# parts without a function in the model: capacitors, wires and pulls (handled as such), plugs driven from outside
OHNE_BAUSTEIN = ("C", "CP", "D", "LED", "TP", "RAMPIN", "BAT", "R", "RN9", "F", "PWR4", "HDR2", "JP2", "JP3", "JP3S", "JP2x2", "JP2x3", "SJ2C", "SJ2O", "EFS58", "DIN64B", "Z8001")


def _k(prefix, n):
    return [f"{prefix}{k}" for k in range(n)]


def _oktal244():
    out = []
    for h in "12":
        out += [f"/{h}OE"] + _k(f"{h}A", 4) + _k(f"{h}Y", 4)
    return out


# part type -> (C++ class, pin names in the order the class expects, extra constructor argument)
TYPEN = {
    "74x245": ("Treiber245", ["DIR", "/OE"] + _k("A", 8) + _k("B", 8), None),
    "74x244": ("Treiber244", _oktal244(), "false"),
    "74x240": ("Treiber244", _oktal244(), "true"),
    "74x573": ("Latch573", ["/OE", "LE"] + _k("D", 8) + _k("Q", 8), None),
    "74x574": ("Register8", ["/OE", "CLK"] + _k("D", 8) + _k("Q", 8), "false"),
    "74x273": ("Register8", ["/MR", "CLK"] + _k("D", 8) + _k("Q", 8), "true"),
    "74x74": ("Flipflop74", sum(([f"/{k}R", f"{k}D", f"{k}C", f"/{k}S", f"{k}Q", f"/{k}Q"] for k in "12"), []), None),
    "74HCT646": ("Treiber646", ["/OE", "DIR", "SAB", "SBA", "CPAB", "CPBA"] + _k("A", 8) + _k("B", 8), None),
    "SRAM28": ("Sram", _k("A", 13) + ["A13/CS2", "A14/NC", "/CE", "/OE", "/WE"] + _k("DQ", 8), "15"),
    "AS6C4008": ("Sram", _k("A", 19) + ["/CE", "/OE", "/WE"] + _k("DQ", 8), "19"),
    "RTC72421": ("Rtc72421", ["/CS0", "CS1", "/RD", "/WR"] + _k("A", 4) + _k("D", 4), None),
    "U855": ("U855", ["/CE", "C/D", "B/A", "/IORQ", "/RD", "/M1", "IEI", "IEO", "/INT"] + _k("D", 8) + _k("PA", 8) + _k("PB", 8), None),
    "OSC14": ("Oszillator", ["OUT"], None),
    "IDE40": ("IdeAttrappe", ["25", "23", "37", "38", "35", "33", "36"] + [str(p) for p in platine.IDE_D], None),
}


def bezeichner(name):
    """C identifier of a net."""
    out = "N_" + re.sub(r"[^A-Za-z0-9]", "_", name.replace("+", "P"))
    return out


class Modell:
    def __init__(self, board):
        self.board = board
        names = sorted(board.nets(), key=netzliste.natural)
        self.pinnetz = {}                               # (ref, pin number) -> index into names
        for ref, p in board.parts.items():
            for num, n in p.nets.items():
                if n is not None:
                    self.pinnetz[ref, num] = names.index(n)
                elif p.typ.name in TYPEN or p.typ.name.startswith("GAL_"):
                    self.pinnetz[ref, num] = len(names)     # open pin of a chip: a net of its own
                    name = p.typ.pins[num][0]             # two pins of one name: add the number
                    names.append(f"{ref}.{name}" + (f"#{num}" if p.typ.num[name] is None else ""))
        self.names = names
        self.konst = [bezeichner(n) for n in names]
        if len(set(self.konst)) != len(self.konst):
            raise netzliste.Error("two nets give the same C identifier")

    def netz(self, ref, num):
        return self.konst[self.pinnetz[ref, num]]

    def draehte(self, gekreuzt):
        idx = {n: i for i, n in enumerate(self.names)}
        return [(self.konst[idx[a]], self.konst[idx[b]]) for a, b in platine.draehte(self.board, gekreuzt)]


def _term(info, lits):
    m = [0, 0, 0, 0]                                    # pin high, pin low, flip-flop high, flip-flop low
    for pin, level in lits:
        m[(2 if pin in info.registered else 0) + (0 if level else 1)] |= 1 << pin
    return "{" + ", ".join(f"0x{x:06X}" for x in m) + "}"


def _gal(quelle, info):
    out, rows = [], []
    for pin in sorted(info.outputs):
        a = info.outputs[pin]
        if a.terms:
            out.append(f"const GalTerm {quelle}_t{pin}[] = {{" + ", ".join(_term(info, t) for t in a.terms) + "};\n")
        rows.append(f"    {{{pin}, {str(a.registered).lower()}, {str(a.high).lower()}, {_term(info, a.oe)}, "
                    f"{quelle + '_t' + str(pin) if a.terms else 'nullptr'}, {len(a.terms)}}},\n")
    ar = info.ar
    out.append(f"const GalAusgang {quelle}_aus[] = {{\n" + "".join(rows) + "};\n")
    out.append(f"const GalProgramm {quelle}_prog = {{\"{quelle}\", {quelle}_aus, {len(rows)}, {str(ar is not None).lower()}, "
               f"{_term(info, ar or ())}}};\n")
    return "".join(out)


# assemblies: name -> (C++ condition on the options, bit)
BESTUECKUNGEN = ("voll", "em256", "em256_512", "voll4m")
BEDINGUNG = {0b001: "!opt.em256", 0b010: "opt.em256 && !opt.ram512", 0b100: "opt.em256 && opt.ram512",
             0b110: "opt.em256", 0b101: "!opt.em256 || opt.ram512", 0b011: "!opt.em256 || !opt.ram512"}


def bedingung(maske):
    """C++ condition for a set of assemblies; voll4m counts as !opt.em256."""
    drei, vier = maske & 0b111, bool(maske & 0b1000)
    if vier == bool(drei & 1):
        return BEDINGUNG[drei]
    if vier:
        return f"opt.ram4m || ({BEDINGUNG[drei]})" if drei else "opt.ram4m"
    return "!opt.ram4m" if drei == 0b111 else f"!opt.ram4m && ({BEDINGUNG[drei]})"


def bestueckungen(board, netz):
    """{name: netlist model} of the three assemblies; the full one is `board`."""
    return {"voll": board, "em256": platine.bestuecke_em256(netzliste.bau(netz), 128),
            "em256_512": platine.bestuecke_em256(netzliste.bau(netz), 512), "voll4m": platine.bestuecke_4m(netzliste.bau(netz))}


def _je(listen):
    """[(item, mask)] of the items of the lists {name: [item]}, in the order of their first appearance."""
    maske = {}
    for k, name in enumerate(BESTUECKUNGEN):
        for x in listen[name]:
            maske[x] = maske.get(x, 0) | 1 << k
    return list(maske.items())


def _wenn(zeilen, maske, einzug="    "):
    """The C++ lines, guarded if they do not belong to every assembly."""
    if maske == 0b1111:
        return "".join(f"{einzug}{z}\n" for z in zeilen)
    return f"{einzug}if ({bedingung(maske)}) {{\n" + "".join(f"{einzug}    {z}\n" for z in zeilen) + f"{einzug}}}\n"


def pruefsumme(netz, *weitere):
    h = hashlib.sha256(netz.read_bytes())
    for p in sorted(gal.GAL.glob("*.pld")) + list(weitere):
        h.update(p.name.encode() + p.read_bytes())
    return h.hexdigest()


def zehntel(x, was):
    """x in tenths (ns or pF) as the integer of zeitdaten.h; data values must have at most one decimal."""
    v = round(x * 10)
    if v < 0 or abs(x * 10 - v) > 1e-6:
        raise laufzeit.Error(f"{was}: {x} is not a non-negative number of tenths")
    return v


def _gruppe(name, werte, zusatz=""):
    """(C identifier, table of values, number of values)."""
    ident = "W_" + re.sub(r"[^A-Za-z0-9]", "_", name) + zusatz
    rows = [f'    {{"{k}", {zehntel(w.get("wert", w.get("min")), f"{name}.{k}")}, '
            f'{zehntel(w.get("wert", w.get("max")), f"{name}.{k}")}}},\n' for k, w in werte.items()]
    return ident, f"const Zeitwert {ident}[] = {{\n" + "".join(rows) + "};\n", len(rows)


def _zeiten(m, netz, bretter):
    """(header text, source text) of the timing tables for the nets of the Modell m, one per assembly."""
    tempi = {"": laufzeit.lade()}                        # suffix of the C names -> data; "" = the board at 4 MHz
    tempi.update({f"_T{t}": laufzeit.lade(tempo=t) for t in json.loads(laufzeit.DATEN.read_text(encoding="ascii"))["tempo"]})
    daten = tempi[""]
    mm = json.loads(LEITUNGEN.read_text(encoding="ascii"))
    kopf = ("// GENERATED by mutos8k tools/em1024/cpp.py -- do not edit.\n"
            "// Sources: em1024mmu/schaltung/em1024mmu.net, em1024mmu/gal/*.pld, em1024mmu/schaltung/laufzeiten.json,\n"
            f"// em1024mmu/kicad/layout170/leitungen.json; sha256 {pruefsumme(netz, laufzeit.DATEN, LEITUNGEN)}\n")
    h = (kopf + "#pragma once\n\n#include \"zeitdaten.h\"\n\nnamespace emnetz {\nnamespace em1024 {\n\n"
         "/// Delays of the chips and the bus, loads of the nets, for the assembly given by the options of baue().  mhz = clock of\n"
         "/// the U8001 with the parts that belong to it: 4 (the board as drawn) or an entry of \"tempo\" in laufzeiten.json.\n"
         "const Zeittabelle& zeiten(bool em256 = false, bool ram512 = false, int mhz = 4, bool ram4m = false);\n"
         "bool kenntTempo(int mhz);\n"
         "/// Position of JP401 that belongs to it: clock of the U8001 = oscillator / teiler\n"
         "int teiler(int mhz);\n\n"
         "}  // namespace em1024\n}  // namespace emnetz\n")

    teile, typen = {}, {}                                # per assembly (ref, type key); type key -> load of its values
    for (name, brett), (zusatz, daten) in itertools.product(bretter.items(), tempi.items()):
        teile[name, zusatz] = []
        for ref in sorted(brett.parts, key=netzliste.natural):
            p = brett.parts[ref]
            t = p.typ.name
            if t not in OHNE_ZEITEN and (t in TYPEN or t.startswith("GAL_")):
                key = daten.teil(p)[0]
                teile[name, zusatz].append((ref, key))
                typen[key] = zehntel(daten.last_pf(p), f"{key}: load")
    daten = tempi[""]

    c = [kopf, "#include \"em1024_zeiten.gen.h\"\n\n#include \"em1024_netz.gen.h\"\n\nnamespace emnetz {\nnamespace em1024 {\nnamespace {\n\n"]

    schon = set()

    def tabelle(name, gruppen, eigen=()):
        """eigen: {group: suffix} for the groups that differ between the tables."""
        rows = []
        for key, werte, last in gruppen:
            ident, text, n = _gruppe(key, werte, dict(eigen).get(key, ""))
            if ident not in schon:
                c.append(text)
            schon.add(ident)
            rows.append(f'    {{"{key}", {last}, {ident}, {n}}},\n')
        c.append(f"const Zeitgruppe {name}[] = {{\n" + "".join(rows) + "};\n\n")

    keys = sorted(typen)
    tabelle("GRUPPEN", [(k, daten.parts[k], typen[k]) for k in keys])
    for zusatz, d in tempi.items():
        busse = [(k, v, 0) for k, v in d.bus.items() if k != "last"]   # "last" is used up in NETZE and nsJePf
        tabelle(f"BUS{zusatz}", busse, {"u8001": zusatz})

    for name, brett in bretter.items():
        gross = name.upper()
        for zusatz in tempi:
            c.append(f"const Teilzeit TEILE_{gross}{zusatz}[] = {{\n"
                     + "".join(f'    {{"{r}", &GRUPPEN[{keys.index(k)}]}},\n' for r, k in teile[name, zusatz]) + "};\n\n")
        for lage, d in {d.teiler: d for d in tempi.values()}.items():        # JP401 joins other nets
            board = laufzeit.Board(d, brett, leitungen=mm)
            feld, rows = f"NETZE_{gross}_D{lage}", []
            for netzname in m.names:
                root = board.root.get(netzname, netzname)    # open pins of chips are not in root: no load, no trace
                rows.append(f"    {{{round(board.pf(root) * 10)}, {round(board.weg(root) * 10)}}},  // {netzname}\n")
            c.append(f"const Netzlast {feld}[] = {{\n" + "".join(rows) + "};\n"
                     f"static_assert(sizeof({feld}) / sizeof({feld}[0]) == ANZAHL_NETZE, \"one entry per net\");\n\n")
        for zusatz in tempi:
            c.append(f"const Zeittabelle TABELLE_{gross}{zusatz} = {{TEILE_{gross}{zusatz}, {len(teile[name, zusatz])}, BUS{zusatz}, {len(busse)}, "
                     f"NETZE_{gross}_D{tempi[zusatz].teiler}, ANZAHL_NETZE, {zehntel(daten.b('last', 'ns_je_pf'), 'ns_je_pf')}}};\n")
        c.append("\n")
    c.append("}  // namespace\n\nconst Zeittabelle& zeiten(bool em256, bool ram512, int mhz, bool ram4m) {\n"
             + "".join(f"    if (mhz == {z[2:]}) return ram4m ? TABELLE_VOLL4M{z} : !em256 ? TABELLE_VOLL{z} : ram512 ? TABELLE_EM256_512{z} : TABELLE_EM256{z};\n" for z in tempi if z)
             + "    return ram4m ? TABELLE_VOLL4M : !em256 ? TABELLE_VOLL : ram512 ? TABELLE_EM256_512 : TABELLE_EM256;\n}\n\n"
             "bool kenntTempo(int mhz) { return mhz == 4" + "".join(f" || mhz == {z[2:]}" for z in tempi if z) + "; }\n"
             "int teiler(int mhz) { return " + "".join(f"mhz == {z[2:]} ? {d.teiler} : " for z, d in tempi.items() if z) + f"{tempi[''].teiler}; }}\n\n"
             "}  // namespace em1024\n}  // namespace emnetz\n")
    return h, "".join(c)


def erzeuge(board=None, netz=None):
    """Texts of the generated files, in the order of DATEIEN."""
    netz = pathlib.Path(netz or netzliste.NETZ)
    board = board or netzliste.bau(netz)
    for ref, p in board.parts.items():
        t = p.typ.name
        if t not in TYPEN and not t.startswith("GAL_") and t not in OHNE_BAUSTEIN:
            raise netzliste.Error(f"{ref}: no C++ model for part type {t}")
    m = Modell(board)
    bretter = bestueckungen(board, netz)
    kopf = ("// GENERATED by mutos8k tools/em1024/cpp.py -- do not edit.\n"
            f"// Sources: em1024mmu/schaltung/em1024mmu.net, em1024mmu/gal/*.pld; sha256 {pruefsumme(netz)}\n")

    h = [kopf, "#pragma once\n\n#include <cstddef>\n\n#include \"platine.h\"\n\nnamespace emnetz {\nnamespace em1024 {\n\n",
         "/// Net numbers (before the wires join them)\nenum : int {\n"]
    h += [f"    {k},\n" for k in m.konst]
    h.append(f"    ANZAHL_NETZE\n}};\n\n/// Creates nets, wires, pulls and chips in an empty Platine.\n"
             "void baue(Platine& p, const Optionen& opt);\n\n}  // namespace em1024\n}  // namespace emnetz\n")

    c = [kopf, "#include \"em1024_netz.gen.h\"\n\n#include <string>\n#include <vector>\n\n#include \"bausteine.h\"\n#include \"gal22v10.h\"\n"
         "#include \"u855.h\"\n\nnamespace emnetz {\nnamespace em1024 {\nnamespace {\n\n"]
    c.append("const char* const NETZNAMEN[] = {\n" + "".join(f"    \"{n}\",\n" for n in m.names) + "};\n\n")

    refs = sorted(board.parts, key=netzliste.natural)
    pins = [(ref, num) for ref in refs for num in sorted(board.parts[ref].typ.pins, key=netzliste.natural) if (ref, num) in m.pinnetz]
    c.append("struct PinEintrag { const char* ref; const char* pin; int netz; bool em256; };  // em256: fitted there too\n"
             "const PinEintrag PINS[] = {\n"
             + "".join(f"    {{\"{r}\", \"{n}\", {m.netz(r, n)}, {str(r in bretter['em256'].parts).lower()}}},\n" for r, n in pins)
             + "};\n\n")

    quellen = sorted(set(board.gals.values()) | ({"mode_diag"} if "mode" in board.gals.values() else set()))
    varianten = {}                                       # GAL source -> C++ expression of the program
    for q in quellen:
        text = _gal(q, platine.gal_info(q))
        c.append(f"// ---- {q}.pld\n" + text + "\n")
        varianten[q] = f"{q}_prog"
        if q in bretter["em256"].gals.values() or (q == "mode_diag" and "mode" in bretter["em256"].gals.values()):
            anders = _gal(f"{q}_em256", platine.gal_info(q, "em256"))
            if anders.replace(f"{q}_em256", q) != text:
                c.append(f"// ---- {q}.pld, variant em256\n" + anders + "\n")
                varianten[q] = f"(opt.em256 ? {q}_em256_prog : {q}_prog)"
        vier = _gal(f"{q}_voll4m", platine.gal_info(q, "voll4m"))
        if vier.replace(f"{q}_voll4m", q) != text:
            c.append(f"// ---- {q}.pld, variant voll4m\n" + vier + "\n")
            varianten[q] = f"(opt.ram4m ? {q}_voll4m_prog : {varianten[q]})"
    c.append("}  // namespace\n\nvoid baue(Platine& p, const Optionen& opt) {\n    Netzwerk& n = p.netz;\n"
             "    for (const char* name : NETZNAMEN) n.neuesNetz(name);\n\n    // series resistors, jumpers (JP109 both ways, "
             "JP301 by RAM size, JP401 by clock) and the wires of em256\n")

    def draehte(gekreuzt, teiler=4):
        idx = {n: i for i, n in enumerate(m.names)}

        def paar(a, b):                                  # the first net names the joined one: keep MAn (shadow reads it)
            if b == netzliste.VCC or re.fullmatch(r"MA\d+", b) and not re.fullmatch(r"MA\d+", a):
                a, b = b, a
            return m.konst[idx[a]], m.konst[idx[b]]
        return {name: [paar(a, b) for a, b in platine.draehte(brett, gekreuzt, teiler)] for name, brett in bretter.items()}

    gerade, gekreuzt = draehte(False), draehte(True)
    halb = draehte(False, 2)                             # JP401 on 8 MHz
    for (a, b), maske in _je({k: [x for x in v if x in gekreuzt[k] and x in halb[k]] for k, v in gerade.items()}):
        c.append(_wenn([f"n.verbinde({a}, {b});"], maske))
    for bedingung, hier, dort in (("    if (opt.takt8) {\n", halb, gerade), ("    } else {\n", gerade, halb)):
        c.append(bedingung)
        for (a, b), maske in _je({k: [x for x in v if x not in dort[k]] for k, v in hier.items()}):
            c.append(_wenn([f"n.verbinde({a}, {b});"], maske, "        "))
    c.append("    }\n")
    for bedingung, hier, dort in (("    if (opt.jp109Gekreuzt) {\n", gekreuzt, gerade), ("    } else {\n", gerade, gekreuzt)):
        c.append(bedingung)
        for (a, b), maske in _je({k: [x for x in v if x not in dort[k]] for k, v in hier.items()}):
            c.append(_wenn([f"n.verbinde({a}, {b});"], maske, "        "))
    c.append("    }\n")

    c.append("\n    // supply and pull resistors\n")
    idx = {n: i for i, n in enumerate(m.names)}
    c.append(f"    n.treibe(n.neuerTreiber({bezeichner(netzliste.VCC)}, \"VCC\"), Pegel::H);\n"
             f"    n.treibe(n.neuerTreiber({bezeichner(netzliste.GND)}, \"GND\"), Pegel::L);\n")
    for (net, hoch), maske in _je({k: platine.pulls(v) for k, v in bretter.items()}):
        c.append(_wenn([f"n.setzePull({m.konst[idx[net]]}, Pegel::{'H' if hoch else 'L'});"], maske))

    c.append("\n    // chips\n")

    def baustein(ref, brett):
        t = brett.parts[ref].typ.name
        typ = brett.parts[ref].typ
        if t.startswith("GAL_"):
            q = brett.gals[ref]
            nums = [str(k) for k in range(1, 24) if k != 12]
            prog = f"opt.diagnose ? {varianten['mode_diag']} : {varianten['mode']}" if q == "mode" else varianten[q]
            cls, extra = "Gal22V10", prog
        elif t in TYPEN:
            cls, namen, extra = TYPEN[t]
            if brett.parts[ref].value.startswith("AS6C1008"):   # 128K x 8: A17/A18 are CE2 (tied high) and open
                namen, extra = [x for x in namen if x not in ("A17", "A18")], "17"
            fehlt = [x for x in namen if x not in typ.num]
            if fehlt:
                raise netzliste.Error(f"{ref} ({t}): pin {', '.join(fehlt)} unknown")
            nums = [typ.num[x] for x in namen]
            if brett.parts[ref].value == platine.RAM4M_VALUE:
                k = namen.index("A18") + 1                     # A19, A20: wires TP301, TP302
                return (f"p.teile[\"{ref}\"] = &n.neu<{cls}>(std::string(\"{ref}\"), std::vector<int>{{"
                        + ", ".join([m.netz(ref, x) for x in nums[:k]] + [m.konst[m.names.index(brett.parts[ref].nets[a])] for a in ("A19", "A20")]
                                    + [m.netz(ref, x) for x in nums[k:]]) + "}, 21);")
        else:
            return None
        args = ", ".join(m.netz(ref, k) for k in nums)
        args = f"std::vector<int>{{{args}}}" + (f", {extra}" if extra else "")
        return f"p.teile[\"{ref}\"] = &n.neu<{cls}>(std::string(\"{ref}\"), {args});"

    for ref in refs:
        zeilen = _je({k: [z] if ref in v.parts and (z := baustein(ref, v)) else [] for k, v in bretter.items()})
        for z, maske in zeilen:
            c.append(_wenn([z], maske))

    c.append("\n    // resistors between an output and a net that others drive at times\n")
    mm, daten = json.loads(LEITUNGEN.read_text(encoding="ascii")), laufzeit.lade()

    def ziehen(brett):
        board = laufzeit.Board(daten, brett, leitungen=mm)
        return [f"p.teile[\"{ref}\"] = &n.neu<Ziehwiderstand>(std::string(\"{ref}\"), std::vector<int>{{{m.konst[idx[a]]}, {m.konst[idx[b]]}}}, "
                f"{math.ceil(board.rc(ref) * 10)});" for ref, a, b, _ in platine.folger(brett)]
    for z, maske in _je({k: ziehen(v) for k, v in bretter.items()}):
        c.append(_wenn([z], maske))

    c.append("\n    for (const PinEintrag& e : PINS)\n        if (!opt.em256 || e.em256) p.pins[std::string(e.ref) + \".\" + e.pin] = e.netz;\n"
             "}\n\n}  // namespace em1024\n}  // namespace emnetz\n")
    return ("".join(h), "".join(c), *_zeiten(m, netz, bretter))


def schreibe(ziel, texte):
    ziel.mkdir(parents=True, exist_ok=True)
    for name, text in zip(DATEIEN, texte):
        (ziel / name).write_text(text, encoding="ascii")


def standardziel():
    e = emu.emulator()
    return None if e is None else pathlib.Path(e) / "core" / "cards" / "em_netz"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--netz")
    ap.add_argument("--ziel")
    ap.add_argument("--pruefen", action="store_true")
    a = ap.parse_args()
    ziel = pathlib.Path(a.ziel) if a.ziel else standardziel()
    if ziel is None:
        print("cpp.py: emulator not found (set K1520EMU or use --ziel)", file=sys.stderr)
        return emu.SKIP
    try:
        texte = erzeuge(netz=a.netz)
    except (netzliste.Error, gal.Error, laufzeit.Error, OSError, ValueError) as e:
        print(f"cpp.py: {e}", file=sys.stderr)
        return 2
    if a.pruefen:
        alt = [(ziel / n).read_text(encoding="ascii") if (ziel / n).is_file() else None for n in DATEIEN]
        anders = [n for n, x, y in zip(DATEIEN, alt, texte) if x != y]
        print("cpp.py: " + (f"not up to date: {', '.join(anders)}" if anders else "generated files are up to date"))
        return 1 if anders else 0
    schreibe(ziel, texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())
