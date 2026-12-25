"""druck.py IN.kicad_pcb OUT.kicad_pcb: the silkscreen.  Component side: values; solder side: references, with a name for the ICs
(em1024mmu/schaltung/druck.json); LEDs, fuses, jumpers and the pins of X4 and X5 on both sides.  The title of the board stands in the free strip
at the side: printed on the component side, in bare copper on the solder side.  Tables for jumpers and test points are under the bodies of X1 and X2.

No text lies on a solder joint, on another text or on a drawn outline; vias are covered by the solder mask and may be printed on.  Every text has a
list of possible places (two directions, some sizes, one or two lines) with a cost; a text without a free place pushes others away.
The texts belong to the footprints.  A second run replaces the texts of the first."""
import collections
import json
import math
import pathlib
import sys

import numpy as np
import pcbnew as P
from PIL import Image, ImageDraw

HIER = pathlib.Path(__file__).resolve()
DATEN = HIER.parents[3] / "em1024mmu" / "schaltung" / "druck.json"
LIB_TEXT = {"K", "+", "-", "A1", "C1", "A29", "C29"}         # printed texts of the library footprints
H = 0.1                                                 # raster of the obstacles
SIZES = (1.3, 1.15, 1.0, 0.9, 0.8)                      # text height; from 1.0 on every board house prints it safely
PAD, GAP, EDGE, SIDE = 0.15, 0.45, 0.5, 4.0              # room to a solder joint, between texts, to the edge, strip of the guide rails
mm, un = (lambda x: P.FromMM(float(x))), P.ToMM
FRONT, BACK = P.F_SilkS, P.B_SilkS
ROW, FIELD = 1.65, 38.5                                 # tables: distance of the lines, half width


def xy(v):
    return un(v.x), un(v.y)


def box(b):
    return un(b.GetLeft()), un(b.GetTop()), un(b.GetRight()), un(b.GetBottom())


class Text:
    """One text: words = variants to choose from, body = the area it belongs to, home = part."""

    def __init__(self, fp, side, words, body, pin=None):
        self.fp, self.side, self.words, self.body, self.pin, self.place = fp, side, words, body, pin, None
        self.ref = fp.GetReference()

    def __repr__(self):
        return f"{self.ref}{'.' + self.pin if self.pin else ''} {'front' if self.side == FRONT else 'back'} {self.words[0]!r}"


def measure(board, words, cache={}):
    """Width and height of a text at height 1, stroke included."""
    if words not in cache:
        t = P.PCB_TEXT(board)
        t.SetText(words)
        t.SetTextSize(P.VECTOR2I(mm(1), mm(1)))
        t.SetTextThickness(mm(.15))
        b = t.GetEffectiveTextShape().BBox()
        cache[words] = un(b.GetWidth()), un(b.GetHeight()), un(b.GetCenter().x), un(b.GetCenter().y)
    return cache[words]


def make(owner, words, side, centre, size, angle, board, stroke=.15):
    t = P.PCB_TEXT(owner)
    t.SetText(words)
    t.SetLayer(side)
    t.SetTextSize(P.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(.15, round(size * stroke, 3))))
    t.SetMirrored(side in (BACK, P.B_Cu, P.B_Mask))
    if isinstance(owner, P.FOOTPRINT):
        t.SetKeepUpright(False)
    t.SetTextAngleDegrees(angle)
    t.SetPosition(P.VECTOR2I(mm(centre[0]), mm(centre[1])))
    c = t.GetEffectiveTextShape().BBox().GetCenter()     # the middle of the ink, not of the line
    t.Move(P.VECTOR2I(mm(centre[0]), mm(centre[1])) - c)
    return t


def clean(board, pins):
    for f in board.GetFootprints():
        for g in [g for g in f.GraphicalItems() if g.GetClass() == "PCB_TEXT" and g.GetLayer() in (FRONT, BACK) and (g.GetText() not in LIB_TEXT or f.GetReference() in pins)]:
            f.Delete(g)
        f.Reference().SetVisible(False)
    for g in [g for g in board.GetDrawings() if g.GetLayer() in (FRONT, BACK, P.B_Cu, P.B_Mask)]:
        board.Delete(g)


