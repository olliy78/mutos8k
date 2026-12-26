#!/usr/bin/env python3
"""Assembler and simulator for the GAL22V10 sources of the EM1024/MMU board (em1024mmu/gal/*.pld).  Stdlib only.

  gal.py bauen [--variante V] [--em A8] [--latch B0] [--gide D0] [--nach DIR]
        write the fuse maps of one fitting variant (default voll, em1024mmu/gal/jed/VARIANTE/, not committed)
        voll = everything, z8001 = without GIDE/RTC, gide = RAM disk + GIDE/RTC, ram = RAM disk only,
        em256 = z8001 without MMU, looks like the original EM256 (em1024mmu/doc/em256.md)
        voll4m = voll for the 4 MB RAM board in the sockets of U302/U303 (em1024mmu/doc/ram4m.md)
        --em: base of the EM ports (multiple of 8), --latch: port of the segment latch (multiple of 8), --gide: multiple of 16
  gal.py netze  list every net with its driving and reading GAL pins

Source format = subset of GALasm (GAL22V10, suffixes .T .R .E, AR/SP), so galasm/galette can cross-check the fuse maps.
Two independent evaluations: Pld.eval works on the equations, Jedec.eval on the fuses read back from the .jed text;
tests/test_em1024mmu_gal.py compares them and checks the complete network (nets are connected BY NAME).
"""
import argparse
import os
import pathlib
import re
import sys

GAL = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu" / "gal"
# product terms per output pin, in fuse row order (pin 23 first); one OE row precedes each group
TERMS = {23: 8, 22: 10, 21: 12, 20: 14, 19: 16, 18: 16, 17: 14, 16: 12, 15: 10, 14: 8}
# array columns: true column of each pin, complement = +1
COLS = {p: 2 * i for i, p in enumerate((1, 23, 2, 22, 3, 21, 4, 20, 5, 19, 6, 18, 7, 17, 8, 16, 9, 15, 10, 14, 11, 13))}
ROWS, WIDTH = 132, 44

# Fitting variants: GALs, and the levels of signals whose source is not fitted.  They are put into the equations, so the
# open pins have no influence and need no resistors.
_KERN = ("iodec", "kctl", "ramctl")
_CPU = ("status", "segsel", "mapctl", "mode", "mode_diag")
_OHNE_CPU = {"ramctl": {"SEL16": False, "NDS": True, "RW": True}}
_OHNE_GIDE = {"kctl": {"NGIDERD": True}}
VARIANTEN = {
    "voll": (_KERN + _CPU + ("gide",), {}),
    "voll4m": (_KERN + _CPU + ("gide",), {}),
    "z8001": (_KERN + _CPU, _OHNE_GIDE),
    "gide": (_KERN + ("gide",), _OHNE_CPU),
    "ram": (_KERN, {**_OHNE_CPU, **_OHNE_GIDE}),
    # U502..U511 not fitted, wires in the sockets of U502 and U504; segment = two bits, no table window
    "em256": (_KERN + tuple(n for n in _CPU if n != "mapctl"), {**_OHNE_GIDE, "segsel": {"MAPEN": False, "SN2": False, "SN3": False, "SN6": False}}),
}
# Further changes of a variant.  FREIGABE: outputs that get an enable {GAL: {output: (signal, level)}}: the wires in place of U504 join
# SG0..3 with MA16..19, which the U880 drives while M8 = H (MEMC contains /M8).  OHNE_LATCH: port B0H does not exist, software takes it for an EM1024.
FREIGABE = {"em256": {"segsel": {f"SG{i}": ("MEMC", True) for i in range(4)}}}
OHNE_LATCH = {"em256"}
# ZUSATZ: product terms added to an output {GAL: {output: [term, ...]}}.  voll4m: MA20/MA21 are bits 3 and 4 of the protection table (U506).  Outside
# mapped cycles nobody may drive them, so that port B0H bits 3 and 4 select the megabyte through R303, R304: NOEPRO = MEMC*WIN*/RW + /MAPACT*/WIN + /MAPACT*/MEMC
# (the last one because WIN is not tied to memory cycles).
# Only for that board: on the 1 MB card the protection table drives PD0..7 all the time and nothing pulls them down.
ZUSATZ = {"voll4m": {"mapctl": {"NOEPRO": [{"MAPACT": False, "WIN": False}, {"MAPACT": False, "MEMC": False}]}}}
BASEN = {"em": 0xA8, "latch": 0xB0, "gide": 0xD0}      # as written in the sources


