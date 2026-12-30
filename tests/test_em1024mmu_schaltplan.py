"""EM1024/MMU: the net list of the schematic (em1024mmu/schaltung/em1024mmu.net), simulated as a complete board.

The bus masters work on PIN NUMBERS (K1520 connector after TGL 37271/01 table 11, U8001 after the Zilog manual, IDE header),
not on net names; so exchanged pins, wrong directions and wrong polarities show up.  Unit delay per chip, no real timing.
"""
import pathlib
import random
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "em1024"))
import gal  # noqa: E402
import netzliste  # noqa: E402
import platine  # noqa: E402
from platine import EM256_DRAHT, EM256_OHNE  # noqa: E402
import schaltplan  # noqa: E402

# ---- independent pin tables of the bus masters
X1 = {**{f"D{i}": p for i, p in enumerate(("C7", "A7", "C6", "A6", "C5", "A5", "C4", "A4"))},
      **{f"A{i}": ("A" if i % 2 == 0 else "C") + str(19 - i // 2 if i < 8 else 18 - i // 2) for i in range(16)},
      "WR": "A8", "RD": "C8", "MREQ": "A9", "MEMDI": "C9", "IEO": "A10", "IEI": "C10", "RESET": "A20", "TAKT": "A21", "IODI": "A22",
      "INT": "C23", "IORQ": "C24", "RFSH": "A25", "RDY": "C25", "M1": "A26"}
CPU = {"AD": (1, 38, 39, 40, 43, 41, 44, 45, 48, 2, 3, 4, 5, 6, 10, 9), "SN": (26, 25, 37, 24, 42, 46, 47), "ST": (23, 22, 21, 20),
       "AS": 34, "DS": 19, "MREQ": 18, "RW": 30, "NS": 31, "BW": 32, "BUSACK": 29, "MO": 17, "VI": 12, "NVI": 13, "SEGT": 14, "WAIT": 28,
       "BUSREQ": 27, "RESET": 16, "CLK": 35, "MI": 8, "STOP": 7}
IDE_D = (17, 15, 13, 11, 9, 7, 5, 3, 4, 6, 8, 10, 12, 14, 16, 18)


class Conflict(Exception):
    pass


class Sim:
    pio_control = False         # True: control words set up port B; False: the first data write makes it an output

    def __init__(self, board=None, mode="mode", mdi_crossed=False, ram128=False, jp301=None, variante="voll", ohne=(), draehte=(), ram4m=False, takt8=False):
        """ohne = parts not fitted; draehte = [(part, pin, pin)] wires in their sockets; ram4m = the 4 MB RAM board, variante says which GALs; takt8 = JP401 on 8 MHz"""
        self.ram4m = ram4m
        self.ram128 = ram128                                     # AS6C1008 in the RAM sockets: pin 1 (A18) open, pin 30 (A17) = CE2
        self.b = board or netzliste.bau()
        if ram4m:
            platine.bestuecke_4m(self.b)
        bruecken = [(self.b.parts[r].nets[p], self.b.parts[r].nets[q]) for r, p, q in draehte]
        for r in ohne:
            self.b.parts.pop(r)
            self.b.gals.pop(r, None)
        self.net = {(r, p): n for r, q in self.b.parts.items() for p, n in q.nets.items() if n is not None}
        self.v = {n: True for n in self.b.nets()}
        self.v.update({netzliste.GND: False})
        self.st, self.ext, self.weak = {}, {}, {}
        self.join, self.gals = {}, {}
        for r, q in self.b.parts.items():
            t = q.typ.name
            if t in ("74x74",):
                self.st[r] = [False, False]
            elif t in ("74x573", "74x574", "74x273"):
                self.st[r] = [False] * 8
            elif t == "74HCT646":
                self.st[r] = [[False] * 8, [False] * 8]
            elif t in ("AS6C4008", "SRAM28", "RTC72421"):
                self.st[r] = {}
            elif t == "U855":
                self.st[r] = {"B": 0xFF, "out": 0, "mask": False}
            elif t.startswith("GAL_"):
                name = self.b.gals[r]
                self.gals[r] = g = gal.lade(mode if name == "mode" else name, variante)
                self.st[r] = g.regs()
            elif t == "RN9":
                for p in range(2, 10):
                    self.weak[self.net[r, str(p)]] = q.nets["1"] == netzliste.VCC
            elif t == "R" and not q.value.startswith("33"):
                for a, c in (("1", "2"), ("2", "1")):
                    if q.nets[a] in (netzliste.VCC, netzliste.GND):
                        self.weak[q.nets[c]] = q.nets[a] == netzliste.VCC
        self.folger = [(a, c) for _, a, c, _ in platine.folger(self.b)]      # R303, R304: the level of an output behind a resistor
        for name in ("RDY", "MEMDI", "INT"):                     # open collector lines: pull-ups in the computer
            if self.b.parts["X1"].nets[X1[name]]:
                self.weak[self.b.parts["X1"].nets[X1[name]]] = True
        # series resistors and the default jumpers are wires
        wires = [(q.nets["1"], q.nets["2"]) for q in self.b.parts.values() if q.typ.name == "R" and q.value == "33"]
        wires += [(q.nets["1"], q.nets["2"]) for q in self.b.parts.values() if q.typ.name in ("JP2", "JP3", "SJ2C") and q.value not in ("IEI-IEO", "IDE pin 20")]
        q = self.b.parts["JP301"]                                # RAM size: 1-2 for 512K x 8, 2-3 for 128K x 8
        wires += [(q.nets["2"], q.nets["1" if (jp301 or ("2-3" if ram128 else "1-2")) == "1-2" else "3"])]      # the supply keeps its name
        jp = next(q for q in self.b.parts.values() if q.typ.name == "JP2x2")
        wires += [(jp.nets["1"], jp.nets["3" if mdi_crossed else "2"]), (jp.nets["2" if mdi_crossed else "3"], jp.nets["4"])]
        q = self.b.parts["JP401"]                                # clock of the U8001: both caps on one side
        wires += [(q.nets[x], q.nets[y]) for x, y in (("35", "46") if takt8 else ("13", "24"))]
        wires += bruecken
        root = {}

        def find(x):
            while root.get(x, x) != x:
                x = root[x]
            return x
        for a, c in wires:
            root[find(a)] = find(c)
        self.net = {k: find(n) for k, n in self.net.items()}
        self.weak = {find(k): w for k, w in self.weak.items()}
        self.folger = [(find(a), find(c)) for a, c in self.folger]
        self.find = find
        self.v = {find(n): w for n, w in self.v.items()}
        self.ide = {}
        self.busy = []
        self.nets_of = {r: tuple(dict.fromkeys(self.net[r, p] for p in q.nets if (r, p) in self.net)) for r, q in self.b.parts.items()
                        if not (q.typ.name in ("C", "CP", "R", "RN9", "F", "PWR4", "HDR2", "D", "LED", "EFS58", "DIN64B", "Z8001", "TP", "RAMPIN", "BAT", "OSC14") or q.typ.name.startswith("JP"))}
        self.ver, self.memo = {r: 0 for r in self.nets_of}, {}
        self.settle()

    # --- levels at pins
    def pin(self, ref, p):
        n = self.net.get((ref, str(p)))
        return self.v[n] if n else None

    def x1(self, name):
        return self.pin("X1", X1[name])

    def cpu(self, p):
        return self.pin(self.cpuref, p)

    @property
    def cpuref(self):
        return next(r for r, q in self.b.parts.items() if q.typ.name == "Z8001")

    def drive(self, ref, levels):
        for p, lv in levels.items():
            k = (ref, str(p))
            if lv is None:
                self.ext.pop(k, None)
            else:
                self.ext[k] = bool(lv)

    # --- one evaluation of all parts on the levels v: list of (ref, pin, level)
    def _out(self, v):
        res = []
        for r, nets in self.nets_of.items():
            key = (self.ver[r], [v[n] for n in nets])
            if r not in self.memo or self.memo[r][0] != key or r == "X3":
                self.memo[r] = (key, self._part(v, r, self.b.parts[r]))
            res += self.memo[r][1]
        return res

    def _part(self, v, r, q):
        out = []
        t, num = q.typ.name, q.typ.num
        if True:

            def i(name, _r=r, _n=num):
                n = self.net.get((_r, _n.get(name) or name))
                return v[n] if n else True

            def o(name, lv, _r=r, _n=num):
                out.append((_r, _n.get(name) or name, lv))
            s = self.st.get(r)
            if t == "74x245" and not i("/OE"):
                a, c = ("A", "B") if i("DIR") else ("B", "A")
                for k in range(8):
                    o(f"{c}{k}", i(f"{a}{k}"))
            elif t in ("74x244", "74x240"):
                for h in "12":
                    if not i(f"/{h}OE"):
                        for k in range(4):
                            o(f"{h}Y{k}", i(f"{h}A{k}") != (t == "74x240"))
            elif t == "74x573" and not i("/OE"):
                for k in range(8):
                    o(f"Q{k}", i(f"D{k}") if i("LE") else s[k])
            elif t == "74x574" and not i("/OE"):
                for k in range(8):
                    o(f"Q{k}", s[k])
            elif t == "74x273":
                for k in range(8):
                    o(f"Q{k}", s[k] and i("/MR"))
            elif t == "74x74":
                for k in "12":
                    se, re = not i(f"/{k}S"), not i(f"/{k}R")
                    q1 = True if se else False if re else s[int(k) - 1]
                    o(f"{k}Q", q1)
                    o(f"/{k}Q", True if se and re else not q1)
            elif t == "74HCT646" and not i("/OE"):
                a, c, sel, reg = ("A", "B", "SAB", 0) if i("DIR") else ("B", "A", "SBA", 1)
                for k in range(8):
                    o(f"{c}{k}", s[reg][k] if i(sel) else i(f"{a}{k}"))
            elif t in ("AS6C4008", "SRAM28"):
                if not i("/CE") and not i("/OE") and i("/WE") and self._ce2(r, q, v):
                    w = s.get(self._adr(r, q, v), 0xFF)
                    for k in range(8):
                        o(f"DQ{k}", bool(w >> k & 1))
            elif t == "RTC72421":
                if not i("/CS0") and i("CS1") and not i("/RD"):
                    w = s.get(sum(i(f"A{k}") << k for k in range(4)), 0)
                    for k in range(4):
                        o(f"D{k}", bool(w >> k & 1))
            elif t == "U855":
                for k in range(8):
                    if k != 7 and s["out"] >> k & 1:          # an input until the software programs it: the resistors decide
                        o(f"PB{k}", bool(s["B"] >> k & 1))
                if not i("/CE") and not i("/IORQ") and not i("/RD") and i("/M1") and not i("C/D"):
                    for k in range(8):
                        o(f"D{k}", i(("PB" if i("B/A") else "PA") + str(k)))
                o("IEO", i("IEI"))
            elif t == "IDE40":
                cs = 0 if not i("37") else 1 if not i("38") else None
                if cs is not None and not i("25"):
                    w = self.ide.get((cs, i("35") | i("33") << 1 | i("36") << 2), 0)
                    if callable(w):
                        w = w(False)
                    for k in range(16):
                        o(str(IDE_D[k]), bool(w >> k & 1))
            elif t.startswith("GAL_"):
                g = self.gals[r]
                for p, (lv, en) in g.comb(self._gv(r, g, v), s).items():
                    if en and (r, str(p)) in self.net:
                        out.append((r, str(p), lv))
        return out

    def _gv(self, r, g, v):
        w = {p: v[self.net[r, str(p)]] if (r, str(p)) in self.net else True for p in range(1, 24) if p != 12}
        # internal nodes without a wire: value from the outputs
        w.update(g.feedback(self.st[r]))
        for _ in range(3):
            for p, (lv, _e) in g.comb(w, self.st[r]).items():
                if (r, str(p)) not in self.net:
                    w[p] = lv
            w.update(g.feedback(self.st[r]))
        return w

    def _ce2(self, r, q, v):
        return q.typ.name != "AS6C4008" or not self.ram128 or v[self.net[r, "30"]]

    def _adr(self, r, q, v):
        n = (21 if self.ram4m else 17 if self.ram128 else 19) if q.typ.name == "AS6C4008" else 13
        return sum(v[self.net[r, q.typ.num[f"A{k}"]]] << k for k in range(n))

    def _step(self):
        strong = {}
        for r, p, lv in self._out(self.v) + [(r, p, lv) for (r, p), lv in self.ext.items()]:
            n = self.net.get((r, p))
            if n:
                strong.setdefault(n, []).append((lv, f"{r}.{p}"))
        new = {n: self.weak.get(n, old) for n, old in self.v.items()}      # bus keeper where nothing pulls
        new.update({c: self.v[a] for a, c in self.folger})
        new[netzliste.VCC], new[netzliste.GND] = True, False
        self.busy = []
        for n, d in strong.items():
            levels = {lv for lv, _ in d}
            if len(levels) > 1 or (n in (netzliste.VCC, netzliste.GND) and levels != {n == netzliste.VCC}):
                self.busy.append((n, d))
            new[n] = all(lv for lv, _ in d) if n not in (netzliste.VCC, netzliste.GND) else new[n]
        return new

    def _edges(self, old, new):
        changed = {n for n, lv in new.items() if old[n] != lv}
        for r, nets in self.nets_of.items():
            q = self.b.parts[r]
            t, num, s = q.typ.name, q.typ.num, self.st.get(r)
            if s is None or changed.isdisjoint(nets):
                continue
            before = repr(s) if t not in ("AS6C4008", "SRAM28") else None

            def g(vv, name, _r=r, _n=num):
                n = self.net.get((_r, _n.get(name) or name))
                return vv[n] if n else True

            def rise(name):
                return not g(old, name) and g(new, name)
            if t == "74x573":
                if g(old, "LE"):
                    self.st[r] = [g(old, f"D{k}") for k in range(8)]
            elif t in ("74x574", "74x273"):
                if t == "74x273" and not g(new, "/MR"):
                    self.st[r] = [False] * 8
                elif rise("CLK"):
                    self.st[r] = [g(old, f"D{k}") for k in range(8)]
            elif t == "74x74":
                for k in "12":
                    if not g(new, f"/{k}S"):
                        s[int(k) - 1] = True
                    elif not g(new, f"/{k}R"):
                        s[int(k) - 1] = False
                    elif rise(f"{k}C"):
                        s[int(k) - 1] = g(old, f"{k}D")
            elif t == "74HCT646":
                for x, (clk, side) in enumerate((("CPAB", "A"), ("CPBA", "B"))):
                    if rise(clk):
                        s[x] = [g(old, f"{side}{k}") for k in range(8)]
            elif t in ("AS6C4008", "SRAM28"):
                if not g(old, "/CE") and not g(old, "/WE") and (g(new, "/CE") or g(new, "/WE")) and self._ce2(r, q, old):
                    s[self._adr(r, q, old)] = sum(g(old, f"DQ{k}") << k for k in range(8))
            elif t == "RTC72421":
                if not g(old, "/CS0") and not g(old, "/WR") and (g(new, "/CS0") or g(new, "/WR")):
                    s[sum(g(old, f"A{k}") << k for k in range(4))] = sum(g(old, f"D{k}") << k for k in range(4))
            elif t == "U855":
                # no write strobe at the U855: /RD = H; simplified: only port B, and only mode 3 of the control words
                if not g(old, "/CE") and not g(old, "/IORQ") and g(old, "/RD") and g(new, "/IORQ") and g(old, "/M1") and g(old, "B/A"):
                    w = sum(g(old, f"D{k}") << k for k in range(8))
                    if not g(old, "C/D"):
                        s["B"] = w
                        if not self.pio_control:
                            s["out"] = 0x7F
                    elif s["mask"]:
                        s["out"], s["mask"] = ~w & 0xFF, False       # direction word: 1 = input
                    elif w & 0xCF == 0xCF:
                        s["mask"] = True
            elif t.startswith("GAL_"):
                gg = self.gals[r]
                if s and not old[self.net[r, "1"]] and new[self.net[r, "1"]]:
                    self.st[r] = gg.clock(self._gv(r, gg, old), s)
            self.ver[r] += before is None or repr(self.st[r]) != before
        x = "X3"
        if x not in self.b.parts:
            return
        if not self._l(old, x, 23) and self._l(new, x, 23):
            cs = 0 if not self._l(old, x, 37) else 1 if not self._l(old, x, 38) else None
            a = self._l(old, x, 35) | self._l(old, x, 33) << 1 | self._l(old, x, 36) << 2
            self.ide[cs, a] = sum(self._l(old, x, p) << k for k, p in enumerate(IDE_D))

    def _l(self, v, ref, p):
        return v[self.net[ref, str(p)]]

    def settle(self, check=True):
        same = 0
        for _ in range(200):
            st = sum(self.ver.values())
            new = self._step()
            self._edges(self.v, new)
            done = new == self.v and st == sum(self.ver.values())
            self.v = new
            same = same + 1 if done else 0
            if same == 2:
                break
        else:
            raise Conflict("does not settle")
        if check and self.busy:
            raise Conflict(str(self.busy))

    # ---------------------------------------------------------------- U880 (pins of X1)
    IDLE = dict(WR=1, RD=1, MREQ=1, IORQ=1, M1=1, RFSH=1, RESET=1, TAKT=1, IODI=1, IEI=0)

    def u880(self, **k):
        self.drive("X1", {X1[n]: lv for n, lv in k.items()})
        self.settle()

    def _bus(self, req, adr, data=None):
        self.u880(**{f"A{i}": adr >> i & 1 for i in range(16)})
        w = {} if data is None else {f"D{i}": data >> i & 1 for i in range(8)}
        self.u880(**w)
        self.u880(**{req: 0, "WR" if data is not None else "RD": 0})
        got = sum(self.x1(f"D{i}") << i for i in range(8))
        self.rdy = not self.x1("RDY")
        self.u880(**{"WR" if data is not None else "RD": 1, req: 1})
        self.u880(**{f"D{i}": None for i in range(8)})
        return got

    def out(self, port, data, b=0):
        self._bus("IORQ", port | b << 8, data)

    def inp(self, port, b=0):
        return self._bus("IORQ", port | b << 8)

    def poke(self, adr, data):
        self._bus("MREQ", adr, data)

    def peek(self, adr):
        return self._bus("MREQ", adr)

    def m1(self):
        self.u880(M1=0)
        self.u880(M1=1)

    # ---------------------------------------------------------------- U8001 (pin numbers)
    def z(self, st, seg, adr, data=None, byte=False, normal=False, mreq=True):
        """One bus cycle; returns the 16 bit read, checks nothing.  data None = read."""
        r, rd = self.cpuref, data is None
        c = CPU
        lv = {p: st >> i & 1 for i, p in enumerate(c["ST"])}
        lv.update({p: seg >> i & 1 for i, p in enumerate(c["SN"])})
        lv.update({p: adr >> i & 1 for i, p in enumerate(c["AD"])})
        lv.update({c["RW"]: rd, c["NS"]: normal, c["BW"]: byte, c["DS"]: 1, c["MREQ"]: 1, c["AS"]: 0})
        self.drive(r, lv)
        self.settle()
        self.drive(r, {c["AS"]: 1})
        self.settle()
        self.drive(r, {c["MREQ"]: not mreq})
        self.settle()
        self.clk()
        ad = {p: None if rd else data >> i & 1 for i, p in enumerate(c["AD"])}
        self.drive(r, ad)
        self.settle()
        self.drive(r, {c["DS"]: 0})
        self.settle()
        got = sum(self.pin(r, p) << i for i, p in enumerate(c["AD"]))
        self.drive(r, {c["DS"]: 1})
        self.settle()
        self.drive(r, {c["MREQ"]: 1})
        self.settle()
        self.clk()
        return got

    def clk(self):
        """One full CPU clock from the oscillator pin."""
        osc = next(r for r, q in self.b.parts.items() if q.typ.name == "OSC14")
        for _ in range(4):
            for lv in (1, 0):
                self.drive(osc, {8: lv})
                self.settle()

    def mapreg(self, v):
        self.z(3, 0, 0, v, mreq=False)

    def start16(self):
        """RESET16 = 0, /TRQ8 = 1: the U8001 gets the card."""
        c = CPU
        self.drive(self.cpuref, {c["BUSACK"]: 1, c["MO"]: 1, c["DS"]: 1, c["AS"]: 1, c["MREQ"]: 1, c["RW"]: 1, c["NS"]: 0, c["BW"]: 0,
                                 **{p: 0 for k in ("ST", "SN", "AD") for p in c[k]}})
        self.out(0xA9, 0b11101011)
        for _ in range(3):
            self.clk()

    def stop16(self):
        self.drive(self.cpuref, {p: None for k in CPU.values() for p in (k if isinstance(k, tuple) else (k,))})
        self.out(0xA9, 0b11111011)
        self.m1()


@pytest.fixture
def s():
    x = Sim()
    x.u880(**Sim.IDLE)
    x.u880(RESET=0)
    x.u880(RESET=1)
    x.m1()
    x.clk()
    return x


def window(s, seg, adr):
    """Open page adr >> 12 of the U880 for the board cell (seg, adr): the attributes are written inverted (0 = enabled)."""
    page = 0x4 | (adr >> 12 & 3)
    s.out(0xB0, seg >> 2)
    s.out(0xAF, (~adr >> 14 & 3) << 2, b=page << 4)
    s.out(0xA9, 0b11111000 | seg & 3)
    return page << 12 | (adr & 0xFFF)


def test_parts_and_nets():
    b = netzliste.bau()
    ics = [p for p in b.parts.values() if p.ref[0] == "U"]
    assert [sum(p.block == k for p in ics) for k in "KZI"] == [18, 25, 4]
    assert all(len(v) > 1 for v in b.nets().values())
    assert {n for n in b.gals.values()} == {p.stem for p in gal.GAL.glob("*.pld")} - {"mode_diag"}
    run, diag = gal.lade("mode"), gal.lade("mode_diag")          # same socket: a wire on the board has the same name in both
    for p, (x, y) in enumerate(zip(run.pins, diag.pins), 1):
        assert x == y or "NC" in (x, y) or {x, y} & netzliste.GAL_OPEN, p


def test_every_input_has_a_source_and_no_two_outputs_meet():
    b = netzliste.bau()
    for net, pins in b.nets().items():
        types = [b.parts[r].typ.pins[p][1] for r, p in pins]
        assert types.count("output") <= 1, net
        if "output" in types:
            assert "tri_state" not in types, net
        if "input" in types and net not in (netzliste.VCC, netzliste.GND):
            assert set(types) - {"input"}, net


# ---- parts without a function in the simulation: compared with tables written from the data sheets and the bus standards
ATA = {1: "NRST", 20: "IDE20", 21: "DMARQ", 23: "NIOWR", 25: "NIORD", 27: "IORDY", 29: "NDMACK", 31: None, 32: None, 33: "AB1", 34: None,
       35: "AB0", 36: "AB2", 37: "NCS0", 38: "NCS1", 39: "NDASP", **{p: f"IDED{i}" for i, p in enumerate(IDE_D)},
       **{p: "GND" for p in (2, 19, 22, 24, 26, 28, 30, 40)}}
RESISTORS = [("33", "CLKQ", "CLK"), ("1k", "+5V", "IORDY"), ("5k6", "DMARQ", "GND"), ("10k", "+5V", "NDMACK"), ("10k", "IDED7", "GND"),
             *[("33", f"IDB{i}", f"IDED{i}") for i in range(16)],
             *[("1k5", "+5V", "LED_" + n) for n in ("5V", "8BIT", "RUN", "INT", "SEGT", "HDD")], ("2k7", "+5V", "LED_RAMEIN"),
             ("1k5", "TESTLED", "LED_TEST"), ("1k5", "MAPEN", "LED_MMU"), ("470", "+5V", "LED_CASE"),
             ("22k", "SG0P", "GND"), ("22k", "SG1P", "GND"), ("680", "SG4P", "PD3"), ("680", "SG5P", "PD4")]
PULLS = {("10k", "+5V"): "NRAMEN RESET16 NTRQ8 NPE NSTOP NRES16 NA29R NINTCL NAS NDS NMREQ16 RW NWAIT16 NSEGT NMDI NIODI".split()
         + [f"BD{i}" for i in range(16)],
         ("10k", "GND"): "INT16 NS TREN LA0 LA12 LA13 LA14 LA15".split(), ("4k7", "+5V"): [f"KD{i}" for i in range(8)]}
DIODES = [("GND", "LED_5V"), ("M8LED", "LED_8BIT"), ("NRAMEN", "LED_RAMEIN"), ("GND", "LED_TEST"), ("NLEDRUN", "LED_RUN"), ("NVIREQ", "LED_INT"),
          ("GND", "LED_MMU"), ("NSEGT", "LED_SEGT"), ("NDASP", "LED_HDD"), ("VRTC", "+5V"), ("VRTC", "VBAT")]          # (cathode, anode)
JUMPERS = [("X1_NIEI", "NIEI", "X2_NIEI1"), ("X1_NIEO", "NIEO", "X2_NIEO1"), ("X1_NIEI", "X1_NIEO"), ("X2_NIEI1", "X2_NIEO1"), ("X1_NBAI", "X1_NBAO"),
           ("MA18", "RA17", "+5V"), ("X1_NINT", "NINT"), ("X1_NMEMDI", "NMEMDI"), ("X1_NIODI", "NIODI"), ("X2_A17", "NMDI", "NMDO", "X2_C17"), ("IDE5V", "IDE20"), ("X1_NRDY", "NRDY"), ("NIEI", "GND"),
           ("CLK4", "DIVB", "CLKQ", "NCLK", "OSC8", "DIVA")]


def _of(b, *types):
    return [p for p in b.parts.values() if p.typ.name in types]


def _nets(p):
    return tuple(p.nets[k] for k in sorted(p.nets, key=int))


def test_supply_of_every_part():
    b = netzliste.bau()
    for p in _of(b, "C", "CP"):
        assert _nets(p) == ({"C601": "IDE5V", "C602": "IDE12V"}.get(p.ref, "+5V"), "GND"), p.ref     # CP: pin 1 = plus
    blocked = [p.text for p in _of(b, "C")]
    for p in b.parts.values():
        for n, (name, kind) in p.typ.pins.items():
            if kind == "power_in":
                assert p.nets[n] == ("GND" if name == "GND" else "VRTC" if p.typ.name == "RTC72421" else "+5V"), (p.ref, n)
        assert p.ref[0] != "U" or p.ref in blocked, p.ref        # one 100 nF for each chip


def test_passive_parts():
    b = netzliste.bau()
    assert sorted((p.value, *sorted(_nets(p))) for p in _of(b, "R")) == sorted((v, *sorted(n)) for v, *n in RESISTORS)
    pulls = {}
    for p in _of(b, "RN9"):
        common, *rest = _nets(p)
        pulls.setdefault((p.value, common), []).extend(rest)
    assert {k: sorted(v) for k, v in pulls.items()} == {k: sorted(v) for k, v in PULLS.items()}
    assert sorted(_nets(p) for p in _of(b, "D", "LED")) == sorted(DIODES)
    assert sorted(_nets(p) for p in _of(b, "JP2", "JP3", "JP3S", "JP2x2", "JP2x3", "SJ2C", "SJ2O")) == sorted(JUMPERS)
    assert [_nets(p) for p in _of(b, "BAT")] == [("VBAT", "GND")]
    assert sorted((p.value, *_nets(p)) for p in _of(b, "TP")) == [("+5V", "+5V"), ("CLK", "CLK"), ("GND", "GND"), ("GND", "GND"), ("NRST", "NRST")]


def test_no_pio_port_b_line_floats():
    """After reset port B of the PIO is an input until the software programs it: every used line of it needs a resistor."""
    b = netzliste.bau()
    port_b = {n for p, n in b.parts["U201"].nets.items() if n and b.parts["U201"].typ.pins[p][0].startswith("PB")}
    at = b.nets()
    used = {n for n in port_b if len(at[n]) > 1}
    assert {"SG0P", "SG1P", "NRAMEN", "RESET16"} <= used
    assert used <= {n for n, _ in platine.pulls(b)}


def test_plugs():
    b = netzliste.bau()
    assert {int(p): n for p, n in b.parts["X3"].nets.items()} == ATA
    low = {"WR", "RD", "MREQ", "IORQ", "M1", "RFSH", "RESET", "RDY"}
    want = {p: f"DB{n[1:]}" if n[0] == "D" else f"AB{n[1:]}" if n[0] == "A" else "NRST" if n == "RESET" else "N" + n if n in low
            else n if n == "TAKT" else "X1_N" + n for n, p in X1.items()}
    want.update({"C27": "X1_NBAI", "A27": "X1_NBAO", "A29": "+5V", "C29": "+5V", "A28": "P12V", "C28": "P12V", **{p: "GND" for p in ("A1", "A2", "C1", "C2", "C21", "C22")}})
    want["C25"] = "X1_NRDY"                                             # behind JP110
    assert {p: n for p, n in b.parts["X1"].nets.items() if n} == want
    assert {p: n for p, n in b.parts["X2"].nets.items() if n} == {
        "A1": "+5V", "C1": "+5V", "A17": "X2_A17", "C17": "X2_C17", "C26": "X2_NIEI1", "A26": "X2_NIEO1", **{p: "GND" for p in ("A28", "A29", "C28", "C29")}}


def test_drive_supply():
    """Plug X4 as on a 3.5 inch floppy drive; both voltages only behind their fuse, F602 alone switches +12 V."""
    b = netzliste.bau()
    at = {n: sorted(v) for n, v in b.nets().items()}
    assert _nets(b.parts["X4"]) == ("IDE5V", "GND", "GND", "IDE12V")
    assert _nets(b.parts["F601"]) == ("+5V", "IDE5V") and _nets(b.parts["F602"]) == ("P12V", "IDE12V")
    assert at["P12V"] == [("F602", "1"), ("X1", "A28"), ("X1", "C28"), ("X11", "a4"), ("X11", "c4")]
    assert at["IDE12V"] == [("C602", "1"), ("F602", "2"), ("X4", "4")]
    assert at["IDE5V"] == [("C601", "1"), ("F601", "2"), ("JP601", "1"), ("X4", "1")]
    assert {r: b.parts[r].value for r in ("F601", "F602", "C601", "C602")} == {"F601": "T2A", "F602": "T2A", "C601": "47u/16V", "C602": "47u/25V"}
    assert _nets(b.parts["X5"]) == ("LED_CASE", "NDASP")         # anode, cathode of the LED at the cabinet
    assert all("Horizontal" in b.parts[r].typ.fp for r in ("X3", "X4", "X5", "D701"))


def test_straps():
    """Inputs with a fixed level, and the register number of the clock chip: a wrong strap can work by chance in the simulation."""
    b = netzliste.bau()
    for ref, want in {"U203": {"A14/NC": "GND", "A13/CS2": "+5V", "/CE": "GND", "/OE": "GND", **{f"A{k}": "GND" for k in range(4, 13)}},
                      "U505": {"A14/NC": "GND", "A13/CS2": "+5V", "/CE": "GND"}, "U506": {"A14/NC": "GND", "A13/CS2": "+5V", "/CE": "GND"},
                      "U602": {"SBA": "GND", "CPBA": "GND"}, "U603": {"CPAB": "GND", "SAB": "GND", "SBA": "+5V"},
                      "U401": {"/NMI": "+5V", "/STOP": "NSTOP", "CLK": "CLK", "/MI": "NTRQ8"},
                      "U604": {"ALE": "+5V", "CS1": "+5V", **{f"A{k}": f"AB{8 + k}" for k in range(4)},
                               **{f"D{k}": f"KD{k}" for k in range(4)}}}.items():
        p = b.parts[ref]
        assert {n: p.nets[p.typ.num[n]] for n in want} == want, ref


def test_segment_modes_and_stop(s):
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)
    for seg in range(4):
        s.z(8, seg, 0x40, 0x1110 + seg)
    for seg in range(4):                                         # mode 0: segment = A33 bits 5, 6
        s.z(2, 0, 0x80, seg << 5, mreq=False)
        assert s.z(8, 3 - seg, 0x40) == 0x1110 + seg
    for b6 in (0x80, 0xA0):                                      # mode 1: segment = N/S, INSTR; A33 bit 5 has no effect
        s.z(2, 0, 0x80, b6, mreq=False)
        for normal in (False, True):
            for st in (8, 12):
                assert s.z(st, 0, 0x40, normal=normal) == 0x1110 + 2 * normal + (st == 12)
    assert s.cpu(CPU["STOP"])
    s.out(0xA9, 0b11100011)
    assert not s.cpu(CPU["STOP"])


@pytest.mark.parametrize("crossed", [False, True])
def test_memory_disable_chain(crossed):
    """/MDI from the Koppelbus switches the window off and is passed on as /MDO; JP109 exchanges the two contacts."""
    s = Sim(mdi_crossed=crossed)
    s.u880(**Sim.IDLE)
    s.u880(RESET=0)
    s.u880(RESET=1)
    s.m1()
    s.clk()
    mdi, mdo = ("C17", "A17") if crossed else ("A17", "C17")
    a = window(s, 0, 0x123)
    s.poke(a, 0x5A)
    s.u880(**{f"A{i}": a >> i & 1 for i in range(16)})
    assert not s.x1("MEMDI") and not s.pin("X2", mdo)            # window open: RAM of the computer off, next card off
    s.drive("X2", {mdi: 0})
    s.poke(a, 0xA5)
    assert not s.rdy and s.x1("MEMDI") and not s.pin("X2", mdo)
    s.drive("X2", {mdi: 1})
    s.settle()
    assert s.peek(a) == 0x5A and s.rdy
    s.u880(**{f"A{i}": 0 for i in range(16)})
    s.out(0xA9, 0b11111100)                                      # /RAMEN = 1: no window
    assert s.x1("MEMDI") and s.pin("X2", mdo)


def test_u880_window_reaches_every_segment(s):
    rnd, cells = random.Random(1), {}
    for seg in range(16):
        for bit in (0, 1, seg % 12, 12 + seg % 4):
            cells[seg, 1 << bit ^ rnd.randrange(2)] = rnd.randrange(256)
    for a in [0] + [1 << k for k in range(1, 20)]:               # both chips: a stuck or missing address line folds two of these cells
        for k in (0, 1):
            cells[a >> 16, a & 0xFFFF | k] = len(cells)
    for (seg, adr), v in cells.items():
        a = window(s, seg, adr)
        s.poke(a, v)
        assert s.rdy and not s.x1("MEMDI")
    for (seg, adr), v in cells.items():
        assert s.peek(window(s, seg, adr)) == v, (seg, hex(adr))
    ram = [r for r, q in s.b.parts.items() if q.typ.name == "AS6C4008"]
    assert sum(len(s.st[r]) for r in ram) == len(cells)          # no two cells share a place


def bereit(x):
    x.u880(**Sim.IDLE)
    x.u880(RESET=0)
    x.u880(RESET=1)
    x.m1()
    x.clk()
    return x


@pytest.mark.parametrize("ram128", (True, False))
def test_256k_with_the_solder_bridge_at_5v(ram128):
    """JP301 2-3: two 128K x 8 give 256 KB and segments above 3 mirror; both processors see the same cells.  512K x 8 work there too."""
    s, rnd = bereit(Sim(ram128=ram128, jp301="2-3")), random.Random(3)
    cells = {(a >> 16, a & 0xFFFF | k): None for a in [0] + [1 << b for b in range(1, 18)] for k in (0, 1)}
    cells.update({(seg, rnd.randrange(65536)): None for seg in range(4) for _ in range(4)})
    for n, c in enumerate(cells):
        cells[c] = n * 37 + 11 & 0xFF
        s.poke(window(s, *c), cells[c])
    assert all(s.peek(window(s, *c)) == v for c, v in cells.items())
    if ram128:
        assert all(s.peek(window(s, seg + 4 * k, adr)) == v for (seg, adr), v in list(cells.items())[::9] for k in (1, 2, 3))
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)                         # A33: segment mode 2
    for (seg, adr), v in cells.items():
        got = s.z(8, seg, adr, byte=True)
        assert (got if adr & 1 else got >> 8) & 0xFF == v


