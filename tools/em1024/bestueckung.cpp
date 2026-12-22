// Placement of the EM1024/MMU board by simulated annealing: moves, turns and exchanges parts, exchanges equivalent pins.
// Input and output are the text files of bestueckung.py.  Usage: bestueckung IN OUT SEED MOVES_A MOVES_B; MOVES_A = 0 starts from the placement in IN
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace std;
typedef float F;
struct Rect { F x0, y0, x1, y1; };
struct Pad { F x, y; int net; };
struct Sub { string ref; int p0, p1; F left, width; int fixed; };                // part of a rigid row: its pads, its left edge in the row
struct Item { string ref; char kind; Rect box; F x, y; int rot; F turncost; vector<Pad> pads; Rect r; vector<F> ax, ay; vector<Sub> sub; };
struct Group { int per; vector<vector<pair<int, int>>> slot; vector<int> need, cap; };
struct Net { vector<pair<int, int>> pads; F w; F len; int first, n; bool real; };

static vector<Item> it; static vector<Net> net; static vector<Group> grp; static vector<Rect> obst;
static F W, D, rearL, rearR, side; static F lambda = 0.05f, wc = 0; static bool useX = false;
static vector<F> ex0, ey0, ex1, ey1; static vector<int> enet; static mt19937_64 rng;
static F rnd() { return (rng() >> 40) * (1.0f / 16777216.0f); }
static int rint_(int n) { return int(rng() % n); }

static void place(Item& a) {
    static const int C[4] = {1, 0, -1, 0}, S[4] = {0, 1, 0, -1};
    F c = C[a.rot], s = S[a.rot];                                   // KiCad: x' = x cos + y sin, y' = -x sin + y cos
    auto X = [&](F x, F y) { return a.x + x * c + y * s; };
    auto Y = [&](F x, F y) { return a.y - x * s + y * c; };
    F u0 = X(a.box.x0, a.box.y0), u1 = X(a.box.x1, a.box.y1), v0 = Y(a.box.x0, a.box.y0), v1 = Y(a.box.x1, a.box.y1);
    a.r = {min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)};
    for (size_t i = 0; i < a.pads.size(); i++) a.ax[i] = X(a.pads[i].x, a.pads[i].y), a.ay[i] = Y(a.pads[i].x, a.pads[i].y);
}
static F over(const Rect& a, const Rect& b) {
    const F TOL = 0.32f;                                            // half a grid step; the boxes contain a margin of 0.3 or more on every side
    F w = min(a.x1, b.x1) - max(a.x0, b.x0) - TOL, h = min(a.y1, b.y1) - max(a.y0, b.y0) - TOL;
    return w > 0 && h > 0 ? w * h + 4 * min(w, h) : 0;
}
static F overlap(int i, int skip = -1) {
    const Item& a = it[i]; F s = 0;
    for (int j = 0; j < (int)it.size(); j++) if (j != i && j != skip) s += over(a.r, it[j].r);
    if (a.kind == 'M') {
        for (auto& o : obst) s += over(a.r, o);
        F w = a.r.x1 - a.r.x0, h = a.r.y1 - a.r.y0;
        F ox = max(0.f, side - a.r.x0) + max(0.f, a.r.x1 - W + side), oy = max(0.f, 1 - a.r.y0) + max(0.f, a.r.y1 - D + 1);
        s += ox * (h + 4) + oy * (w + 4);
    } else if (a.kind == 'R') s += 20 * (max(0.f, rearL - a.r.x0) + max(0.f, a.r.x1 - rearR));
    return s;
}
// Soft groups: every part costs its distance to the centre of the group, or to the plug it belongs to.
struct Cluster { F w; int anchor; vector<int> m; };
static vector<Cluster> clu;
static F cohesion(int a, int b) {
    F s = 0;
    for (int c = 0; c < (int)clu.size(); c++) {
        const Cluster& C = clu[c]; bool hit = false;
        for (int k : C.m) if (k == a || k == b) hit = true;
        if (C.anchor == a || (b >= 0 && C.anchor == b)) hit = true;
        if (!hit) continue;
        F x = 0, y = 0;
        if (C.anchor >= 0) { const Rect& r = it[C.anchor].r; x = (r.x0 + r.x1) / 2; y = (r.y0 + r.y1) / 2; }
        else { for (int k : C.m) x += (it[k].r.x0 + it[k].r.x1) / 2, y += (it[k].r.y0 + it[k].r.y1) / 2; x /= C.m.size(); y /= C.m.size(); }
        for (int k : C.m) s += C.w * (fabsf((it[k].r.x0 + it[k].r.x1) / 2 - x) + fabsf((it[k].r.y0 + it[k].r.y1) / 2 - y));
    }
    return s;
}
static F turn(int i) { const Item& a = it[i]; return a.rot == 0 ? 0 : a.rot == 2 ? a.turncost * 0.5f : a.turncost; }

