// umlegen IN OUT PENALTY HISTORY SECONDS STUBS: closes gaps like luecken.cpp, but may take up signal tracks of other nets ("soft" items);
// their nets go back into the queue and are routed again.  Search: Dijkstra on a 0.1 mm grid, two layers.
//   PENALTY  extra cost of a step through one soft track: high = few tracks are taken up, but long ways
//   HISTORY  cost added to places that were fought over, so that two nets do not push each other out for ever
//   STUBS    passes that remove the loose ends of a net that was taken up (0 = leave them)
// Item: net layers(1 front, 2 back, 3 both) x0 y0 x1 y1 radius group own-radius soft(0 fixed, 1 may be moved, 2 stitching via: may go) id
#include <bits/stdc++.h>
using namespace std; typedef double F;
struct It { int net, lay; F x0, y0, x1, y1, r; int g; F o = 0; int soft = 0, id = -1; bool tot = false; };
static const F G = 0.1; static int NX, NY, N; static vector<It> it; static F W, D;
static F segd(F px, F py, const It& a) { F dx = a.x1 - a.x0, dy = a.y1 - a.y0, l = dx * dx + dy * dy, t = l > 0 ? clamp(((px - a.x0) * dx + (py - a.y0) * dy) / l, 0.0, 1.0) : 0; return hypot(px - a.x0 - t * dx, py - a.y0 - t * dy); }
static F dist(const It& a, const It& b) { return min({segd(a.x0, a.y0, b), segd(a.x1, a.y1, b), segd(b.x0, b.y0, a), segd(b.x1, b.y1, a)}); }
static bool cross(const It& a, const It& b) { auto o = [](F ax, F ay, F bx, F by, F cx, F cy) { return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax); };
    return o(a.x0, a.y0, a.x1, a.y1, b.x0, b.y0) * o(a.x0, a.y0, a.x1, a.y1, b.x1, b.y1) < 0 && o(b.x0, b.y0, b.x1, b.y1, a.x0, a.y0) * o(b.x0, b.y0, b.x1, b.y1, a.x1, a.y1) < 0; }
