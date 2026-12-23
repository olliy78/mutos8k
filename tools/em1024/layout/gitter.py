"""gitter.py IN OUT [N [WIDTH]]: close the +5V tree to a mesh.  Adds the N connections that take most out of the voltage drop, each as wide as the room allows.
Then looks for a short way from a blocking capacitor to its IC (at least WIDTH mm) where the detour is longer than 30 mm."""
import sys, math, time, numpy as np, pcbnew as P, scipy.sparse as sp, scipy.sparse.linalg as sl, scipy.sparse.csgraph as cg
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
from PIL import Image, ImageDraw
from scipy import ndimage as nd
import pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import netzliste, bestueckung as B  # noqa: E402
from strom import cur  # noqa: E402
src, dst = sys.argv[1:3]; NMAX = int(sys.argv[3]) if len(sys.argv) > 3 else 15; NET = "+5V"; H = 0.2; SS = 2; K = SS / H; RS = 0.5e-3; MINW = .6; mm, un = P.FromMM, P.ToMM
b = P.LoadBoard(src); nb = netzliste.bau(); bb = b.GetBoardEdgesBoundingBox(); W, D = 215.0, round(un(bb.GetBottom()) - 0.05, 1); nx, ny = int(W / H) + 1, int(D / H) + 1; xy = lambda v: (un(v.x), un(v.y))
class Img:
    def __init__(s): s.im = Image.new("L", (nx * SS, ny * SS)); s.d = ImageDraw.Draw(s.im)
    def disc(s, p, r): s.d.ellipse([(p[0] - r) * K, (p[1] - r) * K, (p[0] + r) * K, (p[1] + r) * K], fill=1)
    def cap(s, a, c, r):
        l = math.dist(a, c)
        if l: ux, uy = (c[1] - a[1]) / l * r, -(c[0] - a[0]) / l * r; s.d.polygon([((x + i * ux) * K, (y + i * uy) * K) for (x, y), i in ((a, 1), (c, 1), (c, -1), (a, -1))], fill=1)
        s.disc(a, r); s.disc(c, r)
    def box(s, x0, y0, x1, y1): s.d.rectangle([x0 * K, y0 * K, x1 * K, y1 * K], fill=1)
