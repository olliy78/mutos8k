"""W9b: compare the 29 non-G libc.a members (shipped vs. our objects) section by section and report which of them
are linked into ls / ed / od (non-xcc guest builds).  Host only.
  python3 -I tools/userspace/w9_libc.py     (needs userspace/libc/work from wk_w8.py cbau/sbau and the program builds)
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import objformat as O  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HIER))
LW = pfade.ort("userspace", "libc", "work")


def members():
    ar = O.Archiv.lesen(open(os.path.join(LW, "libc.a"), "rb").read())
    for m in ar.mitglieder:
        yield m.name.decode()[:-2], m.daten


def objs():
    for n, d in members():
        p = os.path.join(LW, "bau", n + ".o")
        yield n, O.Objekt.lesen(d), (O.Objekt.lesen(open(p, "rb").read()) if os.path.isfile(p) else None), d
    for n in ("crt0", "mcrt0"):
        pass


def normreloc(o, rel):
    """Relocation words with the external-symbol INDEX replaced by the symbol NAME (a different symbol table order moves the
    indices but not the meaning)."""
    out = []
    for w in rel:
        r = O.Reloc(w)
        out.append((w & 0xF, o.syms[r.sym].name) if w and r.art == O.R_EXT else w)
    return out


def sectionseq(a, b):
    return (a.text, a.data, a.bss, normreloc(a, a.rtext), normreloc(a, a.rdata), a.magic, a.entry, a.flag) == \
           (b.text, b.data, b.bss, normreloc(b, b.rtext), normreloc(b, b.rdata), b.magic, b.entry, b.flag)


def exportset(o):
    """What ld looks at when it merges and strips: names, types, values of all EXTERNAL (defined and undefined) symbols (order ignored)."""
    return sorted((s.name, s.typ, s.wert) for s in o.syms if s.ext)


def tilde(o):
    return sorted((s.name, s.typ) for s in o.syms if s.name.startswith(b"~"))


def linked(member, progbin):
    """Heuristic evidence of linkage: the member's text with relocated words wildcarded occurs in the program text."""
    k = O.Objekt.lesen(progbin)
    pt = k.text
    t, mask = member.maskierter_text()
    if len(t) < 8:
        return None
    # search by anchoring on the longest run of non-wildcard bytes
    best, bs, i = (0, 0), 0, 0
    while i < len(t):
        if mask[i]:
            i += 1
            continue
        j = i
        while j < len(t) and not mask[j]:
            j += 1
        if j - i > best[0]:
            best = (j - i, i)
        i = j
    ln, off = best
    if ln < 6:
        return None
    pos = pt.find(t[off:off + ln])
    while pos >= 0:
        s = pos - off
        if s >= 0 and s + len(t) <= len(pt) and all(mask[x] or pt[s + x] == t[x] for x in range(len(t))):
            return True
        pos = pt.find(t[off:off + ln], pos + 1)
    return False


def main():
    progs = {n: open(pfade.ort("userspace", "w9", "lt", n + ".orig.bin"), "rb").read() for n in ("ls", "ed", "od")}
    nong = []
    print("%-9s %-5s %-7s %-6s %s" % ("member", "same", "sect", "sym", "linked into"))
    for n, o, e, d in objs():
        if e is None:
            print("%-9s no own object" % n)
            continue
        if e.schreiben() == d:
            continue
        nong.append(n)
        sect = sectionseq(o, e)
        ex = exportset(o) == exportset(e)
        tl = tilde(o) == tilde(e)
        li = []
        for p, b in progs.items():
            r = linked(o, b)
            li.append("%s:%s" % (p, {True: "yes", False: "no", None: "?"}[r]))
        print("%-9s %-5s %-7s %-6s %s" % (n, "no", "equal" if sect else "DIFF", ("equal" if ex else "diff") + ("/~ok" if tl else "/~DIFF"), " ".join(li)))
    print("non-G members: %d" % len(nong))
    return 0


if __name__ == "__main__":
    sys.exit(main())
