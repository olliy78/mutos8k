"""din.py IN.kicad_pcb OUT.kicad_pcb FPDIR: add X11, the DIN 41612 alternative to plug X1, and the solder bridges JP110/JP111 to a routed
board (python with pcbnew).

X11 is type C (rows a and c, 5.08 mm) on the component side, as on the modern rebuilds (KC87.20, Z1013-128): EFS position n stands in
column n+1 from the left, which is contact 32-n of the connector.  So the connections are a few millimetres long.  Row a lies 5.3 mm
from the plug edge (Harting board drillings).  JP104 moves to the right, off the fixing hole.  Copper of other nets in the way of the
new pads and holes is removed; run luecken.py --reissen afterwards to close the connections.

The stubs X1 -> X11 are laid here: rows A/a on the front, rows C/c on the back, so that they cannot cross each other.
"""
import math
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import pcbnew as P  # noqa: E402
import netzliste  # noqa: E402

FOOTPRINT = "DIN41612_C_2x32_Horizontal_X11"
EDGE = 5.3                      # plug edge to row a
CENTRE = 47.5                   # same middle as X1
JP104_X = 95.7
CLEAR = 0.21

mm, un = P.FromMM, P.ToMM


def pt(x, y):
    return P.VECTOR2I(mm(x), mm(y))


def xy(v):
    return un(v.x), un(v.y)


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def near(p, t, limit):
    """Is the point p closer than limit to the copper of track or via t (width included)?"""
    width = un(t.GetWidth(P.F_Cu) if t.Type() == P.PCB_VIA_T else t.GetWidth())
    return seg_dist(p, xy(t.GetStart()), xy(t.GetEnd())) < limit + width / 2


def track(board, a, b, width, layer, net):
    t = P.PCB_TRACK(board)
    t.SetStart(a)
    t.SetEnd(b)
    t.SetWidth(mm(width))
    t.SetLayer(layer)
    t.SetNet(net)
    t.SetLocked(True)
    board.Add(t)
    return t


def free_spot(board, target):
    """Nearest place around target without a solder joint under a footprint of 4.2 x 2.8 mm."""
    boxes = []
    for p in board.GetPads():
        r = p.GetBoundingBox()
        boxes.append((un(r.GetLeft()), un(r.GetTop()), un(r.GetRight()), un(r.GetBottom())))
    best = None
    for i in range(-160, 161):
        for j in range(-160, 41):
            x, y = target[0] + i * 0.25, target[1] + j * 0.25
            if not (7 < x < 93 and 100 < y < 150) or (best and i * i + j * j >= best[0]):
                continue
            if all(x + 2.1 < a or x - 2.1 > c or y + 1.4 < b or y - 1.4 > d for a, b, c, d in boxes):
                best = i * i + j * j, x, y
    return best[1], best[2]


