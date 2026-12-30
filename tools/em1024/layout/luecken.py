"""luecken.py IN.kicad_pcb OUT.kicad_pcb [--signale] [--reissen] [--masse=C701-U101 ...]: close the connections the router left open (search: luecken.cpp).
Nothing is moved; with --reissen signal tracks in the way may be taken out and laid again (supply and ground never).
Signals first, then ground against the real fill of the planes; --signale leaves out the ground.
--masse (with --reissen) only adds one direct ground track from each block capacitor to the nearest ground pin of its IC."""
import math
import os
import subprocess
import sys
import tempfile
import time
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


def soft(t):
    """May this track or via be ripped up?  Signals only, and never a locked one."""
    width = un(t.GetWidth(P.F_Cu) if t.Type() == P.PCB_VIA_T else t.GetWidth())
    return 2 if t.GetNetCode() != gnd and not t.IsLocked() and width < (0.85 if t.Type() == P.PCB_VIA_T else 0.3) else 0


def run(ground, pair=()):
    """With a pair of ground pads only these two are the ground: all other ground copper is left out, so a direct track is laid."""
    print(time.strftime("%T"), " ".join(map("-".join, pair)) or ("ground" if ground else "signals"), flush=True)
    fill(); b.BuildConnectivity(); whole = ground and not pair; pc = flaechen.pieces(b, gnd) if whole else []; find = flaechen.union(b, gnd, pc)[0] if whole else None; ids = {}
    gid = lambda key: ids.setdefault(find(key), len(ids)) if whole else -1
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
            if npth: r2 += 0.05          # hole clearance of the board rules is 0.25 mm, not 0.2
            other = pair and n == gnd and (f.GetReference(), p.GetNumber()) not in pair     # flag 4: only in the way of other nets
            items.append((n, lay, x - ux, y - uy, x + ux, y + uy, r2, gid(("p", f.GetReference(), p.GetNumber())) if ground and n == gnd else -1, r, 4 if other else 1))
    tracks = {}
    for i, t in enumerate(list(b.GetTracks())):
        n = t.GetNetCode()
        tracks[len(items)] = t
        if t.Type() == P.PCB_VIA_T:
            q = t.GetPosition(); x, y = un(q.x), un(q.y); holes.append((x, y, un(t.GetDrillValue()) / 2)); items.append((n, 3, x, y, x, y, un(t.GetWidth(P.F_Cu)) / 2, gid(("v", i)) if ground and n == gnd else -1, un(t.GetWidth(P.F_Cu)) / 2, 4 if pair and n == gnd else soft(t)))
        else:
            q, e = t.GetStart(), t.GetEnd(); items.append((n, 1 if t.GetLayer() == P.F_Cu else 2, un(q.x), un(q.y), un(e.x), un(e.y), un(t.GetWidth()) / 2, gid(("t", i)) if ground and n == gnd else -1, un(t.GetWidth()) / 2, 4 if pair and n == gnd else soft(t)))
    bb = b.GetBoardEdgesBoundingBox(); W, D = 215.0, round(un(bb.GetBottom()) - 0.05, 1); m = 0.125 + 0.03
    ban = [(0, 0, 4 + m, D), (211 - m, 0, W, D), (0, 0, W, 0.5 + m), (0, D - 0.5 - m, W, D), (97.5 - .6 - m, D - 10.5 - .6 - m, 117.5 + .6 + m, D)]
    todo = [gnd] if ground else sorted({i.GetNetCode() for i in list(b.GetPads()) if i.GetNetCode() > 0 and i.GetNetCode() != gnd})
    with open(dst + ".in", "w") as o:
        print(W, D, b.GetNetCount(), len(items), len(holes), len(ban), file=o)
        for t in items + holes + ban + [todo]: print(*t, file=o)
    r = subprocess.run([EXE, dst + ".in", dst + ".out", *(["rip", *(["short"] if pair else [])] if "--reissen" in sys.argv else [])], stderr=subprocess.PIPE, text=True); print(r.returncode, *(z.replace("net %s " % z.split()[1], b.FindNet(int(z.split()[1])).GetNetname() + " ") for z in r.stderr.splitlines()), sep="\n  ")
    for z in open(dst + ".out"):
        f = z.split()
        if f[0] == "DEL":
            b.Delete(tracks[int(f[1])])
            continue
        xy = [P.VECTOR2I(mm(float(f[k])), mm(float(f[k + 1]))) for k in ((2,) if f[0] == "VIA" else (3, 5))]
        if f[0] == "VIA": t = P.PCB_VIA(b); t.SetPosition(xy[0]); t.SetWidth(mm(0.6)); t.SetDrill(mm(0.3))
        else: t = P.PCB_TRACK(b); t.SetStart(xy[0]); t.SetEnd(xy[1]); t.SetWidth(mm(0.25)); t.SetLayer(L[int(f[2])])
        t.SetNetCode(int(f[1])); b.Add(t)