def test_128k_with_the_wrong_bridge_is_silent():
    """JP301 1-2 with 128K x 8: the RAMs are off in the segments 0..3, nothing drives against anything."""
    s = bereit(Sim(ram128=True, jp301="1-2"))
    s.poke(window(s, 0, 0x100), 0x5A)
    s.peek(window(s, 0, 0x100))
    assert not s.busy and not s.st["U302"] and not s.st["U303"]


def test_em256_parts_and_wires():
    b = netzliste.bau()
    assert [(b.parts[r].nets[p], b.parts[r].nets[q]) for r, p, q in EM256_DRAHT[:1]] == [("MEMC", "SEL16")]
    joined = {frozenset((b.parts[r].nets[p], b.parts[r].nets[q])) for r, p, q in EM256_DRAHT[1:]}
    assert joined == {frozenset(x) for x in [(f"LA{k}", f"MA{k}") for k in range(12, 16)] + [(f"SG{k}", f"MA{16 + k}") for k in range(4)]}
    assert sum(r[0] == "U" and r not in EM256_OHNE for r in b.parts) == 33
    assert {r for r, p in b.parts.items() if p.block == "I"} <= set(EM256_OHNE)
    # an input of a fitted part without a source: only signals with a pull-up, a wire, or ignored by the GAL
    left = {n: [(r, b.parts[r].typ.pins[p][1]) for r, p in pins if r not in EM256_OHNE] for n, pins in b.nets().items()}
    source = {"output", "tri_state", "bidirectional", "passive", "power_in"}
    open_ = {n for n, q in left.items() if any(t == "input" for _, t in q) and not any(t in source for _, t in q)}
    assert open_ == {"MAPEN", "SEL16", "NGIDERD"}


