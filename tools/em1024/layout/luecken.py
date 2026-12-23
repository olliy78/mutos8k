"""luecken.py IN.kicad_pcb OUT.kicad_pcb [--signale]: close the connections the router left open, without moving anything (search: luecken.cpp).
Signals first, then ground against the real fill of the planes; --signale leaves out the ground."""
import math
import os
import subprocess
import sys
import tempfile
import pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import pcbnew as P  # noqa: E402
import flaechen  # noqa: E402

src, dst = sys.argv[1:3]
mm, un, L = P.FromMM, P.ToMM, flaechen.L
b = P.LoadBoard(src)
gnd = b.FindNet("GND").GetNetCode()
EXE = os.path.join(tempfile.mkdtemp(), "luecken")
subprocess.run(["g++", "-std=c++17", "-O2", "-o", EXE, str(pathlib.Path(__file__).with_suffix(".cpp"))], check=True)


def fill(): P.ZONE_FILLER(b).Fill(b.Zones())


def run(ground):
    fill(); b.BuildConnectivity(); pc = flaechen.pieces(b, gnd) if ground else []; find = flaechen.union(b, gnd, pc)[0] if ground else None; ids = {}
    gid = lambda key: ids.setdefault(find(key), len(ids)) if ground else -1
    items, holes, ban = [], [], []
    for f in b.GetFootprints():
        for p in f.Pads():
            q = p.GetPosition(); h = p.GetDrillSize(); x, y = un(q.x), un(q.y); smd = p.GetAttribute() == P.PAD_ATTRIB_SMD; lay = (2 if p.IsOnLayer(P.B_Cu) else 1) if smd else 3
            if not smd: holes.append((x, y, un(max(h.x, h.y)) / 2))
            npth = p.GetAttribute() == P.PAD_ATTRIB_NPTH
            s = p.GetSize(); a, w = un(s.x), un(s.y); r = min(a, w) / 2; n = p.GetNetCode() if not npth and p.GetNetCode() > 0 else -1
            ang = p.GetOrientation().AsRadians(); dx, dy = (max(0, a / 2 - r), 0) if a >= w else (0, w / 2 - r)
            ux, uy = dx * math.cos(ang) + dy * math.sin(ang), -dx * math.sin(ang) + dy * math.cos(ang)
            if n < 0 or p.GetShape() not in (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL): r2 = r * (1.42 if p.GetShape() not in (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL) else 1)
            else: r2 = r
            items.append((n, lay, x - ux, y - uy, x + ux, y + uy, r2, gid(("p", f.GetReference(), p.GetNumber())) if ground and n == gnd else -1, r))
    for i, t in enumerate(b.GetTracks()):
        n = t.GetNetCode()
        if t.Type() == P.PCB_VIA_T:
            q = t.GetPosition(); x, y = un(q.x), un(q.y); holes.append((x, y, un(t.GetDrillValue()) / 2)); items.append((n, 3, x, y, x, y, un(t.GetWidth(P.F_Cu)) / 2, gid(("v", i)) if ground and n == gnd else -1, un(t.GetWidth(P.F_Cu)) / 2))
        else:
            q, e = t.GetStart(), t.GetEnd(); items.append((n, 1 if t.GetLayer() == P.F_Cu else 2, un(q.x), un(q.y), un(e.x), un(e.y), un(t.GetWidth()) / 2, gid(("t", i)) if ground and n == gnd else -1, un(t.GetWidth()) / 2))
    bb = b.GetBoardEdgesBoundingBox(); W, D = 215.0, round(un(bb.GetBottom()) - 0.05, 1); m = 0.125 + 0.03
    ban = [(0, 0, 4 + m, D), (211 - m, 0, W, D), (0, 0, W, 0.5 + m), (0, D - 0.5 - m, W, D), (97.5 - .6 - m, D - 10.5 - .6 - m, 117.5 + .6 + m, D)]
    todo = [gnd] if ground else sorted({i.GetNetCode() for i in list(b.GetPads()) if i.GetNetCode() > 0 and i.GetNetCode() != gnd})
    with open(dst + ".in", "w") as o:
        print(W, D, b.GetNetCount(), len(items), len(holes), len(ban), file=o)
        for t in items + holes + ban + [todo]: print(*t, file=o)
    r = subprocess.run([EXE, dst + ".in", dst + ".out"], stderr=subprocess.PIPE, text=True); print(r.returncode, *(z.replace("net %s " % z.split()[1], b.FindNet(int(z.split()[1])).GetNetname() + " ") for z in r.stderr.splitlines()), sep="\n  ")
    for z in open(dst + ".out"):
        f = z.split(); xy = [P.VECTOR2I(mm(float(f[k])), mm(float(f[k + 1]))) for k in ((2,) if f[0] == "VIA" else (3, 5))]
        if f[0] == "VIA": t = P.PCB_VIA(b); t.SetPosition(xy[0]); t.SetWidth(mm(0.6)); t.SetDrill(mm(0.3))
        else: t = P.PCB_TRACK(b); t.SetStart(xy[0]); t.SetEnd(xy[1]); t.SetWidth(mm(0.25)); t.SetLayer(L[int(f[2])])
        t.SetNetCode(int(f[1])); b.Add(t)


run(False)
if "--signale" not in sys.argv:
    run(True); run(True)
os.remove(dst + ".in"); os.remove(dst + ".out")
fill(); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(dst)
