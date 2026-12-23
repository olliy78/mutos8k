"""Pieces of the filled ground planes and what they join (used by luecken.py)."""
import pcbnew as P

L = (P.F_Cu, P.B_Cu)


def pieces(b, gnd):
    out = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != gnd: continue
        for l in L:
            if z.IsOnLayer(l):
                ps = z.GetFilledPolysList(l)
                for i in range(ps.OutlineCount()):
                    q = P.SHAPE_POLY_SET(ps.Outline(i))
                    for h in range(ps.HoleCount(i)): q.AddHole(ps.Hole(i, h))
                    out.append((l, q, q.BBox()))
    return out


def union(b, gnd, pc):
    up = {}
    def find(a):
        up.setdefault(a, a)
        while up[a] != a: a = up[a]
        return a
    def join(a, c): up[find(a)] = find(c)
    def near(p, r, l): return [k for k, (m, q, bb) in enumerate(pc) if m == l and bb.GetInflated(r).Contains(p) and q.Collide(p, r)]
    for k in range(len(pc)): find(("z", k))
    conn = [(("p", f.GetReference(), p.GetNumber()), [p.GetPosition()], int(min(p.GetSize()) / 2), L) for f in b.GetFootprints() for p in f.Pads() if p.GetNetCode() == gnd]
    tracks = []
    for n, t in enumerate(b.GetTracks()):
        if t.GetNetCode() != gnd: continue
        if t.Type() == P.PCB_VIA_T: conn.append((("v", n), [t.GetPosition()], int(t.GetWidth(P.F_Cu) / 2), L))
        else: tracks.append((("t", n), [t.GetStart(), t.GetEnd()], int(t.GetWidth() / 2), (t.GetLayer(),)))
    for key, pts, r, ls in conn + tracks:
        find(key)
        for l in ls:
            for p in pts:
                for k in near(p, r, l): join(key, ("z", k))
    for key, pts, r, ls in tracks:
        for p in pts:
            for k2, p2, r2, l2 in conn + tracks:
                if k2 != key and set(ls) & set(l2) and any((p - q).EuclideanNorm() <= max(r, r2) for q in p2): join(key, k2)
    return find, join