@pytest.mark.parametrize("ram128,jp301", ((True, "2-3"), (False, "2-3"), (False, "1-2")))
@pytest.mark.parametrize("u504", (False, True))
def test_em256(ram128, jp301, u504):
    """The card without MMU, wires (or the chip) in U504: 256 KB for both processors, no table window, no port B0H, no bus conflict."""
    ohne = [r for r in EM256_OHNE if not (u504 and r == "U504")]
    s = bereit(Sim(ram128=ram128, jp301=jp301, variante="em256", ohne=ohne, draehte=[d for d in EM256_DRAHT if not (u504 and d[0] == "U504")]))
    rnd = random.Random(5)
    cells = {(a >> 16, a & 0xFFFF | k): None for a in [0] + [1 << b for b in range(1, 18)] for k in (0, 1)}
    for n, c in enumerate(cells):
        cells[c] = n * 41 + 7 & 0xFF
        s.poke(window(s, *c), cells[c])
    assert all(s.peek(window(s, seg + 4 * rnd.randrange(4), adr)) == v for (seg, adr), v in cells.items())    # B0H has no effect
    for v in (0x00, 0xA5, 0xFF):                                # nobody drives: the open bus keeps the last level (full card: FCH | latch)
        s.out(0xB0, v)
        assert s.inp(0xB0) == v and not s.rdy
    s.inp(0xA9)
    assert s.rdy
    s.start16()
    s.mapreg(0x5F)                                              # there is no mapper register
    s.z(2, 0, 0x80, 0x00E0, mreq=False)                         # segment mode 2
    for (seg, adr), v in cells.items():
        got = s.z(8, seg | rnd.choice((0, 4, 8, 0x40, 0x4C)), adr, byte=True, normal=rnd.random() < .5)
        assert (got if adr & 1 else got >> 8) & 0xFF == v       # segment bits 2, 3 and 6 count for nothing
    for seg in range(4):
        s.z(8, seg | 0x40, 0x2340, 0x1110 + seg)                # written where the MMU has its table window
    for seg in range(4):                                         # mode 0
        s.z(2, 0, 0x80, seg << 5, mreq=False)
        assert s.z(8, 3 - seg, 0x2340) == 0x1110 + seg
    s.z(2, 0, 0x80, 0x80, mreq=False)                           # mode 1
    for normal in (False, True):
        for st in (8, 12):
            assert s.z(st, 0, 0x2340, normal=normal) == 0x1110 + 2 * normal + (st == 12)
    s.stop16()
    assert [s.peek(window(s, seg, 0x2341)) for seg in range(4)] == [0x10, 0x11, 0x12, 0x13]


