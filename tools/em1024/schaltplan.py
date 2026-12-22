#!/usr/bin/env python3
"""Write the KiCad 9 project of the EM1024/MMU board (em1024mmu/kicad/) from the net list in netzliste.py.  Stdlib only.

  schaltplan.py schreiben           write the project: symbols, connector footprint, one sheet per function group
  schaltplan.py pruefen             committed files == generated files (exit 1 if not)
  schaltplan.py gehaeuse FPDIR SYMDIR
        every footprint exists in the KiCad library FPDIR (or in em1024.pretty) and has exactly the pads of its symbol;
        pin numbers against the KiCad symbols in SYMDIR where KiCad has the type (names are normalised)
  schaltplan.py netzliste FILE      compare a net list exported by kicad-cli (sch export netlist --format kicadxml) with netzliste.py

The files are generated: change netzliste.py or the .pld files, not the schematic.  Wires are drawn as short stubs with net
labels: local labels inside one sheet, global labels between the sheets.
"""
import pathlib
import re
import sys
import uuid
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import netzliste  # noqa: E402

ZIEL = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "kicad"
PROJ, LIB = "em1024mmu", "em1024"
DATE, REV = "2026-12-22", "0.1 draft"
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
class Sym:
    """Geometry of one symbol, library coordinates (y up)."""

    def __init__(self, t):
        self.t, self.pos = t, {}                        # pin -> (x, y, angle of the pin)
        if t.shape == "box":
            rows = max(len(t.left), len(t.right), 5 if t.top else 1)
            wl = max([len(p[1].strip("/")) for p in t.left if p] or [0])
            wr = max([len(p[1].strip("/")) for p in t.right if p] or [0])
            self.w = max(3, int((wl + wr) * 1.2 / 2 / P) + 2) * P
            top = (rows // 2) * P
            for side, x, ang in ((t.left, -self.w - P, 0), (t.right, self.w + P, 180)):
                for i, p in enumerate(side):
                    if p:
                        self.pos[p[0]] = (x, top - i * P, ang)
            self.y1, self.y0 = top + P, top - rows * P
            self.pos.update({p[0]: (0, self.y1 + P, 270) for p in t.top})
            self.pos.update({p[0]: (0, self.y0 - P, 90) for p in t.bottom})
        elif t.shape in ("C", "CP"):
            self.w, self.y1, self.y0 = 2 * P, P, -P
            self.pos = {"1": (0, 2 * P, 270), "2": (0, -2 * P, 90)}
        else:
            self.w, self.y1, self.y0 = P, P / 2, -P / 2
            self.pos = {t.left[0][0]: (-2 * P, 0, 0), t.right[0][0]: (2 * P, 0, 180)}

    def body(self):
        s = self.t.shape
        st = "(stroke (width 0.254) (type default)) (fill (type %s))"

        def line(*pts):
            return "(polyline (pts " + " ".join(f"(xy {f(x)} {f(y)})" for x, y in pts) + ") " + st % "none" + ")"
        if s == "box":
            return [f"(rectangle (start {f(-self.w)} {f(self.y1)}) (end {f(self.w)} {f(self.y0)}) " + st % "background" + ")"]
        if s == "R":
            return ["(rectangle (start -2.54 1.016) (end 2.54 -1.016) " + st % "none" + ")"]
        if s in ("C", "CP"):
            r = [line((-1.524, 0.508), (1.524, 0.508)), line((-1.524, -0.508), (1.524, -0.508)), line((0, 2.54), (0, 0.508)), line((0, -2.54), (0, -0.508))]
            return r + ([line((-2.032, 1.27), (-1.016, 1.27)), line((-1.524, 1.778), (-1.524, 0.762))] if s == "CP" else [])
        if s == "BAT":
            return [line((-0.508, 2.032), (-0.508, -2.032)), line((0.508, 1.016), (0.508, -1.016)), line((-2.54, 0), (-0.508, 0)), line((2.54, 0), (0.508, 0))]
        r = [line((-1.27, 1.27), (-1.27, -1.27), (1.27, 0), (-1.27, 1.27)), line((1.27, 1.27), (1.27, -1.27)), line((-2.54, 0), (2.54, 0))]
        return r + ([line((0, 1.524), (1.27, 2.794)), line((1.016, 1.27), (2.286, 2.54))] if s == "LED" else [])

    def text(self, name):
        t = self.t
        hide = "(pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))" if t.shape != "box" else "(pin_names (offset 0.762))"
        ref = {"box": "U", "R": "R", "C": "C", "CP": "C", "LED": "D", "D": "D", "BAT": "BT"}[t.shape]
        ref = {"RN9": "RN", "JP2": "JP", "JP3": "JP", "JP2x2": "JP", "TP": "TP", "IDE40": "X", "EFS58": "X"}.get(t.name, ref)
        out = [f"(symbol {q(name)} {hide} (exclude_from_sim no) (in_bom yes) (on_board yes)",
               prop("Reference", ref, 0, self.y1 + 1.27), prop("Value", t.name, 0, self.y0 - 1.27), prop("Footprint", t.fp, 0, 0, hide=True),
               prop("Datasheet", "", 0, 0, hide=True), prop("Description", t.desc, 0, 0, hide=True),
               f"(symbol {q(t.name + '_0_1')} " + " ".join(self.body()) + ")", f"(symbol {q(t.name + '_1_1')}"]
        for n, (x, y, a) in self.pos.items():
            nm, ty = t.pins[n]
            out.append(f"(pin {ty} line (at {f(x)} {f(y)} {a}) (length {f(P)}) (name {q(nice(nm))} {eff()}) (number {q(n)} {eff()}))")
        return "\n\t".join(out) + ")\n\t(embedded_fonts no))"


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
class Sheet:
    def __init__(self, name, board, scope):
        self.name, self.b, self.scope = name, board, scope
        self.title, self.nr = netzliste.SHEETS[name]
        self.items, self.used, self.pwr = [], {}, 0
        self.path = f"/{uid('root')}/{uid('sheet', name)}"

    def k(self, kind, *a):
        return uid(self.name, kind, *a)

    def width(self, net):
        if net is None:
            return 1.5
        if net in POWER:
            return 7.0 if net == "+5V" else 4.0
        return len(net) * 1.25 + (5.0 if self.scope[net] == "global" else 1.0)

    @staticmethod
    def high(p):
        """Extra height of a net label (instead of the power symbol) on the supply pin."""
        return 6 if p.nets[p.typ.top[0][0]] not in POWER else 0

    def extent(self, p):
        """Free space needed (left, right, up, down) around the origin, sheet coordinates."""
        s = Sym(p.typ)
        box = p.typ.shape == "box"
        lab = {0: 0, 180: 0}
        for n, (_, _, a) in s.pos.items():
            if a in lab:
                lab[a] = max(lab[a], self.width(p.nets[n]))
        reach = max(abs(x) for x, _, _ in s.pos.values()) + P
        text = max(len(p.ref) + len(p.value) + 2, len(p.text)) * 1.15 / 2 if box else 0
        up, down = s.y1 + (10.5 + self.high(p) if p.typ.top else 7) if box else 5.5, -s.y0 + (7 if p.typ.bottom else 3) if box else 3
        if p.typ.shape in ("C", "CP"):
            return 5.08, 5.08, 14, 12
        return max(reach + lab[0], text), max(reach + lab[180], text), up, down

    def place(self, parts):
        """Fill columns from top to bottom, columns from left to right; smallest paper that holds the sheet."""
        for paper, (w, h) in PAPER.items():
            pos, x, y, col = {}, 15.0, 22.0, []
            ok, wmax = True, 0

            def flush():
                nonlocal x, col, wmax
                if col:
                    le = max(self.extent(p)[0] for p, _ in col)
                    ri = max(self.extent(p)[1] for p, _ in col)
                    for p, yy in col:
                        pos[p.ref] = (round((x + le) / P) * P + P, yy)
                    x += le + ri + 4
                    wmax, col = x, []
            for p in parts:
                _, _, up, down = self.extent(p)
                if y + up + down > h - (45 if x > w - 230 else 15) and col:
                    flush()
                    y = 22.0
                yy = round((y + up) / P + 0.49) * P
                col.append((p, yy))
                y = yy + down + 2
            flush()
            ok = wmax < w - 12
            if ok:
                return paper, pos
        raise ValueError(f"sheet {self.name} too large")

    def wire(self, x0, y0, x1, y1):
        self.items.append(f"(wire (pts (xy {f(x0)} {f(y0)}) (xy {f(x1)} {f(y1)})) (stroke (width 0) (type default)) (uuid {q(self.k('w', f(x0), f(y0), f(x1), f(y1)))}))")

    def power(self, name, x, y, ang=0):
        self.pwr += 1
        self.used[name] = None
        ref = f"#{'FLG' if name == 'PWR_FLAG' else 'PWR'}{self.nr}{self.pwr:03d}"
        dx, dy = {0: (0, -1), 90: (-1, 0), 180: (0, 1), 270: (1, 0)}[ang] if name != "GND" else {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}[ang]
        just = "left" if dx else ""                      # KiCad mirrors the justification with the symbol
        r = 3.4 if dx else 3.9
        # the text angle is relative to the symbol: compensate for 90 and 270 degrees
        self.items.append(f"(symbol (lib_id {q(LIB + ':' + name)}) (at {f(x)} {f(y)} {ang}) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) "
                          f"(uuid {q(self.k('pwr', self.pwr))})\n\t" + "\n\t".join([
                              prop("Reference", ref, x, y, hide=True), prop("Value", name, x + dx * r, y + dy * r, just, hide=name == "GND", angle=90 if dx else 0),
                              prop("Footprint", "", x, y, hide=True), prop("Datasheet", "", x, y, hide=True), prop("Description", "", x, y, hide=True)])
                          + f"\n\t(pin \"1\" (uuid {q(self.k('pwrpin', self.pwr))}))\n\t(instances (project {q(PROJ)} (path {q(self.path)} (reference {q(ref)}) (unit 1)))))")

    def end(self, net, x, y, ang, ty="passive"):
        """Net label, power symbol or no-connect at the pin end (x, y); ang = library angle of the pin (0 = left side)."""
        if net is None:
            self.items.append(f"(no_connect (at {f(x)} {f(y)}) (uuid {q(self.k('nc', f(x), f(y)))}))")
            return
        dx, dy = {0: (-1, 0), 180: (1, 0), 270: (0, -1), 90: (0, 1)}[ang]
        if net in POWER:
            n = 0 if dy else P
            if n:
                self.wire(x, y, x + dx * n, y)
            rot = {(0, -1): 0, (0, 1): 180, (-1, 0): 90, (1, 0): 270} if net == "+5V" else {(0, 1): 0, (0, -1): 180, (-1, 0): 270, (1, 0): 90}
            self.power(net, x + dx * n, y, rot[dx, dy])
            return
        x1, y1 = x + dx * P, y + dy * P
        self.wire(x, y, x1, y1)
        a, j = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}[dx, dy]
        if self.scope[net] == "global":
            sh = {"input": "input", "output": "output", "tri_state": "tri_state", "bidirectional": "bidirectional", "open_collector": "output"}.get(ty, "passive")
            self.items.append(f"(global_label {q(net)} (shape {sh}) (at {f(x1)} {f(y1)} {a}) {eff(j)} (uuid {q(self.k('g', f(x1), f(y1)))}))")
        else:
            self.items.append(f"(label {q(net)} (at {f(x1)} {f(y1)} {a}) {eff(j + ' bottom', size=1.0)} (uuid {q(self.k('l', f(x1), f(y1)))}))")

    def symbol(self, p, x, y):
        s, t = Sym(p.typ), p.typ
        self.used[t.name] = t
        box = t.shape == "box"
        if box:
            yt = y - s.y1 - (6.6 if t.top else 3.2)
            pr = [prop("Reference", p.ref, x, yt - 1.9, size=1.5), prop("Value", p.value, x, yt, "")]
            if t.top:                                    # text beside the supply pin
                pr = [prop("Reference", p.ref, x - s.w, y - s.y1 - 3.3, "left", size=1.5), prop("Value", p.value, x - s.w, y - s.y1 - 1.3, "left")]
                if len(p.value) * 1.2 > s.w - 2.5:
                    pr[1] = prop("Value", p.value, x + 2, y - s.y1 - 1.3, "left") if len(p.value) * 1.2 < s.w + 6 else prop("Value", p.value, x + 2, y - s.y1 - 3.3, "left")
            fx, fy, fj = x, y - s.y1 - (8 + self.high(p) if t.top else 1.3), ""
            if not t.top:
                pr = [prop("Reference", p.ref, x, y - s.y1 - 5.3, size=1.5), prop("Value", p.value, x, y - s.y1 - 3.2)]
        elif t.shape in ("C", "CP"):
            pr = [prop("Reference", p.ref, x + 0.8, y - 1.6, "left", size=1.0), prop("Value", p.value, x + 0.8, y + 1.8, "left", size=1.0)]
            fx, fy, fj = x + 0.8, y + 3.4, "left"
        else:
            pr = [prop("Reference", p.ref, x - 0.5, y - 3.6, "right"), prop("Value", p.value, x + 0.5, y - 3.6, "left")]
            fx, fy, fj = x, y + 2.6, ""
        pr += [prop("Footprint", t.fp, x, y, hide=True), prop("Datasheet", "", x, y, hide=True), prop("Description", t.desc, x, y, hide=True),
               prop("Function", p.text, fx, fy, fj, hide=not p.text, size=1.27 if box else 1.0), prop("Block", p.block, x, y, hide=True)]
        self.items.append(f"(symbol (lib_id {q(LIB + ':' + t.name)}) (at {f(x)} {f(y)} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) "
                          f"(uuid {q(uid('part', p.ref))})\n\t" + "\n\t".join(pr) + "\n\t"
                          + "\n\t".join(f"(pin {q(n)} (uuid {q(uid('pin', p.ref, n))}))" for n in t.pins)
                          + f"\n\t(instances (project {q(PROJ)} (path {q(self.path)} (reference {q(p.ref)}) (unit 1)))))")
        for n, (px, py, a) in s.pos.items():
            self.end(p.nets[n], x + px, y - py, a, t.pins[n][1])

    def text(self, page):
        parts = [p for p in self.b.parts.values() if p.sheet == self.name]
        caps = [p for p in parts if p.typ.shape in ("C", "CP")]
        paper, pos = self.place([p for p in parts if p not in caps])
        if caps:
            w, h = PAPER[paper]
            xs = max(x for x, _ in pos.values()) + 40
            x, y = xs, 40.64
            xs = x = round(x / P) * P
            for p in caps:
                pos[p.ref] = (x, y)
                x += 4 * P
                if x > w - 25:
                    x, y = xs, y + 12 * P
        for p in parts:
            self.symbol(p, *pos[p.ref])
        if self.name == "power":
            y = 40.64 + 12 * P * 5
            for i, net in enumerate(("+5V", "GND", "VRTC")):
                x = xs + i * 10 * P
                self.power("PWR_FLAG", x, y)
                self.wire(x, y, x, y + P)
                self.end(net, x, y + P, 90) if net != "+5V" else (self.wire(x, y + P, x + P, y + P), self.power("+5V", x + P, y + P, 180))
        lib = "\n".join(Sym(t).text(f"{LIB}:{n}") if t else power_symbol(n, f"{LIB}:{n}") for n, t in sorted(self.used.items()))
        return kopf(uid("file", self.name), paper, self.title, page) + f"(lib_symbols\n{lib})\n" + "\n".join(self.items) + "\n(embedded_fonts no))\n"