class Error(Exception):
    pass


def first_rows():
    r, out = 1, {}
    for p, n in TERMS.items():
        out[p] = r                              # OE row; terms follow
        r += n + 1
    return out


FIRST = first_rows()


class Pld:
    """One parsed source.  A product term is a dict {pin: wanted level}; terms None = constant true, [] = constant false."""

    def __init__(self, path, basen=None, fest=None):
        self.path, self.name = pathlib.Path(path), pathlib.Path(path).stem
        text = self.path.read_text(encoding="ascii")
        text = umbasieren(self.name, text, basen or {})
        lines = text.split("\n")
        if lines[0].split()[0] != "GAL22V10":
            raise Error(f"{path}: only GAL22V10")
        self.sig = lines[1].strip()[:8]
        body = "\n".join(l.split(";")[0] for l in lines[2:])
        body, sep, _ = body.partition("DESCRIPTION")
        if not sep:
            raise Error(f"{path}: DESCRIPTION missing")
        tok = re.findall(r"[A-Za-z0-9_]+(?:\.[A-Z]+)?|\S", body)
        self.pins, rest = tok[:24], tok[24:]
        if len(self.pins) < 24 or self.pins[11] != "GND" or self.pins[23] != "VCC":
            raise Error(f"{path}: pin list")
        self.pin = {}
        for i, n in enumerate(self.pins, 1):
            if not re.fullmatch(r"[A-Za-z0-9_]{1,8}", n):
                raise Error(f"{path}: pin name {n}")
            if n != "NC":
                if n in self.pin:
                    raise Error(f"{path}: {n} twice")
                self.pin[n] = i
        self.out, self.oe, self.special = {}, {}, {}   # pin -> (kind, active_high, terms); pin -> term; AR/SP -> term
        i = 0
        while i < len(rest):
            neg = rest[i] == "/"
            i += neg
            lhs, eq = rest[i], rest[i + 1]
            if eq != "=":
                raise Error(f"{path}: '=' expected after {lhs}")
            i += 2
            terms, cur = [], {}
            const = None
            while True:
                n = rest[i] == "/"
                i += n
                t = rest[i]
                i += 1
                if t in ("VCC", "GND"):
                    const = t
                elif t not in self.pin:
                    raise Error(f"{path}: unknown name {t} in equation {lhs}")
                elif cur is not None:
                    p = self.pin[t]
                    if cur.get(p, not n) != (not n):
                        raise Error(f"{path}: {t} and /{t} in one term of {lhs}")
                    cur[p] = not n
                if i < len(rest) and rest[i] in "*+":
                    if rest[i] == "+":
                        terms.append(cur)
                        cur = {}
                    i += 1
                    continue
                break
            terms.append(cur)
            if const:
                terms = [{}] if const == "VCC" else []
            self._define(lhs, neg, terms)
        for p in self.oe:
            if p not in self.out:
                raise Error(f"{path}: .E without output on pin {p}")
        for name, level in (fest or {}).items():
            p = self.pin[name]
            self.out = {q: (k, h, [{x: l for x, l in t.items() if x != p} for t in terms if t.get(p, level) == level])
                        for q, (k, h, terms) in self.out.items()}
            if any(p in t for t in list(self.oe.values()) + list(self.special.values())):
                raise Error(f"{path}: {name} is used in an enable")

    def _define(self, lhs, neg, terms):
        name, _, suf = lhs.partition(".")
        if name in ("AR", "SP"):
            if len(terms) != 1 or neg:
                raise Error(f"{self.path}: {name} must be one positive term")
            self.special[name] = terms[0]
            return
        p = self.pin.get(name)
        if p not in TERMS:
            raise Error(f"{self.path}: {name} is not an output pin")
        if suf == "E":
            if len(terms) != 1:
                raise Error(f"{self.path}: enable of {name} must be one term")
            self.oe[p] = terms[0]
            return
        if p in self.out:
            raise Error(f"{self.path}: {name} defined twice")
        if len(terms) > TERMS[p]:
            raise Error(f"{self.path}: {name} needs {len(terms)} terms, pin {p} has {TERMS[p]}")
        self.out[p] = ("R" if suf == "R" else "C", not neg, terms)

    # --- evaluation on the equations.  v: pin -> bool; reg: pin -> flip-flop state (D side, before the polarity)
    def comb(self, v, reg):
        """{pin: (level, driven)}; registered feedback inside the array must already be in v (see feedback)."""
        res = {}
        for p, (kind, high, terms) in self.out.items():
            s = reg[p] if kind == "R" else sop(terms, v)
            res[p] = (s == high, p not in self.oe or holds(self.oe[p], v))
        return res

    def feedback(self, reg):
        """Registered outputs feed back from the flip-flop, not from the pin."""
        return {p: reg[p] == high for p, (kind, high, _) in self.out.items() if kind == "R"}

    def clock(self, v, reg):
        return {p: sop(t, v) for p, (kind, _, t) in self.out.items() if kind == "R"}

    def areset(self, v):
        return "AR" in self.special and holds(self.special["AR"], v)

    def regs(self):
        return {p: False for p, o in self.out.items() if o[0] == "R"}          # power-on reset

    # --- fuse map
    def jedec(self):
        fuse = [[0] * WIDTH for _ in range(ROWS)]           # 0 = connected; a row with all 0 is constant false

        def row(r, term):
            fuse[r] = [1] * WIDTH
            for p, level in term.items():
                # the array sees /Q of a register: for an active high registered output that is the inverted pin level
                if p in self.out and self.out[p][0] == "R" and self.out[p][1]:
                    level = not level
                fuse[r][COLS[p] + (0 if level else 1)] = 0

        if "AR" in self.special:
            row(0, self.special["AR"])
        if "SP" in self.special:
            row(ROWS - 1, self.special["SP"])
        cfg = []
        for p in TERMS:
            kind, high, terms = self.out.get(p, ("C", False, []))
            if p in self.out:
                row(FIRST[p], self.oe.get(p, {}))
                for i, t in enumerate(terms):
                    row(FIRST[p] + 1 + i, t)
            cfg += [int(high), int(kind == "C")]
        bits = [b for r in fuse for b in r] + cfg
        for i in range(8):
            c = ord(self.sig[i]) if i < len(self.sig) else 0
            bits += [(c >> (7 - k)) & 1 for k in range(8)]
        lines = [f"Device GAL22V10, {self.name}, EM1024/MMU", "*F0", "*G0", f"*QF{len(bits)}"]
        for start in list(range(0, ROWS * WIDTH, WIDTH)) + [5808, 5828]:
            end = {5808: 5828, 5828: 5892}.get(start, start + WIDTH)
            if any(bits[start:end]):
                lines.append(f"*L{start:04d} " + "".join(map(str, bits[start:end])))
        chk = sum(b << (i % 8) for i, b in enumerate(bits)) & 0xFFFF
        lines += [f"*C{chk:04x}", "*"]
        body = "\x02" + "\n".join(lines) + "\n\x03"
        return body + f"{sum(map(ord, body)) & 0xFFFF:04x}\n"


