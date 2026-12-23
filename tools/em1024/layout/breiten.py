"""breiten.py IN OUT [MAX]: make the supply tracks as wide as the room allows (0.2 mm clearance kept), piece by piece."""
import sys, math, collections, pcbnew as P
src, dst = sys.argv[1:3]; MAX = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0; mm, un = P.FromMM, P.ToMM
b = P.LoadBoard(src); NETS = {"+5V", "GND", "IDE5V", "IDE12V", "P12V"}; CELL = 5.0
D = round(un(b.GetBoardEdgesBoundingBox().GetBottom()) - 0.05, 1); W = 215.0
def seg(p, q, a, c):                                    # distance of two segments
    def d(x, y, s, t):
        vx, vy = t[0] - s[0], t[1] - s[1]; l = vx * vx + vy * vy; u = max(0, min(1, ((x - s[0]) * vx + (y - s[1]) * vy) / l)) if l else 0
        return math.hypot(x - s[0] - u * vx, y - s[1] - u * vy)
    o = lambda s, t, u: (t[0] - s[0]) * (u[1] - s[1]) - (t[1] - s[1]) * (u[0] - s[0])
    if o(p, q, a) * o(p, q, c) < 0 and o(a, c, p) * o(a, c, q) < 0: return 0.0
    return min(d(*p, a, c), d(*q, a, c), d(*a, p, q), d(*c, p, q))
xy = lambda v: (un(v.x), un(v.y)); grid = collections.defaultdict(list); obj = []
def add(o):                                             # [net, layers, a, b, radius]
    obj.append(o); r = o[4] + MAX / 2 + 0.3
    for i in range(int((min(o[2][0], o[3][0]) - r) // CELL), int((max(o[2][0], o[3][0]) + r) // CELL) + 1):
        for j in range(int((min(o[2][1], o[3][1]) - r) // CELL), int((max(o[2][1], o[3][1]) + r) // CELL) + 1): grid[i, j].append(o)
for f in b.GetFootprints():
    for p in f.Pads():
        q = xy(p.GetPosition()); a, w = xy(p.GetSize()); npth = p.GetAttribute() == P.PAD_ATTRIB_NPTH; r = min(a, w) / 2; t = p.GetOrientation().AsRadians()
        dx, dy = (a / 2 - r, 0) if a >= w else (0, w / 2 - r); ux, uy = dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t)
        if p.GetShape() not in (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL): r *= 1.415
        add([None if npth else p.GetNetname() or None, 3, (q[0] - ux, q[1] - uy), (q[0] + ux, q[1] + uy), r + (0.05 if npth else 0)])
todo, before = [], collections.defaultdict(float)
for t in list(b.GetTracks()):
    n = t.GetNetname()
    if t.Type() == P.PCB_VIA_T: add([n, 3, xy(t.GetPosition()), xy(t.GetPosition()), un(t.GetWidth(P.F_Cu)) / 2]); continue
    lay = 1 if t.GetLayer() == P.F_Cu else 2
    if n not in NETS: add([n, lay, xy(t.GetStart()), xy(t.GetEnd()), un(t.GetWidth()) / 2]); continue
    s, e, l, w = t.GetStart(), t.GetEnd(), un(t.GetLength()), un(t.GetWidth()); k = max(1, math.ceil(l / 1.5)); pts = [P.VECTOR2I(int(s.x + (e.x - s.x) * i / k), int(s.y + (e.y - s.y) * i / k)) for i in range(k + 1)]
    for p, q in zip(pts, pts[1:]):
        x = P.PCB_TRACK(b); x.SetStart(p); x.SetEnd(q); x.SetLayer(t.GetLayer()); x.SetNet(t.GetNet()); x.SetWidth(t.GetWidth()); b.Add(x)
        o = [n, lay, xy(p), xy(q), w / 2]; add(o); todo.append((x, o))
    b.Delete(t)
def room(o):
    p, q = o[2], o[3]; m = MAX / 2
    for x, y in (p, q): m = min(m, x - 4.02, W - 4.02 - x, y - 0.52, D - 0.52 - y, max(96.88 - x, x - 118.12, D - 11.12 - y))
    seen = set()
    for i in range(int(min(p[0], q[0]) // CELL), int(max(p[0], q[0]) // CELL) + 1):
        for j in range(int(min(p[1], q[1]) // CELL), int(max(p[1], q[1]) // CELL) + 1):
            for c in grid[i, j]:
                if c[0] == o[0] and c[0] is not None or not c[1] & o[1] or id(c) in seen: continue
                seen.add(id(c)); m = min(m, seg(p, q, c[2], c[3]) - c[4] - 0.21)
    return m
for step in (0.4, 0.5, 0.75, MAX / 2):                  # all grow together, so that no net takes the room of its neighbour
    for x, o in todo:
        r = math.floor(min(step, room(o)) * 200) / 200
        if r > o[4]: o[4] = r; x.SetWidth(mm(2 * r))
hist = collections.defaultdict(lambda: collections.Counter())
for x, o in todo:
    w = 2 * o[4]; hist[o[0]]["<0.6" if w < .59 else "0.6-0.8" if w < .8 else "0.8-1.2" if w < 1.2 else "1.2-2" if w < 1.99 else "2.0"] += un(x.GetLength())
for n, h in hist.items(): s = sum(h.values()); print(n, f"{s:.0f} mm:", ", ".join(f"{k} {100 * h[k] / s:.0f} %" for k in ("<0.6", "0.6-0.8", "0.8-1.2", "1.2-2", "2.0") if h[k]))
P.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(dst)