def kopf(uu, paper, title, page):
    return (f"(kicad_sch (version 20250114) (generator \"em1024_schaltplan\") (generator_version \"9.0\") (uuid {q(uu)}) (paper {q(paper)})\n"
            f"(title_block (title {q('EM1024/MMU: ' + title)}) (date {q(DATE)}) (rev {q(REV)}) (company \"mutos8k\") "
            f"(comment 1 \"generated by tools/em1024/schaltplan.py - do not edit\") (comment 2 {q(f'sheet {page}')}))\n")


NOTES = [
    "EM1024/MMU: K1520 card with U8001, 1 MB SRAM, mapper with protection, IDE and real time clock",
    "",
    "Net names: leading N = active low, as in the GAL sources em1024mmu/gal/*.pld.  Pins of the GALs are read from these files.",
    "Fitting blocks (property Block): K = core (always), Z = U8001 with MMU, I = GIDE + RTC.",
    "References: first digit = sheet.  All chips in sockets, no SMD.  Decoupling capacitors are drawn on sheet 'power'; their text names the chip.",
    "",
    "Default jumpers: JP101 1-2, JP102 1-2, JP103 open, JP104 to JP108 closed, JP109 see below, JP601 only for a DOM.",
    "JP109: A17/C17 of the Koppelbus are /MDI and /MDO; manual and original schematic contradict each other - measure before closing.",
    "Unverified: fit of the battery holder, height of the IDE plug, exact type of the K1520 connector.",
]


