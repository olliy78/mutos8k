"""draht.py IN OUT [W401 ...]: wire bridges on the solder side, all or the named ones.  Each gets two pads with holes; finds the free places next to both ends."""
import sys, math, pcbnew as P
# net, joint at one end, joint at the other, pad diameter, fixed place (x, y, layer) of the first pad where nothing is free: signals there are cut, luecken.py closes them again.
# W401: U8001 to its blocking capacitors; W402, W403: the longest ground ways from a blocking capacitor to its IC
WIRES = {"W401": ("+5V", ("U401", "11"), ("C746", "1"), 2.0, None), "W402": ("GND", ("C702", "2"), ("U102", "12"), 1.8, (56.71, 80.25, 1)),
         "W403": ("GND", ("C720", "2"), ("U303", "16"), 1.8, None)}
b = P.LoadBoard(sys.argv[1]); mm, un = P.FromMM, P.ToMM; xy = lambda v: (un(v.x), un(v.y)); V = lambda p: P.VECTOR2I(mm(float(p[0])), mm(float(p[1]))); DR = 1.0
def seg(p, q, a, c):
    def d(x, y, s, t):
        vx, vy = t[0] - s[0], t[1] - s[1]; l = vx * vx + vy * vy; u = max(0, min(1, ((x - s[0]) * vx + (y - s[1]) * vy) / l)) if l else 0
        return math.hypot(x - s[0] - u * vx, y - s[1] - u * vy)
    o = lambda s, t, u: (t[0] - s[0]) * (u[1] - s[1]) - (t[1] - s[1]) * (u[0] - s[0])
    if o(p, q, a) * o(p, q, c) < 0 and o(a, c, p) * o(a, c, q) < 0: return 0.0
    return min(d(*p, a, c), d(*q, a, c), d(*a, p, q), d(*c, p, q))
def place(end, other):
    foe, holes = [o for o in FOE if seg(end, end, o[1], o[2]) < 10], [h for h in HOLES if math.dist(h[0], end) < 10]
    best = None
    for i in range(-60, 61):
        for j in range(-60, 61):
            p = (round(end[0] + i * .1, 2), round(end[1] + j * .1, 2)); l = math.dist(p, end)
            if not 1.9 <= l <= 6 or any(math.dist(p, q) < r + DR / 2 + .3 for q, r in holes) or any(seg(p, p, a, c) < r + PAD / 2 + .21 for _, a, c, r in foe): continue
            for lay in (1, 2):
                room = min([2.0] + [2 * (seg(p, end, a, c) - r - .21) for m, a, c, r in foe if m & lay])
                if room >= .8:
                    s = l / room + .1 * math.dist(p, other)
                    if best is None or s < best[0]: best = (s, p, lay, math.floor(room * 20) / 20)
    return best
for ref in sys.argv[3:] or WIRES:
    name, start, end, PAD, fixed = WIRES[ref]; NET = b.FindNet(name)
    if fixed:
        e = next(p.GetPosition() for p in b.FindFootprintByReference(start[0]).Pads() if p.GetNumber() == start[1]); q = V(fixed); way = P.SEG(e, q); cut = set()
        for t in list(b.GetTracks()):
            via = t.Type() == P.PCB_VIA_T; r = un(t.GetWidth(P.F_Cu) if via else t.GetWidth()) / 2; s = P.SEG(t.GetStart(), t.GetEnd())
            if t.GetNetname() == name: hit = via and un(s.Distance(q)) < un(t.GetDrillValue()) / 2 + DR / 2 + .3
            else: hit = un(s.Distance(q)) < r + PAD / 2 + .21 or (via or t.GetLayer() == (P.F_Cu if fixed[2] == 1 else P.B_Cu)) and un(s.Distance(way)) < r + .3 + .21
            if hit: cut.add(t.GetNetname()); b.Delete(t)
        print(ref, "cut", *sorted(cut))
    foe, holes, pads = [], [], {}
    for f in b.GetFootprints():
        for p in f.Pads():
            q = xy(p.GetPosition()); r = un(max(p.GetSize().x, p.GetSize().y)) / 2 * (1 if p.GetShape() in (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL) else 1.415); holes.append((q, un(p.GetDrillSize().x) / 2)); pads[f.GetReference(), p.GetNumber()] = q
            if p.GetNetname() != name: foe.append((3, q, q, r))
    for t in b.GetTracks():
        if t.Type() == P.PCB_VIA_T: q = xy(t.GetPosition()); holes.append((q, un(t.GetDrillValue()) / 2)); foe += [(3, q, q, un(t.GetWidth(P.F_Cu)) / 2)] if t.GetNetname() != name else []
        elif t.GetNetname() != name: foe.append((1 if t.GetLayer() == P.F_Cu else 2, xy(t.GetStart()), xy(t.GetEnd()), un(t.GetWidth()) / 2))
    FOE, HOLES = foe, holes; A, C = pads[start], pads[end]; ends = [(A, (0, fixed[:2], fixed[2], .6) if fixed else place(A, C)), (C, place(C, A))]; print(ref, ends)
    if not all(e[1] for e in ends): sys.exit(f"{ref}: no room")
    f = P.FOOTPRINT(b); f.SetReference(ref); f.SetValue("wire bridge, insulated 0.5 mm2, solder side"); f.SetPosition(V(ends[0][1][1])); f.SetAttributes(P.FP_THROUGH_HOLE | P.FP_BOARD_ONLY | P.FP_EXCLUDE_FROM_BOM); f.Value().SetVisible(False); b.Add(f)
    f.Reference().SetLayer(P.B_SilkS); f.Reference().SetMirrored(True); f.Reference().SetPosition(V([(ends[0][1][1][k] + ends[1][1][1][k]) / 2 - k * 1.2 for k in (0, 1)]))
    for n, (e, (_, p, lay, w)) in enumerate(ends, 1):
        d = P.PAD(f); d.SetNumber(str(n)); d.SetAttribute(P.PAD_ATTRIB_PTH); d.SetShape(P.PAD_SHAPE_CIRCLE); d.SetSize(P.VECTOR2I(mm(PAD), mm(PAD))); d.SetDrillSize(P.VECTOR2I(mm(DR), mm(DR))); d.SetLayerSet(P.PAD.PTHMask()); d.SetPosition(V(p)); d.SetNet(NET); d.SetLocalZoneConnection(P.ZONE_CONNECTION_FULL); f.Add(d)
        t = P.PCB_TRACK(b); t.SetStart(V(e)); t.SetEnd(V(p)); t.SetWidth(mm(w)); t.SetLayer(P.F_Cu if lay == 1 else P.B_Cu); t.SetNet(NET); b.Add(t)
    s = P.PCB_SHAPE(f, P.SHAPE_T_SEGMENT); a, c = ends[0][1][1], ends[1][1][1]; l = math.dist(a, c); u = [(c[k] - a[k]) / l * 1.3 for k in (0, 1)]; s.SetStart(V((a[0] + u[0], a[1] + u[1]))); s.SetEnd(V((c[0] - u[0], c[1] - u[1]))); s.SetLayer(P.B_SilkS); s.SetWidth(mm(.2)); f.Add(s); print(f"wire {l:.1f} mm")
P.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(sys.argv[2])
