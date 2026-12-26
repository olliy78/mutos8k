"""Single steps for a change to the routed board (verlegen.py aendern runs them in order).

  aendern.py einsetzen IN OUT PLACEMENT.json FPDIR   parts and nets as in the circuit: puts in the missing parts at the place in PLACEMENT, takes
                                                     out those the circuit no longer has, sets changed nets, cuts the tracks in the way
  aendern.py bruecken FINISHED IN OUT                wire bridges W40x of FINISHED with their joints and tracks; signals in the way are cut
  aendern.py ohnebruecken BASE IN OUT                the reverse: bridges off, and the supply tracks that BASE does not have
  aendern.py stumpf IN OUT                           loose ends of signals off; nothing goes that opens a connection
  aendern.py massevias OLD IN OUT                    ground vias of OLD wherever they are clear of the tracks of IN
  aendern.py lose BOARD DRC.json                     ground vias off that the rule check finds unconnected (BOARD is changed)
  aendern.py unterschied OLD NEW                     nets whose tracks differ, with old and new length

Needs the pcbnew module of KiCad 10.  Lengths in mm."""
import collections
import json
import math
import pathlib
import sys
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[k]) for k in (0, 1)]
import pcbnew as P  # noqa: E402

VERSORGUNG = ("GND", "+5V", "+12V")
RUND = (P.PAD_SHAPE_CIRCLE, P.PAD_SHAPE_OVAL)
ABSTAND = 0.202                                         # clearance 0.2 and a little for rounding
SCHMAL = 0.4                                            # a supply track in the way gets narrower, but not below this
mm, un = P.FromMM, P.ToMM


def ist_via(t): return t.Type() == P.PCB_VIA_T
def breite(t): return un(t.GetWidth(P.F_Cu) if ist_via(t) else t.GetWidth())
def lagen(t): return 3 if ist_via(t) else 1 if t.GetLayer() == P.F_Cu else 2
def strecke(t): return P.SEG(t.GetStart(), t.GetEnd())


def radius(p):
    s = p.GetSize()
    return un(max(s.x, s.y)) / 2 if p.GetShape() in RUND else math.hypot(un(s.x), un(s.y)) / 2


def offen(b):
    b.BuildConnectivity()
    return b.GetConnectivity().GetUnconnectedCount(False)


def fertig(b, ziel, text=""):
    P.ZONE_FILLER(b).Fill(b.Zones())
    print(text, "open", offen(b))
    b.Save(ziel)


def freischneiden(b, pads):
    """Tracks of other nets too near to the pads: signals are cut, supply tracks made narrower."""
    cut = collections.Counter()
    for t in list(b.GetTracks()):
        n = t.GetNetname()
        room = min((un(strecke(t).Distance(p.GetPosition())) - radius(p) for p in pads if p.GetNetname() != n), default=9)
        if room >= breite(t) / 2 + ABSTAND:
            continue
        w = math.floor((room - ABSTAND) * 40) / 20
        if n in VERSORGUNG and not ist_via(t) and w >= SCHMAL:
            print(f"{n}: track {breite(t):.2f} -> {w:.2f} mm")
            t.SetWidth(mm(w))
            continue
        cut[n] += 1
        b.Delete(t)
    print("cut", dict(cut))