def bridges(board, netlist, fpdir):
    """JP110 into the /RDY line behind contact C25, JP111 from NIEI to ground; on the solder side.  Returns their pads."""
    if not board.FindNet("X1_NRDY"):
        board.Add(P.NETINFO_ITEM(board, "X1_NRDY"))
    c25 = next(p for p in board.FindFootprintByReference("X1").Pads() if p.GetNumber() == "C25")
    at = c25.GetPosition()
    for t in list(board.GetTracks()):
        if t.GetNetname() == "NRDY" and at in (t.GetStart(), t.GetEnd()):
            board.Delete(t)
    c25.SetNet(board.FindNet("X1_NRDY"))
    pads = []
    for ref, target in (("JP110", (72.5, 148.0)), ("JP111", (33.0, 148.0))):
        part = netlist.parts[ref]
        lib, name = part.fp.split(":")
        f = P.FootprintLoad(str(pathlib.Path(fpdir) / f"{lib}.pretty"), name)
        f.SetFPID(P.LIB_ID(lib, name))
        f.SetReference(ref)
        f.SetValue(part.value)
        f.SetPosition(pt(*free_spot(board, target)))
        board.Add(f)
        f.Flip(f.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        for p in f.Pads():
            p.SetNet(board.FindNet(part.nets[p.GetNumber()]))
            pads.append(p)
    return pads


def main():
    src, dst, fpdir = sys.argv[1:4]
    board = P.LoadBoard(src)
    if board.FindFootprintByReference("X11"):
        sys.exit("X11 is on the board already")
    netlist = netzliste.bau()
    part = netlist.parts["X11"]
    depth = un(board.GetBoardEdgesBoundingBox().GetBottom()) - 0.05

    f = P.FootprintLoad(str(netzliste.NETZ.parents[1] / "kicad" / "em1024.pretty"), FOOTPRINT)
    f.SetFPID(P.LIB_ID("em1024", FOOTPRINT))
    f.SetReference("X11")
    f.SetValue(part.value)
    f.SetPosition(pt(CENTRE + 31 * 2.54 / 2, round(depth - EDGE, 3)))       # contact a1: on the right
    f.SetOrientationDegrees(180)
    board.Add(f)
    pads = {}
    if not board.FindNet("X1_NRDY"):               # new with JP110, needed for the pads of X11 already
        board.Add(P.NETINFO_ITEM(board, "X1_NRDY"))
    for p in f.Pads():
        net = part.nets.get(p.GetNumber())
        if net:
            p.SetNet(board.FindNet(net))
        if p.GetNumber():
            pads[p.GetNumber()] = p
    assert xy(pads["a2"].GetPosition())[0] > xy(pads["a31"].GetPosition())[0], "a1 must be on the right"

    extra = bridges(board, netlist, fpdir)

    jp = board.FindFootprintByReference("JP104")
    old = [(p.GetPosition().x, p.GetPosition().y) for p in jp.Pads()]
    ends = [[(t.GetLayer(), t.GetNet()) for t in board.GetTracks() if t.Type() != P.PCB_VIA_T and
             (v.x, v.y) in ((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y))]
            for v in (p.GetPosition() for p in jp.Pads())]
    jp.Move(P.VECTOR2I(mm(JP104_X) - old[0][0], 0))
    for p, was, list_ in zip(jp.Pads(), old, ends):
        for layer, net in list_[:1]:
            track(board, P.VECTOR2I(*was), p.GetPosition(), 0.25, layer, net)

    # supply contacts: wide tracks on the back
    x1 = {p.GetNumber(): p for p in board.FindFootprintByReference("X1").Pads() if p.GetNumber()}
    wide = []
    for efs, b, a, width in (("A29", "c3", "a3", 1.2), ("A28", "c4", "a4", 1.0)):
        net = x1[efs].GetNet()
        for s, e in ((x1[efs], pads[b]), (pads[b], pads[a])):
            wide.append(track(board, s.GetPosition(), e.GetPosition(), width, P.B_Cu, net))
    for s, e in (("a3", "a2"), ("a2", "c2")):
        wide.append(track(board, pads[s].GetPosition(), pads[e].GetPosition(), 1.2, P.B_Cu, pads[s].GetNet()))

    # positions 1..27: through the gap of the pad row in between
    for n in range(1, 28):
        for row, din, layer in (("A", "a", P.F_Cu), ("C", "c", P.B_Cu)):
            s, e = x1[f"{row}{n}"], pads[f"{din}{32 - n}"]
            if not e.GetNetname():
                continue
            (x0, y0), (x, y) = xy(s.GetPosition()), xy(e.GetPosition())
            if row == "A":                              # between the pads of row c
                rows = [(x + 1.27, y - 5.08 - 1.1), (x + 1.27, y - 5.08 + 1.3)]
            else:                                       # between the pads of row A
                rows = [(x0 - 1.25, y0 + 3.5), (x0 - 1.25, y0 + 5.9)]
            way = [s.GetPosition(), *(pt(*q) for q in rows), e.GetPosition()]
            wide.extend(track(board, a, b, 0.25, layer, s.GetNet()) for a, b in zip(way, way[1:]))

    holes = [(xy(p.GetPosition()), un(p.GetDrillSize().x) / 2) for p in f.Pads() if not p.GetNumber()]
    lands = [(xy(p.GetPosition()), un(max(p.GetSize().x, p.GetSize().y)) / 2, p.GetNetname()) for p in [*pads.values(), *jp.Pads(), *extra]]
    own = {t.m_Uuid.AsString() for t in wide}
    gone = []
    for t in list(board.GetTracks()):
        if t.m_Uuid.AsString() in own:
            continue
        bad = any(near(c, t, r + 0.3) for c, r in holes)
        bad = bad or any(t.GetNetname() != n and near(c, t, r + CLEAR) for c, r, n in lands)
        for w in wide:
            if not bad and t.GetNetname() != w.GetNetname() and (t.Type() == P.PCB_VIA_T or t.GetLayer() == w.GetLayer()):
                a, b = xy(w.GetStart()), xy(w.GetEnd())
                steps = int(math.dist(a, b) / 0.05) + 1
                bad = any(near((a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps), t, un(w.GetWidth()) / 2 + CLEAR)
                          for k in range(steps + 1))
        if bad:
            gone.append(t)
    names = sorted({t.GetNetname() for t in gone})
    for t in gone:
        board.Delete(t)
    print(f"X11 placed, JP104 moved, {len(gone)} tracks and vias removed: {' '.join(names)}")
    P.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(dst)


if __name__ == "__main__":
    main()
