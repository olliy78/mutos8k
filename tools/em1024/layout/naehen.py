"""naehen.py IN OUT [front=NET] [pitch=MM]: optional +5V fill on the front; stitch the fills of one net on both layers (and fill to tracks of the net) with vias."""
import sys, math, numpy as np, pcbnew as P
from PIL import Image, ImageDraw
from scipy import ndimage as nd
src, dst = sys.argv[1:3]; opt = dict(a.split("=") for a in sys.argv[3:]); PITCH = float(opt.get("pitch", 5)); mm, un = P.FromMM, P.ToMM; H = 0.1
b = P.LoadBoard(src); zs = [z for z in b.Zones() if not z.GetIsRuleArea()]; print("zones", [(z.GetNetname(), [b.GetLayerName(l) for l in z.GetLayerSet().Seq()]) for z in zs])
if "front" in opt:
    for z in zs:
        if z.IsOnLayer(P.F_Cu): z.SetNet(b.FindNet(opt["front"]))
for z in zs: z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_NEVER)
P.ZONE_FILLER(b).Fill(b.Zones()); bb = b.GetBoardEdgesBoundingBox(); nx, ny = int(un(bb.GetRight()) / H) + 2, int(un(bb.GetBottom()) / H) + 2; xy = lambda v: (un(v.x), un(v.y)); total = 0
def solid(net, lay, tracks):
    im = Image.new("L", (nx, ny)); d = ImageDraw.Draw(im)
    for z in zs:
        if z.GetNetname() == net and z.IsOnLayer(lay):
            s = z.GetFilledPolysList(lay)
            for i in range(s.OutlineCount()):
                o = s.Outline(i); d.polygon([(un(o.CPoint(j).x) / H, un(o.CPoint(j).y) / H) for j in range(o.PointCount())], fill=1)
                for h in range(s.HoleCount(i)): q = s.Hole(i, h); d.polygon([(un(q.CPoint(j).x) / H, un(q.CPoint(j).y) / H) for j in range(q.PointCount())], fill=0)
    if tracks:
        for t in b.GetTracks():
            if t.GetNetname() == net and t.Type() != P.PCB_VIA_T and t.GetLayer() == lay: a, c = xy(t.GetStart()), xy(t.GetEnd()); d.line([a[0] / H, a[1] / H, c[0] / H, c[1] / H], fill=1, width=max(1, int(un(t.GetWidth()) / H) - 1))
    return np.asarray(im) > 0
for net in sorted({z.GetNetname() for z in zs}):
    m = [solid(net, l, True) for l in (P.F_Cu, P.B_Cu)]; ok = np.minimum(nd.distance_transform_edt(m[0]), nd.distance_transform_edt(m[1])) * H >= 0.44
    keep = np.ones((ny, nx), bool)
    for f in b.GetFootprints():
        for p in f.Pads(): q = xy(p.GetPosition()); keep[int(q[1] / H), int(q[0] / H)] = False if max(un(p.GetSize().x), un(p.GetSize().y)) < 3 else True
    ok &= nd.distance_transform_edt(keep) * H >= 1.25; via = np.ones((ny, nx), bool)
    for t in b.GetTracks():
        if t.Type() == P.PCB_VIA_T: q = xy(t.GetPosition()); via[int(q[1] / H), int(q[0] / H)] = False
    ok &= nd.distance_transform_edt(via) * H >= 1.0; lf, _ = nd.label(m[0]); lb, _ = nd.label(m[1]); n = 0; free = ok.copy(); yy, xx = np.ogrid[:ny, :nx]
    def put(j, i, r):
        global total
        v = P.PCB_VIA(b); v.SetPosition(P.VECTOR2I(mm(round(float(i) * H, 3)), mm(round(float(j) * H, 3)))); v.SetWidth(P.F_Cu, mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(b.FindNet(net)); b.Add(v); total += 1
        k = int(r / H); s = (slice(max(0, j - k), j + k + 1), slice(max(0, i - k), i + k + 1)); free[s] &= (yy[s[0]] - j) ** 2 + (xx[:, s[1]] - i) ** 2 > k * k
    pairs = {}
    for j, i in zip(*np.nonzero(ok)): pairs.setdefault((lf[j, i], lb[j, i]), []).append((j, i))
    up = {}                                             # only areas that end up at a real track of the net are worth a via
    def find(a):
        while up.setdefault(a, a) != a: a = up[a]
        return a
    big = [np.bincount(l.ravel()) * H * H >= float(opt.get("area", 3)) for l in (lf, lb)]; pairs = {k: v for k, v in pairs.items() if big[0][k[0]] and big[1][k[1]]}
    for k in pairs: up[find((0, k[0]))] = find((1, k[1]))
    real = set()
    for t in b.GetTracks():
        if t.GetNetname() == net and t.Type() != P.PCB_VIA_T: q = xy(t.GetStart()); s = t.GetLayer() != P.F_Cu; real.add(find((int(s), (lb if s else lf)[int(q[1] / H), int(q[0] / H)])))
    pairs = {k: v for k, v in pairs.items() if find((0, k[0])) in real}; use = np.zeros_like(ok)
    for v in pairs.values(): a = np.array(v); use[a[:, 0], a[:, 1]] = True
    ok &= use; free &= use
    for ps in sorted(pairs.values(), key=len):          # at least one via for every pair of areas lying above each other
        c = [q for q in ps if free[q]]; 
        if c: put(*c[len(c) // 2], 1.0); n += 1
    k = int(PITCH / H)
    for j0 in range(0, ny, k):
        for i0 in range(0, nx, k):
            c = np.argwhere(free[j0:j0 + k, i0:i0 + k])
            if len(c): q = c[np.argmin(((c - k / 2) ** 2).sum(1))]; put(j0 + int(q[0]), i0 + int(q[1]), PITCH * .6); n += 1
    print(net, "vias", n, "area pairs", len(pairs))
for z in zs: z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
P.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(dst)
