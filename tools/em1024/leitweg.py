"""Orthogonal wire router for one schematic sheet.  Stdlib only, deterministic.

Grid of W x H nodes.  A net is a set of edges; two nets may share a node only where both run straight through it at right
angles (a crossing).  Nets that are in the way may be ripped up and routed again.
"""
import heapq

R, D, L, U = range(4)
DX, DY = (1, 0, -1, 0), (0, 1, 0, -1)
STEP, BEND, CROSS, AHEAD, NEAR, RIP = 1.0, 4.0, 2.5, 5.0, 2.0, 60.0
PASSES = 4


class Net:
    def __init__(self, idx, name, bus=False):
        self.idx, self.name, self.bus = idx, name, bus
        self.frags = []                 # fixed pieces to connect: lists of nodes
        self.fixed = set()              # fixed edges (node, direction R or D)
        self.edges = set()              # routed edges
        self.flag = None                # wanted flag length in nodes, 0 = none
        self.flagpos = None             # (node, direction, cells)
        self.rips = 0
        self.exits = {}                 # pin node -> the only direction a wire may leave it


class Router:
    def __init__(self, w, h):
        self.w, self.h, n = w, h, w * h
        self.step = (1, w, -1, -w)
        self.hard = bytearray(n)        # bodies, texts, margins
        self.pin = [0] * n              # node belongs to a fixed piece of net idx
        self.soft = [0] * n             # node in front of a pin of net idx (avoided by others)
        self.hh, self.vv, self.ff = [0] * n, [0] * n, [0] * n
        self.hist = [0.0] * n
        self.nets = {}
        for x in range(w):
            for y in range(h):
                if x < 6 or y < 6 or x >= w - 6 or y >= h - 6:
                    self.hard[y * w + x] = 1

    def node(self, x, y):
        return y * self.w + x

    def xy(self, n):
        return n % self.w, n // self.w

    def block(self, x0, y0, x1, y1):
        for y in range(max(0, y0), min(self.h - 1, y1) + 1):
            for x in range(max(0, x0), min(self.w - 1, x1) + 1):
                self.hard[y * self.w + x] = 1

    # ------------------------------------------------------------ occupancy
    def masks(self, net):
        m = {}
        for e in (net.edges, net.fixed):
            for n, d in e:
                m[n] = m.get(n, 0) | 1 << d
                o = n + self.step[d]
                m[o] = m.get(o, 0) | 1 << (d ^ 2)
        return m

    def mark(self, net, on):
        k = net.idx if on else 0
        for n, m in self.masks(net).items():
            t = self.hh if m == 5 else self.vv if m == 10 else self.ff
            if on or t[n] == net.idx:
                t[n] = k
        if net.flagpos:
            for c in net.flagpos[2]:
                self.ff[c] = k

    def rip(self, net):
        self.mark(net, False)
        net.edges, net.flagpos = set(), None
        net.rips += 1

    # ------------------------------------------------------------ search
    def other(self, n, d, k):
        """Nets in conflict when net k enters node n in direction d; second value: a crossing."""
        bad = []
        f = self.ff[n]
        if f and f != k:
            bad.append(f)
        same, perp = (self.vv[n], self.hh[n]) if d & 1 else (self.hh[n], self.vv[n])
        if same and same != k:
            bad.append(same)
        return bad, bool(perp and perp != k)

    def flag_at(self, n, k, length):
        """Free place for a flag at node n: (direction, cells) or None."""
        for d in (L, R):
            cells = [n + self.step[d] * i for i in range(1, length + 1)]
            x = n % self.w + DX[d] * length
            if not 5 <= x < self.w - 5:
                continue
            if all(not (self.hard[c] or self.pin[c] or self.hh[c] or self.vv[c] or self.ff[c] or self.soft[c] not in (0, k)) for c in cells):
                yield d, cells

    def search(self, net, tree, mask, targets, box):
        """Cheapest way from the tree to one of the target nodes (None = to a free flag place)."""
        k, step, w = net.idx, self.step, self.w
        best, prev, heap, cnt = {}, {}, [], 0
        x0, y0, x1, y1 = box or (0, 0, 0, 0)

        def h(n):
            if not box:
                return 0.0
            x, y = n % w, n // w
            return max(x0 - x, 0, x - x1) + max(y0 - y, 0, y - y1)
        for n in sorted(tree):
            m = mask.get(n, 0)
            cross = (self.hh[n] not in (0, k)) or (self.vv[n] not in (0, k))
            ex = net.exits.get(n)
            if cross or bin(m).count("1") >= 3 or (ex is not None and m):
                continue
            for d in range(4):
                if m >> d & 1 or (ex is not None and d != ex):
                    continue
                # start state: standing on the tree, about to leave in direction d
                c = 0.0 if m in (0, 1 << (d ^ 2)) else 2.0
                s = n * 4 + d
                if c < best.get(s, 1e9):
                    best[s], prev[s] = c, None
                    cnt += 1
                    heapq.heappush(heap, (c + h(n), cnt, s, True))
        while heap:
            _, _, s, start = heapq.heappop(heap)
            c, n, d = best[s], s >> 2, s & 3
            if (s, "done") in prev:
                continue
            prev[s, "done"] = True
            if targets is not None and n in targets and not start:
                return self.path(prev, s), None
            if targets is None:
                if not (self.hh[n] not in (0, k) or self.vv[n] not in (0, k) or self.ff[n] not in (0, k)):
                    for fd, cells in self.flag_at(n, k, net.flag):
                        if fd != d ^ 2 and not mask.get(n, 0) >> fd & 1 and (not start or fd == d):
                            return self.path(prev, s), (n, fd, cells)
            crossing = not start and ((self.vv if not d & 1 else self.hh)[n] not in (0, k))
            for nd in ((d,) if start or crossing else (d, (d + 1) & 3, (d + 3) & 3)):
                o = n + step[nd]
                if self.hard[o] and not (targets and o in targets):
                    continue
                p = self.pin[o]
                if p and p != k:
                    continue
                if o in tree:
                    continue
                if targets and o in targets:
                    ex = net.exits.get(o)
                    if ex is not None and nd ^ 2 != ex:
                        continue
                bad, cr = self.other(o, nd, k)
                if cr and targets and o in targets:
                    continue
                nc = c + STEP + (BEND if nd != d else 0) + self.hist[o]
                nc += CROSS if cr else 0
                nc += RIP * (1 + sum(self.by[b].rips for b in bad)) if bad else 0
                nc += AHEAD if self.soft[o] not in (0, k) else 0
                for side in (step[(nd + 1) & 3], step[(nd + 3) & 3]):
                    q = o + side
                    t = (self.vv if nd & 1 else self.hh)[q]
                    if t and t != k and (net.bus or self.by[t].bus):
                        nc += NEAR
                t = o * 4 + nd
                if nc < best.get(t, 1e9):
                    best[t], prev[t] = nc, s
                    cnt += 1
                    heapq.heappush(heap, (nc + h(o), cnt, t, False))
        return None, None

    @staticmethod
    def path(prev, s):
        out = [s >> 2]
        while prev[s] is not None:
            s = prev[s]
            out.append(s >> 2)
        return out[::-1]

    def add_path(self, net, path):
        for a, b in zip(path, path[1:]):
            d = self.step.index(b - a)
            net.edges.add((a, d) if d < 2 else (b, d ^ 2))

    def route(self, net):
        """Connect all pieces of the net; returns the nets that had to go."""
        frags = [set(f) for f in net.frags]
        tree, rest, victims = frags[0], frags[1:], set()
        while rest or (net.flag and not net.flagpos):
            mask = self.masks(net)
            if rest:
                def dist(f):
                    return min(abs(a % self.w - b % self.w) + abs(a // self.w - b // self.w) for a in f for b in tree)
                i = min(range(len(rest)), key=lambda j: (dist(rest[j]), j))
                tgt = {n for n in rest[i] if bin(mask.get(n, 0)).count("1") < 3}
                xs, ys = [n % self.w for n in tgt], [n // self.w for n in tgt]
                path, _ = self.search(net, tree, mask, tgt, (min(xs), min(ys), max(xs), max(ys)))
            else:
                path, flag = self.search(net, tree, mask, None, None)
            if path is None:
                raise ValueError(f"no way for {net.name}")
            for a, b in zip(path, path[1:]):
                bad, _ = self.other(b, self.step.index(b - a), net.idx)
                victims.update(bad)
            # a bend on a node somebody else runs through
            for a, b, c in zip(path, path[1:], path[2:]):
                if b - a != c - b:
                    victims.update(t for t in (self.hh[b], self.vv[b], self.ff[b]) if t not in (0, net.idx))
            self.add_path(net, path)
            tree |= set(path)
            if rest:
                tree |= rest.pop(i)
            else:
                net.flagpos = flag
        return victims

    def run(self, log=None):
        self.by = {n.idx: n for n in self.nets.values()}

        def size(n):
            p = [self.xy(x) for f in n.frags for x in f]
            return max(a for a, _ in p) - min(a for a, _ in p) + max(b for _, b in p) - min(b for _, b in p)
        for n in self.nets.values():
            self.mark(n, True)
        queue = sorted(self.nets.values(), key=lambda n: (not n.bus, len(n.frags) == 1, size(n), n.idx))
        rounds = 0
        while queue:
            net = queue.pop(0)
            rounds += 1
            if rounds > 40 * len(self.nets):
                raise ValueError("router does not settle: " + net.name)
            self.mark(net, False)
            net.edges, net.flagpos = set(), None
            victims = self.route(net)
            for v in sorted(victims):
                for n in self.masks(self.by[v]):
                    self.hist[n] += 0.5
                self.rip(self.by[v])
                self.mark(self.by[v], True)      # the fixed pieces stay
                if self.by[v] not in queue:
                    queue.append(self.by[v])
            self.mark(net, True)
        # now that everybody has a place: lay every net again, without pushing others away, to straighten detours
        self.hist = [0.0] * (self.w * self.h)
        for _ in range(PASSES):
            before = self.cost()
            for net in sorted(self.nets.values(), key=lambda n: (not n.bus, -len(n.edges), n.idx)):
                old = net.edges, net.flagpos
                was = self.cost(net)
                self.mark(net, False)
                net.edges, net.flagpos = set(), None
                try:
                    ok = not self.route(net)
                except ValueError:
                    ok = False
                if ok:
                    self.mark(net, True)
                    ok = self.cost(net) < was
                    if not ok:
                        self.mark(net, False)
                if not ok:
                    net.edges, net.flagpos = old
                    self.mark(net, True)
            if self.cost() == before:
                break
        if log is not None:
            log.append(rounds)

    def cost(self, only=None):
        """Length, bends and crossings of one net or of all."""
        c = 0
        for net in [only] if only else self.nets.values():
            c += len(net.edges) * STEP
            for n, m in self.masks(net).items():
                c += BEND * (m not in (1, 2, 4, 8, 5, 10)) + CROSS * (m in (5, 10) and (self.vv if m == 5 else self.hh)[n] not in (0, net.idx))
        return c

    # ------------------------------------------------------------ result
    def lines(self, net):
        """Straight runs [(x0, y0, x1, y1)] split at junctions, and the junction nodes."""
        m = self.masks(net)
        dots = sorted(n for n, v in m.items() if bin(v).count("1") >= 3)
        out = []
        for d in (R, D):
            b = 1 << d
            for n in sorted(m):
                if m[n] & b and (not m[n] >> (d ^ 2) & 1 or n in dots):
                    e = n + self.step[d]
                    while m[e] & b and e not in dots:
                        e += self.step[d]
                    out.append((*self.xy(n), *self.xy(e)))
        return out, [self.xy(n) for n in dots]