def _muster(wert, bits):
    return "*".join(("" if wert >> b & 1 else "/") + f"AB{b}" for b in bits)


def umbasieren(name, text, basen):
    """Move port bases: replaces the address patterns in the source text (comments keep the default numbers)."""
    b = {**BASEN, **basen}
    if b["em"] & 7 or b["latch"] & 7 or b["gide"] & 15 or any(not 0 <= x <= 255 for x in b.values()):
        raise Error("bases: --em and --latch multiples of 8, --gide multiple of 16")
    if len({b["em"], b["latch"]}) < 2 or b["gide"] in (b["em"] & 0xF0, b["latch"] & 0xF0):
        raise Error("bases overlap")
    if name == "iodec":
        hi = range(7, 2, -1)
        a, l = _muster(BASEN["em"], hi), _muster(BASEN["latch"], hi)
        if (text.count(a), text.count(l)) != (7, 3):
            raise Error("iodec: address patterns not found")
        text = text.replace(a, "@E").replace(l, "@L").replace("@E", _muster(b["em"], hi)).replace("@L", _muster(b["latch"], hi))
    elif name == "gide":
        hi = range(7, 3, -1)
        def halten(x):
            return " + ".join(("/" if x >> i & 1 else "") + f"AB{i}*LH" for i in hi)
        if text.count(_muster(BASEN["gide"], hi)) != 32 or text.count(halten(BASEN["gide"])) != 1:
            raise Error("gide: address patterns not found")
        text = text.replace(_muster(BASEN["gide"], hi), _muster(b["gide"], hi)).replace(halten(BASEN["gide"]), halten(b["gide"]))
    return text


