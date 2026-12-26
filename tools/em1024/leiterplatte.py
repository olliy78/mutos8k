#!/usr/bin/env python3
"""Make a KiCad board from a placement (best.json of bestueckung.py).  Needs the pcbnew module of KiCad (used with 9, boards since 2026-12-24 in the format of 10).

  leiterplatte.py BEST.json FPDIR OUT.kicad_pcb [--luftlinien] [--dsn] [--oval] [--caps] [--gnd=MM]

Outline, cut-out, extraction holes, all parts with their nets.  --oval: narrow pads for DIL parts.  --gnd: width of the ground tracks (0.6).
--caps lays a fixed ground track under every IC, from its blocking capacitor to its ground pin.  --dsn also writes the file for the autorouter.  --luftlinien draws the shortest connections on layer User.1 (for pictures only).
"""
import json
import pathlib
import shutil
import sys
import tempfile

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bestueckung  # noqa: E402
import netzliste  # noqa: E402

HOLE = 3.5                                              # M9; its centre is 5 mm from both edges (M10)


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))


def linie(board, pts, layer, width):
    for a, b in zip(pts, pts[1:]):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(*a))
        s.SetEnd(mm(*b))
        s.SetLayer(layer)
        s.SetWidth(pcbnew.FromMM(width))
        board.Add(s)


def umriss(board, d):
    w, (x0, x1, t) = bestueckung.WIDTH, bestueckung.CUTOUT
    linie(board, [(0, 0), (w, 0), (w, d), (x1, d), (x1, d - t), (x0, d - t), (x0, d), (0, d), (0, 0)], pcbnew.Edge_Cuts, 0.1)
    for x in (5, w - 5):
        a, b, c, e = x - HOLE / 2, x + HOLE / 2, 5 - HOLE / 2, 5 + HOLE / 2
        linie(board, [(a, c), (b, c), (b, e), (a, e), (a, c)], pcbnew.Edge_Cuts, 0.1)


def rechteck(board, x0, y0, x1, y1, layers):
    z = pcbnew.ZONE(board)
    s = pcbnew.LSET()
    for n in layers:
        s.AddLayer(n)
    z.SetLayerSet(s)
    z.AddPolygon(pcbnew.VECTOR_VECTOR2I([mm(x0, y0), mm(x1, y0), mm(x1, y1), mm(x0, y1)]))
    board.Add(z)
    return z


def sperrstreifen(board, d):
    """No copper at the side edges, on both layers: the board sits in metal guide rails."""
    w, s, (c0, c1, t) = bestueckung.WIDTH, bestueckung.SIDE_FREE, bestueckung.CUTOUT
    # the router does not know the distance to the edge, so the cut-out gets a strip of 0.6 mm as well
    # the router keeps only the clearance of the net class (0.2 mm) from the rear edge; the strip makes it 0.5
    for name, x0, y0, x1, y1 in (("guide rail", 0, 0, s, d), ("guide rail", w - s, 0, w, d), ("cut-out", c0 - .6, d - t - .6, c1 + .6, d), ("rear edge", s, 0, w - s, .32)):
        z = rechteck(board, x0, y0, x1, y1, (pcbnew.F_Cu, pcbnew.B_Cu))
        z.SetIsRuleArea(True)
        z.SetZoneName(name)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowFootprints(False)


def masseflaechen(board, d):
    w, s = bestueckung.WIDTH, bestueckung.SIDE_FREE
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = rechteck(board, s, 0.5, w - s, d - 0.5, (layer,))
        z.SetNet(board.FindNet("GND"))
        z.SetLocalClearance(pcbnew.FromMM(0.25))
        z.SetMinThickness(pcbnew.FromMM(0.25))


def regeln(board, gnd=0.6):
    """Net classes: signals 0.25 mm, supply 0.6 mm, clearance 0.2 mm."""
    s = board.GetDesignSettings()
    s.m_CopperEdgeClearance = pcbnew.FromMM(0.5)
    n, power = s.m_NetSettings, pcbnew.NETCLASS("Power")
    for k, breite, via, bohrung in ((n.GetDefaultNetclass(), 0.25, 0.8, 0.4), (power, 0.6, 0.9, 0.5)):
        k.SetClearance(pcbnew.FromMM(0.2))
        k.SetTrackWidth(pcbnew.FromMM(breite))
        k.SetViaDiameter(pcbnew.FromMM(via))
        k.SetViaDrill(pcbnew.FromMM(bohrung))
    n.SetNetclass("Power", power)
    for name in ("+5V", "IDE5V", "IDE12V", "P12V"):
        n.SetNetclassPatternAssignment(name, "Power")
    ground = pcbnew.NETCLASS("Ground")                  # a class of its own, so that the router can leave it to the planes
    ground.SetClearance(pcbnew.FromMM(0.2))
    ground.SetTrackWidth(pcbnew.FromMM(gnd))
    ground.SetViaDiameter(pcbnew.FromMM(0.8))
    ground.SetViaDrill(pcbnew.FromMM(0.4))
    n.SetNetclass("Ground", ground)
    n.SetNetclassPatternAssignment("GND", "Ground")
    board.SynchronizeNetsAndNetClasses(True)


def spannbaum(pts):
    """Edges of the minimum spanning tree, Manhattan length."""
    inside, rest, out = [pts[0]], list(pts[1:]), []
    while rest:
        _, i, a = min((abs(p[0] - q[0]) + abs(p[1] - q[1]), i, q) for i, p in enumerate(rest) for q in inside)
        out.append((a, rest[i]))
        inside.append(rest.pop(i))
    return out