def test_attributes_protect_and_read_back(s):
    for page in range(16):
        s.out(0xAF, page, b=page << 4)
    for page in range(16):
        assert s.inp(0xAF, b=page << 4) == 0xF0 | page ^ 0xF
    a = window(s, 0, 0x123)
    s.poke(a, 0x5A)
    s.out(0xAF, 0b1110, b=a >> 8)                                # page enabled, WE off
    s.poke(a, 0xA5)
    assert s.peek(a) == 0x5A


def test_latch_b0(s):
    for v in (0, 1, 2, 3):
        s.out(0xB0, v)
        assert s.inp(0xB0) == 0xFC | v
    s.out(0xB0, 0x80)
    assert s.v["TESTLED"]


def test_both_processors_see_the_same_cells(s):
    rnd, cells = random.Random(2), {}
    for seg in range(16):
        for _ in range(3):
            cells[seg, rnd.randrange(65536)] = rnd.randrange(256)
    for (seg, adr), v in cells.items():
        s.poke(window(s, seg, adr), v)
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)                         # A33: segment mode 2
    for (seg, adr), v in cells.items():
        got = s.z(8, seg, adr, byte=True)
        assert (got if adr & 1 else got >> 8) & 0xFF == v
    words = {(seg, rnd.randrange(32768) * 2): rnd.randrange(65536) for seg in range(16)}
    for (seg, adr), w in words.items():
        s.z(8, seg, adr, w)
        s.z(8, seg, adr ^ 0x8000 | 1, 0xEEEE, byte=True)        # a byte write must leave the neighbour alone
    for (seg, adr), w in words.items():
        assert s.z(8, seg, adr) == w
    s.stop16()
    for (seg, adr), w in words.items():
        assert s.peek(window(s, seg, adr)) == w >> 8 and s.peek(window(s, seg, adr + 1)) == w & 0xFF


