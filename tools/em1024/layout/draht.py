"""draht.py IN OUT: wire bridge W401 (+5V, solder side) from pin 11 of the U8001 to its blocking capacitors.  Finds the free places next to both ends."""
import sys, math, pcbnew as P
b = P.LoadBoard(sys.argv[1]); mm, un = P.FromMM, P.ToMM; NET = b.FindNet("+5V"); xy = lambda v: (un(v.x), un(v.y)); V = lambda p: P.VECTOR2I(mm(float(p[0])), mm(float(p[1]))); PAD, DR = 2.0, 1.0
def seg(p, q, a, c):
    def d(x, y, s, t):
        vx, vy = t[0] - s[0], t[1] - s[1]; l = vx * vx + vy * vy; u = max(0, min(1, ((x - s[0]) * vx + (y - s[1]) * vy) / l)) if l else 0
        return math.hypot(x - s[0] - u * vx, y - s[1] - u * vy)
    o = lambda s, t, u: (t[0] - s[0]) * (u[1] - s[1]) - (t[1] - s[1]) * (u[0] - s[0])
    if o(p, q, a) * o(p, q, c) < 0 and o(a, c, p) * o(a, c, q) < 0: return 0.0
    return min(d(*p, a, c), d(*q, a, c), d(*a, p, q), d(*c, p, q))
foe, holes, pads = [], [], {}
for f in b.GetFootprints():
    for p in f.Pads():
        q = xy(p.GetPosition()); r = un(max(p.GetSize().x, p.GetSize().y)) / 2 * (1 if p.GetShape() in (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL) else 1.415); holes.append((q, un(p.GetDrillSize().x) / 2)); pads[f.GetReference(), p.GetNumber()] = q
        if p.GetNetname() != "+5V": foe.append((3, q, q, r))
for t in b.GetTracks():
    if t.Type() == P.PCB_VIA_T: q = xy(t.GetPosition()); holes.append((q, un(t.GetDrillValue()) / 2)); foe += [(3, q, q, un(t.GetWidth(P.F_Cu)) / 2)] if t.GetNetname() != "+5V" else []
    elif t.GetNetname() != "+5V": foe.append((1 if t.GetLayer() == P.F_Cu else 2, xy(t.GetStart()), xy(t.GetEnd()), un(t.GetWidth()) / 2))
def place(end, other):
    foe, holes = [o for o in FOE if seg(end, end, o[1], o[2]) < 10], [h for h in HOLES if math.dist(h[0], end) < 10]
    best = None
    for i in range(-40, 41):
        for j in range(-40, 41):
            p = (round(end[0] + i * .1, 2), round(end[1] + j * .1, 2)); l = math.dist(p, end)
            if not 1.9 <= l <= 5 or any(math.dist(p, q) < r + DR / 2 + .5 for q, r in holes) or any(seg(p, p, a, c) < r + PAD / 2 + .21 for _, a, c, r in foe): continue
            for lay in (1, 2):
                room = min([2.0] + [2 * (seg(p, end, a, c) - r - .21) for m, a, c, r in foe if m & lay])
                if room >= .8:
                    s = l / room + .1 * math.dist(p, other)
                    if best is None or s < best[0]: best = (s, p, lay, math.floor(room * 20) / 20)
    return best
FOE, HOLES = foe, holes; A, C = pads["U401", "11"], pads["C746", "1"]; ends = [(A, place(A, C)), (C, place(C, A))]; print(ends)
if not all(e[1] for e in ends): sys.exit("no room")
f = P.FOOTPRINT(b); f.SetReference("W401"); f.SetValue("wire bridge, insulated 0.5 mm2, solder side"); f.SetPosition(V(ends[0][1][1])); f.SetAttributes(P.FP_THROUGH_HOLE | P.FP_BOARD_ONLY | P.FP_EXCLUDE_FROM_BOM); f.Value().SetVisible(False); b.Add(f)
f.Reference().SetLayer(P.B_SilkS); f.Reference().SetMirrored(True); f.Reference().SetPosition(V([(ends[0][1][1][k] + ends[1][1][1][k]) / 2 - k * 1.2 for k in (0, 1)]))
for n, (e, (_, p, lay, w)) in enumerate(ends, 1):
    d = P.PAD(f); d.SetNumber(str(n)); d.SetAttribute(P.PAD_ATTRIB_PTH); d.SetShape(P.PAD_SHAPE_CIRCLE); d.SetSize(P.VECTOR2I(mm(PAD), mm(PAD))); d.SetDrillSize(P.VECTOR2I(mm(DR), mm(DR))); d.SetLayerSet(P.PAD.PTHMask()); d.SetPosition(V(p)); d.SetNet(NET); d.SetLocalZoneConnection(P.ZONE_CONNECTION_FULL); f.Add(d)
    t = P.PCB_TRACK(b); t.SetStart(V(e)); t.SetEnd(V(p)); t.SetWidth(mm(w)); t.SetLayer(P.F_Cu if lay == 1 else P.B_Cu); t.SetNet(NET); b.Add(t)
s = P.PCB_SHAPE(f, P.SHAPE_T_SEGMENT); a, c = ends[0][1][1], ends[1][1][1]; l = math.dist(a, c); u = [(c[k] - a[k]) / l * 1.3 for k in (0, 1)]; s.SetStart(V((a[0] + u[0], a[1] + u[1]))); s.SetEnd(V((c[0] - u[0], c[1] - u[1]))); s.SetLayer(P.B_SilkS); s.SetWidth(mm(.2)); f.Add(s); print(f"wire {l:.1f} mm")
P.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(sys.argv[2])