def lade_gehaeuse(names, fpdir):
    """{name: footprint}.  KiCad reads the whole library for every footprint, so give it libraries with the needed files only."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            lib, fp = name.split(":")
            src = (bestueckung.KICAD if lib == "em1024" else pathlib.Path(fpdir)) / f"{lib}.pretty" / f"{fp}.kicad_mod"
            d = pathlib.Path(tmp) / f"{lib}-{fp}.pretty"
            d.mkdir()
            shutil.copy(src, d)
            out[name] = pcbnew.FootprintLoad(str(d), fp)
            out[name].SetFPID(pcbnew.LIB_ID(lib, fp))
    return out


def ovale_augen(f, name):
    """Pads of DIL sockets and resistor networks 1.3 mm along the row and 2.0 mm across: two tracks fit between two pins."""
    if ":DIP-" in name or ":R_Array_SIP" in name:
        for pad in f.Pads():
            pad.SetShape(pcbnew.PAD_SHAPE_RECT if pad.GetNumber() == "1" else pcbnew.PAD_SHAPE_OVAL)
            pad.SetSize(mm(2.0, 1.3) if ":DIP-" in name else mm(1.3, 2.0))


def stuetzwege(board, schaltung, width=0.8):
    """Ground from the blocking capacitor to the ground pin of its IC: between the pin rows, on the component side, locked for the router.
    Without it the way through the planes can be ten times as long and the capacitor is of no use."""
    pads = {(f.GetReference(), p.GetNumber()): p for f in board.GetFootprints() for p in f.Pads()}
    done = []
    for u, caps in bestueckung.abblock(schaltung).items():
        p = schaltung.parts[u]
        gnd = [n for n, q in p.nets.items() if q == "GND" and p.typ.pins[n][0] == "GND"]
        c = next((pads[c, n] for c in caps[:1] for n in ("1", "2") if pads[c, n].GetNetname() == "GND"), None)
        if p.typ.name in ("Z8001", "U855") or c is None or not gnd:
            continue
        a, e = c.GetPosition(), pads[u, gnd[-1]].GetPosition()
        n1, n2 = sorted((n for v, n in pads if v == u), key=int)[:2]
        r = pads[u, n2].GetPosition() - pads[u, n1].GetPosition()       # along the pin row
        k = pcbnew.VECTOR2I(a.x, e.y) if abs(r.y) > abs(r.x) else pcbnew.VECTOR2I(e.x, a.y)
        way = [(a, k), (k, e)]
        reach = pcbnew.FromMM(width / 2 + 0.8 + 0.2)
        if any(pcbnew.SEG(s, t).Distance(q.GetPosition()) < reach for q in pads.values() if q.GetNetname() != "GND" for s, t in way):
            continue
        for s, t in way:
            if s != t:
                w = pcbnew.PCB_TRACK(board)
                w.SetStart(s)
                w.SetEnd(t)
                w.SetLayer(pcbnew.F_Cu)
                w.SetWidth(pcbnew.FromMM(width))
                w.SetNet(board.FindNet("GND"))
                w.SetLocked(True)
                board.Add(w)
        done.append(u)
    return done


def baue(best, fpdir, luftlinien=False, oval=False, caps=False, gnd=0.6):
    schaltung, board = netzliste.bau(), pcbnew.BOARD()
    for r, ch in best["pins"].items():
        schaltung.parts[r].nets.update(ch)
    nets = {}
    for n in schaltung.nets():
        nets[n] = pcbnew.NETINFO_ITEM(board, n)
        board.Add(nets[n])
    umriss(board, best["tiefe"])
    missing = set(schaltung.parts) ^ set(best["parts"])
    if missing:
        raise netzliste.Error(f"placement and netlist differ: {sorted(missing)}")
    points = {}
    muster = lade_gehaeuse(sorted({p.fp for p in schaltung.parts.values()}), fpdir)
    if oval:
        for name, f in muster.items():
            ovale_augen(f, name)
    for r, p in schaltung.parts.items():
        f = muster[p.fp].Duplicate(False).Cast()          # Duplicate gives new UUIDs; with equal ones KiCad reports the wrong part
        f.SetReference(r)
        f.SetValue(p.value)
        x, y, deg = best["parts"][r]
        f.SetPosition(mm(x, y))
        if p.fp.startswith("Jumper:SolderJumper"):   # solder bridges are on the solder side
            f.Flip(mm(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(deg)
        for pad in f.Pads():
            net = p.nets.get(pad.GetNumber())
            if net:
                pad.SetNet(nets[net])
                q = pad.GetPosition()
                points.setdefault(net, []).append((pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)))
        board.Add(f)
    regeln(board, gnd)
    if caps:
        print("ground tracks under", *stuetzwege(board, schaltung), file=sys.stderr)
    sperrstreifen(board, best["tiefe"])
    masseflaechen(board, best["tiefe"])
    if luftlinien:
        for n, pts in points.items():
            if n not in bestueckung.POWER:
                for a, b in spannbaum(pts):
                    linie(board, [a, b], pcbnew.User_1, 0.1)
    return board


def main():
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    best, fpdir, out = [a for a in sys.argv[1:] if not a.startswith("--")]
    board = baue(json.loads(pathlib.Path(best).read_text()), fpdir, "--luftlinien" in flags, "--oval" in flags, "--caps" in flags,
                 next((float(a[6:]) for a in flags if a.startswith("--gnd=")), 0.6))
    pcbnew.SaveBoard(out, board)
    if "--dsn" in flags and not pcbnew.ExportSpecctraDSN(board, str(pathlib.Path(out).with_suffix(".dsn"))):
        sys.exit("DSN export failed")


if __name__ == "__main__":
    main()