def test_status_vector_and_interrupts(s):
    s.start16()
    s.out(0xAC, 0xC3)
    assert s.cpu(CPU["VI"])
    s.out(0xAD, 0x5A)
    assert not s.cpu(CPU["VI"]) and not s.inp(0xA8) & 8
    assert s.z(2, 0, 0x80, mreq=False) >> 8 == 0xC3
    assert s.z(7, 0, 0, mreq=False) == 0xC35A
    assert s.cpu(CPU["VI"]) and s.inp(0xA8) & 8
    for v in [1 << i for i in range(8)] + [0xFF ^ 1 << i for i in range(8)]:
        s.out(0xAC, v)
        s.out(0xAD, v ^ 0xFF)
        assert s.z(2, 0, 0x80, mreq=False) >> 8 == v
        assert s.z(7, 0, 0, mreq=False) == v << 8 | v ^ 0xFF
        s.z(2, 0, 0x80, v << 8, mreq=False)
        assert s.inp(0xAE) == v
    for v in (0x01, 0x02, 0x04, 0x10, 0x00, 0x17, 0x16, 0x15, 0x13, 0x07):
        s.z(2, 0, 0x80, 0x9600 | v, mreq=False)
        assert s.inp(0xAE) == 0x96
        assert s.inp(0xA8) == v | 8 | 0x00                       # A3 = /VI = 1; system mode, 16 bit, TREN = 0
    s.z(9, 0, 0x100, 0, normal=True)
    assert s.inp(0xA8) & 0x20


