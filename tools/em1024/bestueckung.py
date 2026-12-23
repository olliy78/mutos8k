#!/usr/bin/env python3
"""Placement of the EM1024/MMU board: writes the task for bestueckung.cpp and reads its result.  Stdlib only.

  bestueckung.py suche FPDIR WORKDIR [--tiefe MM] [--laeufe N] [--a MOVES] [--b MOVES]    search with N seeds, best result -> WORKDIR/best.json
  bestueckung.py regeln                                                                  print the groups of equivalent pins

FPDIR = directory of the KiCad footprint libraries.  Coordinates in mm: x to the right, y down, component side, rear edge at y = 0,
plugs X1 (left) and X2 (right) at the opposite edge.  Nothing in the circuit is changed here: the exchanged pins are part of the result.
"""
import argparse
import concurrent.futures
import json
import math
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gal  # noqa: E402
import netzliste  # noqa: E402

HIER = pathlib.Path(__file__).resolve().parent
KICAD = HIER.parents[1] / "em1024mmu" / "kicad"
WIDTH, REAR_FREE = 215.0, 30.0                          # M1; free length at both ends of the rear edge
SIDE_FREE = 4.0                                         # M11: metal guide rails (3 mm) at the side edges, no copper and no parts
PLUG_X = {"X1": 47.5, "X2": 167.5}                      # M3, M4, M5: centres of the plugs
IDE_X = 40.0                                            # pin 1 of X3 when its place is fixed
CUTOUT = (97.5, 117.5, 10.5)                            # M8: x from, x to, depth
# Rotation, y of pin 1.  The bodies of the angled parts stand out over the rear edge, only their pins need board (owner, 2026-12-22).
REAR_Y = {"X3": (90, 4.9), "X4": (180, 4.0), "X5": (90, 2.4), "LED": (180, 2.2)}
# Rigid groups: ICs side by side on one bus, pin 1 at the same height; "-" turns a part by 180 degrees.
# "@X1": the row stands directly behind this plug and stays there, "@KD" continues it to the right; "=" keeps the place in the row.
GROUPS = {
    "none": [],
    "drive": [],
    "function": ["U302 U303", "U505 U506 U504", "U407 U408", "U306 U307 U308", "U304 U305", "U405 U406", "U412 -U413 U414", "U602 U603",
                 "U510 U511", "U507 U508", "U409 U410", "U202 U203"],
    "system": ["@X1 U103 U304 U305 U306 U307 U308 U202", "U407 U408 U302 U303", "U505 U506 U504", "U507 U508 U510 U511", "U405 U406",
               "U412 U413 U414", "U602 U603", "U409 U410", "@X3 " + " ".join(f"R{k}" for k in range(605, 621))],
    "kdbus": ["@X1 U304 U305 U306 U307 U308 U202 =U103", "@KD =U201 U412 U413 U414 U206", "U407 U408 U302 U303", "U505 U506 U504",
              "U507 U508 U510 U511", "U405 U406", "U601 U602 U603", "U409 U410", "@X3 " + " ".join(f"R{k}" for k in range(605, 621))],
    "byte": ["U302 U303", "U505 U506 U504", "U306 U307", "U406 -U305 U407", "U405 -U304 U408", "U412 -U413 U414", "U602 U603", "U510 U511"],
}
# Soft groups: parts that attract each other or, with "@", a plug.  They may turn and leave lanes between them.
SOFT = ["@X1 U103 U304 U305 U306 U307 U308 U202", "U302 U303 U407 U408", "U505 U506 U504 U502 U503", "U507 U508 U510 U511", "U401 U405 U406 U409 U410",
        "U103 U201 U206 U412 U413 U414", "@X3 U601 U602 U603 " + " ".join(f"R{k}" for k in range(605, 621)), "U402 U403 U404 U401"]