def obstacles(board, side, W, D, areas=()):
    im = Image.new("L", (int(W / H) + 1, int(D / H) + 1))
    d = ImageDraw.Draw(im)

    def rect(x0, y0, x1, y1):
        d.rectangle([x0 / H, y0 / H, x1 / H, y1 / H], fill=1)
    rect(0, 0, SIDE, D), rect(W - SIDE, 0, W, D), rect(0, 0, W, EDGE), rect(0, D - EDGE, W, D)
    rect(97.5 - EDGE, D - 10.5 - EDGE, 117.5 + EDGE, D)
    for a in areas:
        rect(a[0] - .3, a[1] - .3, a[2] + .3, a[3] + .3)
    for f in board.GetFootprints():
        for p in f.Pads():
            x0, y0, x1, y1 = box(p.GetBoundingBox())
            hole = max(xy(p.GetDrillSize())) / 2
            x, y = xy(p.GetPosition())
            x0, y0, x1, y1 = min(x0, x - hole), min(y0, y - hole), max(x1, x + hole), max(y1, y + hole)
            rect(x0 - PAD, y0 - PAD, x1 + PAD, y1 + PAD)
        for g in f.GraphicalItems():
            if g.GetLayer() != side:
                continue
            if g.GetClass() == "PCB_TEXT":
                rect(*[a + b for a, b in zip(box(g.GetEffectiveTextShape().BBox()), (-.2, -.2, .2, .2))])
                continue
            s = P.SHAPE_POLY_SET()
            g.TransformShapeToPolygon(s, side, mm(.12), mm(.01), P.ERROR_OUTSIDE)
            for i in range(s.OutlineCount()):
                o = s.Outline(i)
                d.polygon([(un(o.CPoint(j).x) / H, un(o.CPoint(j).y) / H) for j in range(o.PointCount())], fill=1)
                for k in range(s.HoleCount(i)):
                    h = s.Hole(i, k)
                    d.polygon([(un(h.CPoint(j).x) / H, un(h.CPoint(j).y) / H) for j in range(h.PointCount())], fill=0)
    a = np.asarray(im, dtype=np.int32)
    return np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))


def fields(board, d, D):
    """The tables on the solder side, between the pin row of a connector and the edge of the board.  Returns their areas."""
    out = []
    for q in d.get("felder", ()):
        f = board.FindFootprintByReference(q["unter"])
        x = sum(xy(p.GetPosition())[0] for p in f.Pads() if p.GetNumber()) / sum(1 for p in f.Pads() if p.GetNumber())
        rows = math.ceil(len(q["zeilen"]) / 2)
        y1 = D - .6
        y0 = y1 - (rows + 1) * ROW - .65
        area = x - FIELD, y0, x + FIELD, y1
        for g in board.GetFootprints():
            for p in g.Pads():
                b = box(p.GetBoundingBox())
                if b[0] < area[2] + PAD and b[2] > area[0] - PAD and b[1] < y1 + PAD and b[3] > y0 - PAD:
                    sys.exit(f"table {q['titel']}: solder joint {g.GetReference()}.{p.GetNumber()} in the way")

        def line(xa, ya, xb, yb):
            s = P.PCB_SHAPE(board, P.SHAPE_T_SEGMENT)
            s.SetStart(P.VECTOR2I(mm(xa), mm(ya)))
            s.SetEnd(P.VECTOR2I(mm(xb), mm(yb)))
            s.SetLayer(BACK)
            s.SetWidth(mm(.15))
            board.Add(s)

        def put(words, left, row, right=None):
            """left, right: distance from the left edge of the table as seen from the solder side, where x runs backwards."""
            w = measure(board, words)[0]
            c = left + w / 2 if right is None else right - w / 2
            t = make(board, words, BACK, (0, 0), 1.0, 0, board)
            t.SetHorizJustify(P.GR_TEXT_H_ALIGN_CENTER)
            t.SetPosition(P.VECTOR2I(mm(area[2] - c), mm(y0 + .25 + (row + .5) * ROW)))        # one base line for the whole row
            board.Add(t)
            return c - w / 2, c + w / 2
        for xa, ya, xb, yb in ((area[0], y0, area[2], y0), (area[0], y1, area[2], y1), (area[0], y0, area[0], y1), (area[2], y0, area[2], y1), (area[0], y0 + ROW + .4, area[2], y0 + ROW + .4), (x, y0 + ROW + .4, x, y1)):
            line(xa, ya, xb, yb)
        put(q["titel"], .6, 0)
        for col in (0, 1):
            if q["rechts"]:
                put(q["rechts"], 0, 0, FIELD * (col + 1) - .6) if col else None
        for n, (ref, words, state) in enumerate(q["zeilen"]):
            col, row = divmod(n, rows)
            a = col * FIELD + .6
            put(ref, a, row + 1.1)
            _, end = put(words, a + 5.6, row + 1.1)
            begin = put(state, 0, row + 1.1, (col + 1) * FIELD - .6)[0] if state else (col + 1) * FIELD - .3
            if end + .4 > begin:
                sys.exit(f"table {q['titel']}: {ref} is {end + .4 - begin:.1f} mm too long")
        pins = max(box(p.GetBoundingBox())[3] for p in f.Pads() if p.GetNumber())
        out.append((area[0], min(y0, pins), area[2], y1))       # keep the gap above free too: the name of the connector goes between its pin rows
    return out