def test_single_step_counter(s):
    """A53: after power on the counter holds its load value 11 (original, measured with em16abl), so the first NVI comes
    with the fourth stack cycle after A33 bit 3 has released it."""
    s.start16()
    for _ in range(8):
        s.z(9, 0, 0x0FF0, 0x1234)                                  # not released: stack cycles do not count
    assert s.cpu(CPU["NVI"])
    s.z(2, 0, 0x80, 0x0008, mreq=False)                            # release
    s.z(2, 0, 0x80, 0x0000, mreq=False)                            # the release holds
    for i in range(4):
        assert s.cpu(CPU["NVI"]), i
        s.z(9, 0, 0x0FF0, 0x1234)
    assert not s.cpu(CPU["NVI"])
    s.z(6, 0, 0, mreq=False)                                       # acknowledge: load and hold again
    assert s.cpu(CPU["NVI"])
    for _ in range(12):
        s.z(9, 0, 0x0FF0, 0x1234)
    assert s.cpu(CPU["NVI"])


@pytest.mark.parametrize("takt8, teiler", [(False, 4), (True, 2)])
def test_clock_jumper(takt8, teiler):
    """JP401: oscillator / 4 or / 2, and U509 always gets the inverted clock of the same divider stage."""
    s = Sim(takt8=takt8)
    osc = next(r for r, q in s.b.parts.items() if q.typ.name == "OSC14")
    folge = []
    for _ in range(16):
        s.drive(osc, {"8": 1})
        s.settle()
        folge.append(s.cpu(CPU["CLK"]))
        assert s.pin("U509", 3) == s.pin("U509", 11) == (not folge[-1]) and s.pin("U404", 3) == folge[-1]
        s.drive(osc, {"8": 0})
        s.settle()
        assert s.cpu(CPU["CLK"]) == folge[-1]
    h = teiler // 2
    assert all(folge[i] != folge[i + h] for i in range(16 - h)) and sum(a != b for a, b in zip(folge, folge[1:])) in (16 // h - 1, 16 // h)


def test_mode_switch(s):
    assert s.inp(0xA8) & 0x40
    s.start16()
    assert not s.inp(0xA8) & 0x40 and s.cpu(CPU["RESET"])
    s.out(0xA9, 0b11001011)                                      # /TRQ8 = 0
    assert not s.cpu(CPU["MI"]) and s.cpu(CPU["BUSREQ"])
    s.drive(s.cpuref, {CPU["MO"]: 0})
    s.settle()
    assert not s.cpu(CPU["BUSREQ"]) and s.inp(0xA8) & 0x80
    s.drive(s.cpuref, {CPU["BUSACK"]: 0, **{p: None for k in ("AD", "ST", "SN") for p in CPU[k]},
                       **{CPU[k]: None for k in ("AS", "DS", "MREQ", "RW", "NS", "BW")}})
    s.settle()
    s.m1()
    assert s.inp(0xA8) & 0x40


def test_mapper_and_protection(s):
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)
    rnd = random.Random(3)
    entries = {}
    for ctx in (0, 5, 15):
        s.mapreg(ctx)
        for ins in (0, 1):
            for seg, page in ((0, 0), (3, 9), (9, 15)):
                phys = rnd.randrange(1, 256)
                entries[ctx, ins, seg, page] = phys
                s.z(8, 0x40 | seg, page << 12 | ins << 11, phys << 8 | 0x03)
                assert s.z(8, 0x40 | seg, page << 12 | ins << 11) == phys << 8 | 0x03
    for w in [1 << i for i in range(16)] + [0xFFFF ^ 1 << i for i in range(16)]:                # every bit of both tables, unused ones too
        s.z(8, 0x41, 0x7000, w)
        s.z(8, 0x42, 0x8000, w ^ 0xFFFF)
        assert s.z(8, 0x41, 0x7000) == w
    index = [0] + [1 << i for i in range(13)]                    # context, I/D, segment, page: every line of the table memories
    for k in (0, 1):
        for i, n in enumerate(index):
            s.mapreg(n >> 9)
            a = 0x40 | n >> 4 & 15, (n & 15) << 12 | (n >> 8 & 1) << 11
            if not k:
                s.z(8, *a, i * 0x1111 ^ 0x00FF)
            else:
                assert s.z(8, *a) == i * 0x1111 ^ 0x00FF
    for (ctx, ins, seg, page), phys in entries.items():
        s.mapreg(ctx)
        s.z(8, 0x40 | seg, page << 12 | ins << 11, phys << 8 | 0x03)
    for (ctx, ins, seg, page), phys in entries.items():
        w = rnd.randrange(65536)
        s.mapreg(ctx)
        s.z(8, phys >> 4, (phys & 15) << 12 | 0x246, w)          # mapper off
        s.mapreg(0x50 | ctx)
        assert s.z(12 if ins else 8, seg, page << 12 | 0x246, normal=True) == w
        assert s.cpu(CPU["SEGT"])
    ctx, ins, seg, page = 5, 0, 3, 9
    phys = entries[ctx, ins, seg, page]
    s.mapreg(ctx)
    s.z(8, 0x40 | seg, page << 12, phys << 8 | 0x01)             # valid, not writable
    s.z(8, phys >> 4, (phys & 15) << 12, 0x1111)
    s.mapreg(0x50 | ctx)
    s.z(8, seg, page << 12, 0x2222, normal=True)
    assert not s.cpu(CPU["SEGT"]) and s.inp(0xB0) == 0xF4       # bit 3 = /SEGT
    assert s.z(3, 0, 0, mreq=False) == 1 << 11 | 0 << 9 | 1 << 8 | seg << 4 | page
    s.z(4, 0, 0, mreq=False)
    assert s.cpu(CPU["SEGT"])
    s.mapreg(ctx)
    assert s.z(8, phys >> 4, (phys & 15) << 12) == 0x1111       # the write was suppressed
    s.mapreg(0x50 | ctx)                                        # the same for system data
    s.z(8, seg, page << 12, 0x3333)
    assert not s.cpu(CPU["SEGT"]) and s.z(3, 0, 0, mreq=False) == 1 << 11 | 0 << 9 | 1 << 8 | seg << 4 | page
    s.z(4, 0, 0, mreq=False)
    s.mapreg(ctx)
    assert s.cpu(CPU["SEGT"]) and s.z(8, phys >> 4, (phys & 15) << 12) == 0x1111