# Parts with a fixed place: drive supply plug, its capacitors, and the fuses with the end at the plug side given.  (x, y, degrees) or (x, y, net)
DRIVE = {"X4": (181.0, 4.0, 180), "C601": (179.5, 9.8, 0), "C602": (174.5, 9.8, 180), "F601": (184.0, 19.6, "IDE5V"), "F602": (178.0, 19.6, "IDE12V")}
FIXED = {"kdbus": DRIVE, "drive": DRIVE}
POWER = {"+5V", "GND"}                                  # routed as grid and planes, not part of the length
WEIGHT = {"CLK": 4, "CLKQ": 3, "OSC16": 4, "OSC8": 3, "TAKT": 2, "NWEM": 3, "NWEMAP": 2, "NWEPRO": 2, "NOEM": 1.5, "NCEH": 1.5, "NCEL": 1.5,
          "NDS": 2, "AS": 2, "NAS": 2, "NIORQ": 1.5, "NMREQ": 1.5, "NRD": 1.5, "NWR": 1.5, "NWR8": 1.5, "NIOWR": 1.5, "NIORD": 1.5,
          "IDE5V": 3, "IDE12V": 3, "VBAT": 0.5}


# ---------------------------------------------------------------- footprints

def sexpr(text):
    stack = [[]]
    for m in re.finditer(r'[()]|"((?:\\.|[^"\\])*)"|[^\s()"]+', text):
        if m[0] == "(":
            stack.append([])
        elif m[0] == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(m[1] if m[1] is not None else m[0])
    return stack[0][0]


class Footprint:
    """Courtyard box and pads of a .kicad_mod."""

    def __init__(self, path):
        root = sexpr(path.read_text(encoding="utf-8"))
        xs, ys, self.pads = [], [], {}
        for e in root:
            if not isinstance(e, list):
                continue
            sub = {k[0]: k[1:] for k in e if isinstance(k, list) and k}
            if e[0] == "pad" and e[1]:
                self.pads[str(e[1])] = (float(sub["at"][0]), float(sub["at"][1]))
            if e[0].startswith("fp_") and sub.get("layer") == ["F.CrtYd"]:
                if e[0] == "fp_circle":
                    (cx, cy), (px, py) = [tuple(map(float, sub[k])) for k in ("center", "end")]
                    r = ((cx - px) ** 2 + (cy - py) ** 2) ** .5
                    pts = [(cx - r, cy - r), (cx + r, cy + r)]
                elif "pts" in sub:
                    pts = [tuple(map(float, p[1:3])) for p in sub["pts"]]
                else:
                    pts = [tuple(map(float, sub[k][:2])) for k in ("start", "mid", "end") if k in sub]
                xs += [p[0] for p in pts]
                ys += [p[1] for p in pts]
        self.box = (min(xs), min(ys), max(xs), max(ys))


def footprint(name, fpdir, cache={}):
    if name not in cache:
        lib, fp = name.split(":")
        cache[name] = Footprint((KICAD if lib == "em1024" else pathlib.Path(fpdir)) / f"{lib}.pretty" / f"{fp}.kicad_mod")
    return cache[name]


# ---------------------------------------------------------------- equivalent pins

def gruppen(board):
    """[(text, [(need, capacity, [(ref, pin), ...]), ...])]: the slots of a group may be exchanged without changing the function."""
    out, merged = [], {}

    def pins(t, pattern):
        return [t.num[pattern.format(i)] for i in range(8)]

    for r, p in board.parts.items():
        t, k = p.typ, p.nets
        n = t.name
        if n in ("74x245", "74HCT646", "74x573", "74x574", "74x273"):
            a, b = ("A{}", "B{}") if n in ("74x245", "74HCT646") else ("D{}", "Q{}")
            ctl = tuple((nm, k[num]) for num, (nm, ty) in t.pins.items() if not re.fullmatch(r"[ABDQ]\d", nm) and ty != "power_in")
            merged.setdefault((n, p.block, ctl), []).extend((0, 0, [(r, x), (r, y)]) for x, y in zip(pins(t, a), pins(t, b)))
        elif n in ("74x244", "74x240"):
            for h in "12":
                key = (n, p.block, k[t.num[f"/{h}OE"]])
                merged.setdefault(key, []).extend((0, 0, [(r, t.num[f"{h}A{i}"]), (r, t.num[f"{h}Y{i}"])]) for i in range(4))
        elif n == "74x74":
            merged.setdefault((n, r), []).extend((0, 0, [(r, x) for x in h]) for h in (("1", "2", "3", "4", "5", "6"), ("13", "12", "11", "10", "9", "8")))
        elif n == "RN9":
            merged.setdefault((n, p.block, p.value, k["1"]), []).extend((0, 0, [(r, str(i))]) for i in range(2, 10))
        elif n in ("AS6C4008", "SRAM28"):
            # pins 1 and 26 of a 28 pin SRAM stay: they differ between 8K and 32K types
            # pins 1 and 30 of the main RAM too: they differ between 512K and 128K types (solder bridge JP301)
            adr = [x for x, (nm, _) in t.pins.items() if re.fullmatch(r"A\d+", nm) and not (n == "AS6C4008" and x in ("1", "30"))]
            merged[(n, r, "address")] = [(0, 0, [(r, x)]) for x in adr]
            merged[(n, r, "data")] = [(0, 0, [(r, x)]) for x, (nm, _) in t.pins.items() if nm.startswith("DQ")]
        elif r in board.gals:
            g = gal.lade(board.gals[r])
            clocked = any(kind == "R" for kind, _, _ in g.out.values())
            merged[(n, r, "input")] = [(0, 0, [(r, str(x))]) for x in (*range(2 if clocked else 1, 12), 13)]
            merged[(n, r, "output")] = [(len(g.out[x][2]) if x in g.out else 0, gal.TERMS[x], [(r, str(x))]) for x in gal.TERMS]
    for key, slots in merged.items():
        if len(slots) > 1:
            out.append((" ".join(map(str, key)), slots))
    return out


