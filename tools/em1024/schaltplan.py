#!/usr/bin/env python3
"""Write the KiCad 9 project of the EM1024/MMU board (em1024mmu/kicad/) from em1024mmu/schaltung/.  Stdlib only.

  schaltplan.py schreiben           write the project: symbols, connector footprint, one sheet per function group
  schaltplan.py pruefen             committed files == generated files (exit 1 if not)
  schaltplan.py gehaeuse FPDIR SYMDIR
        every footprint exists in the KiCad library FPDIR (or in em1024.pretty) and has exactly the pads of its symbol;
        pin numbers against the KiCad symbols in SYMDIR where KiCad has the type (names are normalised)
  schaltplan.py netzliste FILE      compare a net list exported by kicad-cli (sch export netlist --format kicadxml) with em1024mmu.net

The files are generated: change schaltung/em1024mmu.net (circuit), schaltung/anordnung.json (places on the sheets) or the
.pld files, not the schematic.  Inside a sheet every connection is a drawn wire or a bus (router: leitweg.py); global labels join the sheets.
"""
import math
import multiprocessing
import os
import pathlib
import re
import sys
import textwrap
import uuid
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import anordnung  # noqa: E402
import leitweg  # noqa: E402
import netzliste  # noqa: E402

ZIEL = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "kicad"
PROJ, LIB = "em1024mmu", "em1024"
DATE, REV = "2026-12-23", "0.1 draft"
P = 2.54
PAPER = {"A3": (420, 297), "A2": (594, 420), "A1": (841, 594)}


def uid(*key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "em1024mmu/" + "/".join(map(str, key))))


def f(x):
    s = f"{x:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def eff(just="", hide=False, size=1.27):
    return f"(effects (font (size {f(size)} {f(size)}))" + (f" (justify {just})" if just else "") + (" (hide yes)" if hide else "") + ")"


def prop(name, val, x, y, just="", hide=False, size=1.27, angle=0):
    return f"(property {q(name)} {q(val)} (at {f(x)} {f(y)} {angle}) {eff(just, hide, size)})"


def nice(name):
    """/OE -> ~{OE} (overbar)."""
    return re.sub(r"^/(.*)$", r"~{\1}", name)


# ---------------------------------------------------------------- symbols
class Unit:
    """One drawing unit of a symbol.  Coordinates in grid steps, x to the right, y DOWN; pins: number -> (x, y, direction out)."""

    def __init__(self, shape, left=(), right=(), top=(), bottom=(), names=None, w=0, long=0):
        self.shape, self.names, self.pins, self.long = shape, names or {}, {}, long
        left, right = list(left), list(right)
        self.args = (left, right, top, bottom, names, w, long)
        if shape == "box":
            rows = max(len(left), len(right))
            wl, wr = (max([len(self.names[p].strip("/")) for p in side if p] or [0]) for side in (left, right))
            self.w = w or max(3, math.ceil(((wl + wr) * 1.1 + 5) / 2 / P))
            self.y0, self.y1 = -1, rows
        elif shape == "FF":
            self.w, self.y0, self.y1, left, right = 3, -1, 3, [left[0], None, left[1]], [right[0], None, right[1]]
        elif shape == "PWR":
            self.w, self.y0, self.y1 = 2, 1, 3
        elif shape == "INV":
            self.w, self.y0, self.y1 = 1, -1, 1
        elif shape in ("C", "CP"):
            self.w, self.y0, self.y1 = 1, 1, 3
        else:
            self.w, self.y0, self.y1 = 1, -1, 1
        arm = {"box": self.w + 1 + long, "FF": 4, "PWR": 3, "INV": 2, "TP": 0, "C": 0, "CP": 0}.get(shape, 2)
        for side, x, d in ((left, -arm, leitweg.L), (right, arm, leitweg.R)):
            for i, p in enumerate(side):
                if p:
                    self.pins[p] = (x, i + (2 if shape == "PWR" else 0), d)
        if shape in ("PWR", "C", "CP"):
            self.pins[top[0]], self.pins[bottom[0]] = (0, 0, leitweg.U), (0, 4, leitweg.D)
        elif shape == "FF":
            self.pins[top[0]], self.pins[bottom[0]] = (0, -2, leitweg.U), (0, 4, leitweg.D)
        elif shape == "TP":
            self.pins = {p: (0, 0, leitweg.D) for p in left if p}
        elif shape == "box":
            for p in top:
                self.pins[p] = (0, -2, leitweg.U)
            for p in bottom:
                self.pins[p] = (0, rows + 1, leitweg.D)


def natural(s):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


BUS = {"DB": (0, 7), "AB": (0, 15), "KD": (0, 7), "BD": (0, 15), "MA": (1, 19), "AD": (0, 15), "LA": (12, 15), "SG": (0, 3), "CTX": (0, 3), "PD": (3, 7),
       "IDB": (0, 15), "IDED": (0, 15), "ST": (0, 3), "SN": (0, 3), "ATA": (0, 3)}


def bus_of(net):
    m = re.fullmatch(r"([A-Z]+)(\d+)", net or "")
    return m[1] if m and m[1] in BUS and BUS[m[1]][0] <= int(m[2]) <= BUS[m[1]][1] else None


def bus_label(b):
    return f"{b}[{BUS[b][0]}..{BUS[b][1]}]"


def by_net(p, wanted):
    """Pin numbers of a part in the order of net names; '-' = gap, 'NAME*' = all pins with this net."""
    out, free = [], {n: [k for k, v in p.nets.items() if v == n] for n in p.nets.values() if n}
    for n in wanted:
        if n == "-":
            out.append(None)
        elif n.endswith("*"):
            out += free.pop(n[:-1])
        else:
            out.append(free[n].pop(0))
    return out


def plain(net):
    """Net name -> pin name on a plug."""
    n = net.replace("X1_", "").replace("X2_", "")
    n = re.sub(r"^IDED", "D", n)
    n = "KEY" if n == "IDE20" else n
    return "/" + n[1:] if n[0] == "N" and n != "NC" else n


GROUP = {"LA": 0, "SG": 1, "IDX": 2, "CTX": 3}         # order of the signals at the mapper RAMs
DATA = re.compile(r"[12]?[ADQBY]\d|A\d+|DQ\d")