def outside(x, y, b):
    """Distance of points from a box."""
    return np.hypot(np.maximum(np.maximum(b[0] - x, x - b[2]), 0), np.maximum(np.maximum(b[1] - y, y - b[3]), 0))


def places(t, board, S, bodies):
    """All places without an obstacle: rows (cost, x, y, half width, half height, variant, size, angle), cheapest first."""
    b, reach = t.body, 4.5 if t.pin else 5.0
    step = 0.1 if t.pin else 0.2 if (b[2] - b[0]) * (b[3] - b[1]) < 150 else 0.4
    gx, gy = np.meshgrid(np.arange(b[0] - reach, b[2] + reach, step), np.arange(b[1] - reach, b[3] + reach, step))
    gx, gy = gx.ravel(), gy.ravel()
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    along = b[2] - b[0] >= b[3] - b[1]
    kind = t.ref.rstrip("0123456789")
    others = [(r, o) for r, o in bodies.items() if r != t.ref and outside(cx, cy, o) < 40]
    out = []
    for n, words in enumerate(t.words):
        w1, h1, *_ = measure(board, words)
        for size in SIZES:
            for angle in (0, 90):
                w, h = ((w1, h1) if angle == 0 else (h1, w1))
                w, h = w * size / 2, h * size / 2
                x0, y0, x1, y1 = (np.round((gx - w) / H).astype(int), np.round((gy - h) / H).astype(int), np.round((gx + w) / H).astype(int) + 1, np.round((gy + h) / H).astype(int) + 1)
                ok = (x0 >= 0) & (y0 >= 0) & (x1 < S.shape[1]) & (y1 < S.shape[0])
                i = np.flatnonzero(ok)
                i = i[S[y1[i], x1[i]] - S[y0[i], x1[i]] - S[y1[i], x0[i]] + S[y0[i], x0[i]] == 0]
                if not len(i):
                    continue
                x, y = gx[i], gy[i]
                c = 14 * (SIZES[0] - size) + (12 if size < 1 else 0) + 0.8 * n
                if t.pin:                               # beside its pin
                    c = c + 6 * np.minimum(abs(x - cx), abs(y - cy)) + 1.5 * np.hypot(np.maximum(abs(x - cx) - w, 0), np.maximum(abs(y - cy) - h, 0))
                else:
                    c = c + 4 * outside(x, y, b) + 0.25 * np.hypot(x - cx, y - cy) + (1.5 if (angle == 0) != along else 0)
                near = np.full(len(i), 1e9)
                for r, o in others:
                    over = np.maximum(np.minimum(x + w, o[2]) - np.maximum(x - w, o[0]), 0) * np.maximum(np.minimum(y + h, o[3]) - np.maximum(y - h, o[1]), 0) / (4 * w * h)
                    c = c + over * (40 if t.side == FRONT else 12)     # in front it disappears under the other part
                    if r.rstrip("0123456789") == kind:
                        near = np.minimum(near, outside(x, y, o))
                c = c + np.where(near < outside(x, y, bodies[t.ref]) + .3, 15, 0)       # must not look like the text of the neighbour
                if t.pin:                               # clearly nearer to its own pin than to any other
                    gap = {q.GetNumber(): np.hypot(np.maximum(abs(x - xy(q.GetPosition())[0]) - w, 0), np.maximum(abs(y - xy(q.GetPosition())[1]) - h, 0)) for q in t.fp.Pads()}
                    c = c + np.where(gap.pop(t.pin) + .5 > np.min(list(gap.values()), axis=0), 1e3, 0)
                if t.pin and t.side == FRONT:
                    o = bodies[t.ref]
                    c = c + 22 * ((x > o[0]) & (x < o[2]) & (y > o[1]) & (y < o[3]))
                c = np.broadcast_to(c, x.shape)
                k = np.argsort(c)[:1500]
                k = k[c[k] < 900]
                out.append(np.column_stack([c[k], x[k], y[k], np.full(len(k), w), np.full(len(k), h), np.full(len(k), n), np.full(len(k), size), np.full(len(k), angle)]))
    if not out:
        return np.zeros((0, 8))
    a = np.concatenate(out)
    return a[np.argsort(a[:, 0], kind="stable")][:12000]