# ---------------------------------------------------------------- task for the search

def abblock(board):
    """{IC: [capacitors]} for the 100 nF capacitors, by block; the CPU and the two main SRAMs have a second one."""
    ics = [r for r in board.parts if r[0] == "U"]
    want = {b: [r for r in ics if board.parts[r].block == b] for b in "KZI"}
    want["K"] += [r for r in ics if board.parts[r].typ.name == "AS6C4008"]
    want["Z"] += [r for r in ics if board.parts[r].typ.name == "Z8001"]
    out = {r: [] for r in ics}
    for b, refs in want.items():
        caps = sorted((r for r, p in board.parts.items() if p.typ.name == "C" and p.block == b), key=netzliste.natural)
        if len(caps) != len(refs):
            raise netzliste.Error(f"block {b}: {len(caps)} capacitors for {len(refs)} places")
        for r, c in zip(refs, caps):
            out[r].append(c)
    return out


def mitgenommen(slots, old, board):
    """Slots of a GAL output group after an exchange: the number of product terms moves with the net.

    Outputs without a wire (registers used only inside the GAL) go to the open pins, the largest to the pin with the most terms.
    """
    if not any(cap for _, cap, _ in slots):
        return slots
    need = {old[r][n]: k for k, _, ((r, n),) in slots if old[r][n]}
    now = {q: need.get(board.parts[q[0]].nets[q[1]]) for _, _, (q,) in slots}
    silent = sorted((k for k, _, ((r, n),) in slots if not old[r][n]), reverse=True)
    for (cap, q), k in zip(sorted(((cap, q) for _, cap, (q,) in slots if now[q] is None), reverse=True), silent):
        now[q] = k
    out = [(now[q], cap, [q]) for _, cap, (q,) in slots]
    if any(k > cap for k, cap, _ in out) or sorted(k for k, _, _ in out) != sorted(k for k, _, _ in slots):
        raise netzliste.Error("the exchanged GAL outputs do not fit")
    return out


def vollstaendig(pins, board):
    """Supply levels of an exchange.  The search knows GND and +5 V only as "no net"; an input tied to one of them must keep its level
    at its new place.  pins = {ref: {pin: net or None}} (only changes), board = the circuit before; returns every exchangeable pin,
    changed or not, so that a placement stays valid when the circuit takes over other pins later."""
    new = {r: {**{n: None if v in POWER else v for n, v in p.nets.items()}, **pins.get(r, {})} for r, p in board.parts.items()}
    out = {}
    for text, slots in gruppen(board):
        old = [tuple(board.parts[r].nets[n] for r, n in ps) for _, _, ps in slots]
        rest = list(range(len(slots)))
        bare = [tuple(None if v in POWER else v for v in o) for o in old]
        now = [tuple(None if new[r][n] in POWER else new[r][n] for r, n in ps) for _, _, ps in slots]
        # first the slots that kept their content, then the others
        for same in (True, False):
            for i, (_, _, ps) in enumerate(slots):
                if (bare[i] == now[i]) != same:
                    continue
                k = i if same else next((k for k in rest if bare[k] == now[i]), None)
                if k is None:
                    raise netzliste.Error(f"{text}: {now[i]} is not a content of this group")
                rest.remove(k)
                for (r, n), v in zip(ps, old[k]):
                    out.setdefault(r, {})[n] = v
    return out