def lade(name, variante="voll", basen=None):
    namen, fest = VARIANTEN[variante]
    if name not in namen:
        raise Error(f"{name} is not fitted in variant {variante}")
    g = Pld(GAL / f"{name}.pld", basen, fest.get(name))
    for out, (signal, level) in FREIGABE.get(variante, {}).get(name, {}).items():
        if g.pin[out] in g.oe:
            raise Error(f"{name}: {out} has an enable already")
        g.oe[g.pin[out]] = {g.pin[signal]: level}
    for out, neu in ZUSATZ.get(variante, {}).get(name, {}).items():
        p = g.pin[out]
        kind, high, terms = g.out[p]
        if not high or len(terms) + len(neu) > TERMS[p]:
            raise Error(f"{name}: no term can be added to {out}")
        g.out[p] = (kind, high, terms + [{g.pin[s]: lv for s, lv in t.items()} for t in neu])
    if name == "iodec" and variante in OHNE_LATCH:
        latch = {**BASEN, **(basen or {})}["latch"]
        adr = {g.pin[f"AB{i}"]: bool(latch >> i & 1) for i in range(3, 8)}
        g.out = {p: (k, h, [x for x in terms if not adr.items() <= x.items()]) for p, (k, h, terms) in g.out.items()}
    return g


def holds(term, v):
    return all(v[p] == lv for p, lv in term.items())


def sop(terms, v):
    return any(holds(t, v) for t in terms)


class Jedec:
    """GAL22V10 rebuilt from the text of a .jed file; knows nothing about the source."""

    def __init__(self, text):
        body = text[text.index("\x02"):text.index("\x03") + 1]
        if int(text[text.index("\x03") + 1:].strip(), 16) != sum(map(ord, body)) & 0xFFFF:
            raise Error("transmission checksum")
        self.f = [0] * 5892
        chk = None
        for field in body.strip("\x02\x03").split("*")[1:]:
            field = field.strip()
            if field.startswith("L"):
                a, b = field[1:].split()
                for i, c in enumerate(b):
                    self.f[int(a) + i] = int(c)
            elif field.startswith("C"):
                chk = int(field[1:], 16)
        if chk != sum(b << (i % 8) for i, b in enumerate(self.f)) & 0xFFFF:
            raise Error("fuse checksum")
        self.s0 = {p: self.f[5808 + 2 * i] for i, p in enumerate(TERMS)}
        self.s1 = {p: self.f[5809 + 2 * i] for i, p in enumerate(TERMS)}
        self.rows = [[c for c in range(WIDTH) if not self.f[r * WIDTH + c]] for r in range(ROWS)]

    def _row(self, r, col):
        return all(col[c] for c in self.rows[r])

    def _columns(self, v, reg):
        col = [False] * WIDTH
        for p, c in COLS.items():
            lv = (not reg[p]) if p in self.s1 and not self.s1[p] else v[p]
            col[c], col[c + 1] = lv, not lv
        return col

    def comb(self, v, reg):
        col, res = self._columns(v, reg), {}
        for p, n in TERMS.items():
            s = reg[p] if not self.s1[p] else any(self._row(FIRST[p] + 1 + i, col) for i in range(n))
            res[p] = (s == bool(self.s0[p]), self._row(FIRST[p], col))
        return res

    def clock(self, v, reg):
        col = self._columns(v, reg)
        return {p: any(self._row(FIRST[p] + 1 + i, col) for i in range(n)) for p, n in TERMS.items() if not self.s1[p]}

    def areset(self, v, reg):
        return self._row(0, self._columns(v, reg))