def test_system_cycles_are_mapped(s):
    """With MAPEN every system cycle takes the frame of its own entry: program and data space, stack, all segments."""
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)
    s.mapreg(0)
    s.z(8, 0x40, 0x3000 | 0x800, 0xF3 << 8 | 0x03)                # (I, segment 0, page 3) -> segment 15, page 3
    s.z(8, 0x40, 0x3000, 0x57 << 8 | 0x03)                       # (D, segment 0, page 3) -> segment 5, page 7
    s.z(8, 0x41, 0x3000 | 0x800, 0x57 << 8 | 0x03)               # (I, segment 1, page 3) -> the same frame
    for seg, word in ((0, 0x0D0D), (1, 0x0101), (5, 0x5757), (15, 0xF3F3)):
        s.z(8, seg, 0x7246 if seg == 5 else 0x3246, word)
    s.mapreg(0x50)
    for st in (12, 13):
        assert s.z(st, 0, 0x3246) == 0xF3F3
        assert s.z(st, 1, 0x3246) == 0x5757
    assert s.z(8, 0, 0x3246) == 0x5757 and s.z(9, 0, 0x3246) == 0x5757
    s.z(8, 0, 0x3246, 0x1234)                                    # system data goes to the data frame, not to the code frame
    assert s.z(8, 0, 0x3246) == 0x1234 and s.z(12, 0, 0x3246) == 0xF3F3
    assert s.cpu(CPU["SEGT"])
    s.mapreg(0)                                                  # MAPEN off: the fetch reads segment 0 again
    assert s.z(12, 0, 0x3246) == 0x0D0D and s.z(8, 5, 0x7246) == 0x1234


def ram4m_card(variante):
    x = Sim(ram4m=True, variante=variante)
    x.u880(**Sim.IDLE)
    x.u880(RESET=0)
    x.u880(RESET=1)
    x.m1()
    x.clk()
    return x


def test_4m_every_frame_is_its_own_memory():
    """4 MB RAM board with the GAL version voll4m: the frame has 10 bits, bits 3 and 4 of the protection byte are frame bits 8 and 9.  Every
    address line of the RAMs is moved once; both bytes, reads, writes and the write protection."""
    s = ram4m_card("voll4m")
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)
    s.mapreg(0)
    frames = [0x005] + [0x005 ^ 1 << i for i in range(10)] + [0x305, 0x3FF]

    def entry(page, frame, w=1):
        s.z(8, 0x43, page << 12, (frame & 0xFF) << 8 | frame >> 8 << 3 | w << 1 | 1)
        assert s.z(8, 0x43, page << 12) == (frame & 0xFF) << 8 | frame >> 8 << 3 | w << 1 | 1
    for p, f in enumerate(frames):
        entry(p, f)
    s.mapreg(0x50)
    for p, f in enumerate(frames):
        s.z(8, 3, p << 12 | 0x246, f * 0x21 & 0xFFFF)
    for p, f in enumerate(frames):
        assert s.z(8, 3, p << 12 | 0x246) == f * 0x21 & 0xFFFF, hex(f)
    assert s.cpu(CPU["SEGT"])
    s.mapreg(0)
    for r in ("U302", "U303"):                                   # one cell per frame, in the quarter bits 8 and 9 say (lower lines and data are swapped)
        assert sorted(a >> 19 for a in s.st[r]) == sorted(f >> 8 for f in frames)
    for p, f in enumerate(frames):
        entry(p, f, 0)
    s.mapreg(0x50)
    s.z(8, 3, 11 << 12 | 0x246, 0x1111)                          # frame 0x305, protected
    assert not s.cpu(CPU["SEGT"])
    s.z(4, 0, 0, mreq=False)
    assert s.z(8, 3, 11 << 12 | 0x246) == 0x305 * 0x21 & 0xFFFF


@pytest.mark.parametrize("variante", ("voll4m", "voll"))
def test_4m_unmapped_cycles_stay_in_the_first_megabyte(variante):
    """The table holds ones in bits 3 and 4 of every page: bypass, U880 window and table window must not see them.  With MAPCTL of the
    1 MB card the protection table drives the two wires all the time, so the same test has to fail there."""
    s = ram4m_card(variante)
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)
    s.mapreg(0)
    for seg in (0, 2, 9):
        for page in range(16):
            for ins in (0, 1):
                s.z(8, 0x40 | seg, page << 12 | ins << 11, 0x00FF)
    for seg, adr in ((0, 0x1246), (2, 0x7246), (9, 0xF246)):
        s.z(8, seg, adr, 0x4000 | seg)
    high = [a for r in ("U302", "U303") for a in s.st[r] if a >> 19]
    s.stop16()
    for seg, adr in ((0, 0x1246), (2, 0x7246), (9, 0xF246)):
        a = window(s, seg, adr)
        s.poke(a, 0x55)
        assert s.peek(a) == 0x55
    high += [a for r in ("U302", "U303") for a in s.st[r] if a >> 19]
    assert bool(high) == (variante == "voll"), high


def test_4m_the_u880_reaches_every_megabyte():
    """Port B0H bits 3 and 4 are MA20 and MA21 of the U880 window.  Every megabyte is its own memory, the frames are those of the mapper, and
    the U8001 does not see the two bits: its table drives the wires against the resistors."""
    s = ram4m_card("voll4m")

    def fenster(mb, seg, adr):
        a = window(s, seg, adr)
        s.out(0xB0, seg >> 2 | mb << 3)
        return a
    orte = [(mb, seg, adr) for mb in range(4) for seg, adr in ((0, 0x1246), (6, 0x7247), (15, 0xF246))]
    for i, o in enumerate(orte):
        s.poke(fenster(*o), 0x31 + 7 * i)
        assert not s.busy
    for i, o in enumerate(orte):
        assert s.peek(fenster(*o)) == 0x31 + 7 * i, o
    for bits in (0x00, 0x18):                                    # whatever the U880 left in the latch
        s.out(0xB0, bits)
        s.start16()
        s.z(2, 0, 0x80, 0x00E0, mreq=False)
        s.mapreg(0)
        for i, (mb, seg, adr) in enumerate(orte):
            s.z(8, 0x43, i << 12, (seg << 4 | adr >> 12) << 8 | mb << 3 | 3)
        s.mapreg(0x50)
        for i, (mb, seg, adr) in enumerate(orte):
            got = s.z(8, 3, i << 12 | adr & 0xFFF, byte=True)
            assert (got if adr & 1 else got >> 8) & 0xFF == 0x31 + 7 * i, (bits, mb, seg)
            assert not s.busy
        s.mapreg(0)
        s.stop16()
    s.out(0xB0, 0x1B)
    assert s.inp(0xB0) == 0xFF                                   # bits 3 and 4 cannot be read back: 3 is /SEGT, 4 nobody drives
    s.u880(RESET=0)
    s.u880(RESET=1)
    assert not s.v["SG4P"] and not s.v["SG5P"]


def test_fault_word(s):
    """Every bit of the fault word: one violation for each address line, with changing protection, direction and space."""
    s.start16()
    s.z(2, 0, 0x80, 0x00E0, mreq=False)
    for i, n in enumerate([0, 255] + [1 << k for k in range(8)] + [255 ^ 1 << k for k in range(8)]):
        seg, page, prot, rd, ins = n >> 4, n & 15, (0, 1, 2, 4, 5, 6)[i % 6], i // 6 % 2, i // 2 % 2
        rd = rd and not prot & 1                                 # reading a valid page is no violation
        s.mapreg(0)
        s.z(8, 0x40 | seg, page << 12 | ins << 11, 0x1200 | prot)
        s.mapreg(0x50)
        s.z(12 if ins else 8, seg, page << 12, None if rd else 0x5555, normal=True)
        assert not s.cpu(CPU["SEGT"]), i
        assert s.z(3, 0, 0, mreq=False) == prot << 11 | ins << 10 | bool(rd) << 9 | 1 << 8 | n, i
        s.z(4, 0, 0, mreq=False)
        assert s.cpu(CPU["SEGT"])
    s.mapreg(0)
    for page, prot in ((1, 0), (2, 0), (3, 7)):
        s.z(8, 0x40, page << 12, 0x1200 | prot)
    s.mapreg(0x50)
    for page, latched in ((1, 1), (2, 2), (3, 2)):               # the last violation wins, a pure warning does not reload while SEGT waits
        s.z(8, 0, page << 12, normal=True)
        assert not s.cpu(CPU["SEGT"]) and s.z(3, 0, 0, mreq=False) & 0xFF == latched