static F wx0 = 1, wy0 = 1, wx1, wy1;                      // the part of the board that is searched
template <class T> static void near(const It& a, F m, T f) {
    int j0 = max(int(wy0 / G), int((min(a.y0, a.y1) - m) / G)), j1 = min(int(wy1 / G), int((max(a.y0, a.y1) + m) / G) + 1);
    for (int j = j0; j <= j1; j++) {                        // only the part of the row near the capsule
        F y = j * G, xa = min(a.x0, a.x1), xb = max(a.x0, a.x1), dy = a.y1 - a.y0;
        if (fabs(dy) > 1e-9) { F t0 = (y - m - a.y0) / dy, t1 = (y + m - a.y0) / dy; if (t0 > t1) swap(t0, t1); t0 = clamp(t0, 0.0, 1.0); t1 = clamp(t1, 0.0, 1.0); F p = a.x0 + t0 * (a.x1 - a.x0), q = a.x0 + t1 * (a.x1 - a.x0); xa = min(p, q); xb = max(p, q); }
        int i0 = max(int(wx0 / G), int((xa - m) / G)), i1 = min(int(wx1 / G), int((xb + m) / G) + 1);
        for (int i = i0; i <= i1; i++) if (segd(i * G, y, a) < m) f(j * NX + i);
    }
}
int main(int c, char** v) {
    if (c != 7) return 2;
    ifstream in(v[1]); int nn, ni, nh, nr; in >> W >> D >> nn >> ni >> nh >> nr; wx1 = W - 1; wy1 = D - 1; NX = W / G + 1; NY = D / G + 1; N = NX * NY;
    it.resize(ni); for (auto& a : it) in >> a.net >> a.lay >> a.x0 >> a.y0 >> a.x1 >> a.y1 >> a.r >> a.g >> a.o >> a.soft >> a.id;
    for (auto& a : it) if (a.soft && (min(a.x0, a.x1) < wx0 + 1 || max(a.x0, a.x1) > wx1 - 1 || min(a.y0, a.y1) < wy0 + 1 || max(a.y0, a.y1) > wy1 - 1)) a.soft = 0;
    vector<array<F,3>> hole(nh); for (auto& h : hole) in >> h[0] >> h[1] >> h[2];
    vector<array<F,4>> ban(nr); for (auto& b : ban) for (F& q : b) in >> q;
    deque<int> todo; { int n; while (in >> n) todo.push_back(n); }
    ofstream out(v[2]); const F HW = 0.125, CL = 0.2, VR = 0.3, VH = 0.15, S = 0.01;
    const float PEN = atof(v[3]), HI = atof(v[4]); const int limit = atoi(v[5]), paesse = atoi(v[6]); time_t t0 = time(0);
    vector<float> hist(2 * N, 0.f), sc(2 * N, 0.f), sv(N, 0.f); vector<short> hc(2 * N, 0), hv(N, 0), hd(2 * N, 0); vector<char> nov(N, 1), bad(2 * N, 1);
    for (int j = wy0 / G; j <= wy1 / G; j++) for (int i = wx0 / G; i <= wx1 / G; i++) nov[j * NX + i] = 0, bad[j * NX + i] = bad[N + j * NX + i] = 0;
    for (auto& b : ban) for (int j = max(0, int((b[1] - .2) / G)); j <= min(NY - 1, int((b[3] + .2) / G)); j++) for (int i = max(0, int((b[0] - .2) / G)); i <= min(NX - 1, int((b[2] + .2) / G)); i++) nov[j * NX + i] = 1, bad[j * NX + i] = bad[N + j * NX + i] = 1;
    for (auto& h : hole) near(It{0, 3, h[0], h[1], h[0], h[1], 0, 0}, h[2] + VH + 0.25 + S, [&](int k) { nov[k] = 1; });
    auto paint = [&](const It& a, int z) {
        for (int l = 0; l < 2; l++) if (a.lay >> l & 1) {
            if (a.soft) near(a, a.r + CL + HW + S, [&](int k) { sc[l * N + k] += z * a.soft; });
            else near(a, a.r + CL + HW + S, [&](int k) { hc[l * N + k] += z; }), near(a, a.r + CL + HW + 0.002, [&](int k) { hd[l * N + k] += z; });
        }
        if (a.soft) near(a, a.r + CL + VR + S, [&](int k) { sv[k] += z * a.soft; }); else near(a, a.r + CL + VR + S, [&](int k) { hv[k] += z; });
    };
    for (auto& a : it) paint(a, 1);
    vector<float> d(2 * N, 1e9f); vector<int> from(2 * N, -1), own(2 * N, -1); 
    while (!todo.empty()) {
        int n = todo.front(); todo.pop_front(); if (time(0) - t0 > limit) { cerr << "net " << n << " gives up, queue " << todo.size() + 1 << endl; break; }
        for (auto& a : it) if (!a.tot && a.net == n) paint(a, -1);
        for (;;) {
            vector<int> me; for (int i = 0; i < (int)it.size(); i++) if (!it[i].tot && it[i].net == n) me.push_back(i);
            vector<int> up(me.size()); iota(up.begin(), up.end(), 0); function<int(int)> find = [&](int a) { return up[a] == a ? a : up[a] = find(up[a]); };
            for (size_t a = 0; a < me.size(); a++) for (size_t b = 0; b < a; b++) { auto &p = it[me[a]], &q = it[me[b]]; if ((p.lay & q.lay) && dist(p, q) < max(p.o, q.o)) up[find(a)] = find(b); }
            map<int, int> size; for (size_t a = 0; a < me.size(); a++) size[find(a)]++;
            if (size.size() < 2) break;
            vector<int> ownl, ovia;
            for (size_t a = 0; a < me.size(); a++) { auto& p = it[me[a]]; int f = find(a); for (int l = 0; l < 2; l++) if (p.lay >> l & 1) near(p, max(0.08, p.o - 0.05), [&](int k) { if (hd[l * N + k] <= 0) own[l * N + k] = f, ownl.push_back(l * N + k); });
                if (p.lay == 3 && p.soft) near(p, 0.56, [&](int k) { if (!nov[k]) nov[k] = 1, ovia.push_back(k); }); }
            vector<pair<int, int>> order; for (auto& s : size) order.push_back({s.second, s.first}); sort(order.begin(), order.end());
            bool done = false; vector<int> besucht;
            for (auto& [cnt, src] : order) {
                for (int k : besucht) d[k] = 1e9f, from[k] = -1; besucht.clear();
                priority_queue<pair<float, int>, vector<pair<float, int>>, greater<>> q;
                for (int k : ownl) if (own[k] == src && d[k] > 0) d[k] = 0, besucht.push_back(k), q.push({0, k});
                int end = -1;
                while (!q.empty()) {
                    auto [dd, k] = q.top(); q.pop(); if (dd > d[k]) continue;
                    if (own[k] >= 0 && own[k] != src) { end = k; break; }
                    int l = k / N, m = k % N;
                    auto weiter = [&](int t, float e) { if (e < d[t]) { if (d[t] > 9e8f) besucht.push_back(t); d[t] = e; from[t] = k; q.push({e, t}); } };
                    for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) if (a || b) { int t = l * N + m + b * NX + a; if (!bad[t] && hc[t] <= 0) weiter(t, dd + (a && b ? 1.4142f : 1.f) * (1 + (sc[t] > 0 ? PEN * sc[t] * (1 + hist[t]) : 0))); }
                    int t = (1 - l) * N + m; if (!nov[m] && hv[m] <= 0 && !bad[t] && hc[t] <= 0) weiter(t, dd + 15 + (sv[m] > 0 ? 6 * PEN * sv[m] * (1 + hist[m]) : 0));
                }
                if (end < 0) continue;
                vector<int> p; for (int k = end; k >= 0; k = from[k]) p.push_back(k);
                auto X = [&](int k) { return k % N % NX * G; }; auto Y = [&](int k) { return k % N / NX * G; };
                size_t s = 0; F len = 0; size_t neu = it.size();
                while (s + 1 < p.size()) {
                    if (p[s] / N != p[s + 1] / N) { it.push_back({n, 3, X(p[s]), Y(p[s]), X(p[s]), Y(p[s]), VR, -1, VR, 1}); s++; continue; }
                    size_t e = s + 1; while (e + 1 < p.size() && p[e + 1] / N == p[e] / N && p[e + 1] - p[e] == p[s + 1] - p[s]) e++;
                    it.push_back({n, 1 << (p[s] / N), X(p[s]), Y(p[s]), X(p[e]), Y(p[e]), HW, -1, HW, 1}); len += hypot(X(p[s]) - X(p[e]), Y(p[s]) - Y(p[e])); s = e;
                }
                int weg = 0; set<int> netze;
                for (size_t a = 0; a < neu; a++) if (!it[a].tot && it[a].soft && it[a].net != n) for (size_t b = neu; b < it.size(); b++) if ((it[a].lay & it[b].lay) && (cross(it[a], it[b]) || dist(it[a], it[b]) < it[a].r + it[b].r + CL)) {
                    it[a].tot = true; paint(it[a], -1); weg++; if (it[a].soft == 1) netze.insert(it[a].net);
                    for (int l = 0; l < 2; l++) if (it[a].lay >> l & 1) near(it[a], it[a].r + CL + HW, [&](int k) { if (from[l * N + k] >= 0 && d[l * N + k] < 9e8f) hist[l * N + k] += HI * .1f; });
                    break; }
                for (int k : p) hist[k] += HI;
                for (int w : netze) for (int z = 0, go = 1; go && z < paesse; z++) {          // stubs of the nets taken up only stand in the way
                    go = 0; vector<int> k; for (int i = 0; i < (int)it.size(); i++) if (!it[i].tot && it[i].net == w) k.push_back(i);
                    for (int i : k) if (it[i].soft == 1 && !it[i].tot) { int t = 0; for (int j : k) if (j != i && !it[j].tot && (it[i].lay & it[j].lay) && dist(it[i], it[j]) < max(it[i].o, it[j].o)) t++; if (t < 2) it[i].tot = true, paint(it[i], -1), go = 1; }
                }
                for (int w : netze) if (std::find(todo.begin(), todo.end(), w) == todo.end()) todo.push_back(w);
                cerr << "net " << n << " joined, " << len << " mm, took up " << weg << " queue " << todo.size() << " t " << time(0) - t0 << endl; done = true; break;
            }
            for (int k : besucht) d[k] = 1e9f, from[k] = -1; for (int k : ownl) own[k] = -1; for (int k : ovia) nov[k] = 0;
            if (!done) { cerr << "net " << n << " stays in " << size.size() << " pieces" << endl; break; }
        }
        for (auto& a : it) if (!a.tot && a.net == n) paint(a, 1);
    }
    for (auto& a : it) {
        if (a.id >= 0) { if (a.tot) out << "DEL " << a.id << "\n"; continue; }
        if (a.tot || a.soft != 1) continue;
        if (a.lay == 3) out << "VIA " << a.net << " " << a.x0 << " " << a.y0 << "\n"; else out << "SEG " << a.net << " " << a.lay - 1 << " " << a.x0 << " " << a.y0 << " " << a.x1 << " " << a.y1 << "\n";
    }
}
