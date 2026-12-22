"""EM1024/MMU schematic: read the connections back from the drawn lines, without KiCad, and compare them with the net list.

Rules as in KiCad: wires join at their ends and at junctions, a crossing does not connect; a bus entry gives a wire
access to the bus members its label names; equal labels join inside a sheet, global labels and supply symbols everywhere.
"""
import collections
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import netzliste  # noqa: E402

KICAD = ROOT / "em1024mmu" / "kicad"


def parse(text):
    stack = [[]]
    for quoted, par, atom in re.findall(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', text):
        if par == "(":
            stack.append([])
        elif par == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(atom or quoted)
    return stack[0][0]


def sub(x, name):
    return [y for y in x if isinstance(y, list) and y and y[0] == name]


def at(x):
    return tuple(round(float(v) * 1000) for v in sub(x, "at")[0][1:3])


def members(label):
    m = re.fullmatch(r"(\w+)\[(\d+)\.\.(\d+)\]", label)
    return [f"{m[1]}{i}" for i in range(int(m[2]), int(m[3]) + 1)] if m else None


class Drawing:
    def __init__(self):
        self.up = {}
        self.pins, self.flags, self.crossings = {}, collections.defaultdict(list), 0
        for sheet in netzliste.SHEETS:
            self.read(sheet, parse((KICAD / f"{sheet}.kicad_sch").read_text(encoding="ascii")))

    def find(self, a):
        self.up.setdefault(a, a)
        while self.up[a] != a:
            self.up[a] = self.up[self.up[a]]
            a = self.up[a]
        return a

    def join(self, a, b):
        self.up[self.find(a)] = self.find(b)

    def read(self, sheet, doc):
        lines = {k: [tuple(tuple(round(float(v) * 1000) for v in p[1:3]) for p in sub(sub(w, "pts")[0], "xy")) for w in sub(doc, k)] for k in ("wire", "bus")}

        def on(p, l):
            (x0, y0), (x1, y1) = l
            return min(x0, x1) <= p[0] <= max(x0, x1) and min(y0, y1) <= p[1] <= max(y0, y1)
        for k, ls in lines.items():
            for a, b in ls:
                assert a[0] == b[0] or a[1] == b[1], "slanted line"
                self.join((sheet, k, a), (sheet, k, b))
        dots = [at(j) for j in sub(doc, "junction")]
        for k, ls in lines.items():                     # three ends in one point: drawn with a dot
            meet = collections.Counter(p for l in ls for p in l)
            assert not [p for p, n in meet.items() if n > 2 and p not in dots], f"{sheet}: branch without a dot"
        for k, ls in lines.items():
            for d in dots:
                for l in ls:
                    if on(d, l):
                        self.join((sheet, k, d), (sheet, k, l[0]))

        def attach(p, kinds=("wire", "bus")):
            """The line a label stands on."""
            for k in kinds:
                for l in lines[k]:
                    if on(p, l):
                        return sheet, k, l[0]
            return sheet, "wire", p
        for e in sub(doc, "bus_entry"):
            a = at(e)
            size = [round(float(v) * 1000) for v in sub(e, "size")[0][1:3]]
            b = (a[0] + size[0], a[1] + size[1])
            wire, bus = attach(a, ("wire",)), attach(b, ("bus",))
            assert wire[1] == "wire" and bus[1] == "bus" and any(on(b, l) for l in lines["bus"]), f"{sheet}: bus entry in the air at {b}"
            self.up.setdefault(wire, wire)
            self.entries = getattr(self, "entries", []) + [(wire, bus)]
        names = {}
        for kind in ("label", "global_label"):
            for l in sub(doc, kind):
                n = attach(at(l))
                names.setdefault(n, []).append(l[1])
                self.join(n, ("glob", l[1]) if kind == "global_label" else (sheet, "name", l[1]))
                if kind == "global_label":
                    self.flags[sheet].append(l[1])
                    self.join((sheet, "name", l[1]), ("glob", l[1]))
                    for m in members(l[1]) or ():
                        self.join((sheet, "name", m), ("glob", m))
        # a member wire may only touch the bus that carries its name
        busname = {}
        for n, ls in names.items():
            for l in ls:
                if members(l):
                    busname[self.find(n)] = l
        for wire, bus in self.entries:
            if wire[0] == sheet:
                label = [l for n, ls in names.items() if self.find(n) == self.find(wire) for l in ls]
                assert self.find(bus) in busname, f"{sheet}: bus without name at {bus}"
                assert set(label) <= set(members(busname[self.find(bus)])) and label, f"{sheet}: {label} at bus {busname[self.find(bus)]}"
        lib = {s[1]: s for s in sub(sub(doc, "lib_symbols")[0], "symbol")}
        for s in sub(doc, "symbol"):
            x, y = at(s)
            rot = int(float(sub(s, "at")[0][3])) % 360
            c, sn = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[rot]
            name, unit = sub(s, "lib_id")[0][1], sub(s, "unit")[0][1]
            ref = next(p[2] for p in sub(s, "property") if p[1] == "Reference")
            for u in sub(lib[name], "symbol"):
                if u[1].rsplit("_", 2)[1] not in ("0", unit):
                    continue
                for p in sub(u, "pin"):
                    px, py = at(p)
                    pos = (x + px * c - py * sn, y - (px * sn + py * c))
                    node = (sheet, "wire", pos)
                    for l in lines["wire"]:
                        if pos in l:
                            self.join(node, (sheet, "wire", l[0]))
                    if ref[0] == "#":
                        if "PWR_FLAG" not in name:
                            self.join(node, ("glob", name.split(":")[1]))
                    else:
                        num = sub(p, "number")[0][1]
                        assert (ref, num) not in self.pins, f"{ref} pin {num} drawn twice"
                        self.pins[ref, num] = self.find(node)
                        self.up.setdefault(node, node)
        self.crossings += sum(1 for a in lines["wire"] for b in lines["wire"] if a[0][1] == a[1][1] and b[0][0] == b[1][0]
                              and min(a[0][0], a[1][0]) < b[0][0] < max(a[0][0], a[1][0]) and min(b[0][1], b[1][1]) < a[0][1] < max(b[0][1], b[1][1]))

    def nets(self):
        out = collections.defaultdict(set)
        for p, n in self.pins.items():
            out[self.find(n)].add(p)
        return {frozenset(v) for v in out.values() if len(v) > 1}


@pytest.fixture(scope="module")
def drawing():
    return Drawing()


def test_drawn_connections_equal_the_net_list(drawing):
    b = netzliste.bau()
    want = {frozenset(v) for v in b.nets().values() if len(v) > 1}
    got = drawing.nets()
    assert not got ^ want, [sorted(x)[:6] for x in list(got ^ want)[:6]]
    assert set(drawing.pins) == {(r, n) for r, p in b.parts.items() for n in p.typ.pins}


def test_a_signal_is_one_line_on_its_sheet(drawing):
    """Only the sheet of the pull resistors and LEDs names a signal at more than one place."""
    for sheet, names in drawing.flags.items():
        twice = [n for n, k in collections.Counter(names).items() if k > 1]
        assert sheet == "power" or not twice, (sheet, twice)


def test_no_loose_wires_joined_only_by_name(drawing):
    """Inside a sheet a signal (not a bus member) carries its name once: the rest is drawn."""
    for sheet in netzliste.SHEETS:
        doc = parse((KICAD / f"{sheet}.kicad_sch").read_text(encoding="ascii"))
        labels = collections.Counter(l[1] for l in sub(doc, "label"))
        entries = len(sub(doc, "bus_entry"))
        single = [n for n, k in labels.items() if k > 1 and not re.fullmatch(r"(DB|AB|KD|BD|MA|AD|LA|SG|CTX|PD|IDB|IDED|ST|SN|ATA)\d+", n)]
        assert not single, (sheet, single)
        assert entries == sum(k for n, k in labels.items() if re.fullmatch(r"(DB|AB|KD|BD|MA|AD|LA1|SG|CTX|PD|IDB|IDED|ST|SN|ATA)\d+", n))