def rank(net):
    """Sort key of a signal: buses in their order, open and supply pins at the end."""
    if net is None or net in POWER:
        return (2, 0, [str(net)])
    if net in ("PV", "PW", "PX"):                       # bits 0..2 of the bus PD
        return (0, 9, ["PD", "PVPWPX".index(net) // 2, ""])
    m = re.fullmatch(r"([A-Z]+)\d+P?", net)
    return (0 if bus_of(net) or net == "IDX8" else 1, GROUP.get(m[1], 9) if m else 9, natural(net))


def in_order(p, left, right):
    """The pin rows of a driver, latch or RAM in the order of the signals, not of the pin numbers: the layout exchanges equivalent pins.
    Gaps, control pins and the fixed address pins of the RAMs keep their row."""
    t, left, right = p.typ, list(left), list(right)

    def rows(side):
        return [i for i, n in enumerate(side) if n and DATA.fullmatch(t.pins[n][0])]
    a, b = rows(left), rows(right)
    if t.name == "RN9":
        gap = None in right
        nums = sorted((n for n in right if n), key=lambda n: (p.nets[n] in POWER or p.nets[n] is None, bus_of(p.nets[n]) is not None, rank(p.nets[n])))
        if gap:                                         # RN703: the piece of bus needs a row above its first pin
            nums.insert(next(i for i, n in enumerate(nums) if bus_of(p.nets[n])), None)
        return left, nums
    if t.name in ("SRAM28", "AS6C4008"):
        for side, at in ((left, a), (right, b)):
            for i, n in zip(at, sorted((side[i] for i in at), key=lambda n: rank(p.nets[n]))):
                side[i] = n
    elif len(a) == len(b):
        pairs = [(left[i], right[k]) for i, k in zip(a, b)]
        lead = next((k for k in (0, 1) if all(bus_of(p.nets[q[k]]) for q in pairs)), 0)
        pairs.sort(key=lambda q: (rank(p.nets[q[lead]]), rank(p.nets[q[1 - lead]])))
        for i, k, q in zip(a, b, pairs):
            left[i], right[k] = q
    return left, right


def layout(p):
    """Drawing units of a part and the name of its library symbol; a part with exchanged pins gets a symbol of its own."""
    units, name = _layout(p)
    if p.typ.name not in ("74x245", "74x244", "74x573", "74x574", "74x273", "74HCT646", "SRAM28", "AS6C4008", "RN9"):
        return units, name
    changed = False
    for k, u in units.items():
        if u.shape == "box":
            left, right = in_order(p, *u.args[:2])
            if (left, right) != u.args[:2]:
                units[k], changed = Unit("box", left, right, *u.args[2:]), True
    return units, f"{name}_{p.ref}" if changed else name


def _layout(p):
    """Drawing units of a part, {unit number: Unit}, and the name of the library symbol."""
    t, nm = p.typ, {n: a for n, (a, _) in p.typ.pins.items()}
    pw = {"top": [n for n, _, _ in t.top], "bottom": [n for n, _, _ in t.bottom]}
    if p.ref in ("X1", "X2", "X11"):
        used = [n for n in anordnung.PLUG[p.ref]]
        nm = {n: plain(p.nets[n] or "NC") for n in t.pins}
        right = by_net(p, used)
        nc = [n for n, v in p.nets.items() if v is None]
        half = (len(nc) + 1) // 2
        return {1: Unit("box", (), right, names=nm, w=4, long=1), 2: Unit("box", nc[:half], nc[half:], names=nm, w=4, long=1)}, f"{p.typ.name}_{p.ref}"
    if t.name == "IDE40":
        nm = {n: plain(p.nets[n] or "NC") for n in t.pins}
        return {1: Unit("box", by_net(p, anordnung.PLUG["X3"]) + [n for n, v in p.nets.items() if v is None], (), names=nm, w=4)}, t.name
    if t.name == "74x74":
        return {1: Unit("FF", ("2", "3"), ("5", "6"), "4", "1", nm), 2: Unit("FF", ("12", "11"), ("9", "8"), ("10",), ("13",), nm),
                3: Unit("PWR", names=nm, **pw)}, t.name
    if t.name == "74x240":
        inv = {k + 2: Unit("INV", (a,), (y,), names=nm) for k, (a, y) in enumerate((("17", "3"), ("15", "5"), ("13", "7"), ("11", "9")))}
        return {1: Unit("box", ("2", "4", "6", "8", None, "1"), ("18", "16", "14", "12"), names=nm), **inv, 6: Unit("PWR", ("19",), names=nm, **pw)}, t.name
    if t.name == "74x244":
        return {1: Unit("box", ("2", "4", "6", "8", None, "1"), ("18", "16", "14", "12"), names=nm),
                2: Unit("box", ("17", "15", "13", "11", None, "19"), ("3", "5", "7", "9"), names=nm), 3: Unit("PWR", names=nm, **pw)}, t.name
    if t.name == "Z8001":
        o = {v: k for k, v in nm.items()}
        g = [None]
        left = [o[x] for x in ("CLK", "/RESET", "/WAIT", "/STOP", "/BUSREQ", "/MI")] + g + [o[x] for x in ("/NMI", "/VI", "/NVI", "/SEGT")] + g + [o["RES"]]
        right = ([o[f"AD{i}"] for i in range(16)] + g + [o[f"SN{i}"] for i in range(7)] + g + [o[f"ST{i}"] for i in range(4)] + g
                 + [o[x] for x in ("/AS", "/DS", "/MREQ", "R/W", "B/W", "N/S")] + g + [o["/BUSACK"], o["/MO"]])
        return {1: Unit("box", left, right, names=nm), 2: Unit("PWR", names=nm, **pw)}, t.name
    if t.name.startswith("GAL_"):
        def key(n):
            net = p.nets[n]
            return (net is None or net in POWER, not bus_of(net), natural(net) if bus_of(net) else [int(n)])
        ins, outs = (sorted((n for n, (_, ty) in t.pins.items() if (ty in ("output", "open_collector")) == o and ty != "power_in"), key=key) for o in (False, True))
        nets = [bus_of(p.nets[n]) for n in ins]
        k = next((i for i, b in enumerate(nets) if not b), 0)
        ins = ins[:k] + ([None] if k else []) + ins[k:]
        if p.ref in anordnung.PINS:
            ins = by_net(p, anordnung.PINS[p.ref])
        return {1: Unit("box", ins, outs, names=nm), 2: Unit("PWR", names=nm, **pw)}, t.name
    if t.shape in ("C", "CP"):
        return {1: Unit(t.shape, top=["1"], bottom=["2"], names=nm)}, t.name
    if t.shape != "box" or t.name in ("JP2", "TP", "RAMPIN"):
        return {1: Unit(t.shape if t.shape != "box" else t.name, [x[0] for x in t.left], [x[0] for x in t.right], names=nm)}, t.name
    left, right = ([x and x[0] for x in side] for side in (t.left, t.right))
    if p.ref == "RN703":
        right[4:4] = [None]
    if t.name == "SRAM28":                               # gaps between the groups: the piece of bus needs a row above its first pin
        cut = (4,) if p.sheet == "pio" else (8, 9, 13)
        left = [y for i, x in enumerate(left) for y in ([None, x] if i in cut else [x])]
    if t.top and p.ref[0] == "U" and p.nets[t.top[0][0]] == "+5V":
        return {1: Unit("box", left, right, names=nm), 2: Unit("PWR", names=nm, **pw)}, t.name + ("_ATTR" if p.ref == "U203" else "")
    return {1: Unit("box", left, right, names=nm, **pw)}, t.name + ("_LA" if p.ref == "RN703" else "")


LINE = "(stroke (width 0.254) (type default)) (fill (type %s))"


def body(u):
    """Graphics of a unit in library coordinates (y up)."""
    def line(*pts, fill="none"):
        return "(polyline (pts " + " ".join(f"(xy {f(x)} {f(-y)})" for x, y in pts) + ") " + LINE % fill + ")"

    def circle(x, y, r):
        return f"(circle (center {f(x)} {f(-y)}) (radius {f(r)}) " + LINE % "none" + ")"
    s = u.shape
    if s in ("box", "FF", "PWR"):
        r = [f"(rectangle (start {f(-u.w * P)} {f(-u.y0 * P)}) (end {f(u.w * P)} {f(-u.y1 * P)}) " + LINE % "background" + ")"]
        if s == "FF":
            r.append(line((-3 * P, 2 * P - 1), (-3 * P + 1.4, 2 * P), (-3 * P, 2 * P + 1)))
        return r
    if s == "INV":
        return [line((-P, -P), (-P, P), (1.6, 0), (-P, -P), fill="background"), circle(2.07, 0, 0.47)]
    if s in ("R", "F"):
        return ["(rectangle (start -2.54 0.9) (end 2.54 -0.9) " + LINE % "none" + ")"] + ([line((-2.54, 0), (2.54, 0))] if s == "F" else [])
    if s in ("C", "CP"):
        m = 2 * P
        r = [line((-1.7, m - 0.45), (1.7, m - 0.45)), line((-1.7, m + 0.45), (1.7, m + 0.45)), line((0, P), (0, m - 0.45)), line((0, 3 * P), (0, m + 0.45))]
        return r + ([line((-2.1, m - 1.4), (-1.1, m - 1.4)), line((-1.6, m - 1.9), (-1.6, m - 0.9))] if s == "CP" else [])
    if s == "BAT":
        return [line((-0.508, 2.032), (-0.508, -2.032)), line((0.508, 1.016), (0.508, -1.016)), line((-2.54, 0), (-0.508, 0)), line((2.54, 0), (0.508, 0))]
    if s == "JP2":
        return [circle(-1.9, 0, 0.64), circle(1.9, 0, 0.64), line((-1.9, -1.3), (1.9, -1.3))]
    if s == "TP":
        return [circle(0, -0.9, 0.9)]
    r = [line((-1.27, 1.27), (-1.27, -1.27), (1.27, 0), (-1.27, 1.27)), line((1.27, 1.27), (1.27, -1.27)), line((-2.54, 0), (2.54, 0))]
    return r + ([line((0, -1.524), (1.27, -2.794)), line((1.016, -1.27), (2.286, -2.54))] if s == "LED" else [])


def pin_length(u, x, d):
    return {"box": 1, "FF": 1, "PWR": 1, "INV": 1, "TP": 0, "C": 1, "CP": 1}.get(u.shape, 1) * P + u.long * P


def lib_symbol(name, p, units):
    t = p.typ
    small = t.shape != "box" or t.name in ("JP2", "TP", "RAMPIN")
    hide = "(pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))" if small else "(pin_names (offset 0.6)" + (" (hide yes))" if t.name.startswith("JP") else ")")
    ref = re.match(r"[A-Z]+", p.ref)[0]
    short = name.split(":")[-1]
    out = [f"(symbol {q(name)} {hide} (exclude_from_sim no) (in_bom yes) (on_board yes)",
           prop("Reference", ref, 0, 2 * P), prop("Value", t.name, 0, 1.3 * P), prop("Footprint", t.fp, 0, 0, hide=True),
           prop("Datasheet", "", 0, 0, hide=True), prop("Description", t.desc, 0, 0, hide=True)]
    for k, u in units.items():
        out.append(f"(symbol {q(f'{short}_{k}_1')} " + " ".join(body(u)))
        for n, (x, y, d) in u.pins.items():
            nm = "~" if u.shape in ("INV", "PWR") or name.endswith(("EFS58_X1", "EFS58_X2", "DIN64B_X11")) and u.names[n] == "NC" else nice(u.names[n])
            if u.shape == "FF":
                nm = {"1D": "D", "1C": "~", "/1S": "~{S}", "/1R": "~{R}", "2D": "D", "2C": "~", "/2S": "~{S}", "/2R": "~{R}",
                      "1Q": "Q", "/1Q": "~{Q}", "2Q": "Q", "/2Q": "~{Q}"}[u.names[n]]
            ang = {leitweg.L: 0, leitweg.R: 180, leitweg.U: 270, leitweg.D: 90}[d]
            out.append(f"(pin {t.pins[n][1]} line (at {f(x * P)} {f(-y * P)} {ang}) (length {f(pin_length(u, x, d))}) "
                       f"(name {q(nm)} {eff()}) (number {q(n)} {eff(size=1.0)}))")
        out[-1] += ")"
    return "\n\t".join(out) + "\n\t(embedded_fonts no))"


POWER = {
    "+5V": ("power_in", [(-0.762, 1.27, 0, 2.54), (0, 2.54, 0.762, 1.27), (0, 0, 0, 2.54)], 3.81),
    "GND": ("power_in", [(0, 0, 0, -1.27), (-1.27, -1.27, 1.27, -1.27), (-0.762, -1.778, 0.762, -1.778), (-0.254, -2.286, 0.254, -2.286)], -3.81),
    "PWR_FLAG": ("power_out", [(0, 0, 0, 1.27), (0, 1.27, -1.016, 1.905), (-1.016, 1.905, 0, 2.54), (0, 2.54, 1.016, 1.905), (1.016, 1.905, 0, 1.27)], 3.81),
}


def power_symbol(name, full):
    ty, lines, ty_ = POWER[name]
    g = " ".join(f"(polyline (pts (xy {f(a)} {f(b)}) (xy {f(c)} {f(d)})) (stroke (width 0) (type default)) (fill (type none)))" for a, b, c, d in lines)
    return (f"(symbol {q(full)} (power) (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n\t"
            + "\n\t".join([prop("Reference", "#PWR" if ty == "power_in" else "#FLG", 0, 0, hide=True), prop("Value", name, 0, ty_), prop("Footprint", "", 0, 0, hide=True),
                           prop("Datasheet", "", 0, 0, hide=True), prop("Description", "", 0, 0, hide=True)])
            + f"\n\t(symbol {q(name + '_0_1')} {g})\n\t(symbol {q(name + '_1_1')} (pin {ty} line (at 0 0 90) (length 0) (name {q(name)} {eff()}) (number \"1\" {eff()})))\n\t(embedded_fonts no))")


# ---------------------------------------------------------------- one sheet
def turn(x, y, d, rot):
    """rot = 0 or 270 (first pin on top)."""
    return (x, y, d) if not rot else (-y, x, (d + 1) & 3)


class Sheet:
    """Places the units as anordnung.json says, draws buses and wires with the router of leitweg.py."""

    def __init__(self, name, board, where):
        self.name, self.b, self.where = name, board, where      # where: net -> set of sheets
        self.title, self.nr = netzliste.SHEETS[name]
        self.plan = anordnung.SHEETS[name]
        self.w, self.h = PAPER[self.plan["paper"]]
        self.items, self.used, self.pwr = [], {}, 0
        self.path = f"/{uid('root')}/{uid('sheet', name)}"
        self.r = leitweg.Router(int(self.w / P), int(self.h / P))
        self.r.block(self.r.w - 48, self.r.h - 17, self.r.w, self.r.h)      # title block
        self.busses, self.sig, self.ties, self.entries, self.labels = {}, {}, [], [], []

    def k(self, kind, *a):
        return uid(self.name, kind, *a)

    def wire(self, x0, y0, x1, y1, kind="wire"):
        """Grid coordinates."""
        c = [f(v * P) for v in (x0, y0, x1, y1)]
        self.items.append(f"({kind} (pts (xy {c[0]} {c[1]}) (xy {c[2]} {c[3]})) (stroke (width 0) (type default)) (uuid {q(self.k(kind, *c))}))")

    def dot(self, x, y):
        self.items.append(f"(junction (at {f(x * P)} {f(y * P)}) (diameter 0) (color 0 0 0 0) (uuid {q(self.k('j', x, y))}))")

    def note(self, text, x, y, size=1.27, just="left"):
        """Free text, millimetres."""
        self.items.append(f"(text {q(text)} (exclude_from_sim no) (at {f(x)} {f(y)} 0) {eff(just, size=size)} (uuid {q(self.k('t', text, f(x), f(y)))}))".replace("\\\\n", "\\n"))

    def power(self, name, gx, gy, d):
        """Supply symbol at a grid node, pointing in direction d."""
        x, y = gx * P, gy * P
        ang = {leitweg.U: 0, leitweg.L: 90, leitweg.D: 180, leitweg.R: 270}[d] if name != "GND" else {leitweg.D: 0, leitweg.R: 90, leitweg.U: 180, leitweg.L: 270}[d]
        self.pwr += 1
        self.used[name] = power_symbol(name, f"{LIB}:{name}")
        ref = f"#{'FLG' if name == 'PWR_FLAG' else 'PWR'}{self.nr}{self.pwr:03d}"
        dx, dy = leitweg.DX[d], leitweg.DY[d]
        r = 3.2 if dx else 3.7
        # the text angle is relative to the symbol, KiCad mirrors the justification with it
        self.items.append(f"(symbol (lib_id {q(LIB + ':' + name)}) (at {f(x)} {f(y)} {ang}) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) "
                          f"(uuid {q(self.k('pwr', self.pwr))})\n\t" + "\n\t".join([
                              prop("Reference", ref, x, y, hide=True), prop("Value", name, x + dx * r, y + dy * r, "left" if dx else "", hide=name == "GND", angle=90 if dx else 0, size=1.0),
                              prop("Footprint", "", x, y, hide=True), prop("Datasheet", "", x, y, hide=True), prop("Description", "", x, y, hide=True)])
                          + f"\n\t(pin \"1\" (uuid {q(self.k('pwrpin', self.pwr))}))\n\t(instances (project {q(PROJ)} (path {q(self.path)} (reference {q(ref)}) (unit 1)))))")

    # ------------------------------------------------------------ nets of the sheet
    def net(self, table, name, bus=False):
        if name not in table:
            table[name] = leitweg.Net(len(self.r.nets) + 1, name, bus)
            self.r.nets[len(self.r.nets) + 1] = table[name]
        return table[name]

    def fix(self, net, nodes):
        """Fixed straight piece through the given neighbouring nodes."""
        for a, b in zip(nodes, nodes[1:]):
            d = self.r.step.index(b - a)
            net.fixed.add((a, d) if d < 2 else (b, d ^ 2))
        for n in nodes:
            self.r.pin[n] = net.idx

    def symbol(self, p, no, x, y, rot=0):
        units, name = layout(p)
        u = units[no]
        self.used[name] = lib_symbol(f"{LIB}:{name}", p, units)
        t, box = p.typ, u.shape in ("box", "FF")
        X, Y = x * P, y * P
        texts = []                                      # graphic remarks
        ref = p.ref
        fun = anordnung.TEXT.get(f"{p.ref}.{no}", p.text if no == 1 and u.shape != "PWR" else "")
        if box:
            top = Y + u.y0 * P
            if u.shape == "FF" or any(d == leitweg.U for _, _, d in u.pins.values()):
                pr = [(X - u.w * P - 1.2, top - 1.2, "left"), (X + 0.8, top - 1.2, "left")]
            else:
                pr = [(X - u.w * P, top - 3.0, "left"), (X - u.w * P, top - 1.1, "left")]
            width = max(12, int((u.w * 2 + 1) * P / 0.95))
            lines = textwrap.wrap(fun, width)
            bx, by = (X - u.w * P, Y + u.y1 * P + 1.4) if u.shape == "box" and not any(d == leitweg.D for _, _, d in u.pins.values()) else (X + 0.9, Y + u.y1 * P + 1.4)
            if u.shape == "FF":
                lines = textwrap.wrap(fun, 14)
            for i, l in enumerate(lines):
                texts.append((l, bx, by + 1.75 * i))
            n = math.ceil(len(lines) * 1.75 / P)
            self.r.block(x - u.w, y + u.y0 - (1 if u.shape == "FF" or pr[0][1] == pr[1][1] else 2), x + u.w, y + u.y1 + (n if u.shape == "box" else 0))
            if u.long:
                self.r.block(x - u.w - u.long, y - 1, x + u.w + u.long, y + u.y1)
            if u.shape == "FF" and lines:
                self.r.block(x + 1, y + u.y1, x + 1 + math.ceil(max(map(len, lines)) * 0.95 / P), y + u.y1 + n)
        elif u.shape == "PWR":
            pr = [(X, Y + 2 * P, ""), (X, Y + 2.6 * P, "")]
            self.r.block(x - 2, y + 1, x + 2, y + 3)
        elif u.shape in ("C", "CP"):
            pr = [(X + 1.0, Y + 1.25 * P, "left"), (X + 1.0, Y + 2.85 * P, "left")]
            self.r.block(x - 1, y + 1, x + 3, y + 3)
        elif u.shape == "INV":
            pr = [(X + 0.2, Y - 1.9, "left"), (X, Y + 3.2, "")]
            self.r.block(x - 1, y - 1, x + 1, y + 1)
        elif u.shape == "TP":
            pr = [(X + 1.5, Y - 1.9, "left"), (X + 1.5, Y - 0.3, "left")]
            self.r.block(x, y - 1, x + 3, y - 1)
        elif rot:
            pr = [(X + 1.6, Y - 0.9, "left"), (X + 1.6, Y + 0.9, "left")]
            self.r.block(x - 1, y - 1, x + 3, y + 1)
        else:
            pr = [(X - 0.4, Y - 1.9, "right"), (X + 0.4, Y - 1.9, "left")]
            if t.name in ("JP2", "LED"):
                pr = [(X, Y - (2.3 if t.name == "JP2" else 3.6), ""), (X, Y + 2.2, "")]
            if t.name == "LED":
                pr = [(X - 1.0, Y - 2.2, "right"), (X + 3.2, Y - 2.2, "left")]
            self.r.block(x - 1, y - 1, x + 1, y + (1 if t.name in ("JP2",) else 0))
            if fun and t.name != "LED":
                texts.append((fun, X - 2 * P, Y + (4.2 if t.name == "JP2" else 2.4)))
                self.r.block(x - 2, y + 1, x - 2 + int(len(fun) * 0.95 / P), y + (2 if t.name == "JP2" else 1))
        small = u.shape in ("R", "F", "C", "CP", "D", "LED", "BAT", "PWR", "INV", "JP2", "TP")
        rs, vs = (1.1, 1.0) if small else (1.27, 1.1) if u.shape == "FF" else (1.5, 1.2)
        ta = 90 if rot else 0
        (rx, ry, rj), (vx, vy, vj) = pr
        pr = [prop("Reference", ref, rx, ry, rj, size=rs, angle=ta), prop("Value", p.value, vx, vy, vj, size=vs, angle=ta, hide=u.shape in ("INV", "PWR")),
              prop("Footprint", p.fp, X, Y, hide=True), prop("Datasheet", "", X, Y, hide=True), prop("Description", t.desc, X, Y, hide=True),
              prop("Function", p.text, X, Y, hide=True), prop("Block", p.block, X, Y, hide=True)]
        self.items.append(f"(symbol (lib_id {q(LIB + ':' + name)}) (at {f(X)} {f(Y)} {rot}) (unit {no}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) "
                          f"(uuid {q(uid('part', ref, no))})\n\t" + "\n\t".join(pr) + "\n\t"
                          + "\n\t".join(f"(pin {q(n)} (uuid {q(uid('pin', ref, n))}))" for n in u.pins)
                          + f"\n\t(instances (project {q(PROJ)} (path {q(self.path)} (reference {q(ref)}) (unit {no})))))")
        for l, tx, ty in texts:
            self.note(l, tx, ty, size=1.0)
        self.pins(p, u, x, y, rot)

    def pins(self, p, u, x, y, rot):
        r = self.r
        ends = [(n, *turn(*u.pins[n], rot)) for n in u.pins]
        ends = [(p.nets[n], x + a, y + b, d) for n, a, b, d in ends]
        for net, a, b, d in ends:                       # keep others off the pin itself
            r.pin[r.node(a, b)] = 10 ** 6
        for d in range(4):
            side = sorted(((b, a, net) if d in (leitweg.L, leitweg.R) else (a, b, net)) for net, a, b, e in ends if e == d)
            i = 0
            while i < len(side):
                j, net = i, side[i][2]
                key = bus_of(net) or (net if net in POWER else None)
                while j + 1 < len(side) and key and side[j + 1][0] == side[j][0] + 1 and (bus_of(side[j + 1][2]) or side[j + 1][2]) == key:
                    j += 1
                run = [(s[1], s[0], s[2]) if d in (leitweg.L, leitweg.R) else (s[0], s[1], s[2]) for s in side[i:j + 1]]
                i = j + 1
                if net is None:
                    a, b = run[0][:2]
                    self.items.append(f"(no_connect (at {f(a * P)} {f(b * P)}) (uuid {q(self.k('nc', a, b))}))")
                elif net in POWER:
                    self.tie(net, run, d)
                elif bus_of(net):
                    self.trunk(bus_of(net), run, d)
                else:
                    a, b = run[0][:2]
                    w = self.net(self.sig, net + (f" {a},{b}" if self.plan.get("split") and self.where[net] != {self.name} else ""))
                    n = r.node(a, b)
                    w.frags.append([n])
                    w.exits[n] = d
                    r.pin[n] = w.idx
                    for i2 in (1, 2):
                        o = n + r.step[d] * i2
                        if not r.soft[o]:
                            r.soft[o] = w.idx

    def tie(self, net, run, d):
        """Pins at a supply net: one symbol, several neighbours joined by a bar."""
        r, (dx, dy) = self.r, (leitweg.DX[d], leitweg.DY[d])
        if len(run) == 1:
            a, b = run[0][:2]
            self.power(net, a, b, d)
            self.r.block(min(a, a + dx * (3 if net == "+5V" else 1)), min(b, b + dy * 2), max(a, a + dx * (3 if net == "+5V" else 1)), max(b, b + dy * 2))
            return
        for a, b, _ in run:
            self.wire(a, b, a + dx, b + dy)
        (a0, b0, _), (a1, b1, _) = run[0], run[-1]
        a0, b0, a1, b1 = a0 + dx, b0 + dy, a1 + dx, b1 + dy
        for (a, b, _), (c, e, _) in zip(run, run[1:]):
            self.wire(a + dx, b + dy, c + dx, e + dy)
        for a, b, _ in run[1:-1]:
            if (a, b) != run[len(run) // 2][:2]:
                self.dot(a + dx, b + dy)
        r.block(min(a0, a1), min(b0, b1), max(a0, a1), max(b0, b1))
        m = run[len(run) // 2]                          # symbol outwards from the middle pin
        a, b = m[0] + dx, m[1] + dy
        self.dot(a, b)
        self.power(net, a, b, d)
        n = 3 if net == "+5V" and dx else 1
        r.block(min(a, a + dx * n), min(b, b + dy * n), max(a, a + dx * n), max(b, b + dy * n))

    def trunk(self, bus, run, d):
        """Bus pins: labelled wires with entries into a piece of bus beside the part."""
        r = self.r
        dx = leitweg.DX[d]
        n = max(2, math.ceil(max(len(net) for _, _, net in run) * 0.9 / P + 0.15))
        up = -1
        nodes = []
        for a, b, net in run:
            x = a + dx * n
            self.wire(a, b, x, b)
            self.items.append(f"(label {q(net)} (at {f(a * P)} {f(b * P)} {0 if dx > 0 else 180}) {eff(('left' if dx > 0 else 'right') + ' bottom', size=0.95)} (uuid {q(self.k('l', a, b))}))")
            self.items.append(f"(bus_entry (at {f(x * P)} {f(b * P)}) (size {f(dx * P)} {f(up * P)}) (stroke (width 0) (type default)) (uuid {q(self.k('be', x, b))}))")
            r.block(min(a, x), b, max(a, x), b)
            nodes.append(r.node(x + dx, b + up))
        w = self.net(self.busses, bus, True)
        self.fix(w, nodes)
        w.frags.append(nodes)

    # ------------------------------------------------------------ the whole sheet
    def bus_flag(self, bus, x, y, d):
        """Global label of a bus at a fixed place; d = side on which the flag lies."""
        w = self.net(self.busses, bus, True)
        text = bus_label(bus)
        a, j = (180, "right") if d == leitweg.L else (0, "left")
        self.items.append(self.flag(text, x, y, a, j, "bidirectional", {s for n, v in self.where.items() if bus_of(n) == bus for s in v}))
        n = self.r.node(x, y)
        self.r.pin[n] = w.idx
        w.frags.append([n])
        w.exits[n] = d ^ 2
        c = self.cells(text, 4)
        self.r.block(*((x - c, y, x - 1, y) if d == leitweg.L else (x + 1, y, x + c, y)))

    def cells(self, text, pages):
        return math.ceil((len(text) * 0.95 + 4.6 + (pages * 2 + 1) * 0.9) / P)

    def flag(self, text, x, y, a, j, shape, sheets):
        pages = sorted(list(netzliste.SHEETS).index(s) + 2 for s in sheets if s != self.name)
        ref = "[" + ",".join(map(str, pages)) + "]"
        dx = -1 if a else 1
        rx = x * P + dx * (len(text) * 0.93 + 3.3 + (1.3 if shape == "bidirectional" else 0))
        return (f"(global_label {q(text)} (shape {shape}) (at {f(x * P)} {f(y * P)} {a}) {eff(j, size=1.1)} (uuid {q(self.k('g', x, y))})\n\t"
                f"(property \"Intersheetrefs\" \"${{INTERSHEET_REFS}}\" (at {f(x * P)} {f(y * P)} 0) {eff(j, True, 0.9)}))\n"
                f"(text {q(ref)} (exclude_from_sim no) (at {f(rx)} {f(y * P)} 0) {eff(j, size=0.9)} (uuid {q(self.k('gt', x, y))}))")

    def supply(self):
        """Supply units with their capacitors: rows between a +5 V rail and a ground rail."""
        x0, y0, per, px, py = self.plan["supply"]
        ics = [p for p in self.b.parts.values() if any(u.shape == "PWR" for u in layout(p)[0].values())]
        caps = [p for p in self.b.parts.values() if p.typ.shape in ("C", "CP") and p.sheet == self.name]
        cells = []
        for p in ics:
            cells.append((p, max(layout(p)[0])))
            cells += [(c, 1) for c in caps if c.text == p.ref]
        cells += [(c, 1) for c in caps if c.text[0] != "U"]
        others = [c for c in caps if c.text[0] == "U" and c.text not in {p.ref for p in ics}]
        cells += [(c, 1) for c in others]
        x, row, rail = x0, 0, []
        done = []
        for p, no in cells:
            step = 5 if p.ref[0] == "C" else 6
            if x + step > x0 + per and p.ref[0] != "C":
                done.append((row, rail))
                x, row, rail = x0, row + 1, []
            u = layout(p)[0][no]
            x += (5 if len(u.pins) > 2 else 3) if p.ref[0] != "C" else 1
            y = y0 + row * py
            self.supply_symbol(p, no, u, x, y)
            rail.append(x)
            if p.ref[0] == "C" and p.text[0] != "U":
                self.note(p.text, x * P - 2.5, (y + 2) * P, size=1.0, just="right")
            x += 3 if p.ref[0] != "C" else 4
        done.append((row, rail))
        for row, rail in done:
            y = y0 + row * py
            for yy, net, d in ((y, "+5V", leitweg.U), (y + 4, "GND", leitweg.D)):
                xs = [rail[0] - 3] + rail
                for a, b in zip(xs, xs[1:]):
                    self.wire(a, yy, b, yy)
                for a in rail[:-1]:
                    self.dot(a, yy)
                self.power(net, xs[0], yy, d)
        self.r.block(x0 - 2, y0 - 3, x0 + per + 4, y0 + (len(done) - 1) * py + 7)

    def supply_symbol(self, p, no, u, x, y):
        nets = p.nets
        keep, self.pins = self.pins, lambda *a: None
        self.symbol(p, no, x, y)
        self.pins = keep
        for n, (a, b, d) in u.pins.items():
            if d in (leitweg.L, leitweg.R):
                self.power(nets[n], x + a, y + b, leitweg.L)
                self.note(p.typ.pins[n][0], (x + a) * P - 1.8, (y + b) * P - 1.6, size=0.9, just="right")

    def text(self, page):
        for key, pos in self.plan["parts"].items():
            ref, _, no = key.partition(".")
            self.symbol(self.b.parts[ref], int(no or 1), *pos)
        if "supply" in self.plan:
            self.supply()
        for bus, x, y, d in self.plan.get("flags", ()):
            self.bus_flag(bus, x, y, leitweg.L if d == "L" else leitweg.R)
        for t, x, y, size in self.plan.get("texts", ()):
            self.note(t, x * P, y * P, size)
        for net, x, y in self.plan.get("pwrflags", ()):
            self.power("PWR_FLAG", x, y, leitweg.U)
            if net in POWER:
                self.power(net, x, y, leitweg.D)
                self.r.block(x - 2, y - 3, x + 2, y + 3)
            else:
                w = self.net(self.sig, net)
                n = self.r.node(x, y)
                w.frags.append([n])
                w.exits[n] = leitweg.D
                self.r.pin[n] = w.idx
                self.r.block(x - 2, y - 3, x + 2, y - 1)
        for n, w in self.sig.items():
            n = n.split()[0]
            if self.where[n] != {self.name}:
                w.flag = self.cells(n, len(self.where[n]) - 1)
        log = []
        self.r.run(log)
        self.log = log[0]
        for w in self.busses.values():
            ls, dots = self.r.lines(w)
            for l in ls:
                self.wire(*l, kind="bus")
            for x in dots:
                self.dot(*x)
            if w.name not in {b for b, *_ in self.plan.get("flags", ())}:
                self.bus_name(w, ls)
        for n, w in self.sig.items():
            n = n.split()[0]
            ls, dots = self.r.lines(w)
            for l in ls:
                self.wire(*l)
            for x in dots:
                self.dot(*x)
            if w.flagpos:
                node, d, cells = w.flagpos
                kinds = {p.typ.pins[k][1] for p in self.b.parts.values() if p.sheet == self.name for k, v in p.nets.items() if v == n}
                src = kinds & {"output", "tri_state", "open_collector"}
                self.items.append(self.flag(n, *self.r.xy(node), 180 if d == leitweg.L else 0, "right" if d == leitweg.L else "left",
                                            "bidirectional" if src and "bidirectional" in kinds else "output" if src else "input" if "input" in kinds else "passive", self.where[n]))
            else:
                self.wire_name(n, ls)
        return (kopf(uid("file", self.name), self.plan["paper"], self.title, page) + "(lib_symbols\n" + "\n".join(v for _, v in sorted(self.used.items())) + ")\n"
                + "\n".join(self.items) + "\n(embedded_fonts no))\n")

    def bus_name(self, w, ls):
        text = bus_label(w.name)
        x0, y0, x1, y1 = max(ls, key=lambda l: (l[0] != l[2] and l[2] - l[0] >= 5, abs(l[2] - l[0]) + abs(l[3] - l[1])))
        if x0 != x1:
            a, x, y = 0, x0, y0
        else:
            a, x, y = 90, x0, y1
        self.items.append(f"(label {q(text)} (at {f(x * P)} {f(y * P)} {a}) {eff('left bottom', size=1.27)} (uuid {q(self.k('bl', x, y))}))")

    def wire_name(self, n, ls):
        """Name a local wire on its longest horizontal piece where there is room."""
        need = len(n) * 0.95 / P + 0.5
        hor = [l for l in ls if l[1] == l[3] and l[2] - l[0] >= need]
        if hor:
            x0, y0, _, _ = max(hor, key=lambda l: l[2] - l[0])
            self.items.append(f"(label {q(n)} (at {f(x0 * P)} {f(y0 * P)} 0) {eff('left bottom', size=0.95)} (uuid {q(self.k('l', x0, y0))}))")


def kopf(uu, paper, title, page):
    return (f"(kicad_sch (version 20250114) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (uuid {q(uu)}) (paper {q(paper)})\n"
            f"(title_block (title {q('EM1024/MMU: ' + title)}) (date {q(DATE)}) (rev {q(REV)}) (company \"mutos8k\") "
            f"(comment 1 \"generated by tools/em1024/schaltplan.py - do not edit\") (comment 2 {q(f'sheet {page}')}))\n")


NOTES = [
    "EM1024/MMU: K1520 card with U8001, 1 MB SRAM, mapper with protection, IDE and real time clock",
    "",
    "Net names: leading N = active low, as in the GAL sources em1024mmu/gal/*.pld.  Flags lead to other sheets, [page] tells where.",
    "Fitting blocks (property Block): K = core (always), Z = U8001 with MMU, I = GIDE + RTC.",
    "References: first digit = sheet.  All chips in sockets, no SMD.  Supply pins and decoupling capacitors are drawn on sheet 'power'.",
    "",
    "Default jumpers: JP101 1-2, JP102 1-2, JP103 open, JP104 to JP108 closed, JP109 see below, JP601 only for a DOM, JP301 1-2 (2-3 for 128K x 8).",
    "JP401, clock of the U8001 from the 16 MHz oscillator: 1-3 and 2-4 = 4 MHz (default), 3-5 and 4-6 = 8 MHz.  Always move both caps, power off.",
    "JP109: A17/C17 of the Koppelbus are /MDI and /MDO; manual and original schematic contradict each other - measure before closing.",
    "X3, X4, X5 and all LEDs: angled, at the edge opposite to X1 and X2.  F602 only for a disk that needs +12 V.",
    "W401: wire bridge on the solder side of the board, +5V from pin 11 of U401 to C721/C746 (insulated, 0.5 mm2, 19 mm); both ends are the same net.",
    "W402, W403: the same for GND, C702.2 - U102.12 (30 mm) and C720.2 - U303.16 (47 mm): short way for the blocking capacitors.",
    "Unverified: fit of the battery holder, side of pin 1 of X4 (check +5V with a floppy supply cable), pin rows of the K1520 connector.",
]


# overview as a block diagram: sheet -> x of its box; rails with the way each sheet uses them (i = in, o = out, b = both)
BLOCKS = {"bus": 22, "ide": 82, "pio": 142, "ram": 202, "cpu": 262, "mapper": 322}
RAILS = [("DB[0..7]  K1520 data", 34, {"bus": "b", "ram": "b"}), ("AB[0..15]  K1520 address", 44, {"bus": "o", "ide": "i", "pio": "i", "ram": "i"}),
         ("KD[0..7]  card data, U880 side", 54, {"bus": "b", "ide": "b", "pio": "b", "cpu": "b"}),
         ("BD[0..15]  card data, 16 bit", 142, {"ram": "b", "cpu": "b", "mapper": "b"}),
         ("MA[1..19]  memory address (U880: ram; U8001: 1..11 cpu, 12..19 mapper)", 152, {"ram": "b", "cpu": "o", "mapper": "o"}),
         ("LA[12..15], SN[0..3]  logical address, segment", 162, {"cpu": "o", "mapper": "i"})]


def wurzel(sheets):
    out = [kopf(uid("root"), "A3", "overview", 1), "(lib_symbols)\n"]

    def text(t, x, y, size=1.5, just="left bottom"):
        out.append(f"(text {q(t)} (exclude_from_sim no) (at {f(x)} {f(y)} 0) {eff(just, size=size)} (uuid {q(uid('note', t, x, y))}))".replace("\\\\n", "\\n"))

    def line(*pts, w=0.8):
        out.append("(polyline (pts " + " ".join(f"(xy {f(x)} {f(y)})" for x, y in pts) + f") (stroke (width {w}) (type solid)) (uuid {q(uid('line', *pts))}))")
    top, high, wide = 76.2, 48.26, 45.72
    for i, (n, (title, _)) in enumerate(sheets.items()):
        x, y, h = (round(BLOCKS[n] / 1.27) * 1.27, top, high) if n in BLOCKS else (22.86, 180.34, 25.4)
        out.append(f"(sheet (at {f(x)} {f(y)}) (size {f(wide)} {f(h)}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.3) (type solid)) (fill (color 255 255 194 1.0)) "
                   f"(uuid {q(uid('sheet', n))}) (property \"Sheetname\" {q(n)} (at {f(x)} {f(y - 0.7)} 0) {eff('left bottom', size=2.0)}) "
                   f"(property \"Sheetfile\" {q(n + '.kicad_sch')} (at {f(x)} {f(y + h + 0.6)} 0) {eff('left top', True)}) "
                   f"(instances (project {q(PROJ)} (path {q('/' + uid('root'))} (page {q(i + 2)})))))")
        text(f"sheet {i + 2}", x + 2, y + 4.5, 1.27)
        text("\\n".join(l for part in title.split(", ") for l in textwrap.wrap(part, 28)), x + 2, y + 8, 1.5, "left top")
    for i, (name, y, use) in enumerate(RAILS):
        xs = []
        up = y < top
        for n, way in use.items():
            x = round(BLOCKS[n] / 1.27) * 1.27 + 8 + 13 * (i % 3)
            edge = top if up else top + high
            line((x, y), (x, edge))
            for at, on in ((edge, way in "ib"), (y, way in "ob")):
                if on:
                    s = (-1 if at == edge else 1) * (1 if up else -1)
                    line((x - 1.2, at + 2.6 * s), (x, at), (x + 1.2, at + 2.6 * s), w=0.5)
            xs.append(x)
        line((min(xs) - 4, y), (max(xs) + 4, y), w=1.2)
        text(name, *((min(xs) + 2, y - 1.2, 1.7) if up else (min(xs) - 7, y + 0.9, 1.7, "right bottom")))
    for i, l in enumerate(NOTES):
        if l:
            text(l, 82, 180 + 5 * i, 2.0 if i == 0 else 1.5)
    out.append('(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- footprint of the K1520 connector
def din41612():
    """Footprint of X11: DIN 41612 type C male, rows a and c, angled (Harting 09 03 164 series, board drillings as for type B).
    a1 at the origin, component side view with the plug face towards -y.  No holes for a1 and a32: they would cut into the fixing holes
    of plug X1."""
    o = [f"(footprint \"DIN41612_C_2x32_Horizontal_X11\" (version 20241229) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (layer \"F.Cu\")",
         "(descr \"DIN 41612 C 2 x 32 male angled, rows a and c without a1 and a32; alternative to plug X1\") (tags \"DIN41612 K1520\")"]

    def pr(name, val, y, layer, hide=False):
        return (f"(property \"{name}\" \"{val}\" (at 39.37 {y} 0) (layer \"{layer}\") {'(hide yes) ' if hide else ''}(uuid \"{uid('din', name)}\") "
                "(effects (font (size 1 1) (thickness 0.15))))")
    o += [pr("Reference", "REF**", 2, "F.SilkS"), pr("Value", "DIN41612 C", -8, "F.Fab"), pr("Datasheet", "", 0, "F.Fab", True),
          pr("Description", "", 0, "F.Fab", True), "(attr through_hole)"]
    for layer, w, box in (("F.Fab", 0.1, (-7.63, -12.74, 86.37, 0)), ("F.CrtYd", 0.05, (-8.13, -13.23, 86.87, 6.4))):
        o.append(f"(fp_rect (start {box[0]} {box[1]}) (end {box[2]} {box[3]}) (stroke (width {w}) (type solid)) (fill no) (layer \"{layer}\") (uuid \"{uid('din', layer)}\"))")
    for x in (-5.08, 83.82):
        o.append(f"(pad \"\" np_thru_hole circle (at {x} -2.54) (size 2.85 2.85) (drill 2.85) (layers \"*.Cu\" \"*.Mask\") (uuid \"{uid('din', 'hole', x)}\"))")
    for row, y in (("a", 0), ("c", 5.08)):
        for k in range(2 if row == "a" else 1, 32 if row == "a" else 33):
            o.append(f"(pad \"{row}{k}\" thru_hole circle (at {round((k - 1) * 2.54, 2)} {y}) (size 1.55 1.55) (drill 1) (layers \"*.Cu\" \"*.Mask\") (uuid \"{uid('din', row, k)}\"))")
    return "\n\t".join(o) + "\n)\n"


def efs():
    """Plug 304-58 TGL 29331/03, angled, rows a and c: pitch 2.5, rows 5 apart, fixing holes 82.5 apart, body 77.5 wide.
    Origin = middle between the fixing holes, contact side towards -y.  A29 on the left, component side view."""
    o = [f"(footprint \"EFS_304-58_TGL29331-03\" (version 20241229) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (layer \"F.Cu\")",
         "(descr \"K1520 plug connector 304-58 TGL 29331/03, 2 x 29 contacts, rows A and C, angled\") (tags \"EFS K1520 TGL29331\")"]

    def pr(n, v, y, layer, hide=False):
        return f"(property {q(n)} {q(v)} (at 0 {f(y)} 0) (layer {q(layer)}) " + ("(hide yes) " if hide else "") + f"(uuid {q(uid('efs', n))}) (effects (font (size 1 1) (thickness 0.15))))"
    o += [pr("Reference", "REF**", -1, "F.SilkS"), pr("Value", "EFS_304-58_TGL29331-03", 2.5, "F.Fab"), pr("Datasheet", "", 0, "F.Fab", True), pr("Description", "", 0, "F.Fab", True),
          "(attr through_hole)"]

    def rect(x0, y0, x1, y1, layer, w):
        return f"(fp_rect (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width {w}) (type solid)) (fill no) (layer {q(layer)}) (uuid {q(uid('efs', layer, x0, y0))}))"
    o += [rect(-38.75, -5, 38.75, 10, "F.SilkS", 0.12), rect(-38.75, -5, 38.75, 10, "F.Fab", 0.1), rect(-44, -5.5, 44, 19, "F.CrtYd", 0.05)]
    for t, x, y in (("A1", 38, 12.5), ("C1", 38, 17.5), ("A29", -38.5, 12.5), ("C29", -38.5, 17.5)):
        o.append(f"(fp_text user {q(t)} (at {x} {y} 0) (layer \"F.SilkS\") (uuid {q(uid('efs', 't', t))}) (effects (font (size 1 1) (thickness 0.15))))")
    for i, x in enumerate((-41.25, 41.25)):
        o.append(f"(pad \"\" np_thru_hole circle (at {x} 5) (size 2.7 2.7) (drill 2.7) (layers \"*.Cu\" \"*.Mask\") (uuid {q(uid('efs', 'h', i))}))")
    for row, y in (("A", 12.5), ("C", 17.5)):
        for i in range(1, 30):
            sh = "rect" if (row, i) == ("A", 1) else "oval"
            o.append(f"(pad {q(f'{row}{i}')} thru_hole {sh} (at {f(35 - 2.5 * (i - 1))} {y}) (size 1.5 1.9) (drill 1) (layers \"*.Cu\" \"*.Mask\") (uuid {q(uid('efs', row, i))}))")
    return "\n\t".join(o) + "\n\t(embedded_fonts no))\n"


def te4():
    """Drive supply plug TE 171826-4, angled, after the customer drawing C-171826 rev. R3: holes 0.9 +0.1, pitch 2.5; body 2.2 behind and 3.8 before the pins,
    10 wide, the mating part 7.5 further.  Origin = pin 1, mating side towards +y.  The drawing does not number the pins."""
    name = "TE_171826-4_P2.50mm_Horizontal"
    o = [f"(footprint {q(name)} (version 20241229) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (layer \"F.Cu\")",
         "(descr \"TE 171826-4, EI series, 4 contacts, pitch 2.5 mm, angled, customer drawing C-171826 R3\") (tags \"floppy power\")"]
    for n, v, y, layer in (("Reference", "REF**", -3, "F.SilkS"), ("Value", name, 13, "F.Fab"), ("Datasheet", "", 0, "F.Fab"), ("Description", "", 0, "F.Fab")):
        o.append(f"(property {q(n)} {q(v)} (at 3.75 {y} 0) (layer {q(layer)}) " + ("" if v else "(hide yes) ")
                 + f"(uuid {q(uid('te4', n))}) (effects (font (size 1 1) (thickness 0.15))))")
    o.append("(attr through_hole)")
    for layer, x0, y0, x1, y1, w in (("F.SilkS", -1.36, -2.31, 8.86, 3.8, 0.12), ("F.Fab", -1.25, -2.2, 8.75, 11.3, 0.1), ("F.CrtYd", -1.75, -2.7, 9.25, 11.8, 0.05)):
        o.append(f"(fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (fill no) (layer {q(layer)}) (uuid {q(uid('te4', layer))}))")
    for i in range(4):
        o.append(f"(pad \"{i + 1}\" thru_hole {'rect' if i == 0 else 'circle'} (at {f(2.5 * i)} 0) (size 1.9 1.9) (drill 1) (layers \"*.Cu\" \"*.Mask\") (uuid {q(uid('te4', 'p', i))}))")
    return "\n\t".join(o) + "\n\t(embedded_fonts no))\n"


def halter():
    """Coin cell holder, flat, one pattern for the usual makes (drawings of the makers, 2026-12-25).  Origin = plus pin of the holders with two pins.
      two pins, 20.0 .. 20.8 apart (holes 1.5): Keystone 103, 106, 1066, Goobay 56617 = Reichelt KZH 20-1, MPD BH32T-C, Takachi BCR20H5
      three pins, plus = pair 2.54 apart, 26.9 .. 27.2 to minus (holes 1.2): Renata HU2032-LF, Takachi HU2032-G, MPD BU2032-1-G
      CR1632, three pins, 23.0 to minus: Renata HU1632-LF, MPD BU1632-JJ-1-G; the minus pin shares the hole of the holders with two pins
    Every plus pad is square, every minus pad round.  The pads of the holders with two pins come last: bestueckung.py takes the last pad of a number as the place of the pin."""
    name = "BatteryHolder_CR2032_CR1632_flat"
    o = [f"(footprint {q(name)} (version 20241229) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (layer \"F.Cu\")",
         "(descr \"coin cell holder, flat: Keystone 103/106/1066, Goobay 56617, MPD BH32T-C and BU2032-1-G, Renata HU2032-LF and HU1632-LF\") (tags \"battery holder CR2032 CR1632\")"]
    for n, v, x, y, layer in (("Reference", "REF**", 0, -4.3, "F.SilkS"), ("Value", name, 15, 13, "F.Fab"), ("Datasheet", "", 0, 0, "F.Fab"), ("Description", "", 0, 0, "F.Fab")):
        o.append(f"(property {q(n)} {q(v)} (at {x} {y} 0) (layer {q(layer)}) " + ("" if v else "(hide yes) ")
                 + f"(uuid {q(uid('halter', n))}) (effects (font (size 1 1) (thickness 0.15))))")
    o.append("(attr through_hole)")
    # outline of all holders together: round body (centre 15.34) and the tab at the plus end
    for layer, w, x0, h, r in (("F.SilkS", 0.12, -3.2, 3.8, 11.36), ("F.CrtYd", 0.05, -3.25, 4.05, 11.61)):
        c, x1 = 15.34, 15.34 - (r * r - h * h) ** .5
        for i, (a, b) in enumerate((((x1, -h), (x0, -h)), ((x0, -h), (x0, h)), ((x0, h), (x1, h)))):
            if layer == "F.SilkS" and i == 1:            # open at the end, the line would cross the pads
                continue
            o.append(f"(fp_line (start {f(a[0])} {f(a[1])}) (end {f(b[0])} {f(b[1])}) (stroke (width {w}) (type solid)) (layer {q(layer)}) (uuid {q(uid('halter', layer, i))}))")
        o.append(f"(fp_arc (start {f(x1)} {f(-h)}) (mid {f(c + r)} 0) (end {f(x1)} {f(h)}) (stroke (width {w}) (type solid)) (layer {q(layer)}) (uuid {q(uid('halter', layer, 'a'))}))")
    # bodies: Keystone 103 (round), Renata HU2032-LF and HU1632-LF
    o.append(f"(fp_circle (center 15.34 0) (end 26.74 0) (stroke (width 0.1) (type solid)) (fill no) (layer \"F.Fab\") (uuid {q(uid('halter', 'k103'))}))")
    for n, x0, x1, h in (("hu2032", -3.15, 25.35, 8.05), ("hu1632", -3.15, 21.15, 7.25)):
        o.append(f"(fp_rect (start {x0} {-h}) (end {x1} {h}) (stroke (width 0.1) (type solid)) (fill no) (layer \"F.Fab\") (uuid {q(uid('halter', n))}))")
    # a sign at every group of holes, on both sides of the board; turned, because the holder stands at 90 degrees on the board
    # and an upright minus would read as a bar
    for layer, just in (("F.SilkS", ""), ("B.SilkS", " (justify mirror)")):
        for i, (s, x, y) in enumerate((("+", 2.6, 0), ("+", -2.5, 2.9), ("+", -2.5, -2.9), ("-", 20.49, 2.5), ("-", 20.49, -2.5), ("-", 24.55, 2), ("-", 24.55, -2))):
            o.append(f"(fp_text user {q(s)} (at {x} {y} 90) (layer {q(layer)}) (uuid {q(uid('halter', layer, 's', i))}) (effects (font (size 1.2 1.2) (thickness 0.2)){just}))")
    for i, (n, sh, x, y, s, d) in enumerate((("1", "rect", -2.5, -1.27, 1.9, 1.2), ("1", "rect", -2.5, 1.27, 1.9, 1.2), ("2", "circle", 24.55, 0, 1.9, 1.2),
                                             ("1", "rect", 0, 0, 3, 1.5), ("2", "circle", 20.49, 0, 3, 1.5))):
        o.append(f"(pad {q(n)} thru_hole {sh} (at {x} {y}) (size {s} {s}) (drill {d}) (layers \"*.Cu\" \"*.Mask\") (uuid {q(uid('halter', 'p', i))}))")
    return "\n\t".join(o) + "\n\t(embedded_fonts no))\n"


def rampin():
    """Pad for one of the two extra pins of the 4 MB RAM board (MA20, MA21).  The courtyard is only as wide as the pad and its clearance: the pins stand in the
    5 mm gap between the sockets of U302 and U303."""
    name = "RAM_ExtraPin_D1.0mm"
    o = [f"(footprint {q(name)} (version 20241229) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (layer \"F.Cu\")",
         "(descr \"single pin of the 4 MB RAM board, hole 1.0 mm, narrow courtyard\") (tags \"pin\")"]
    for n, v, y, layer in (("Reference", "REF**", -1.8, "F.SilkS"), ("Value", name, 1.8, "F.Fab"), ("Datasheet", "", 0, "F.Fab"), ("Description", "", 0, "F.Fab")):
        o.append(f"(property {q(n)} {q(v)} (at 0 {y} 0) (layer {q(layer)}) " + ("" if v else "(hide yes) ")
                 + f"(uuid {q(uid('rampin', n))}) (effects (font (size 1 1) (thickness 0.15))))")
    o.append("(attr through_hole)")
    for layer, r, w in (("F.Fab", 0.85, 0.1), ("F.CrtYd", 0.9, 0.05)):
        o.append(f"(fp_circle (center 0 0) (end {r} 0) (stroke (width {w}) (type solid)) (fill no) (layer {q(layer)}) (uuid {q(uid('rampin', layer))}))")
    o.append(f"(pad \"1\" thru_hole circle (at 0 0) (size 1.7 1.7) (drill 1) (layers \"*.Cu\" \"*.Mask\") (uuid {q(uid('rampin', 'p'))}))")
    return "\n\t".join(o) + "\n\t(embedded_fonts no))\n"


def ramstecker(name, pins, rows):
    """Pins of the 4 MB RAM board that go into the socket of U302 or U303: DIP-32 numbers and places (origin = pin 1), only the pins that carry a signal.
    Seen from above, like the socket itself.  Round pins 0.5 mm, hole 0.8 mm."""
    pos = {k: (0, -2.54 * (k - 1)) if k < 17 else (-15.24, -2.54 * (32 - k)) for k in pins}
    x0, y0, x1, y1 = rows
    o = [f"(footprint {q(name)} (version 20241229) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (layer \"F.Cu\")",
         "(descr \"4 MB RAM board: round pins 0.5 mm into a DIP-32 socket, on the solder side\") (tags \"DIP-32 plug\")"]
    for n, v, y, layer in (("Reference", "REF**", y0 - 1, "F.SilkS"), ("Value", name, y1 + 1, "F.Fab"), ("Datasheet", "", 0, "F.Fab"), ("Description", "", 0, "F.Fab")):
        o.append(f"(property {q(n)} {q(v)} (at -7.62 {f(y)} 0) (layer {q(layer)}) " + ("" if v else "(hide yes) ")
                 + f"(uuid {q(uid(name, n))}) (effects (font (size 1 1) (thickness 0.15))))")
    o.append("(attr through_hole)")
    o.append(f"(fp_rect (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width 0.1) (type solid)) (fill no) (layer \"B.Fab\") (uuid {q(uid(name, 'r'))}))")
    k = min(pos)                                         # the lowest pin number is written beside its pad
    o.append(f"(fp_text user \"{k}\" (at {f(pos[k][0] + 1.7)} {f(pos[k][1])} 0) (layer \"F.SilkS\") (uuid {q(uid(name, 't'))}) (effects (font (size 0.9 0.9) (thickness 0.14))))")
    for k, (x, y) in pos.items():
        o.append(f"(pad \"{k}\" thru_hole circle (at {f(x)} {f(y)}) (size 1.6 1.6) (drill 0.8) (layers \"*.Cu\" \"*.Mask\") (uuid {q(uid(name, 'p', k))}))")
    return "\n\t".join(o) + "\n\t(embedded_fonts no))\n"


def one_sheet(a):
    b = anordnung.gestalten(netzliste.bau())
    where = {}
    for p in b.parts.values():
        for n in p.nets.values():
            if n is not None and n not in POWER:
                where.setdefault(n, set()).add(p.sheet)
    s = Sheet(a[1], b, where)
    return s.text(a[0] + 2), s.log


def dateien(verbose=False):
    b = anordnung.gestalten(netzliste.bau())
    for n in netzliste.SHEETS:                          # every unit is placed exactly once
        plan, want = set(anordnung.SHEETS[n]["parts"]), set()
        for p in b.parts.values():
            if p.sheet == n and (p.typ.shape not in ("C", "CP") or "supply" not in anordnung.SHEETS[n]):
                want |= {p.ref if k == 1 else f"{p.ref}.{k}" for k, u in layout(p)[0].items() if u.shape != "PWR"}
        if plan != want:
            raise ValueError(f"anordnung.json, sheet {n}: not placed {sorted(want - plan)}, unknown {sorted(plan - want)}")
    out = {f"{PROJ}.kicad_sch": wurzel(netzliste.SHEETS)}
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        for n, (t, rounds) in zip(netzliste.SHEETS, pool.map(one_sheet, list(enumerate(netzliste.SHEETS)), 1)):
            out[f"{n}.kicad_sch"] = t
            if verbose:
                print(f"{n}: {rounds} routing steps")
    used = {}
    for p in b.parts.values():
        units, name = layout(p)
        used[name] = lib_symbol(name, p, units)
    out[f"{LIB}.kicad_sym"] = ("(kicad_symbol_lib (version 20241209) (generator \"em1024_schaltplan\") (generator_version \"9.0\")\n"
                              + "\n".join([t for _, t in sorted(used.items())] + [power_symbol(n, n) for n in POWER]) + ")\n")
    out[f"{LIB}.pretty/EFS_304-58_TGL29331-03.kicad_mod"] = efs()
    out[f"{LIB}.pretty/DIN41612_C_2x32_Horizontal_X11.kicad_mod"] = din41612()
    out[f"{LIB}.pretty/TE_171826-4_P2.50mm_Horizontal.kicad_mod"] = te4()
    out[f"{LIB}.pretty/BatteryHolder_CR2032_CR1632_flat.kicad_mod"] = halter()
    out[f"{LIB}.pretty/RAM_ExtraPin_D1.0mm.kicad_mod"] = rampin()
    out[f"{LIB}.pretty/RAM4M_Plug_U303.kicad_mod"] = ramstecker("RAM4M_Plug_U303", range(1, 33), (-16.5, -39.4, 1.3, 1.3))
    out[f"{LIB}.pretty/RAM4M_Plug_U302.kicad_mod"] = ramstecker("RAM4M_Plug_U302", range(13, 23), (-16.5, -39.4, 1.3, -24.2))
    out["sym-lib-table"] = f"(sym_lib_table (version 7)\n  (lib (name \"{LIB}\")(type \"KiCad\")(uri \"${{KIPRJMOD}}/{LIB}.kicad_sym\")(options \"\")(descr \"\"))\n)\n"
    out["fp-lib-table"] = f"(fp_lib_table (version 7)\n  (lib (name \"{LIB}\")(type \"KiCad\")(uri \"${{KIPRJMOD}}/{LIB}.pretty\")(options \"\")(descr \"\"))\n)\n"
    out[f"{PROJ}.kicad_pro"] = '{\n  "meta": {\n    "filename": "em1024mmu.kicad_pro",\n    "version": 3\n  }\n}\n'
    return out


# ---------------------------------------------------------------- checks
def sexpr_pins(path, name):
    """{number: name} of a symbol in a KiCad library, follows 'extends'."""
    s = path.read_text(encoding="utf-8")
    i = s.find(f'(symbol "{name}"')
    if i < 0:
        raise ValueError(f"{name} not in {path}")
    j = s.find('\n\t(symbol "', i + 1)
    blk = s[i:j if j > 0 else len(s)]
    m = re.search(r'\(extends "([^"]+)"', blk)
    if m:
        return sexpr_pins(path, m.group(1))
    return {n: nm for nm, n in re.findall(r'\(pin \w+ \w+.*?\(name "([^"]*)".*?\(number "([^"]*)"', blk, re.S)}


SAME = {"A->B": "DIR", "LOAD": "LE", "CP": "CLK", "VSS": "GND", "CS": "CE", "A13CS2": "A13", "A14NC": "A14", "OE1": "1OE", "OE2": "2OE"}


def norm(n, chip):
    n = re.sub(r"[~{}/#]", "", n).upper()
    if chip == "74x245" and n == "CE":
        n = "OE"
    if chip == "74x74":                                  # KiCad draws two units with equal pin names
        n = n.lstrip("12")
    n = re.sub(r"^Q(\d)$", r"DQ\1", n)
    return SAME.get(n, n)


def gehaeuse(fpdir, symdir):
    b, bad, seen = netzliste.bau(), 0, {}
    for p in b.parts.values():
        seen.setdefault((p.typ.name, p.fp), [p.typ, 0])[1] += 1
    for (name, full), (t, n) in sorted(seen.items()):
        lib, fp = full.split(":")
        path = (ZIEL if lib == LIB else pathlib.Path(fpdir)) / f"{lib}.pretty" / f"{fp}.kicad_mod"
        msg = []
        if not path.is_file():
            msg.append("FOOTPRINT MISSING")
        else:
            txt = path.read_text(encoding="utf-8")
            pads = set(re.findall(r'\(pad "([^"]+)"', txt))
            if pads != set(t.pins):
                msg.append(f"PADS DIFFER: {sorted(pads ^ set(t.pins))}")
            if "(attr smd" in txt or re.search(r'\(pad "[^"]+" smd', txt):
                msg.append("SMD")
        ref = "-"
        if t.kicad:
            klib, ksym = t.kicad.split(":")
            k = {a: norm(c, name) for a, c in sexpr_pins(pathlib.Path(symdir) / f"{klib}.kicad_sym", ksym).items()}
            own = {a: norm(c[0], name) for a, c in t.pins.items()}
            diff = {a: (own.get(a), k.get(a)) for a in set(k) | set(own) if own.get(a) != k.get(a)}
            ref = t.kicad
            if diff:
                msg.append(f"PINS DIFFER from {t.kicad}: {diff}")
        bad += bool(msg)
        print(f"{name:11} {n:3}  {full:75} pins against {ref:28} {'; '.join(msg) or 'ok'}")
    return bad


def vergleich(path):
    b = netzliste.bau()
    want = {frozenset(v) for v in b.nets().values()}
    root = ET.parse(path).getroot()
    got = {frozenset((x.get("ref"), x.get("pin")) for x in n.iter("node")) for n in root.iter("net")}
    got = {g for g in got if len(g) > 1}
    comps = {c.get("ref"): (c.findtext("value"), c.findtext("footprint")) for c in root.iter("comp")}
    if comps != {r: (p.value, p.fp) for r, p in b.parts.items()}:
        print("parts differ")
        return 1
    for g in list(got - want)[:5]:
        print("only in KiCad:", sorted(g)[:12])
    for g in list(want - got)[:5]:
        print("only in em1024mmu.net:", sorted(g)[:12])
    print(f"{len(comps)} parts, {len(got)} nets in KiCad, {len(want)} expected")
    return int(got != want)


def main():
    cmd = sys.argv[1:2]
    if cmd == ["schreiben"]:
        for n, t in dateien().items():
            p = ZIEL / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(t, encoding="ascii")
        print(f"written to {ZIEL}")
        return 0
    if cmd == ["pruefen"]:
        # the project file is only created here, KiCad adds its settings to it
        bad = [n for n, t in dateien().items() if not (ZIEL / n).is_file() or (not n.endswith(".kicad_pro") and (ZIEL / n).read_text(encoding="utf-8") != t)]
        print("up to date" if not bad else f"differs: {bad}")
        return int(bool(bad))
    if cmd == ["gehaeuse"] and len(sys.argv) == 4:
        return int(gehaeuse(sys.argv[2], sys.argv[3]) > 0)
    if cmd == ["netzliste"] and len(sys.argv) == 3:
        return vergleich(sys.argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValueError as e:                             # bad netlist or placement: the message names part and pin
        sys.exit(f"schaltplan.py: {e}")