def solve(texts, can, rounds=14, push=25.0):
    """Every text gets its cheapest free place; who has none (or only an expensive one) may push others away."""
    n = len(texts)
    pos, heat = np.full((n, 4), 1e6), np.zeros(n)
    now = [None] * n
    todo = collections.deque(sorted((i for i in range(n) if len(can[i])), key=lambda i: len(can[i])))
    best, moves = (math.inf, None), 0
    while todo and moves < rounds * n:
        moves += 1
        i = todo.popleft()
        a = can[i]
        pos[i] = 1e6
        near = np.flatnonzero((abs(pos[:, 0] - a[:, 1].mean()) < 60) & (abs(pos[:, 1] - a[:, 2].mean()) < 60))
        hit = (abs(a[:, 1:2] - pos[near, 0]) < a[:, 3:4] + pos[near, 2] + GAP) & (abs(a[:, 2:3] - pos[near, 1]) < a[:, 4:5] + pos[near, 3] + GAP)
        k = int(np.argmin(a[:, 0] + (hit * (push + heat[near])).sum(1)))
        for j in near[hit[k]]:
            pos[j], now[j] = 1e6, None
            heat[j] += 4
            todo.append(j)
        pos[i], now[i] = a[k, 1:5], k
        if not todo:
            cost = sum(can[j][now[j], 0] for j in range(n) if now[j] is not None)
            if cost < best[0] - .1:
                best = cost, list(now)
                todo.extend(sorted((j for j in range(n) if now[j] is not None), key=lambda j: -can[j][now[j], 0]))     # once more, the worst first
    return best[1] or now


def main():
    src, dst = sys.argv[1:3]
    d = json.loads(DATEN.read_text(encoding="utf-8"))
    b = P.LoadBoard(src)
    clean(b, d["stifte"])
    bb = b.GetBoardEdgesBoundingBox()
    W, D = round(un(bb.GetRight()) - .05, 1), round(un(bb.GetBottom()) - .05, 1)
    bodies = {}
    for f in b.GetFootprints():
        c = f.GetCourtyard(P.F_CrtYd)
        bodies[f.GetReference()] = box(c.BBox() if c.OutlineCount() else f.GetBoundingBox(False))
    texts = []
    for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
        r = f.GetReference()
        both, name = d["beide"].get(r), d["namen"].get(r)
        value = d["vorn"].get(r, both or f.GetValue())   # "" = nothing on this side
        extra = both or name
        if r[0] != "W" and value:
            texts.append(Text(f, FRONT, [value] + ([value.replace(" ", "\n", 1)] if " " in value else []), bodies[r]))
        texts.append(Text(f, BACK, [f"{r} {extra}", f"{r}\n{extra}"] if extra else [r], bodies[r]))
        for pin, words in d["stifte"].get(r, {}).items():
            for side in (FRONT, BACK):
                texts.append(Text(f, side, [words], box(f.FindPadByNumber(pin).GetBoundingBox()), pin))
    small, missing, areas = [], [], fields(b, d, D)
    for side in (FRONT, BACK):
        S = obstacles(b, side, W, D, areas if side == BACK else ())
        mine = [t for t in texts if t.side == side]
        can = [places(t, b, S, bodies) for t in mine]
        for t, a, k in zip(mine, can, solve(mine, can)):
            if k is None:
                missing.append(t)
                continue
            cost, x, y, _, _, n, size, angle = a[k]
            t.fp.Add(make(t.fp, t.words[int(n)], side, (x, y), float(size), float(angle), b))
            if size < 1:
                small.append((t, float(size)))
            if cost > 25:
                print(f"far or hidden: {t} cost {cost:.0f}")
    w1, h1, *_ = measure(b, d["platine"])
    size = min(2.2, (SIDE - 1.2) / h1, (D - 24) / w1)
    b.Add(make(b, d["platine"], FRONT, (SIDE / 2, D / 2), round(size, 2), 90, b))
    b.Add(make(b, d["platine"], P.B_Cu, (SIDE / 2, D / 2), round(size, 2), 90, b, .16))
    b.Add(make(b, d["platine"], P.B_Mask, (SIDE / 2, D / 2), round(size, 2), 90, b, .22))      # no mask on the letters: they get tinned
    print(f"title {round(size, 2)} mm high, {size * w1:.0f} mm long; {len(texts)} texts, {len(small)} smaller than 1 mm, {len(missing)} without a place", *missing)
    b.Save(dst)


if __name__ == "__main__":
    main()