def test_step_mode_wait():
    s = Sim(mode="mode_diag")
    s.u880(**Sim.IDLE)
    s.u880(RESET=0)
    s.u880(RESET=1)
    s.m1()
    s.start16()
    r = s.cpuref
    s.drive(r, {**{p: 8 >> i & 1 for i, p in enumerate(CPU["ST"])}, CPU["DS"]: 0, **{p: None for p in CPU["AD"]}})
    s.settle()
    s.clk()
    assert not s.cpu(CPU["WAIT"]) and not s.inp(0xB0) & 4
    s.out(0xB0, 4)
    s.clk()
    assert s.cpu(CPU["WAIT"])


def test_gide_and_rtc(s):
    for r in range(16):
        s.out(0xD5, r ^ 0xA, b=r)
    for r in range(16):
        assert s.inp(0xD5, b=r) & 15 == r ^ 0xA
    for reg in range(1, 8):
        s.out(0xD8 + reg, 0x30 + reg)
        assert s.ide[0, reg] & 0xFF == 0x30 + reg
        assert s.inp(0xD8 + reg) == 0x30 + reg
    s.out(0xD6, 0x77)
    assert s.ide[1, 6] & 0xFF == 0x77
    for w in [0x1234] + [1 << i for i in range(16)]:
        s.ide[0, 0] = w
        assert (s.inp(0xD8), s.inp(0xD8)) == (w & 0xFF, w >> 8)
        s.out(0xD8, ~w & 0xFF)
        s.out(0xD8, ~w >> 8 & 0xFF)
        assert s.ide[0, 0] == ~w & 0xFFFF


def test_board_is_silent_on_foreign_ports(s):
    for port in range(256):
        if port >> 3 == 0xA8 >> 3 or port == 0xB0 or port >> 4 == 0xD:
            continue
        s.u880(**{f"D{i}": 0 for i in range(8)})                 # a foreign card drives the bus
        assert s.inp(port) is not None


@pytest.mark.parametrize("seed", range(12))
def test_simulation_finds_swapped_wires(seed):
    """Effectiveness: exchange two signal pins of one chip; at least one of the tests above must fail."""
    rnd = random.Random(seed)
    b = netzliste.bau()
    p = rnd.choice([q for q in b.parts.values() if q.typ.name in ("74x245", "74x573", "74x574", "74x273", "74HCT646")])
    x, y = rnd.sample([k for k, n in p.nets.items() if n not in (None, "+5V", "GND")], 2)
    p.nets[x], p.nets[y] = p.nets[y], p.nets[x]
    checks = [test_segment_modes_and_stop, test_u880_window_reaches_every_segment, test_latch_b0, test_status_vector_and_interrupts, test_gide_and_rtc,
              test_both_processors_see_the_same_cells, test_mapper_and_protection]
    for c in checks:
        try:
            t = Sim(b)
            t.u880(**Sim.IDLE)
            t.u880(RESET=0)
            t.u880(RESET=1)
            t.m1()
            t.clk()
            c(t)
        except (AssertionError, Conflict, KeyError):
            return
    pytest.fail(f"{p.ref} {p.text}: pins {x}, {y} exchanged, not noticed")


def test_schematic_files_are_up_to_date():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/em1024/schaltplan.py"), "pruefen"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_gal_pins_match_the_sources():
    b = netzliste.bau()
    netzliste.pruefe_gals(b)
    assert sorted(b.gals.values()) == sorted({p.stem for p in gal.GAL.glob("*.pld")} - {"mode_diag"})
    for ref, name in b.gals.items():
        assert b.parts[ref].typ.name == "GAL_" + name.upper()


def _node(ref, pin):
    return r'\n      \(node \(ref "%s"\) \(pin "%s"\)[^\n]*?\)\)(?=\)*\n)' % (ref, pin)


def _break(old, new, count=1):
    def f(text):
        out, n = re.subn(old, new, text, count=count)
        assert n, old
        return out
    return f


def _move(ref, pin, net):
    """Put a node into another net as well."""
    def f(text):
        node = re.search(_node(ref, pin), text)[0]
        return _break(r'\(net \(code "\d+"\) \(name "%s"\) \(class "Default"\)' % net, lambda m: m[0] + node)(text)
    return f


def _gal_direction(text):
    """Output of the port decoder declared as input, in the libpart and in the node."""
    i = text.index('(libpart (lib "em1024") (part "GAL_IODEC")')
    text = text[:i] + _break(r'(\(num "14"\) \(name "[^"]*"\) \(type )"\w+"', r'\1"input"')(text[i:])
    return _break(r'(\(ref "U101"\) \(pin "14"\) \(pinfunction "[^"]*"\)) \(pintype "[^"]*"\)', r'\1 (pintype "input")')(text)


BAD = {
    "unknown part": (_break(r'\(ref "U103"\) \(pin "2"\)', '(ref "U999") (pin "2")'), "unknown part U999"),
    "unknown pin": (_break(r'\(ref "U103"\) \(pin "2"\)', '(ref "U103") (pin "99")'), "U103 .*has no pin 99"),
    "pin in two nets": (_move("U103", "2", "KD0"), "U103 pin 2 is in two nets"),
    "pin in no net": (_break(_node("U103", "2"), ""), r"U103 \(74x245\): pin 2 in no net"),
    "duplicate reference": (_break(r'\(comp \(ref "U103"\)', '(comp (ref "U101")'), "U101: duplicate reference"),
    "missing libpart": (_break(r'\(libsource \(lib "em1024"\) \(part "74x245"\)', '(libsource (lib "em1024") (part "74x999")'),
                        "U103: libpart 74x999 missing"),
    "misspelled net": (_break(r'\(name "TAKT"\)', '(name "TAKT_")(class "x"))(net (name "TAKT")'), "net TAKT"),
    "swapped pin numbers": (_break(r'\(ref "U103"\) \(pin "2"\)', '(ref "U103") (pin "3")'), "U103 pin 3 is A1, the node says A0"),
    "GAL net": (_break(r'\(name "DIR11"\) \(class', '(name "DIR12") (class'), r"U102 pin \d+ \(kctl.pld: DIR11\): net DIR12, expected DIR11"),
    "GAL direction": (_gal_direction, "U101 pin 14 .*pin type input"),
    "syntax": (lambda t: t[:-3], "never closed"),
}


@pytest.mark.parametrize("case", BAD)
def test_bad_netlist_is_rejected(case, tmp_path):
    spoil, message = BAD[case]
    text = spoil(netzliste.NETZ.read_text(encoding="ascii"))
    bad = tmp_path / "bad.net"
    bad.write_text(text, encoding="ascii")
    with pytest.raises(netzliste.Error, match=message):
        netzliste.bau(bad)


def test_part_view():
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/em1024/netzliste.py"), "zeigen", "U103"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("U103  74ABT245") and len(r.stdout.splitlines()) == 21
    assert any(l.split() == ["19", "/OE", "input", "GND"] for l in r.stdout.splitlines())


def test_netlist_stamps_link_to_the_schematic():
    """The tstamps of the netlist are the symbol uuids of the generated schematic, so Pcbnew can match the footprints."""
    text = netzliste.NETZ.read_text(encoding="ascii")
    stamps = dict(re.findall(r'\(comp \(ref "([^"]+)"\).*?\(tstamps ((?:"[0-9a-f-]{36}" ?)+)\)\)', text, re.S))
    assert set(stamps) == set(netzliste.bau().parts)
    for ref, s in stamps.items():
        got = s.replace('"', "").split()
        assert sorted(got) == sorted(schaltplan.uid("part", ref, k) for k in range(1, len(got) + 1)), ref


def test_din_plug_mirrors_x1():
    """X11 (DIN 41612 C, the alternative to X1): EFS n stands in column n+1 from the left, the connector's own contact 32-n; a = row A,
    c = row C; column 31 (contact 2) is +5 V more.  Contacts 1 and 32 have no hole: they would cut into the fixing holes of X1."""
    b = netzliste.bau()
    x1, x11 = b.parts["X1"].nets, b.parts["X11"].nets
    want = {f"{d}{32 - n}": x1[f"{e}{n}"] for n in range(1, 30) for d, e in (("a", "A"), ("c", "C"))}
    want.update(a2="+5V", c2="+5V", c1=None, c32=None)    # solder lands without a net
    assert x11 == want