class Net:
    """All GALs together; nets connected by name.  ext = levels from outside, pull = level of undriven nets."""

    def __init__(self, names, pull=None, variante="voll", basen=None):
        self.gals = {n: lade(n, variante, basen) for n in sorted(names)}
        self.reg = {n: g.regs() for n, g in self.gals.items()}
        self.pull = pull or {}
        self.v, self.ext = {}, {}
        self._memo = {n: {} for n in self.gals}             # outputs per (levels, registers); pure speed-up

    def set(self, **ext):
        """Change outside levels, settle, clock every GAL whose pin 1 rises; returns self."""
        self.ext.update({k: bool(x) for k, x in ext.items()})
        self.settle()
        return self

    def __getitem__(self, net):
        return self.v.get(net, self.pull.get(net, True))    # nobody drives it: pull resistor

    def _view(self, name):
        g = self.gals[name]
        v = {p: self.v.get(n, self.pull.get(n, True)) for n, p in g.pin.items()}
        v.update(g.feedback(self.reg[name]))
        return v

    def _outputs(self, name, g):
        view = self._view(name)
        key = (tuple(view.values()), tuple(self.reg[name].values()))
        memo = self._memo[name]
        if key not in memo:
            memo[key] = g.comb(view, self.reg[name])
        return memo[key]

    def _comb(self):
        for _ in range(40):
            new = dict(self.pull)
            new.update(self.ext)
            for name, g in self.gals.items():
                for p, (lv, en) in self._outputs(name, g).items():
                    if en:
                        net = g.pins[p - 1]
                        if net in self.ext:
                            raise Error(f"{name}: {net} is also driven from outside")
                        new[net] = lv
            if new == self.v:
                return
            self.v = new
        raise Error("network does not settle")

    def settle(self):
        for _ in range(10):
            clk = {n: self.v.get(g.pins[0]) for n, g in self.gals.items()}
            pre = {n: self._view(n) for n in self.gals}      # inputs before the edge
            self._comb()
            hit = False
            for n, g in self.gals.items():
                if not self.reg[n]:
                    continue
                if g.areset(self._view(n)):
                    new = {p: False for p in self.reg[n]}
                elif clk[n] is False and self.v.get(g.pins[0]) is True:
                    new = g.clock(pre[n], self.reg[n])
                else:
                    continue
                hit |= new != self.reg[n]
                self.reg[n] = new
            if not hit:
                return                                  # else settle again: a register may produce the next edge


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("befehl", choices=("bauen", "netze"))
    ap.add_argument("--variante", choices=VARIANTEN, default="voll")
    for k, v in BASEN.items():
        ap.add_argument(f"--{k}", type=lambda x: int(x, 16), default=v, metavar="HEX")
    ap.add_argument("--nach")
    a = ap.parse_args()
    gals = [lade(n, a.variante, {k: getattr(a, k) for k in BASEN}) for n in VARIANTEN[a.variante][0]]
    if a.befehl == "bauen":
        ziel = pathlib.Path(a.nach or GAL / "jed" / a.variante)
        os.makedirs(ziel, exist_ok=True)
        for g in gals:
            (ziel / f"{g.name}.jed").write_text(g.jedec(), encoding="ascii", newline="\n")
            free = sum(n == "NC" for n in g.pins)
            print(f"{g.name:9s} {len(g.out):2d} outputs, {free} pins free, tightest "
                  + max(((len(t) / TERMS[p], f"{g.pins[p-1]} {len(t)}/{TERMS[p]}") for p, (_, _, t) in g.out.items()))[1])
        return 0
    nets = {}
    for g in gals:
        for n, p in g.pin.items():
            if g.name != "mode_diag":                       # same socket as mode
                nets.setdefault(n, []).append(f"{'>' if p in g.out else ''}{g.name}.{p}")
    for n in sorted(set(nets) - {"GND", "VCC"}):
        print(f"{n:8s}", "  ".join(sorted(nets[n], key=lambda s: s[0] != ">")))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Error as e:
        sys.exit(f"gal.py: {e}")
