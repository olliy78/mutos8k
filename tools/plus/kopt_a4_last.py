#!/usr/bin/env python3
"""Plan 62 O4 A4: upper bound for the run-time cost of the shared `jp cret` (letter C of c2xkopt), from the O1 profile (tests/data/kopt_profil).

A converted return costs 6 cycles more (`jr` 6 + `jp cret` 7 instead of `jp cret` 7).  The profile has instruction counts per function, no call counts
and no per-site counts, so the bound is built from them: one execution of a function runs at least `minpfad` instructions (shortest path from the
entry to a `jp cret`, model of kopt_zaehlen.py), so calls <= instructions / minpfad, and every call returns once.  Cost <= 6 cycles x calls of the
functions that contain a converted site (outside the hot modules).  The lower bound of all kernel cycles is 3 x instructions (shortest Z8000
instruction, `ld r,r` 3 cycles).

  python3 -I tools/plus/kopt_a4_last.py            prints the table (host only; needs gcc -m32 for the host c2)
"""
import collections
import difflib
import os
import re
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
import kopt_zaehlen as K  # noqa: E402
import hostc2  # noqa: E402
import kprofil  # noqa: E402

PROFILE = {"Stage 1": ("profil_s1.txt", 556890), "kernel self-build": ("profil_bau.txt", 1439803)}     # (file, executions of cret, doc/plus/kopt.md 2.4)


def c2_aus(text, letters):
    with hostc2.sperre(), tempfile.TemporaryDirectory() as d:
        if hostc2.veraltet("c2xkopt"):
            hostc2.bauen("c2xkopt")
        ein, aus = os.path.join(d, "a.s0"), os.path.join(d, "a.s")
        open(ein, "w", encoding="latin-1").write(text)
        subprocess.run([hostc2.exe("c2xkopt")] + (["-x" + letters] if letters else []) + [ein, aus], check=True, timeout=60)
        return open(aus, encoding="latin-1").read()


def stellen():
    """-> {(module, function marker): converted returns} for profile kopt (hot modules without C)"""
    s0, _fl, _o = K.korpus_lesen()
    res = collections.Counter()
    for m, t in sorted(s0.items()):
        b = c2_aus(t, "QRL").splitlines()
        c = c2_aus(t, "QRL" if m in kprofil.HEISS else "QRCL").splitlines()
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
            if tag == "replace":
                f = [x for x in b[:i1] if x.startswith("~~")][-1][2:-1]
                res[(m, f)] += 1
    return res


def minpfad(kern):
    """{(module, function[:7] without _): fewest instructions from the entry to a `jp cret`} (breadth first over the successors of kopt_zaehlen)"""
    res = {}
    for m in kern.c:
        code = m.items["text"]
        for f, (a, b) in m.funktionen.items():
            dist, front, best = {a: 1}, [a], None
            while front and best is None:
                nxt = []
                for i in front:
                    it = code[i]
                    if (it.mn == "jp" and it.ops == ["cret"]) or it.mn == "ret":
                        best = dist[i]
                        break
                    for j in K.nachfolger(m, i)[0]:
                        if j not in dist and a <= j < b:
                            dist[j] = dist[i] + 1
                            nxt.append(j)
                front = nxt
            res[(m.name, f.lstrip("_")[:7])] = best or 1
    return res


def lesen(pfad):
    d, tot = {}, None
    for ln in open(pfad):
        if ln.startswith("instructions in kernel text"):
            tot = int(ln.split(":")[1].split(",")[0])
            continue
        x = ln.split()
        if len(x) >= 6 and x[0].isdigit():
            d[(x[2], x[1].lstrip("_")[:7])] = int(x[4])
    return d, tot


def main():
    st = stellen()
    kern = K.kern_aus_korpus()
    mp = minpfad(kern)
    ausser = {k: v for k, v in st.items() if k[0] not in kprofil.HEISS}
    print("sites: %d (%d B) in all modules, %d (%d B) outside the hot modules" % (sum(st.values()), 2 * sum(st.values()), sum(ausser.values()), 2 * sum(ausser.values())))
    je_mod = collections.Counter()
    for (m, _f), n in st.items():
        je_mod[m] += n
    print("per module: " + ", ".join("%s %d" % (m, n) for m, n in sorted(je_mod.items())))
    for name, (datei, crets) in PROFILE.items():
        d, tot = lesen(os.path.join(ROOT, "tests", "data", "kopt_profil", datei))
        calls = ins = 0
        for (m, f), n in ausser.items():
            key = (m, f[:7])
            if key in d:
                ins += d[key]
                calls += d[key] // mp[key]
        calls = min(calls, crets)      # every call of any function returns through cret exactly once
        extra = 6 * calls
        print("%s: kernel instructions %d; affected functions run %d instructions (%.2f%%); calls <= %d; extra cycles <= %d = %.3f%% of the lower bound %d cycles (3 x instructions)" % (
            name, tot, ins, 100.0 * ins / tot, calls, extra, 100.0 * extra / (3 * tot), 3 * tot))


if __name__ == "__main__":
    main()
