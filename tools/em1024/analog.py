#!/usr/bin/env python3
"""Rough analog estimate of the routed board: which clock and strobe nets are long for the edges that drive them (reflections),
and how much noise the tracks beside them couple in (crosstalk).  Stdlib only; an estimate, no simulation.

  analog.py [--board FILE.kicad_pcb] [--alle]

Reflection: a net is electrically long when its track length exceeds rise time / (2 * delay per mm).  The length is that of all
tracks of the net, the worst case (the way from driver to receiver is shorter).
Crosstalk: neighbours on the same layer, parallel within 10 degrees, at most ABSTAND mm between the edges.  Backward coupling
K = 0.25 / (1 + (s / h)^2), s = distance of the centres, h = board thickness (no ground plane in between, the pours are ignored:
pessimistic), saturated when the parallel run lasts half a rise time.  The aggressors of one bus switch together, others do not:
the result is the largest sum over one bus.  Noise is compared with 1.2 V, the way from a typical low level (0.2 V) to the typical
threshold of TTL inputs (1.4 V); the guaranteed margin is only 0.3 V."""
import argparse
import collections
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import netzliste  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLATTE = ROOT / "em1024mmu/kicad/layout170/em1024_versorgung.kicad_pcb"
NS_JE_MM = json.loads((ROOT / "em1024mmu/schaltung/laufzeiten.json").read_text())["bus"]["last"]["ns_je_mm"]["wert"]
H, ABSTAND = 1.6, 0.6
# rise time in ns and swing in V, ASSUMED typical values of the families
FAMILIE = {"74ABT": (1.5, 3.0), "74ACT": (1.5, 5.0), "ATF22": (2.0, 3.5), "74HCT": (6.0, 5.0), "16 MHz": (3.0, 5.0)}
SONST = (6.0, 4.0)                                      # memories, U8001, U855, the K1520 bus
FLANKE = re.compile(r"/?\d?(CLK|C|CP(AB|BA)|LE|MR|R|S|WE|WR|AS|DS|RESET|ASTB|BSTB|/?IORQ|/?M1)$")


def flanke(part, name, art):
    return art == "input" and not part.typ.name.startswith(("Z8001", "EFS")) and bool(FLANKE.match(name.lstrip("/")))


def netze(board):
    """{net: (rise time, swing, driver)} by the fastest part that can drive it, and {net: [edge-sensitive pins]}."""
    treiber, empf = {}, collections.defaultdict(list)
    for net, pins in board.nets().items():
        for ref, num in pins:
            p = board.parts[ref]
            name, art = p.typ.pins[num]
            if flanke(p, name, art):
                empf[net].append(f"{ref}.{name}")
            if art not in ("output", "bidirectional", "tri_state", "open_collector") or not ref.startswith(("U", "X")):
                continue
            t = next((v for k, v in FAMILIE.items() if p.value.startswith(k)), SONST)
            if net not in treiber or t[0] < treiber[net][0]:
                treiber[net] = (*t, ref)
    return treiber, empf


def bahnen(path):
    """[(net, layer, x1, y1, x2, y2, width)] of all tracks.  KiCad 9 numbers the nets, KiCad 10 names them."""
    text = path.read_text()
    namen = dict(re.findall(r'^\t\(net (\d+) "([^"]*)"\)', text, re.M))
    zahl = r"(-?[\d.]+)"
    muster = rf'\(segment\s+\(start {zahl} {zahl}\)\s+\(end {zahl} {zahl}\)\s+\(width {zahl}\)\s+(?:\(locked yes\)\s+)?\(layer "([^"]+)"\)\s+\(net (\d+|"[^"]*")\)'
    out = [(n.strip('"') if n[0] == '"' else namen[n], lay, *map(float, (x1, y1, x2, y2, w))) for x1, y1, x2, y2, w, lay, n in re.findall(muster, text)]
    if len(out) != text.count("(segment"):
        raise SystemExit(f"analog.py: {text.count('(segment')} tracks in the file, {len(out)} understood")
    return out


def bus(net):
    return re.sub(r"\d+$", "", net)


def kopplung(opfer, alle):
    """{(aggressor, distance of the centres): parallel length in mm}"""
    out = collections.Counter()
    for _, lay, x1, y1, x2, y2, w in opfer:
        l1 = math.hypot(x2 - x1, y2 - y1)
        if l1 < 0.5:
            continue
        ux, uy = (x2 - x1) / l1, (y2 - y1) / l1
        for net, lay2, a1, b1, a2, b2, w2 in alle:
            l2 = math.hypot(a2 - a1, b2 - b1)
            if lay2 != lay or l2 < 0.5 or abs((a2 - a1) * uy - (b2 - b1) * ux) / l2 > 0.17:
                continue
            s = abs(((a1 + a2) / 2 - x1) * uy - ((b1 + b2) / 2 - y1) * ux)
            if s - (w + w2) / 2 > ABSTAND:
                continue
            p, q = sorted(((a1 - x1) * ux + (b1 - y1) * uy, (a2 - x1) * ux + (b2 - y1) * uy))
            lang = min(q, l1) - max(p, 0.0)
            if lang > 0:
                out[net, round(s, 1)] += lang
    return out


def rechne(path=PLATTE):
    """[dict] per edge-sensitive net, worst crosstalk first."""
    treiber, empf = netze(netzliste.bau())
    segmente = collections.defaultdict(list)
    for b in bahnen(path):
        segmente[b[0]].append(b)
    alle = [b for n, bs in segmente.items() if n in treiber for b in bs]
    out = []
    for net, pins in empf.items():
        if net in ("GND", "+5V") or net not in segmente:
            continue
        lang = sum(math.hypot(b[4] - b[2], b[5] - b[3]) for b in segmente[net])
        tr, _, von = treiber.get(net, (*SONST, "?"))
        je_netz = collections.Counter()
        for (agg, s), mm in kopplung(segmente[net], [b for b in alle if b[0] != net]).items():
            t, hub, _ = treiber[agg]
            je_netz[agg] += hub * 0.25 / (1 + (s / H) ** 2) * min(1.0, 2 * NS_JE_MM * mm / t)
        je_bus = collections.Counter()
        for agg, v in je_netz.items():
            je_bus[bus(agg)] += v
        stoerer, volt = max(je_bus.items(), key=lambda x: x[1], default=("-", 0.0))
        out.append(dict(net=net, von=von, tr=tr, mm=lang, grenze=tr / (2 * NS_JE_MM), stoerer=stoerer, volt=volt, pins=pins))
    return sorted(out, key=lambda e: -e["volt"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", type=pathlib.Path, default=PLATTE)
    ap.add_argument("--alle", action="store_true", help="all edge-sensitive nets, not only the long and the noisy ones")
    a = ap.parse_args()
    erg = rechne(a.board)
    print(f"{'net':10}{'driver':8}{'tr ns':>6}{'mm':>6}{'limit':>7}  {'crosstalk':>9}  from      receivers")
    for e in erg:
        lang = e["mm"] > e["grenze"]
        if a.alle or lang or e["volt"] > 0.6:
            print(f"{e['net']:10}{e['von']:8}{e['tr']:6.1f}{e['mm']:6.0f}{e['grenze']:7.0f}{'!' if lang else ' '} {e['volt']:8.2f}V{'!' if e['volt'] > 1.2 else ' '} "
                  f"{e['stoerer']:9} {', '.join(e['pins'])}")
    print(f"{len(erg)} edge-sensitive nets, {sum(e['mm'] > e['grenze'] for e in erg)} electrically long, {sum(e['volt'] > 1.2 for e in erg)} above 1.2 V")


if __name__ == "__main__":
    main()