def wurzel(sheets):
    out = [kopf(uid("root"), "A4", "overview", 1), "(lib_symbols)\n"]
    for i, l in enumerate(NOTES):
        if l:
            out.append(f"(text {q(l)} (exclude_from_sim no) (at 15.24 {f(20 + 5 * i)} 0) {eff('left bottom', size=2.0 if i == 0 else 1.5)} (uuid {q(uid('note', i))}))")
    for i, (n, (title, _)) in enumerate(netzliste.SHEETS.items()):
        x, y = 15.24 + (i % 4) * 66.04, 76.2 + (i // 4) * 45.72
        out.append(f"(sheet (at {f(x)} {f(y)}) (size 55.88 25.4) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0)) "
                   f"(uuid {q(uid('sheet', n))}) (property \"Sheetname\" {q(n)} (at {f(x)} {f(y - 0.7)} 0) {eff('left bottom')}) "
                   f"(property \"Sheetfile\" {q(n + '.kicad_sch')} (at {f(x)} {f(y + 26)} 0) {eff('left top')}) "
                   f"(instances (project {q(PROJ)} (path {q('/' + uid('root'))} (page {q(i + 2)})))))")
        out.append(f"(text {q(title.replace(', ', chr(10)).replace(chr(10), '\\n'))} (exclude_from_sim no) (at {f(x + 2.54)} {f(y + 4)} 0) {eff('left top')} (uuid {q(uid('sheettext', n))}))".replace("\\\\n", "\\n"))
    out.append('(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- footprint of the K1520 connector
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


def dateien():
    b = netzliste.bau()
    where = {}
    for p in b.parts.values():
        for n in p.nets.values():
            if n is not None:
                where.setdefault(n, set()).add(p.sheet)
    where["VRTC"].add("power")
    scope = {n: "global" if len(s) > 1 else "local" for n, s in where.items()}
    out = {f"{PROJ}.kicad_sch": wurzel(netzliste.SHEETS)}
    for i, n in enumerate(netzliste.SHEETS):
        out[f"{n}.kicad_sch"] = Sheet(n, b, scope).text(i + 2)
    used = {p.typ.name: p.typ for p in b.parts.values()}
    out[f"{LIB}.kicad_sym"] = ("(kicad_symbol_lib (version 20241209) (generator \"em1024_schaltplan\") (generator_version \"9.0\")\n"
                              + "\n".join([Sym(t).text(n) for n, t in sorted(used.items())] + [power_symbol(n, n) for n in POWER]) + ")\n")
    out[f"{LIB}.pretty/EFS_304-58_TGL29331-03.kicad_mod"] = efs()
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
        seen.setdefault(p.typ.name, [p.typ, 0])[1] += 1
    for name, (t, n) in sorted(seen.items()):
        lib, fp = t.fp.split(":")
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
        print(f"{name:11} {n:3}  {t.fp:75} pins against {ref:28} {'; '.join(msg) or 'ok'}")
    return bad


def vergleich(path):
    b = netzliste.bau()
    want = {frozenset(v) for v in b.nets().values()}
    root = ET.parse(path).getroot()
    got = {frozenset((x.get("ref"), x.get("pin")) for x in n.iter("node")) for n in root.iter("net")}
    got = {g for g in got if len(g) > 1}
    comps = {c.get("ref"): (c.findtext("value"), c.findtext("footprint")) for c in root.iter("comp")}
    if comps != {r: (p.value, p.typ.fp) for r, p in b.parts.items()}:
        print("parts differ")
        return 1
    for g in list(got - want)[:5]:
        print("only in KiCad:", sorted(g)[:12])
    for g in list(want - got)[:5]:
        print("only in netzliste.py:", sorted(g)[:12])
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
    sys.exit(main())
