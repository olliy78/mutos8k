"""umlegen.py IN.kicad_pcb OUT.kicad_pcb [--strafe 20] [--haeufung .3] [--zeit 60] [--stummel 2] [--sperre X0,Y0,X1,Y1]... [--fest NET,...]
Close open connections on a routed board and take up signal tracks that stand in the way; those are routed again (search: umlegen.cpp).

For changes to a finished layout: luecken.py moves nothing and finds no way on a full board.  Supply tracks, clocks and strobes (FEST) and
everything in --fest stay where they are; ground vias without a track may go (massevias in aendern.py puts back those that still fit).
--sperre keeps new tracks out of a rectangle in mm, e.g. where a track would cut the ground way of a blocking capacitor.
The result depends strongly on --strafe and --haeufung: run several settings side by side and take the best (verlegen.py aendern does).
Exit 1 if a connection stays open."""
import argparse
import math
import os
import pathlib
import subprocess
import sys
import tempfile
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import pcbnew as P  # noqa: E402
import bestueckung  # noqa: E402
import flaechen  # noqa: E402

FEST = {"GND", "+5V", "CLK", "CLK4", "CLKQ", "NCLK", "DIVA", "DIVB", "OSC8", "AS", "NAS", "NDS", "NMREQ16", "VIOLM", "NWEM", "NOEM", "NCEH", "NCEL"}
RUND = (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL)
mm, un = P.FromMM, P.ToMM


def aufgabe(b, tracks, fest, sperren):
    """The text umlegen.cpp reads."""
    items, holes = [], []
    for f in b.GetFootprints():
        for p in f.Pads():
            q, h, s = p.GetPosition(), p.GetDrillSize(), p.GetSize()
            x, y, a, w = un(q.x), un(q.y), un(s.x), un(s.y)
            smd = p.GetAttribute() == P.PAD_ATTRIB_SMD
            if not smd:
                holes.append((x, y, un(max(h.x, h.y)) / 2))
            n = p.GetNetCode() if p.GetAttribute() != P.PAD_ATTRIB_NPTH and p.GetNetCode() > 0 else -1
            r = min(a, w) / 2                           # a pad is a capsule; a square one is taken larger, up to its corners
            ang, dx, dy = p.GetOrientation().AsRadians(), max(0, a / 2 - r), max(0, w / 2 - r)
            ux, uy = dx * math.cos(ang) + dy * math.sin(ang), -dx * math.sin(ang) + dy * math.cos(ang)
            items.append((n, (2 if p.IsOnLayer(P.B_Cu) else 1) if smd else 3, x - ux, y - uy, x + ux, y + uy, r * (1 if p.GetShape() in RUND else 1.42), -1, r, 0, -1))
    for i, t in enumerate(tracks):
        via, name = t.Type() == P.PCB_VIA_T, t.GetNetname()
        soft = 1 if name not in fest else 2 if name == "GND" and via else 0
        q, e = t.GetStart(), t.GetEnd()
        r = un(t.GetWidth(P.F_Cu) if via else t.GetWidth()) / 2
        if via and soft != 1:
            holes.append((un(q.x), un(q.y), un(t.GetDrillValue()) / 2))
        items.append((t.GetNetCode(), 3 if via else 1 if t.GetLayer() == P.F_Cu else 2, un(q.x), un(q.y), un(e.x), un(e.y), r, -1, r, soft, i))
    w, side, (c0, c1, cut) = bestueckung.WIDTH, bestueckung.SIDE_FREE, bestueckung.CUTOUT
    d, m = round(un(b.GetBoardEdgesBoundingBox().GetBottom()) - 0.05, 1), 0.125 + 0.03
    ban = [(0, 0, side + m, d), (w - side - m, 0, w, d), (0, 0, w, 0.5 + m), (0, d - 0.5 - m, w, d), (c0 - .6 - m, d - cut - .6 - m, c1 + .6 + m, d), *sperren]
    nets = sorted({p.GetNetCode() for p in b.GetPads() if p.GetNetCode() > 0 and p.GetNetname() != "GND"})
    return "\n".join(" ".join(map(str, z)) for z in [(w, d, b.GetNetCount(), len(items), len(holes), len(ban)), *items, *holes, *ban, nets]) + "\n"


def eintragen(b, tracks, text):
    for z in text.splitlines():
        f = z.split()
        if f[0] == "DEL":
            b.Delete(tracks[int(f[1])])
            continue
        xy = [P.VECTOR2I(mm(float(f[k])), mm(float(f[k + 1]))) for k in ((2,) if f[0] == "VIA" else (3, 5))]
        if f[0] == "VIA":
            t = P.PCB_VIA(b)
            t.SetPosition(xy[0])
            t.SetWidth(mm(0.6))
            t.SetDrill(mm(0.3))
        else:
            t = P.PCB_TRACK(b)
            t.SetStart(xy[0])
            t.SetEnd(xy[1])
            t.SetWidth(mm(0.25))
            t.SetLayer(flaechen.L[int(f[2])])
        t.SetNetCode(int(f[1]))
        b.Add(t)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--strafe", type=float, default=20)
    ap.add_argument("--haeufung", type=float, default=.3)
    ap.add_argument("--zeit", type=int, default=60, help="seconds for the search")
    ap.add_argument("--stummel", type=int, default=2)
    ap.add_argument("--sperre", action="append", default=[])
    ap.add_argument("--fest", default="")
    a = ap.parse_args()
    b = P.LoadBoard(a.src)
    tracks = list(b.GetTracks())
    with tempfile.TemporaryDirectory() as tmp:
        exe, ein, aus = (os.path.join(tmp, x) for x in ("umlegen", "in", "out"))
        subprocess.run(["g++", "-std=c++17", "-O3", "-o", exe, str(pathlib.Path(__file__).with_suffix(".cpp"))], check=True)
        pathlib.Path(ein).write_text(aufgabe(b, tracks, FEST | set(a.fest.split(",")), [tuple(map(float, s.split(","))) for s in a.sperre]))
        r = subprocess.run([exe, ein, aus, *map(str, (a.strafe, a.haeufung, a.zeit, a.stummel))], stderr=subprocess.PIPE, text=True, check=True)
        for z in r.stderr.splitlines():
            n = z.split()[1]
            print(z.replace(f"net {n} ", b.FindNet(int(n)).GetNetname() + " ", 1))
        eintragen(b, tracks, pathlib.Path(aus).read_text())
    P.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    offen = b.GetConnectivity().GetUnconnectedCount(False)
    print("open", offen, "length", round(sum(un(t.GetLength()) for t in b.GetTracks() if t.Type() != P.PCB_VIA_T)), "mm")
    b.Save(a.dst)
    return int(offen > 0)


if __name__ == "__main__":
    sys.exit(main())