class Aufgabe:
    def __init__(self, board, fpdir, tiefe, start=None, gruppen_name="none", soft=0.0):
        """start = result to begin with; its exchanged pins are put into the board, the result then counts from the original netlist."""
        self.soft = soft
        self.original = {r: dict(p.nets) for r, p in board.parts.items()}
        if start:
            for r, ch in start["pins"].items():
                board.parts[r].nets.update(ch)
        self.board, self.tiefe = board, tiefe
        self.items, self.links, self.att = [], [], {}   # items: (ref, kind, box, x, y, rot, turncost, [(ref, pin, x, y)])
        caps, fps = abblock(board), {r: footprint(p.typ.fp, fpdir) for r, p in board.parts.items()}
        loose = set()
        for r, p in board.parts.items():
            if p.typ.name == "C" and not any(r in v for v in caps.values()):
                raise netzliste.Error(f"{r}: no place")
            box, pads = list(fps[r].box), [(r, n, *fps[r].pads[n]) for n in p.typ.pins if n in fps[r].pads]
            missing = [n for n in p.typ.pins if n not in fps[r].pads]
            if missing:
                raise netzliste.Error(f"{r}: footprint has no pad {missing}")
            kind, x, y, rot, turn = "M", 0.0, 0.0, 0, 2.0
            if r in PLUG_X:
                kind, x, y, rot = "X", PLUG_X[r], tiefe, 2
            elif r in REAR_Y or p.typ.name == "LED":
                deg, y = REAR_Y.get(r, REAR_Y["LED"])
                kind, x, rot = "R", 107.0, deg // 90
                box = [box[0] - .3, box[1] - .3, box[2] + .3, box[3] + .3]
            elif r[0] == "U":
                turn = 40.0
                if p.typ.name in ("Z8001", "U855"):     # supply pins in the middle: capacitors are placed on their own
                    loose |= set(caps[r])
                    v = next(n for n, q in p.nets.items() if q == "+5V" and p.typ.pins[n][0] == "VCC")
                    g = next(n for n, q in p.nets.items() if q == "GND" and p.typ.pins[n][0] == "GND")
                    self.links += [((r, v), (c, "1")) for c in caps[r]] + [((r, g), (c, "2")) for c in caps[r]]
                else:                                   # at the head, pad 1 (+5 V) beside the supply pin
                    osc = p.typ.name == "OSC14"
                    px = 0.0 if osc else fps[r].pads[max(p.typ.pins, key=int)][0]
                    py, d = box[1] - 1.62, 1 if osc else -1
                    for c in caps[r]:
                        self.att[c] = (r, px, py, 0 if d > 0 else 2)
                        pads += [(c, "1", px, py), (c, "2", px + 5 * d, py)]
                        px += 7.4 * d
                    box[1] = py - 1.5
                box = [box[0] - .95, box[1] - .3, box[2] + .95, box[3] + .3]
            elif p.typ.name == "C" and r not in loose and any(r in v for u, v in caps.items() if board.parts[u].typ.name not in ("Z8001", "U855")):
                continue
            else:
                box = [box[0] - .3, box[1] - .3, box[2] + .3, box[3] + .3]
            self.items.append((r, kind, box, x, y, rot, turn, pads))
        self.fuege_zusammen(GROUPS[gruppen_name])
        for r, (x, y, how) in FIXED.get(gruppen_name, {}).items():
            i = next(i for i, it in enumerate(self.items) if it[0] == r)
            _, _, b, _, _, _, t, ps = self.items[i]
            if isinstance(how, str):                    # a fuse lies along x: pad with net `how` at (x, y), the other end away from X4
                px = next(q[2] for q in ps if board.parts[r].nets[q[1]] == how)
                other = next(q[2] for q in ps if board.parts[r].nets[q[1]] != how)
                how = 0 if (other > px) == (x > 181) else 180
                x += -px if how == 0 else px
            self.items[i] = (r, "X", b, x, y, how // 90, t, ps)
        self.links += [(("X1", "A29"), ("C751", "1")), (("X2", "A1"), ("C752", "1"))]
        self.gruppen = gruppen(board)
        if start:                                       # keep the need of an exchanged GAL output with its signal
            self.gruppen = [(x, mitgenommen(s, self.original, board)) for x, s in self.gruppen]
            at = {**start["parts"], **start.get("gruppen", {})}
            self.items = [(r, k, b, *at[r][:2], at[r][2] // 90, tc, pads) if k != "X" else (r, k, b, x, y, rot, tc, pads)
                          for r, k, b, x, y, rot, tc, pads in self.items]
            self.items = [(r, k, b, x, REAR_Y.get(r, REAR_Y["LED"])[1] if k == "R" else y, *rest) for r, k, b, x, y, *rest in self.items]
            dy = tiefe - start["tiefe"]                 # another depth: compress or stretch everything between the edges
            self.items = [(r, k, b, x, y if k != "M" else 20 + (y - 20) * (1 + dy / (start["tiefe"] - 40)), *rest) for r, k, b, x, y, *rest in self.items]
        self.obst = [(0, 0, REAR_FREE, 12), (WIDTH - REAR_FREE, 0, WIDTH, 12), (CUTOUT[0] - 1, tiefe - CUTOUT[2] - 1, CUTOUT[1] + 1, tiefe)]

    def fuege_zusammen(self, groups):
        """Replace the parts of every group by one item; member[ref] = (item, x, y, quarter turns) inside of it."""
        self.member, self.sub, by_ref = {}, {}, {i[0]: i for i in self.items}
        for k, text in enumerate(groups):
            name, right, box, pads, subs = f"G{k}", 0.0, None, [], []
            anchor = [w[1:] for w in text.split() if w[0] == "@"]
            for word in text.split()[len(anchor):]:
                r, q = word.lstrip("-="), 2 if word[0] == "-" else 0
                _, _, b, _, _, _, _, ps = by_ref[r]
                if r[0] == "R":                         # a resistor stands across the row
                    b, ps = (b[1], -b[2], b[3], -b[0]), [(a, n, y, -x) for a, n, x, y in ps]
                    q = 1
                h = max(p[3] for p in ps if p[0] == r)  # height of the pin rows: a turned part covers the same rows
                b = (-b[2], h - b[3], -b[0], h - b[1]) if q == 2 else b
                dx = right - b[0]
                self.member[r] = (name, dx, h if q == 2 else 0.0, q)
                subs.append((r, len(pads), len(pads) + len(ps), right, b[2] - b[0] - 0.3, int(word[0] == "=")))
                pads += [(a, n, dx + (-x if q == 2 else x), h - y if q == 2 else y) for a, n, x, y in ps]
                b = (b[0] + dx, b[1], b[2] + dx, b[3])
                box = [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])] if box else list(b)
                right = b[2] - 0.3
                self.items.remove(by_ref[r])
            self.sub[name] = subs
            if not anchor:
                self.items.append((name, "M", box, 0.0, 0.0, 0, 40.0, pads))
                continue
            mitte = (box[0] + box[2]) / 2
            if anchor[0] == "X1":
                x, y = PLUG_X["X1"] - mitte, self.tiefe - 19.0 - box[3]
            elif anchor[0] == "KD":
                x, y = PLUG_X["X1"] + 43.4 - box[0], self.tiefe - 19.0 - box[3]
            else:                                       # the IDE plug gets a fixed place as well
                i = next(i for i, it in enumerate(self.items) if it[0] == "X3")
                r, _, b, _, py, rot, t, ps = self.items[i]
                self.items[i] = (r, "X", b, IDE_X, py, rot, t, ps)
                x, y = IDE_X + (b[1] + b[3]) / 2 - mitte, py - b[0] - box[1]
            self.items.append((name, "X", box, x, y, 0, 40.0, pads))

    def text(self):
        nets = [n for n in self.board.nets() if n not in POWER]
        nr = {n: i for i, n in enumerate(nets)}
        where, extra = {}, {}
        for i, it in enumerate(self.items):
            for k, (r, n, _, _) in enumerate(it[7]):
                where[r, n] = (i, k)
        o = [f"BOARD {WIDTH} {self.tiefe} {REAR_FREE} {WIDTH - REAR_FREE} {SIDE_FREE}"] + ["OBST " + " ".join(map(str, q)) for q in self.obst]
        o += [f"NET {n} {WEIGHT.get(n, 1)}" for n in nets]
        # a capacitor that belongs to a supply pin: an extra net on a second, invisible pad at the same place
        for k, (a, b) in enumerate(self.links):
            o.append(f"NET link{k} 2")
            for q in (a, b):
                extra.setdefault(q, []).append(len(nets) + k)
        for ref, kind, box, x, y, rot, turn, pads in self.items:
            full = [(px, py, nr.get(self.board.parts[r].nets[n], -1)) for r, n, px, py in pads]
            full += [(px, py, k) for r, n, px, py in pads for k in extra.get((r, n), [])]
            o.append(f"ITEM {ref} {kind} " + " ".join(f"{v:.3f}" for v in box) + f" {x} {y} {rot} {turn} {len(full)} "
                     + " ".join(f"{a:.3f} {b:.3f} {c}" for a, b, c in full))
            o += [f"SUB {r} {a} {b} {x:.3f} {w:.3f} {e}" for r, a, b, x, w, e in self.sub.get(ref, [])]
        if self.soft:
            number = {it[0]: i for i, it in enumerate(self.items)}
            for text in SOFT:
                refs = text.split()
                anchor = number[refs.pop(0)[1:]] if refs[0][0] == "@" else -1
                o.append(f"CLUSTER {self.soft} {anchor} {len(refs)} " + " ".join(str(number[r]) for r in refs))
        for _, slots in self.gruppen:
            o.append(f"GROUP {len(slots)} {len(slots[0][2])} " + " ".join(f"{a} {b} " + " ".join("%d %d" % where[q] for q in ps) for a, b, ps in slots))
        self.nets = nets
        return "\n".join(o) + "\n"

    def lies(self, text):
        """{parts: {ref: [x, y, degrees]}, pins: {ref: {pin: net}}, length, crossings, overlap}"""
        teile, pins, rows, left = {}, {}, {}, {}
        for z in text.splitlines():
            f = z.split()
            if f[0] == "SUB":
                left[f[1]] = float(f[2])
            elif f[0] == "RESULT":
                res = dict(length=float(f[1]), crossings=int(f[2]), overlap=float(f[3]), density=float(f[4]))
            else:
                rows[f[0]] = f[1:]
        for ref, _, _, _, _, _, _, pads in self.items:
            f = rows[ref]
            teile[ref] = [round(float(f[0]), 3), round(float(f[1]), 3), int(f[2]) * 90]
            for (r, n, _, _), k in zip(pads, f[3:]):
                pins.setdefault(r, {})[n] = self.nets[int(k)] if int(k) >= 0 else None
        blocks = {r: teile.pop(r) for r in list(teile) if r not in self.board.parts}
        teile.update(blocks)
        moved = {r: left[r] - x for subs in self.sub.values() for r, _, _, x, _, _ in subs}
        member = {r: (g, x + moved[r], y, q) for r, (g, x, y, q) in self.member.items()}
        for c, (r, px, py, rot) in [*member.items(), *self.att.items()]:
            x, y, deg = teile[r]
            co, si = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[deg]
            teile[c] = [round(x + px * co + py * si, 3), round(y - px * si + py * co, 3), (deg + 90 * rot) % 360]
        for r in blocks:
            del teile[r]
        changed = {}
        for r, d in pins.items():
            changed[r] = {n: v for n, v in d.items() if v != self.original[r][n]}
        changed = vollstaendig(changed, netzliste.bau())
        return dict(tiefe=self.tiefe, gruppen=blocks, parts=teile, pins=changed, **res)


