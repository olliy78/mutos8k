#!/usr/bin/env python3 -I
"""W11: mechanische Vergleiche MUTOS-Quellen gegen Fremdquellen (nur Zahlen/Namen; nichts wird kopiert).

  w11_vergleich.py funcs A.c[,B.c] C.c[,D.c]   Funktionsnamen: Schnittmenge, Reihenfolge
  w11_vergleich.py strs  A.c[,..] C.c[,..] [n] Zeichenkettenliterale (>= 4 Zeichen): Schnittmenge, Reste
  w11_vergleich.py optab A.c C.c [D.c]         Mnemonikfolge der c2-optab, laengste gemeinsame Teilfolge

WEGA-Quellen liegen ausserhalb des Repositorys (z. B. Klon von OlliL/P8000, WEGA/contrib/lcc).
"""
import re, sys

def _read(fs):
    for f in fs.split(','):
        yield open(f, errors='replace').read()

def _nocomment(t):
    return re.sub(r'/\*.*?\*/', '', t, flags=re.S)

def funcs(fs):
    out = []
    for t in _read(fs):
        t = _nocomment(t)
        for m in re.finditer(r'^([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:[A-Za-z_][^;{}]*;\s*)*\{', t, flags=re.M):
            if m.group(1) not in ('if', 'while', 'for', 'switch', 'struct'):
                out.append(m.group(1))
    return out

def strs(fs):
    s = set()
    for t in _read(fs):
        for m in re.finditer(r'"((?:[^"\\\n]|\\.){4,})"', _nocomment(t)):
            s.add(m.group(1))
    return s

def optab(f):
    out, on = [], False
    for l in open(f, errors='replace'):
        if 'optab[]' in l:
            on = True; continue
        if on:
            l = l.strip()
            if l.startswith('0,'): break
            if l.startswith('"'):
                out.append(l.split(',')[0].strip('"').split('\\t')[0].split('\t')[0])
    return [x for x in out if not x.startswith('$') and x not in ('jp', 'jr')]

def lcs(a, b):
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            d[i+1][j+1] = d[i][j] + 1 if x == y else max(d[i][j+1], d[i+1][j])
    return d[-1][-1]

cmd = sys.argv[1]
if cmd == 'funcs':
    a, b = funcs(sys.argv[2]), funcs(sys.argv[3]); sa, sb = set(a), set(b)
    oa = [x for x in a if x in sb]; ob = [x for x in b if x in sa]
    print('A', len(a), 'B', len(b), 'common', len(sa & sb), 'same order', oa == ob)
    print('only A:', ' '.join(x for x in a if x not in sb)); print('only B:', ' '.join(x for x in b if x not in sa))
elif cmd == 'strs':
    a, b = strs(sys.argv[2]), strs(sys.argv[3]); n = int(sys.argv[4]) if len(sys.argv) > 4 else 20
    print('A', len(a), 'B', len(b), 'common', len(a & b))
    print('only A:', sorted(a - b)[:n]); print('only B:', sorted(b - a)[:n])
elif cmd == 'optab':
    l = [optab(f) for f in sys.argv[2:]]
    for i in range(len(l)):
        for j in range(i + 1, len(l)):
            print(sys.argv[2+i], sys.argv[2+j], 'lcs', lcs(l[i], l[j]), 'of', len(l[i]), len(l[j]))
