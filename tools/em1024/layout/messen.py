"""messen.py BOARD [C702.2-U102.12 ...]: DC drop of +5V/GND from the bus connector to every IC, and the copper path from each block capacitor to its IC (filled zones included).
Further arguments are wire bridges between two solder joints of the same net, to try them out."""
import sys, math, collections, numpy as np, pcbnew as P, scipy.sparse as sp, scipy.sparse.linalg as sl, scipy.sparse.csgraph as cg
from PIL import Image, ImageDraw
import pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import netzliste, bestueckung as B  # noqa: E402
from strom import cur  # noqa: E402
b = P.LoadBoard(sys.argv[1]); un = P.ToMM; H = 0.25; SS = 4; RS = 0.5e-3; RVIA = 1e-3; nb = netzliste.bau(); caps = B.abblock(nb)
bb = b.GetBoardEdgesBoundingBox(); W, D = un(bb.GetRight()), un(bb.GetBottom()); nx, ny = int(W / H) + 2, int(D / H) + 2; K = SS / H
xy = lambda v: (un(v.x), un(v.y)); cell = lambda p: (min(ny - 1, max(0, int(p[1] / H))), min(nx - 1, max(0, int(p[0] / H))))
def analyse(net):
    out = []
    cov = []
    for lay in (P.F_Cu, P.B_Cu):
        im = Image.new("L", (nx * SS, ny * SS)); d = ImageDraw.Draw(im); disc = lambda p, r: d.ellipse([(p[0] - r) * K, (p[1] - r) * K, (p[0] + r) * K, (p[1] + r) * K], fill=1)
        for z in b.Zones():
            if z.GetNetname() == net and not z.GetIsRuleArea() and z.IsOnLayer(lay):
                s = z.GetFilledPolysList(lay)
                for i in range(s.OutlineCount()):
                    o = s.Outline(i); d.polygon([(un(o.CPoint(j).x) * K, un(o.CPoint(j).y) * K) for j in range(o.PointCount())], fill=1)
                    for h in range(s.HoleCount(i)): o2 = s.Hole(i, h); d.polygon([(un(o2.CPoint(j).x) * K, un(o2.CPoint(j).y) * K) for j in range(o2.PointCount())], fill=0)
        for t in b.GetTracks():
            if t.GetNetname() != net: continue
            if t.Type() == P.PCB_VIA_T: disc(xy(t.GetPosition()), un(t.GetWidth(lay)) / 2); continue
            if t.GetLayer() != lay: continue
            a, c, r = xy(t.GetStart()), xy(t.GetEnd()), un(t.GetWidth()) / 2; l = math.dist(a, c) or 1; ux, uy = (c[1] - a[1]) / l * r, -(c[0] - a[0]) / l * r
            d.polygon([((a[0] + ux) * K, (a[1] + uy) * K), ((c[0] + ux) * K, (c[1] + uy) * K), ((c[0] - ux) * K, (c[1] - uy) * K), ((a[0] - ux) * K, (a[1] - uy) * K)], fill=1); disc(a, r); disc(c, r)
        for f in b.GetFootprints():
            for p in f.Pads():
                if p.GetNetname() == net and p.IsOnLayer(lay): disc(xy(p.GetPosition()), un(min(p.GetSize())) / 2)
        cov.append(np.asarray(im, dtype=float).reshape(ny, SS, nx, SS).mean((1, 3)))
    cov = np.stack(cov); idx = np.arange(cov.size).reshape(cov.shape); I, J, G, L = [], [], [], []
    for a, c, ca, cc in ((idx[:, :, :-1], idx[:, :, 1:], cov[:, :, :-1], cov[:, :, 1:]), (idx[:, :-1], idx[:, 1:], cov[:, :-1], cov[:, 1:])):
        m = (ca > 0.2) & (cc > 0.2); I.append(a[m]); J.append(c[m]); g = 2 / (1 / ca[m] + 1 / cc[m]) / RS; G.append(g); L.append(np.full(m.sum(), H))
    for dy, dx in ((1, 1), (1, -1)):                    # diagonals only for the length, not for the resistance
        s0 = (slice(None), slice(0, -1), slice(0, -1) if dx > 0 else slice(1, None)); s1 = (slice(None), slice(1, None), slice(1, None) if dx > 0 else slice(0, -1))
        m = (cov[s0] > 0.2) & (cov[s1] > 0.2); I.append(idx[s0][m]); J.append(idx[s1][m]); G.append(np.zeros(m.sum())); L.append(np.full(m.sum(), H * 2 ** .5))
    th = [cell(xy(t.GetPosition())) for t in b.GetTracks() if t.Type() == P.PCB_VIA_T and t.GetNetname() == net]; pads = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == net: q = cell(xy(p.GetPosition())); th.append(q); pads[f.GetReference(), p.GetNumber()] = (q, xy(p.GetPosition()))
    I.append(np.array([idx[0][q] for q in th])); J.append(np.array([idx[1][q] for q in th])); G.append(np.full(len(th), 1 / RVIA)); L.append(np.full(len(th), 0.01))
    for ends in (*([(w, "1"), (w, "2")] for w in ("W401", "W402", "W403")), *([tuple(e.split(".")) for e in w.split("-")] for w in sys.argv[2:])):     # wire bridges: 0.5 mm2 copper, 0.035 mOhm/mm
        if not all(e in pads for e in ends): continue
        w = [pads[e] for e in ends]; wl = math.dist(w[0][1], w[1][1]); I.append(np.array([idx[0][w[0][0]]])); J.append(np.array([idx[0][w[1][0]]])); G.append(np.array([1 / (wl * 35e-6 + 1e-3)])); L.append(np.array([wl]))
    I, J, G, L = map(np.concatenate, (I, J, G, L)); N = cov.size
    src = [idx[0][q] for (r, n), (q, _) in pads.items() if r == "X1"]; load = {}
    for (r, n), (q, _) in pads.items():
        if r[0] == "U" or r[0] == "F" and net == "+5V": load.setdefault(r, []).append(idx[0][q])
    A = sp.coo_matrix((np.r_[G, G], (np.r_[I, J], np.r_[J, I])), (N, N)).tocsr(); nc, lab = cg.connected_components(A); ok = lab == lab[src[0]]
    rhs = np.zeros(N)
    for r, qs in load.items():
        for q in qs: rhs[q] += cur(nb, r) / len(qs)
    M = sp.diags(np.asarray(A.sum(1)).ravel()) - A; fix = np.zeros(N, bool); fix[src] = True; fr = np.flatnonzero(ok & ~fix)
    v = np.zeros(N); v[fr] = sl.spsolve(M[fr][:, fr].tocsc(), rhs[fr]); bad = [r for r, qs in load.items() if any(not ok[q] for q in qs)]
    drop = {r: 1000 * max(v[q] for q in qs) for r, qs in load.items()}
    out.append(' '.join(map(str, (net, "X1 pins", len(src), "nodes", len(fr), "unconnected", bad, "total A", round(rhs.sum(), 2))))); out.append("  drop mV: " + ", ".join(f"{r} {x:.0f}" for r, x in sorted(drop.items(), key=lambda t: -t[1])[:14]))
    LG = sp.coo_matrix((np.r_[L, L], (np.r_[I, J], np.r_[J, I])), (N, N)).tocsr(); way = {}
    for u, cs in caps.items():
        us = [v for (a, n), v in pads.items() if a == u]
        for c in cs:
            cp = next(v for (a, n), v in pads.items() if a == c); ds = cg.dijkstra(LG, indices=idx[0][cp[0]], limit=150)
            way[u, c] = [min(math.dist(k[1], cp[1]) for k in us), min(ds[idx[0][k[0]]] for k in us)]
    return out, way, drop
import multiprocessing as mp
with mp.get_context('fork').Pool(2) as pool: res = dict(zip(("+5V", "GND"), pool.map(analyse, ("+5V", "GND"))))
for r in res.values(): print(*r[0], sep='\n')
rows = [(*k, *res['+5V'][1][k], *res['GND'][1][k]) for k in res['GND'][1]]
for k, n in ((3, "+5V"), (5, "GND")): v = sorted(r[k] for r in rows); print(f"cap->pin {n}: median {v[len(v)//2]:.0f} max {v[-1]:.0f} mm, over 25 mm: {sum(x > 25 for x in v)} of {len(v)}")
print("worst (sum):", "; ".join(f"{r[0]}-{r[1]} 5V {r[2]:.0f}/{r[3]:.0f} GND {r[4]:.0f}/{r[5]:.0f}" for r in sorted(rows, key=lambda r: -r[3] - r[5])[:20]))
print("types", collections.Counter((nb.parts[r].typ.name, cur(nb, r)) for r in res["GND"][2]))