def prune():
    print(time.strftime("%T"), "prune", flush=True)
    """Remains of ripped tracks: delete signal tracks and vias with a loose end until there is none.  An end that lies anywhere on
    the copper of its net (pad, via, middle of a track) is not loose."""
    while True:
        items = {}
        for t in b.GetTracks():
            items.setdefault(t.GetNetCode(), []).append(t)
        pads = {}
        for p in b.GetPads():
            pads.setdefault(p.GetNetCode(), []).append(p)

        def touches(q, layer, t):
            if t.Type() != P.PCB_VIA_T and t.GetLayer() != layer:
                return False
            width = t.GetWidth(P.F_Cu) if t.Type() == P.PCB_VIA_T else t.GetWidth()
            a, e = t.GetStart(), t.GetEnd()
            dx, dy = e.x - a.x, e.y - a.y
            n = dx * dx + dy * dy
            k = max(0.0, min(1.0, ((q.x - a.x) * dx + (q.y - a.y) * dy) / n)) if n else 0.0
            return math.hypot(q.x - a.x - k * dx, q.y - a.y - k * dy) <= width / 2

        def held(t, q, layer):
            return any(p.IsOnLayer(layer) and p.HitTest(q) for p in pads.get(t.GetNetCode(), ())) or any(
                o.m_Uuid != t.m_Uuid and touches(q, layer, o) for o in items[t.GetNetCode()])

        loose = []
        for net, list_ in items.items():
            if net == gnd:
                continue
            for t in list_:
                if t.IsLocked():
                    continue
                if t.Type() == P.PCB_VIA_T:
                    q = t.GetPosition()
                    if sum(held(t, q, l) for l in (P.F_Cu, P.B_Cu)) < 2:
                        loose.append(t)
                elif not (held(t, t.GetStart(), t.GetLayer()) and held(t, t.GetEnd(), t.GetLayer())):
                    loose.append(t)
        if not loose:
            return
        for t in loose:
            b.Delete(t)

def ground_pads(cap, ic):
    """(cap pad, IC pad) of GND, the IC pad nearest to the capacitor."""
    pads = lambda ref: [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNetCode() == gnd]
    c = pads(cap)[0]
    near = min(pads(ic), key=lambda p: (p.GetPosition() - c.GetPosition()).EuclideanNorm())
    return (cap, c.GetNumber()), (ic, near.GetNumber())


masse = [x[8:] for x in sys.argv[3:] if x.startswith("--masse=")]
for arg in masse:
    run(True, ground_pads(*arg.split("-")))
if not masse:                      # the board was complete before: nothing else to close or to tidy up
    run(False)
    if "--reissen" in sys.argv:
        prune()
    if "--signale" not in sys.argv:
        run(True); run(True)
        if "--reissen" in sys.argv:
            prune()
os.remove(dst + ".in"); os.remove(dst + ".out")
fill(); b.BuildConnectivity(); print("open", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(dst)