static const F BEND = 0.5f;
static void tree(int n) {                                           // minimum spanning tree, Manhattan length
    Net& N = net[n]; int k = N.pads.size(); static F x[256], y[256], d[256]; static int from[256]; static bool in[256];
    for (int i = 0; i < k; i++) { auto [a, b] = N.pads[i]; x[i] = it[a].ax[b]; y[i] = it[a].ay[b]; d[i] = 1e9; in[i] = false; }
    F len = 0; int cur = 0, e = N.first; in[0] = true;
    for (int s = 1; s < k; s++) {
        int best = -1;
        for (int i = 0; i < k; i++) if (!in[i]) {
            F u = fabsf(x[i] - x[cur]), v = fabsf(y[i] - y[cur]), q = u + v + BEND * min(u, v);     // a straight connection is worth more
            if (q < d[i]) d[i] = q, from[i] = cur;
            if (best < 0 || d[i] < d[best]) best = i;
        }
        in[best] = true; len += d[best];
        ex0[e] = x[best]; ey0[e] = y[best]; ex1[e] = x[from[best]]; ey1[e] = y[from[best]]; e++; cur = best;
    }
    N.len = len;
}
// Density of the wiring: length of wire (mm) in every cell, each connection half on either way round its corner; a pad counts as PAD mm.
static const F CELL = 10, FULL = 90, PAD = 3, KC = 0.05f;           // cost KC * (load - FULL)^2 of a cell
static vector<F> load, room; static int cx, cy; static double dense = 0; static bool useD = false;
static void put(int i, int j, F v) {
    int c = min(max(j, 0), cy - 1) * cx + min(max(i, 0), cx - 1);
    F& l = load[c]; F f = room[c], a = max(0.f, l - f); l += v; F b = max(0.f, l - f); dense += KC * (b * b - a * a);
}
static void wire(F a, F b, F c, bool hor, F s) {
    if (a > b) swap(a, b);
    int k = int(floorf(c / CELL));
    for (int i = int(floorf(a / CELL)); i * CELL < b; i++) {
        F l = min(b, (i + 1) * CELL) - max(a, i * CELL);
        if (l > 0) { if (hor) put(i, k, s * l); else put(k, i, s * l); }
    }
}
static void loadNet(int n, F s) {
    if (!net[n].real) return;
    for (int e = net[n].first; e < net[n].first + net[n].n; e++) {
        wire(ex0[e], ex1[e], ey0[e], true, s / 2); wire(ex0[e], ex1[e], ey1[e], true, s / 2);
        wire(ey0[e], ey1[e], ex0[e], false, s / 2); wire(ey0[e], ey1[e], ex1[e], false, s / 2);
    }
}
static void loadItem(int i, F s) { for (size_t k = 0; k < it[i].pads.size(); k++) put(int(it[i].ax[k] / CELL), int(it[i].ay[k] / CELL), s * PAD); }
static void loadAll() {
    cx = int(ceilf(W / CELL)); cy = int(ceilf(D / CELL)); load.assign(cx * cy, 0); room.resize(cx * cy, FULL); dense = 0;
    for (int n = 0; n < (int)net.size(); n++) loadNet(n, 1);
    for (int i = 0; i < (int)it.size(); i++) loadItem(i, 1);
}
static vector<char> mark;                                           // nets of the current move
static int crossings(const vector<int>& ns) {                       // crossings that involve the given nets, each pair once
    int total = 0, twice = 0, E = enet.size(); static vector<int> me; me.assign(E, 0);
    for (int n : ns) for (int e = net[n].first; e < net[n].first + net[n].n; e++) me[e] = 1;
    const F *X0 = ex0.data(), *Y0 = ey0.data(), *X1 = ex1.data(), *Y1 = ey1.data(); const int *M = me.data(), *EN = enet.data();
    for (int n : ns) for (int e = net[n].first; e < net[n].first + net[n].n; e++) {
        F ax = X0[e], ay = Y0[e], bx = X1[e] - ax, by = Y1[e] - ay; int c = 0, t = 0;
#pragma GCC ivdep
        for (int f = 0; f < E; f++) {
            F px = X0[f] - ax, py = Y0[f] - ay, qx = X1[f] - ax, qy = Y1[f] - ay;
            F s1 = bx * py - by * px, s2 = bx * qy - by * qx, dx = qx - px, dy = qy - py;
            F s3 = dx * (-py) - dy * (-px), s4 = dx * (by - py) - dy * (bx - px);
            int h = (s1 * s2 < 0) & (s3 * s4 < 0) & (EN[f] != n);
            c += h; t += h & M[f];
        }
        total += c; twice += t;
    }
    return total - twice / 2;
}
static vector<int> touched;
static void touch(int n) { if (n >= 0 && !mark[n]) mark[n] = 1, touched.push_back(n); }
static void touchItem(int i) { for (auto& p : it[i].pads) touch(p.net); }
static F netcost(int& xc) {
    F s = 0; for (int n : touched) s += net[n].len * net[n].w;
    xc = useX ? crossings(touched) : 0; return s + wc * xc;
}
static void swapSlots(Group& g, int s, int t) {
    for (int k = 0; k < g.per; k++) {
        auto a = g.slot[s][k], b = g.slot[t][k]; int na = it[a.first].pads[a.second].net, nb = it[b.first].pads[b.second].net;
        if (na == nb) continue;
        int ia = -1, ib = -1;
        if (na >= 0) ia = find(net[na].pads.begin(), net[na].pads.end(), a) - net[na].pads.begin();
        if (nb >= 0) ib = find(net[nb].pads.begin(), net[nb].pads.end(), b) - net[nb].pads.begin();
        if (ia >= 0) net[na].pads[ia] = b;
        if (ib >= 0) net[nb].pads[ib] = a;
        it[a.first].pads[a.second].net = nb; it[b.first].pads[b.second].net = na;
    }
    swap(g.need[s], g.need[t]);
}
static void shift(int i, F dx, F dy) {
    Item& a = it[i]; if (a.kind == 'X') return;
    a.x += dx; if (a.kind == 'M') a.y += dy;
    place(a);
    F x = 0, y = 0;
    if (a.kind == 'M') {
        x = max(0.f, side - a.r.x0) - max(0.f, a.r.x1 - W + side); y = max(0.f, 1 - a.r.y0) - max(0.f, a.r.y1 - D + 1);
    } else x = max(0.f, rearL - a.r.x0) - max(0.f, a.r.x1 - rearR);
    a.x += x; a.y += y; place(a);
}
static bool push(int rounds) {                                      // press overlapping parts apart along the shorter way
    for (int k = 0; k < rounds; k++) {
        bool any = false;
        for (int i = 0; i < (int)it.size(); i++) shift(i, 0, 0);     // bring back what lies beside the board
        for (int i = 0; i < (int)it.size(); i++) {
            auto apart = [&](const Rect& q, int j) {
                const Rect p = it[i].r; F w = min(p.x1, q.x1) - max(p.x0, q.x0) - 0.05f, h = min(p.y1, q.y1) - max(p.y0, q.y0) - 0.05f;
                if (w <= 0 || h <= 0) return;
                any = true; bool horizontal = it[i].kind == 'R' && j >= 0 && it[j].kind == 'R' ? true : rnd() < 0.12f ? w > h : w < h;
                F s = horizontal ? (p.x0 + p.x1 < q.x0 + q.x1 ? -1 : 1) : (p.y0 + p.y1 < q.y0 + q.y1 ? -1 : 1);
                F share = j < 0 || it[j].kind == 'X' ? 1 : it[i].kind == 'X' ? 0 : it[j].kind == 'R' && !horizontal ? 1 : it[i].kind == 'R' && !horizontal ? 0 : 0.5f;
                F m = min((horizontal ? w : h) + 0.06f, 1.5f) * s;
                if (share > 0) shift(i, horizontal ? m * share : 0, horizontal ? 0 : m * share);
                if (share < 1) shift(j, horizontal ? -m * (1 - share) : 0, horizontal ? 0 : -m * (1 - share));
            };
            for (int j = i + 1; j < (int)it.size(); j++) apart(it[j].r, j);
            if (it[i].kind == 'M') for (auto& o : obst) apart(o, -1);
        }
        if (!any) break;
    }
    for (int n = 0; n < (int)net.size(); n++) tree(n);
    for (int i = 0; i < (int)it.size(); i++) if (overlap(i) > 0) return false;
    return true;
}
static void reorder(Item& a) {                                      // exchange two parts of a row; the ones between move up
    int n = a.sub.size();
    F x = a.sub[0].left; for (auto& s : a.sub) x = min(x, s.left);
    vector<int> order(n); for (int k = 0; k < n; k++) order[k] = k;
    sort(order.begin(), order.end(), [&](int p, int q) { return a.sub[p].left < a.sub[q].left; });
    int i = rint_(n), j = rint_(n - 1); if (j >= i) j++;
    if (a.sub[order[i]].fixed || a.sub[order[j]].fixed) return;
    swap(order[i], order[j]);
    for (int k : order) {
        Sub& s = a.sub[k]; F d = x - s.left;
        for (int p = s.p0; p < s.p1; p++) a.pads[p].x += d;
        s.left = x; x += s.width;
    }
}
static void run(long moves, F T0, F T1, F l0, F l1) {
    vector<int> mov; for (int i = 0; i < (int)it.size(); i++) if (it[i].kind != 'X' || it[i].sub.size() > 1) mov.push_back(i);
    vector<int> big; for (int i : mov) if (it[i].pads.size() > 8 && it[i].kind == 'M') big.push_back(i);
    if (useD) loadAll();
    for (long m = 0; m < moves; m++) {
        if (useD && m % 100000 == 99999) loadAll();                 // rounding errors
        F f = F(m) / moves, T = T0 * powf(T1 / T0, f); lambda = l0 * powf(l1 / l0, f);
        touched.clear(); F r = rnd(); int a = -1, b = -1, g = -1, s = 0, t = 0; Item oa, ob; F before = 0, after = 0; int xb, xa;
        static vector<F> sx0, sy0, sx1, sy1;
        if (r < 0.35f && !grp.empty()) {
            g = rint_(grp.size()); Group& G = grp[g]; s = rint_(G.slot.size()); t = rint_(G.slot.size());
            if (s == t || G.need[s] > G.cap[t] || G.need[t] > G.cap[s]) continue;
            for (int k = 0; k < G.per; k++) for (int q : {s, t}) { auto p = G.slot[q][k]; touch(it[p.first].pads[p.second].net); }
        } else {
            a = (rnd() < 0.5f) ? big[rint_(big.size())] : mov[rint_(mov.size())];
            if (it[a].kind == 'X') r = 0.6f;                        // a fixed row: only its order changes
            oa = it[a]; touchItem(a);
            if (r > 0.75f) {
                do b = rnd() < 0.6f && it[a].pads.size() > 8 ? big[rint_(big.size())] : mov[rint_(mov.size())]; while (b == a);
                if (it[b].kind != it[a].kind) { for (int n : touched) mark[n] = 0; continue; }
                ob = it[b]; touchItem(b);
            }
            before += lambda * (overlap(a) + (b >= 0 ? overlap(b, a) : 0)) + turn(a) + (b >= 0 ? turn(b) : 0) + cohesion(a, b);
        }
        before += netcost(xb);
        double d0 = dense;
        if (useD) { for (int n : touched) loadNet(n, -1); if (a >= 0) loadItem(a, -1); if (b >= 0) loadItem(b, -1); }
        sx0.clear(); sy0.clear(); sx1.clear(); sy1.clear();
        for (int n : touched) for (int e = net[n].first; e < net[n].first + net[n].n; e++)
            sx0.push_back(ex0[e]), sy0.push_back(ey0[e]), sx1.push_back(ex1[e]), sy1.push_back(ey1[e]);
        static vector<F> sl; sl.clear(); for (int n : touched) sl.push_back(net[n].len);
        if (g >= 0) swapSlots(grp[g], s, t);
        else {
            const F G = 0.635f; Item& A = it[a];
            auto snap = [&](F v) { return roundf(v / G) * G; };
            if (b >= 0) {                                           // exchange the centres
                Item& B = it[b]; F ax = (A.r.x0 + A.r.x1) / 2, ay = (A.r.y0 + A.r.y1) / 2, bx = (B.r.x0 + B.r.x1) / 2, by = (B.r.y0 + B.r.y1) / 2;
                if (A.kind == 'M' && rnd() < 0.4f) swap(A.rot, B.rot);
                place(A); place(B);
                A.x += snap(bx - (A.r.x0 + A.r.x1) / 2); B.x += snap(ax - (B.r.x0 + B.r.x1) / 2);
                if (A.kind == 'M') A.y += snap(by - (A.r.y0 + A.r.y1) / 2), B.y += snap(ay - (B.r.y0 + B.r.y1) / 2);
                place(B);
            } else if (A.sub.size() > 1 && r > 0.55f) {
                reorder(A);
            } else if (A.kind == 'M' && r > 0.62f) {
                F cx = (A.r.x0 + A.r.x1) / 2, cy = (A.r.y0 + A.r.y1) / 2; A.rot = (A.rot + 1 + rint_(3)) & 3; place(A);
                A.x += snap(cx - (A.r.x0 + A.r.x1) / 2); A.y += snap(cy - (A.r.y0 + A.r.y1) / 2);
            } else {
                F R = 1.3f + (l0 > 1e4f ? 6 : 90 * powf(1 - f, 2.f)) * rnd();
                if (rnd() < 0.3f) R = 1.3f;
                A.x += snap((rnd() * 2 - 1) * R); if (A.kind == 'M') A.y += snap((rnd() * 2 - 1) * R);
            }
            place(A);
            after += lambda * (overlap(a) + (b >= 0 ? overlap(b, a) : 0)) + turn(a) + (b >= 0 ? turn(b) : 0) + cohesion(a, b);
        }
        for (int n : touched) tree(n);
        after += netcost(xa);
        if (useD) { for (int n : touched) loadNet(n, 1); if (a >= 0) loadItem(a, 1); if (b >= 0) loadItem(b, 1); after += F(dense - d0); }
        if (after > before && rnd() >= expf((before - after) / T)) {
            if (useD) { for (int n : touched) loadNet(n, -1); if (a >= 0) loadItem(a, -1); if (b >= 0) loadItem(b, -1); }
            if (g >= 0) swapSlots(grp[g], s, t);
            else { it[a] = oa; if (b >= 0) it[b] = ob; }
            size_t q = 0;
            for (size_t k = 0; k < touched.size(); k++) {
                Net& N = net[touched[k]]; N.len = sl[k];
                for (int e = N.first; e < N.first + N.n; e++, q++) ex0[e] = sx0[q], ey0[e] = sy0[q], ex1[e] = sx1[q], ey1[e] = sy1[q];
            }
            if (useD) { for (int n : touched) loadNet(n, 1); if (a >= 0) loadItem(a, 1); if (b >= 0) loadItem(b, 1); }
        }
        for (int n : touched) mark[n] = 0;
    }
}
static void report(const char* w) {
    F len = 0, wl = 0, ov = 0; vector<int> all; for (int n = 0; n < (int)net.size(); n++) { all.push_back(n); wl += net[n].len * net[n].w; if (net[n].w > 0) len += net[n].len; }
    for (int i = 0; i < (int)it.size(); i++) ov += overlap(i);
    loadAll();
    fprintf(stderr, "%s length %.0f weighted %.0f crossings %d overlap %.1f density %.0f fullest %.0f\n", w, len, wl, crossings(all), ov, dense, *max_element(load.begin(), load.end()));
}
int main(int argc, char** argv) {
    if (argc != 6) return 2;
    ifstream in(argv[1]); rng.seed(atoi(argv[3]) * 7919 + 1); string k;
    while (in >> k) {
        if (k == "BOARD") in >> W >> D >> rearL >> rearR >> side;
        else if (k == "OBST") { Rect r; in >> r.x0 >> r.y0 >> r.x1 >> r.y1; obst.push_back(r); }
        else if (k == "NET") { Net n; string name; in >> name >> n.w; n.real = name.compare(0, 4, "link") != 0; net.push_back(n); }
        else if (k == "ITEM") {
            Item a; int n; in >> a.ref >> a.kind >> a.box.x0 >> a.box.y0 >> a.box.x1 >> a.box.y1 >> a.x >> a.y >> a.rot >> a.turncost >> n;
            for (int i = 0; i < n; i++) { Pad p; in >> p.x >> p.y >> p.net; a.pads.push_back(p); if (p.net >= 0) net.at(p.net).pads.push_back({(int)it.size(), i}); }
            a.ax.resize(n); a.ay.resize(n); it.push_back(a);
        } else if (k == "SUB") {                                    // belongs to the last ITEM
            Sub s; in >> s.ref >> s.p0 >> s.p1 >> s.left >> s.width >> s.fixed; it.back().sub.push_back(s);
        } else if (k == "ROOM") {                                   // a cell where the router failed takes less wire
            int c; F f; in >> c >> f; if (c >= (int)room.size()) room.resize(c + 1, FULL); room[c] = f;
        } else if (k == "CLUSTER") {
            Cluster c; int n; in >> c.w >> c.anchor >> n; c.m.resize(n); for (int& v : c.m) in >> v; clu.push_back(c);
        } else if (k == "GROUP") {
            Group g; int n; in >> n >> g.per;
            for (int i = 0; i < n; i++) { int nd, cp; in >> nd >> cp; g.need.push_back(nd); g.cap.push_back(cp); vector<pair<int, int>> v(g.per); for (auto& p : v) in >> p.first >> p.second; g.slot.push_back(v); }
            grp.push_back(g);
        } else { cerr << "bad line " << k << "\n"; return 2; }
    }
    for (auto& a : it) {
        if (a.kind == 'M' && atol(argv[4]) > 0) a.x = 20 + rnd() * (W - 40), a.y = 25 + rnd() * (D - 60);
        place(a);
    }
    int e = 0;
    for (int n = 0; n < (int)net.size(); n++) { net[n].first = e; net[n].n = max(0, (int)net[n].pads.size() - 1); for (int i = 0; i < net[n].n; i++) enet.push_back(n), e++; }
    ex0.resize(e); ey0.resize(e); ex1.resize(e); ey1.resize(e); mark.assign(net.size(), 0);
    for (int n = 0; n < (int)net.size(); n++) tree(n);
    bool fresh = atol(argv[4]) > 0; report("start");
    if (fresh) run(atol(argv[4]), 400, 15, 0.02f, 8);
    report("A");
    useX = useD = true; wc = 8; run(atol(argv[5]), fresh ? 60 : 35, 2, 8, 40); report("B");
    run(atol(argv[5]) / 4, 2, 0.5f, 40, 400); report("C");
    // the last polish cannot create new overlaps: every move with one is refused
    if (push(20000)) { report("D"); run(atol(argv[5]) / 2, 10, 0.5f, 1e5f, 1e5f); }
    report("E");
    loadAll(); ofstream out(argv[2]);
    for (auto& a : it) { out << a.ref << " " << a.x << " " << a.y << " " << a.rot; for (auto& p : a.pads) out << " " << p.net; out << "\n"; }
    for (auto& a : it) for (auto& s : a.sub) out << "SUB " << s.ref << " " << s.left << "\n";
    F len = 0, ov = 0; vector<int> all; for (int n = 0; n < (int)net.size(); n++) all.push_back(n), len += net[n].len * net[n].w;
    for (int i = 0; i < (int)it.size(); i++) ov += overlap(i);
    out << "RESULT " << len << " " << crossings(all) << " " << ov << " " << dense << "\n";
}