def einsetzen(ein, aus, anordnung, fpdir):
    import leiterplatte
    import netzliste
    b, nb, lage = P.LoadBoard(ein), netzliste.bau(), json.loads(pathlib.Path(anordnung).read_text())["parts"]

    def netz(name):
        if name and b.FindNet(name) is None:
            b.Add(P.NETINFO_ITEM(b, name))
        return b.FindNet(name or "")
    da, neu = {f.GetReference(): f for f in b.GetFootprints()}, []
    for r, f in list(da.items()):
        if r not in nb.parts and not f.GetAttributes() & P.FP_BOARD_ONLY:
            print(r, "taken out")
            b.Delete(da.pop(r))
    fehlt = [r for r in nb.parts if r not in da]
    muster = leiterplatte.lade_gehaeuse(sorted({nb.parts[r].fp for r in fehlt}), fpdir)
    for r in fehlt:
        f = muster[nb.parts[r].fp].Duplicate(False).Cast()
        f.SetReference(r)
        f.SetValue(nb.parts[r].value)
        x, y, deg = lage[r]
        f.SetPosition(leiterplatte.mm(x, y))
        if nb.parts[r].fp.startswith("Jumper:SolderJumper"):
            f.Flip(leiterplatte.mm(x, y), P.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(deg)
        b.Add(f)
        da[r] = f
        print(r, "put in at", x, y)
    for r, p in nb.parts.items():
        for pad in da[r].Pads():
            soll = p.nets.get(pad.GetNumber()) or ""
            if pad.GetNetname() != soll:
                print(f"{r}.{pad.GetNumber()}: {pad.GetNetname() or '-'} -> {soll or '-'}")
                pad.SetNet(netz(soll))
                neu.append(pad)
            elif r in fehlt:
                neu.append(pad)
    freischneiden(b, neu)
    fertig(b, aus)


def bruecken(fertige, ein, aus):
    o, b, neu = P.LoadBoard(fertige), P.LoadBoard(ein), []
    alt = {f.GetReference(): f for f in b.GetFootprints()}
    for s in [f for f in o.GetFootprints() if f.GetReference().startswith("W4")]:
        if s.GetReference() in alt:
            b.Delete(alt[s.GetReference()])
        f = s.Duplicate(False).Cast()
        f.thisown = False
        f.SetParent(b)
        b.Add(f)
        for p, q in zip(f.Pads(), s.Pads()):
            n = q.GetNetname()
            p.SetNet(b.FindNet(n))
            neu.append((3, P.SEG(q.GetPosition(), q.GetPosition()), radius(q), n))
            for t in o.GetTracks():                     # the tracks from the joint to the pin; breiten.py makes them wide again
                if t.GetNetname() == n and not ist_via(t) and (q.HitTest(t.GetStart()) or q.HitTest(t.GetEnd())):
                    k = P.PCB_TRACK(b)
                    k.SetStart(t.GetStart())
                    k.SetEnd(t.GetEnd())
                    k.SetWidth(min(t.GetWidth(), mm(.6)))
                    k.SetLayer(t.GetLayer())
                    k.SetNet(b.FindNet(n))
                    b.Add(k)
                    neu.append((lagen(k), strecke(k), breite(k) / 2, n))
    cut = collections.Counter()
    for t in list(b.GetTracks()):
        if any(lagen(t) & m and n != t.GetNetname() and un(s.Distance(strecke(t))) < r + breite(t) / 2 + ABSTAND for m, s, r, n in neu):
            cut[t.GetNetname()] += 1
            b.Delete(t)
    fertig(b, aus, f"cut {dict(cut)}")


def ohnebruecken(basis, ein, aus):
    def art(t): return t.GetNetname(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y
    o, b, n = P.LoadBoard(basis), P.LoadBoard(ein), 0
    alt = {art(t) for t in o.GetTracks()}
    for f in [f for f in b.GetFootprints() if f.GetReference().startswith("W4")]:
        b.Delete(f)
    for t in list(b.GetTracks()):
        if t.GetNetname() in VERSORGUNG and art(t) not in alt:
            b.Delete(t)
            n += 1
    fertig(b, aus, f"supply pieces off {n}")


def stumpf(ein, aus):
    b = P.LoadBoard(ein)
    P.ZONE_FILLER(b).Fill(b.Zones())
    basis, behalten, n = offen(b), set(), 0

    def weg(teil):                                      # try to take all away; where that opens something, half of them
        nonlocal basis, n
        kopie = []
        for t in teil:
            q = t.Duplicate().Cast()
            q.thisown = False
            kopie.append(q)
            b.Delete(t)
        k = offen(b)
        if k <= basis:
            basis, n = k, n + len(teil)
            return
        for t in kopie:
            b.Add(t)
        if len(kopie) == 1:
            behalten.add(kopie[0].m_Uuid.AsString())
            return
        weg(kopie[:len(kopie) // 2])
        weg(kopie[len(kopie) // 2:])
    while True:                                         # a loose end can be several pieces long
        offen(b)
        c = b.GetConnectivity()
        lose = [t for t in b.GetTracks() if t.GetNetname() not in VERSORGUNG and t.m_Uuid.AsString() not in behalten and c.TestTrackEndpointDangling(t, False)]
        if not lose:
            break
        weg(lose)
    fertig(b, aus, f"removed {n}, kept {len(behalten)}")


def massevias(alt, ein, aus):
    import numpy as np
    o, b, fremd, loch, fuenf = P.LoadBoard(alt), P.LoadBoard(ein), [], [], []
    for t in list(b.GetTracks()):                       # gitter.py may set a +5 V via onto an old one
        if ist_via(t) and t.GetNetname() == "+5V":
            q = (un(t.GetStart().x), un(t.GetStart().y))
            if any(math.dist(q, x) < .3 for x in fuenf):
                b.Delete(t)
            else:
                fuenf.append(q)
    for t in b.GetTracks():
        s, e = t.GetStart(), t.GetEnd()
        if ist_via(t):
            loch.append((un(s.x), un(s.y), un(t.GetDrillValue()) / 2))
        if t.GetNetname() != "GND":
            fremd.append((un(s.x), un(s.y), un(e.x), un(e.y), breite(t) / 2))
    for p in b.GetPads():
        q, d = p.GetPosition(), p.GetDrillSize()
        loch.append((un(q.x), un(q.y), un(max(d.x, d.y)) / 2))
        if p.GetNetname() != "GND":
            fremd.append((un(q.x), un(q.y), un(q.x), un(q.y), radius(p)))
    s = np.array(fremd)
    dx, dy = s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]
    ll = np.maximum(dx * dx + dy * dy, 1e-12)
    n = im_weg = 0
    for t in [t for t in o.GetTracks() if ist_via(t) and t.GetNetname() == "GND"]:
        x, y, h = un(t.GetPosition().x), un(t.GetPosition().y), un(t.GetDrillValue()) / 2
        u = np.clip(((x - s[:, 0]) * dx + (y - s[:, 1]) * dy) / ll, 0, 1)
        if (np.hypot(x - s[:, 0] - u * dx, y - s[:, 1] - u * dy) - s[:, 4]).min() < breite(t) / 2 + ABSTAND:
            im_weg += 1
            continue
        a = np.array(loch)
        if (np.hypot(a[:, 0] - x, a[:, 1] - y) - a[:, 2]).min() < h + .255:
            continue
        v = P.PCB_VIA(b)
        v.SetPosition(t.GetPosition())
        v.SetWidth(t.GetWidth(P.F_Cu))
        v.SetDrill(t.GetDrill())
        v.SetNet(b.FindNet("GND"))
        b.Add(v)
        loch.append((x, y, h))
        n += 1
    fertig(b, aus, f"ground vias added {n}, in the way of tracks {im_weg}")


def lose(platine, drc):
    b, n = P.LoadBoard(platine), 0
    weg = {i["uuid"] for v in json.loads(pathlib.Path(drc).read_text())["violations"] if v["type"] == "via_dangling" for i in v["items"]}
    for t in list(b.GetTracks()):
        if t.GetNetname() == "GND" and t.m_Uuid.AsString() in weg:
            b.Delete(t)
            n += 1
    fertig(b, platine, f"vias off {n}")


def unterschied(alt, neu):
    def lies(pcb):
        wege, laenge = collections.defaultdict(set), collections.Counter()
        for t in P.LoadBoard(pcb).GetTracks():
            s, e = t.GetStart(), t.GetEnd()
            wege[t.GetNetname()].add((s.x, s.y, e.x, e.y, lagen(t)))
            if not ist_via(t):
                laenge[t.GetNetname()] += un(t.GetLength())
        return wege, laenge
    (w1, l1), (w2, l2) = lies(alt), lies(neu)
    print(", ".join(f"{n} {l1[n]:.0f} -> {l2[n]:.0f}" for n in sorted(set(w1) | set(w2)) if w1.get(n) != w2.get(n)))


if __name__ == "__main__":
    schritte = {f.__name__: f for f in (einsetzen, bruecken, ohnebruecken, stumpf, massevias, lose, unterschied)}
    if len(sys.argv) < 2 or sys.argv[1] not in schritte:
        sys.exit(__doc__)
    schritte[sys.argv[1]](*sys.argv[2:])