own, foe = [Img(), Img()], [Img(), Img()]; holes = Img(); th, src_c, load = [], [], {}; cell = lambda p: (int(p[1] / H), int(p[0] / H))
for f in b.GetFootprints():
    for p in f.Pads():
        q = xy(p.GetPosition()); a, w = xy(p.GetSize()); r = min(a, w) / 2; t = p.GetOrientation().AsRadians(); dx, dy = (a / 2 - r, 0) if a >= w else (0, w / 2 - r); u = dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t)
        mine = p.GetNetname() == NET and p.GetAttribute() != P.PAD_ATTRIB_NPTH; holes.disc(q, un(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2)
        r2 = r if mine or p.GetShape() in (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL) else r * 1.415
        for l in (0, 1): (own if mine else foe)[l].cap((q[0] - u[0], q[1] - u[1]), (q[0] + u[0], q[1] + u[1]), r2 + (0 if mine else 0.05))
        if mine:
            th.append(cell(q)); R = f.GetReference()
            if R == "X1": src_c.append(cell(q))
            if R[0] in "UF": load.setdefault(R, []).append(cell(q))
for t in b.GetTracks():
    mine = t.GetNetname() == NET; g = own if mine else foe
    if t.Type() == P.PCB_VIA_T:
        q = xy(t.GetPosition()); holes.disc(q, un(t.GetDrillValue()) / 2); [g[l].disc(q, un(t.GetWidth(P.F_Cu)) / 2 + (0 if mine else .05)) for l in (0, 1)]; th += [cell(q)] if mine else []; continue
    g[t.GetLayer() != P.F_Cu].cap(xy(t.GetStart()), xy(t.GetEnd()), un(t.GetWidth()) / 2 + (0 if mine else .05))
for g in foe: [g.box(*z) for z in ((0, 0, 3.8, D), (211.2, 0, W, D), (0, 0, W, .3), (0, D - .3, W, D), (97.2, D - 10.8, 117.8, D))]
E = [nd.distance_transform_edt(np.asarray(g.im) == 0)[::SS, ::SS] / K - 0.07 for g in foe]; hd = nd.distance_transform_edt(np.asarray(holes.im) == 0)[::SS, ::SS] / K
half = np.stack([np.minimum(e - 0.2, 1.0) for e in E]); go = half >= 0.3; viaok = (np.minimum(*E) >= 0.6) & (hd >= 0.5); N = 2 * nx * ny; idx = np.arange(N).reshape(2, ny, nx); wid = np.where(go, 2 * half, 0.0)
def coarse(): return np.stack([np.asarray(g.im, dtype=float).reshape(ny, SS, nx, SS).mean((1, 3)) for g in own])
def solve():
    cov = coarse(); I, J, G = [], [], []
    for a, c, ca, cc in ((idx[:, :, :-1], idx[:, :, 1:], cov[:, :, :-1], cov[:, :, 1:]), (idx[:, :-1], idx[:, 1:], cov[:, :-1], cov[:, 1:])):
        m = (ca > .2) & (cc > .2); I.append(a[m]); J.append(c[m]); G.append(2 / (1 / ca[m] + 1 / cc[m]) / RS)
    I.append(np.array([idx[0][q] for q in th])); J.append(np.array([idx[1][q] for q in th])); G.append(np.full(len(th), 1e3)); I, J, G = map(np.concatenate, (I, J, G))
    A = sp.coo_matrix((np.r_[G, G], (np.r_[I, J], np.r_[J, I])), (N, N)).tocsr(); _, lab = cg.connected_components(A); s = [idx[0][q] for q in src_c]; ok = lab == lab[s[0]]; rhs = np.zeros(N)
    for r, qs in load.items():
        for q in qs: rhs[idx[0][q]] += cur(nb, r) / len(qs)
    fix = np.zeros(N, bool); fix[s] = True; fr = np.flatnonzero(ok & ~fix); M = sp.diags(np.asarray(A.sum(1)).ravel()) - A; v = np.full(N, np.nan); v[s] = 0; v[fr] = sl.spsolve(M[fr][:, fr].tocsc(), rhs[fr])
    return v, {r: 1000 * max(v[idx[0][q]] for q in qs) for r, qs in load.items()}
I, J, C = [], [], []                                    # graph for new copper; cost = squares of copper
for (dy, dx) in ((0, 1), (1, 0), (1, 1), (1, -1)):
    s0 = (slice(None), slice(0, ny - dy), slice(max(0, -dx), nx - max(0, dx))); s1 = (slice(None), slice(dy, ny), slice(max(0, dx), nx - max(0, -dx)))
    m = go[s0] & go[s1]; I.append(idx[s0][m]); J.append(idx[s1][m]); C.append(H * math.hypot(dy, dx) / np.minimum(wid[s0][m], wid[s1][m]))
I.append(idx[0][viaok]); J.append(idx[1][viaok]); C.append(np.full(viaok.sum(), 3.0)); I, J, C = map(np.concatenate, (I, J, C)); GR = sp.coo_matrix((np.r_[C, C], (np.r_[I, J], np.r_[J, I])), (N, N)).tocsr()
inside = lambda: np.stack([nd.distance_transform_edt(np.asarray(g.im))[::SS, ::SS] / K for g in own]) >= 0.2
def search(job):
    lo, hi = job; a = np.flatnonzero(V < lo); z = np.flatnonzero(V > hi)
    if not len(a) or not len(z): return None
    d, pre, _ = cg.dijkstra(GR, indices=a, min_only=True, return_predecessors=True, limit=300); k = z[np.argsort(d[z])[:1]][0]
    if not np.isfinite(d[k]): return None
    p = [k]
    while pre[p[-1]] >= 0: p.append(pre[p[-1]])
    dv = V[k] - V[p[-1]]; r = d[k] * RS + 1e-3; return dv * dv / r, dv, r, p
def lay_track(p):
    c = [np.unravel_index(k, (2, ny, nx)) for k in p]; pos = lambda q: (float(round(q[2] * H, 3)), float(round(q[1] * H, 3))); s = 0; ln = 0
    while s + 1 < len(c):
        if c[s][0] != c[s + 1][0]:
            v = P.PCB_VIA(b); q = pos(c[s]); v.SetPosition(P.VECTOR2I(mm(q[0]), mm(q[1]))); v.SetWidth(P.F_Cu, mm(.8)); v.SetDrill(mm(.4)); v.SetNet(b.FindNet(NET)); b.Add(v); th.append((c[s][1], c[s][2])); [g.disc(q, .4) for g in own]; s += 1; continue
        e = s + 1; step = [c[e][i] - c[s][i] for i in range(3)]
        while e + 1 < len(c) and [c[e + 1][i] - c[e][i] for i in range(3)] == step and e - s < 8: e += 1
        w = math.floor(min(max(wid[q], MINW) for q in c[s:e + 1]) * 100 - 1e-6) / 100; t = P.PCB_TRACK(b); a, z = pos(c[s]), pos(c[e]); t.SetStart(P.VECTOR2I(mm(a[0]), mm(a[1]))); t.SetEnd(P.VECTOR2I(mm(z[0]), mm(z[1]))); t.SetWidth(mm(float(max(w, MINW)))); t.SetLayer(P.B_Cu if c[s][0] else P.F_Cu); t.SetNet(b.FindNet(NET)); b.Add(t)
        own[c[s][0]].cap(a, z, max(w, MINW) / 2); ln += math.dist(a, z); s = e
    return ln
t0 = time.time(); v, drop = solve(); show = lambda d: ", ".join(f"{r} {x:.0f}" for r, x in sorted(d.items(), key=lambda t: -t[1])[:6]); print("start", show(drop))
for n in range(NMAX):
    V = np.where(inside().ravel(), v, np.nan); top = np.nanmax(V); jobs = [(top * a, top * (a + s)) for a in (.02, .1, .2, .3, .4, .5, .6, .7) for s in (.1, .25, .5) if a + s < .97]
    with mp.get_context("fork").Pool(10) as pool: got = [g for g in pool.map(search, jobs, chunksize=1) if g]
    if not got: break
    g = max(got, key=lambda g: g[0]); old = max(drop.values()); ln = lay_track(g[3]); v, drop = solve(); print(f"{n + 1}: {ln:.0f} mm between points {1000 * g[1]:.0f} mV apart -> {show(drop)}  [{time.time() - t0:.0f} s]", flush=True)
    if old - max(drop.values()) < 0.03 * old: break
# second: a direct way from a blocking capacitor to its IC where the detour is long
pos = {(f.GetReference(), p.GetNumber()): cell(xy(p.GetPosition())) for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == NET}
def direct(limit):
    inn = np.stack([np.asarray(g.im, dtype=float).reshape(ny, SS, nx, SS).mean((1, 3)) for g in own]) > .4; can = go | inn; I, J, C, X = [], [], [], []
    for (dy, dx) in ((0, 1), (1, 0), (1, 1), (1, -1)):
        s0 = (slice(None), slice(0, ny - dy), slice(max(0, -dx), nx - max(0, dx))); s1 = (slice(None), slice(dy, ny), slice(max(0, dx), nx - max(0, -dx))); l = H * math.hypot(dy, dx)
        both = inn[s0] & inn[s1]; new = go[s0] & go[s1] & ~both
        for m, f in ((both, 1.0), (new, 1.3)): I.append(idx[s0][m]); J.append(idx[s1][m]); C.append(np.full(m.sum(), l * f)); X.append(np.full(m.sum(), l if f == 1 else 1e4))
    k = np.array([idx[0][q] for q in th]); I.append(k); J.append(k + nx * ny); C.append(np.full(len(k), .01)); X.append(C[-1]); m = viaok & (go[0] | inn[0]) & (go[1] | inn[1]); I.append(idx[0][m]); J.append(idx[1][m]); C.append(np.full(m.sum(), 3.0)); X.append(np.full(m.sum(), 1e4))
    I, J, C, X = map(np.concatenate, (I, J, C, X)); mk = lambda c: sp.coo_matrix((np.r_[c, c], (np.r_[I, J], np.r_[J, I])), (N, N)).tocsr(); old_g, new_g = mk(X), mk(C); done = []
    for u, cs in B.abblock(nb).items():
        us = [idx[0][q] for (r, _), q in pos.items() if r == u]
        for c in cs:
            a = next(idx[0][q] for (r, _), q in pos.items() if r == c); d0 = min(cg.dijkstra(old_g, indices=a, limit=200)[us])
            if d0 < limit: continue
            d, pre = cg.dijkstra(new_g, indices=a, return_predecessors=True, limit=150); k = min(us, key=lambda q: d[q])
            if d[k] > .6 * d0: done.append(f"{u}-{c} {d0:.0f} mm, best {d[k]:.0f}"); continue
            p = [k]
            while pre[p[-1]] >= 0: p.append(pre[p[-1]])
            run = []; tv = set(int(q) for q in [idx[0][q] for q in th])
            for x, y in zip(p, p[1:]):
                zx, zy = np.unravel_index(x, (2, ny, nx)), np.unravel_index(y, (2, ny, nx)); isold = (inn[zx] and inn[zy]) if zx[0] == zy[0] else min(x, y) in tv
                if isold:
                    if len(run) > 1: lay_track(run)
                    run = []
                else: run = run or [x]; run.append(y)
            if len(run) > 1: lay_track(run)
            return f"{u}-{c}: {d0:.0f} -> {d[k]:.0f} mm", done
    return None, done
MINW = float(sys.argv[4]) if len(sys.argv) > 4 else .6; go = half >= MINW / 2; wid = np.where(go, 2 * half, 0.0)
for _ in range(6):
    r, left = direct(30); print("capacitor", r, left, f"[{time.time() - t0:.0f} s]", flush=True)
    if not r: break
v, drop = solve(); print("end", show(drop))
P.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(dst)