def raum(drc, tiefe, step, breite=215.0, cell=10.0, full=90.0, least=40.0):
    """ROOM lines from the design rule check of a routed board: `step` less wire for every open end in a cell, half of it for the cells around.
    Ends at a zone are left out when they are the zone itself: its position is a corner of the board."""
    cx, cy, ends = math.ceil(breite / cell), math.ceil(tiefe / cell), {}
    for u in drc["unconnected_items"]:
        for i in u["items"]:
            if i["description"].startswith("Zone"):
                continue
            x, y = int(i["pos"]["x"] // cell), int(i["pos"]["y"] // cell)
            for a in range(max(0, x - 1), min(cx, x + 2)):
                for b in range(max(0, y - 1), min(cy, y + 2)):
                    ends[b * cx + a] = ends.get(b * cx + a, 0) + (1.0 if (a, b) == (x, y) else 0.5)
    return [f"ROOM {c} {max(least, full - step * n):.1f}" for c, n in sorted(ends.items())]


def suche(fpdir, work, tiefe, laeufe, a, b, tausch=True, start=None, gruppen_name="none", soft=0.0, luecken=None, step=10.0):
    work = pathlib.Path(work)
    work.mkdir(parents=True, exist_ok=True)
    exe = work / "bestueckung"
    subprocess.run(["g++", "-std=c++17", "-O3", "-march=native", "-ffast-math", "-o", str(exe), str(HIER / "bestueckung.cpp")], check=True)
    auf = Aufgabe(netzliste.bau(), fpdir, tiefe, start and json.loads(pathlib.Path(start).read_text()), gruppen_name, soft)
    text = auf.text()
    if not tausch:
        text = "".join(z for z in text.splitlines(True) if not z.startswith("GROUP"))
    if luecken:
        text += "\n".join(raum(json.loads(pathlib.Path(luecken).read_text()), tiefe, step)) + "\n"
    (work / "in.txt").write_text(text)

    def one(s):
        subprocess.run([str(exe), str(work / "in.txt"), str(work / f"out{s}.txt"), str(s), str(0 if start else a), str(b)], check=True, stderr=subprocess.DEVNULL)
        return auf.lies((work / f"out{s}.txt").read_text())

    with concurrent.futures.ThreadPoolExecutor(max(1, min(12, (os.cpu_count() or 2) - 3))) as pool:
        alle = list(pool.map(one, range(1, laeufe + 1)))
    ok = sorted(alle, key=lambda e: (e["overlap"] > 0.5, e["length"] + 8 * e["crossings"] + e["density"]))
    (work / "best.json").write_text(json.dumps(ok[0], indent=1))
    for k, e in enumerate(ok, 1):
        (work / f"platz{k}.json").write_text(json.dumps(e, indent=1))
    for e in ok:
        print(f"depth {tiefe:.0f}: weighted length {e['length'] / 1000:.2f} m, {e['crossings']} crossings, overlap {e['overlap']:.1f}, density {e['density']:.0f}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("suche")
    q.add_argument("fpdir")
    q.add_argument("work")
    q.add_argument("--tiefe", type=float, default=170)
    q.add_argument("--laeufe", type=int, default=12)
    q.add_argument("--ohne-tausch", action="store_true", help="keep the pins as they are (for comparison)")
    q.add_argument("--gruppen", choices=GROUPS, default="none", help="rigid groups of parts")
    q.add_argument("--weich", type=float, default=0.0, help="weight of the soft groups, 0 = off; only without rigid groups")
    q.add_argument("--start", help="begin with this best.json instead of a random placement")
    q.add_argument("--luecken", help="design rule check (json) of a routed board: thin out the wiring where connections stayed open")
    q.add_argument("--schritt", type=float, default=10.0, help="mm of wire less per open end in a cell")
    q.add_argument("--a", type=int, default=3000000)
    q.add_argument("--b", type=int, default=600000)
    s.add_parser("regeln")
    a = p.parse_args()
    if a.cmd == "regeln":
        for text, slots in gruppen(netzliste.bau()):
            print(f"{text}: " + " | ".join(",".join(f"{r}.{n}" for r, n in ps) + (f" ({x}/{y})" if y else "") for x, y, ps in slots))
    else:
        suche(a.fpdir, a.work, a.tiefe, a.laeufe, a.a, a.b, not a.ohne_tausch, a.start, a.gruppen, a.weich, a.luecken, a.schritt)


if __name__ == "__main__":
    main()
