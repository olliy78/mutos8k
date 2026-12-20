#!/usr/bin/env python3
"""Plan 62 seg0 study, part B: host analysis of the kernel code (corpus + length model of tools/plus/kopt_zaehlen.py, no guest run).

  seg0_analyse.py tot         C functions that nothing refers to (no call, no address taken, not in a table)
  seg0_analyse.py gleich      repeated instruction sequences: bytes a tail merge / procedural abstraction could save
Counts on the assembler text as built (modules without -O as they are built; dev0 is the only one)."""
import os
import re
import sys
from collections import defaultdict

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(HIER)))   # plan 66: mutos-plus/versuche/seg0 -> repo
for p in ("tools/plus", "tools/kernel", "tools"):
    sys.path.insert(0, os.path.join(WURZEL, p))
import kopt_zaehlen as kz  # noqa: E402


def referenzen(kern):
    """{name8: count} of references to a symbol anywhere (call, jp, ld #_f, data words)."""
    z = defaultdict(int)
    for m in kern.module:
        for s in ("text", "data"):
            for it in m.items[s]:
                for o in it.ops:
                    for x in re.findall(r"_\w+", o):
                        z[x[:8]] += 1
    return z


def tot(kern):
    ref = referenzen(kern)
    aus = []
    for m in kern.c:
        for f, (a, b) in m.funktionen.items():
            groesse = sum(i.len for i in m.items["text"][a:b])
            # references from inside the function itself (recursion) do not count
            eigen = sum(1 for i in m.items["text"][a:b] for o in i.ops for x in re.findall(r"_\w+", o) if x[:8] == f[:8])
            if ref[f[:8]] - eigen <= 0:
                aus.append((groesse, f, m.name))
    aus.sort(reverse=True)
    return aus


def gleich(kern, minlen=3):
    """Repeated sequences of >= minlen instructions inside the C modules (labels only at the first instruction, no jump/call out of the sequence except as last,
    no sp-relative or fp-relative operand (those depend on the frame)).  -> (tail merge bytes, abstraction bytes, list)"""
    def norm(it):
        return (it.mn, tuple(it.ops))      # labels stay as they are: sequences that jump to different places are different

    def ok(it, erster):
        if it.labels and not erster:
            return False
        if it.mn in ("call", "calr", "djnz", "ret", "sc", "iret"):
            return it.mn in ("ret",)
        if any(re.search(r"\bFP\b|\bSP\b|\br1[45]\b", o) for o in it.ops):
            return False
        return True
    seqs = defaultdict(list)
    for m in kern.c:
        code = m.items["text"]
        n = len(code)
        for i in range(n):
            if not ok(code[i], True):
                continue
            key, ln = [], 0
            for j in range(i, min(n, i + 12)):
                it = code[j]
                if not ok(it, j == i):
                    break
                key.append(norm(it))
                ln += it.len
                if len(key) >= minlen:
                    seqs[tuple(key)].append((m.name, i, j, ln))
                if it.mn in ("jp", "jr") or it.mn == "ret":
                    break           # any jump ends the sequence (it is its last instruction)           # an unconditional jump / return ends the sequence
    # greedy: longest total saving first, no overlap
    belegt = set()
    kand = []
    for key, orte in seqs.items():
        if len(orte) < 2:
            continue
        ln = orte[0][3]
        ende = key[-1]
        schluss = (ende[0] in ("jp", "jr") and len(ende[1]) == 1) or ende[0] == "ret"
        kand.append(((len(orte) - 1) * ln - (0 if schluss else len(orte) * 4 + 2) - (len(orte) - 1) * (4 if schluss else 0), key, orte, schluss, ln))
    kand.sort(key=lambda t: -t[0])
    summe_tail = summe_abs = 0
    liste = []
    for gew, key, orte, schluss, ln in kand:
        if gew <= 0:
            continue
        frei = [o for o in orte if not any((o[0], x) in belegt for x in range(o[1], o[2] + 1))]
        if len(frei) < 2:
            continue
        gew = (len(frei) - 1) * ln - ((len(frei) - 1) * 4 if schluss else len(frei) * 4 + 2)
        if gew <= 0:
            continue
        for o in frei:
            for x in range(o[1], o[2] + 1):
                belegt.add((o[0], x))
        if schluss:
            summe_tail += gew
        else:
            summe_abs += gew
        liste.append((gew, len(frei), ln, schluss, [(o[0], kern.module[0] and o[1]) for o in frei][:4], key))
    return summe_tail, summe_abs, liste


def main(argv=None):
    a = sys.argv[1:] or ["tot"]
    kern = kz.kern_aus_korpus(kz.KORPUS)
    if a[0] == "tot":
        r = tot(kern)
        print("functions with no reference: %d, %d bytes" % (len(r), sum(x[0] for x in r)))
        for g, f, m in r:
            print("%5d %-12s %s" % (g, f, m))
    else:
        t, ab, liste = gleich(kern)
        print("tail merge %d bytes, abstraction %d bytes, %d groups" % (t, ab, len(liste)))
        for g, k, ln, schluss, orte, key in liste[:25]:
            print("%4d B  x%d  %3d B %s  %s  %s" % (g, k, ln, "tail" if schluss else "abstr", orte, " ; ".join("%s %s" % (m, ",".join(o)) for m, o in key)[:140]))


if __name__ == "__main__":
    sys.exit(main())
