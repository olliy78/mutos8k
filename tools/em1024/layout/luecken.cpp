// maze IN OUT [rip [short]]: closes gaps without moving anything; with rip it may take out signal tracks in the way and lay them again,
// with short already for the first net instead of looking for a detour first.  0.1 mm grid, two layers, Dijkstra with 45 degree steps.
#include <bits/stdc++.h>
using namespace std; typedef double F;
struct It { int net, lay; F x0, y0, x1, y1, r; int g; F o = 0; int flag = 0; bool dead = false; };  // flag 1: a pad, 2: may be ripped, 4: in the way of other nets, but no part of its own net's pieces  // r keeps others away, o is copper for sure (inner circle of a square pad)             // capsule; lay bit 0 = front, 1 = back; net -1 = hole or edge
static const F G = 0.1; static int NX, NY; static vector<It> it; static vector<array<F,3>> hole; static F W, D;
static F segd(F px, F py, const It& a) { F dx = a.x1 - a.x0, dy = a.y1 - a.y0, l = dx * dx + dy * dy, t = l > 0 ? clamp(((px - a.x0) * dx + (py - a.y0) * dy) / l, 0.0, 1.0) : 0; return hypot(px - a.x0 - t * dx, py - a.y0 - t * dy); }
static bool cross(const It& a, const It& b) {  // do the centre lines cross?  the end distances alone say nothing then
    auto o = [](F ax, F ay, F bx, F by, F px, F py) { return (bx - ax) * (py - ay) - (by - ay) * (px - ax); };
    return o(a.x0, a.y0, a.x1, a.y1, b.x0, b.y0) * o(a.x0, a.y0, a.x1, a.y1, b.x1, b.y1) < 0 && o(b.x0, b.y0, b.x1, b.y1, a.x0, a.y0) * o(b.x0, b.y0, b.x1, b.y1, a.x1, a.y1) < 0;
}
static F dist(const It& a, const It& b) { if (cross(a, b)) return 0; return min({segd(a.x0, a.y0, b), segd(a.x1, a.y1, b), segd(b.x0, b.y0, a), segd(b.x1, b.y1, a)}); }
template <class T> static void near(const It& a, F m, T f) {
    int i0 = max(0, int((min(a.x0, a.x1) - m) / G)), i1 = min(NX - 1, int((max(a.x0, a.x1) + m) / G) + 1), j0 = max(0, int((min(a.y0, a.y1) - m) / G)), j1 = min(NY - 1, int((max(a.y0, a.y1) + m) / G) + 1);
    for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) if (segd(i * G, j * G, a) < m) f(j * NX + i);
}
int main(int c, char** v) {
    ifstream in(v[1]); int nn, ni, nh, nr; in >> W >> D >> nn >> ni >> nh >> nr; NX = W / G + 1; NY = D / G + 1;
    it.resize(ni); for (auto& a : it) in >> a.net >> a.lay >> a.x0 >> a.y0 >> a.x1 >> a.y1 >> a.r >> a.g >> a.o >> a.flag;
    hole.resize(nh); for (auto& h : hole) in >> h[0] >> h[1] >> h[2];
    vector<array<F,4>> ban(nr); for (auto& b : ban) for (F& q : b) in >> q;
    vector<int> todo; { int n; while (in >> n) todo.push_back(n); }
    ofstream out(v[2]); const bool rip = c > 3; vector<float> hist(2 * (W / G + 1) * (int)(D / G + 1), 0); map<int, int> tries; const size_t old = it.size();
    const F HW = 0.125, CL = 0.2, VR = 0.3, VH = 0.15, S = 0.01; int N = NX * NY;
    for (size_t t = 0; t < todo.size(); t++) {
        int n = todo[t];
        for (;;) {
            vector<int> me; for (int i = 0; i < (int)it.size(); i++) if (it[i].net == n && !it[i].dead && !(it[i].flag & 4)) me.push_back(i);
            vector<int> up(me.size()); iota(up.begin(), up.end(), 0); function<int(int)> find = [&](int a) { return up[a] == a ? a : up[a] = find(up[a]); };
            for (size_t a = 0; a < me.size(); a++) for (size_t b = 0; b < a; b++) { auto &p = it[me[a]], &q = it[me[b]]; if ((p.g >= 0 && p.g == q.g) || ((p.lay & q.lay) && dist(p, q) < max(p.o, q.o))) up[find(a)] = find(b); }
            map<int, int> size; for (size_t a = 0; a < me.size(); a++) size[find(a)]++;
            if (rip) {  // pieces without a pad are remains of ripped tracks
                set<int> pad; for (size_t a = 0; a < me.size(); a++) if (it[me[a]].flag & 1) pad.insert(find(a));
                for (size_t a = 0; a < me.size(); a++) if (!pad.count(find(a)) && (it[me[a]].flag & 2)) it[me[a]].dead = true, size.erase(find(a));
            }
            if (size.size() < 2) break;
            vector<char> bad(2 * N, 0), nov(N, 0), hard(2 * N, 0), soft(2 * N, 0), sov(N, 0);  // hard: too near for a start or an end beside the middle of an own track
            auto box = [&](F x0, F y0, F x1, F y1) { for (int j = max(0, int(y0 / G)); j <= min(NY - 1, int(y1 / G)); j++) for (int i = max(0, int(x0 / G)); i <= min(NX - 1, int(x1 / G)); i++) bad[j * NX + i] = bad[N + j * NX + i] = 1; };
            for (auto& b : ban) box(b[0], b[1], b[2], b[3]);
            for (auto& a : it) if (a.net != n && !a.dead) {
                if (rip && (a.flag & 2)) {
                    for (int l = 0; l < 2; l++) if (a.lay >> l & 1) near(a, a.r + CL + HW + S, [&](int k) { soft[l * N + k] = 1; }), near(a, a.r + CL + HW + 0.002, [&](int k) { hard[l * N + k] = 1; });
                    near(a, a.r + CL + VR + S, [&](int k) { sov[k] = 1; });
                    continue;
                }
                for (int l = 0; l < 2; l++) if (a.lay >> l & 1) near(a, a.r + CL + HW + S, [&](int k) { bad[l * N + k] = 1; }), near(a, a.r + CL + HW + 0.002, [&](int k) { hard[l * N + k] = 1; });
                near(a, a.r + CL + VR + S, [&](int k) { nov[k] = 1; });
            }
            for (auto& b : ban) for (int j = max(0, int((b[1] - .2) / G)); j <= min(NY - 1, int((b[3] + .2) / G)); j++) for (int i = max(0, int((b[0] - .2) / G)); i <= min(NX - 1, int((b[2] + .2) / G)); i++) nov[j * NX + i] = 1;
            for (auto& h : hole) if (h[2] > 0) near(It{0, 3, h[0], h[1], h[0], h[1], 0, 0}, h[2] + VH + 0.25 + S, [&](int k) { nov[k] = 1; });
            vector<int> own(2 * N, -1);
            for (size_t a = 0; a < me.size(); a++) { auto& p = it[me[a]]; int f = find(a); for (int l = 0; l < 2; l++) if (p.lay >> l & 1) near(p, max(0.08, p.o - 0.05), [&](int k) { if (!hard[l * N + k]) own[l * N + k] = f; }); }
            vector<pair<int, int>> order; for (auto& s : size) order.push_back({s.second, s.first}); sort(order.begin(), order.end());
            bool done = false;
            for (int pass = c > 4 && t == 0 ? 1 : 0; pass < (rip && tries[n] < 40 ? 2 : 1) && !done; pass++) for (auto& [cnt, src] : order) {
                if (done) break;
                vector<float> d(2 * N, 1e9f); vector<int> from(2 * N, -1); priority_queue<pair<float, int>, vector<pair<float, int>>, greater<>> q;
                for (int k = 0; k < 2 * N; k++) if (own[k] == src) d[k] = 0, q.push({0, k});
                int end = -1;
                while (!q.empty()) {
                    auto [dd, k] = q.top(); q.pop(); if (dd > d[k]) continue;
                    if (own[k] >= 0 && own[k] != src) { end = k; break; }
                    int l = k / N, m = k % N, i = m % NX, j = m / NX;
                    for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) if (a || b) {
                        int x = i + a, y = j + b; if (x < 0 || y < 0 || x >= NX || y >= NY) continue; int t = l * N + y * NX + x;
                        if (bad[t] || (!pass && soft[t])) continue; float e = dd + (a && b ? 1.4142f : 1.f) + (soft[t] ? 12 + hist[t] : 0); if (e < d[t]) d[t] = e, from[t] = k, q.push({e, t});
                    }
                    int t = (1 - l) * N + m; float e = dd + 15 + (sov[m] ? 150 + hist[t] * 4 : 0);
                    if (!nov[m] && (pass || !sov[m]) && !bad[t] && (pass || !soft[t]) && e < d[t]) d[t] = e, from[t] = k, q.push({d[t], t});
                }
                if (end < 0) continue;
                vector<int> p; for (int k = end; k >= 0; k = from[k]) p.push_back(k);
                auto X = [&](int k) { return k % N % NX * G; }; auto Y = [&](int k) { return k % N / NX * G; };
                size_t s = 0; F len = 0; const size_t first = it.size(); const int keep = c > 4 && t == 0 ? 0 : 2;   // the short track stays where it is
                if (pass) for (int k : p) if (soft[k]) hist[k] += 6;
                while (s + 1 < p.size()) {
                    if (p[s] / N != p[s + 1] / N) { it.push_back({n, 3, X(p[s]), Y(p[s]), X(p[s]), Y(p[s]), VR, -1, VR, keep}); hole.push_back({X(p[s]), Y(p[s]), VH}); s++; continue; }
                    size_t e = s + 1; while (e + 1 < p.size() && p[e + 1] / N == p[e] / N && p[e + 1] - p[e] == p[s + 1] - p[s]) e++;
                    it.push_back({n, 1 << (p[s] / N), X(p[s]), Y(p[s]), X(p[e]), Y(p[e]), HW, -1, HW, keep}); len += hypot(X(p[s]) - X(p[e]), Y(p[s]) - Y(p[e])); s = e;
                }
                cerr << "net " << n << " joined, " << len << " mm\n"; done = true;
                if (pass) { tries[n]++; for (size_t i = 0; i < first; i++) { auto& a = it[i]; if (a.net == n || a.dead || !(a.flag & 2)) continue;
                    for (size_t j = first; j < it.size(); j++) if ((a.lay & it[j].lay) && dist(a, it[j]) < a.r + it[j].r + CL) { a.dead = true; todo.push_back(a.net); break; } } }
                break;
            }
            if (!done) { cerr << "net " << n << " stays in " << size.size() << " pieces\n"; break; }
        }
    }
    for (size_t i = 0; i < it.size(); i++) {
        auto& a = it[i];
        if (i < old) { if (a.dead) out << "DEL " << i << "\n"; }
        else if (a.dead) continue;
        else if (a.lay == 3) out << "VIA " << a.net << " " << a.x0 << " " << a.y0 << "\n";
        else out << "SEG " << a.net << " " << a.lay - 1 << " " << a.x0 << " " << a.y0 << " " << a.x1 << " " << a.y1 << "\n";
    }
}
