"""Function-level comparison of an original program and our build (used for W6n c1 and W7v as).

  fnvergleich.py sizes PROG              function sizes (entries = `call csv`) that differ, original vs. build
  fnvergleich.py diff  PROG OADDR BADDR  instruction diff of one function (hex entry addresses from `sizes`)
  fnvergleich.py relist PROG LO HI      re-disassemble the build with a code entry at every DW gap in [LO, HI) (hex), until none is
                                         left: unoptimized code (W7w: encode of as) has unreachable blocks after jumps that the
                                         generated map misses.  Writes neu_x.lst.relist next to neu_x.lst; sizes/diff use it if present
                                         (it is stale after the next `vergleich`: run relist again).
  fnvergleich.py snip  PROG DIR [--xcc|--noopt]  (--xcc: xcc with the c2x letters of PROG instead of the shipped c2; --noopt: c1 output)
                                                 compile DIR/*.c in the guest with the shipped `cc -O -S` (headers of userspace/PROG);
                                         writes DIR/NAME.s.  Use a fresh DIR for every experiment.

  fnvergleich.py tabelle PROG [MODULE|-] (A1, Plan 59; `-` (A5): all functions of the build are real, pair them all in order) table per function of the original (userspace/PROG/v7zuordnung.txt) against the
                                         build: instructions equal / total, G (all instructions equal, addresses masked) or A.  Pairing by position:
                                         the functions before and after the module without counterpart (default `opset`, built as stubs) are
                                         paired in order.  Variant of the build: env FNV_VAR (default neu_x).

  fnvergleich.py fdiff PROG [ADDR]        instruction comparison at EQUAL addresses (address operands masked; lines with `DW` on either side
                                         skipped) for all functions (entries = `call csv` of the original) whose size is equal; counts per
                                         function, with ADDR (hex) also the differing lines of that function.  `sizes` only compares lengths.

Listings: userspace/PROG/work/PROG.lst (original) and work/bau/neu_x_a/neu_x.lst (build, written by `pipeline.py vergleich PROG --ist neu_x`).
Operands that look like addresses are masked (>= 0x4800 for as; adjust LIMIT for other programs).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import difflib
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIMIT = {"as": 0x4800, "c1": 0x7000, "adb": 0x4000}          # first value treated as an address
ENTRIES = set()       # tabelle: function entries of both listings (function addresses as immediates are masked)
LINE = re.compile(r"^([0-9A-F]{4})  ([0-9A-F ]+?)  +(\S.*)$")


def listing(path):
    return [(int(m.group(1), 16), m.group(3)) for m in (LINE.match(l.rstrip()) for l in open(path, errors="replace")) if m]


def paths(prog):
    w = pfade.ort("userspace", prog, "work")
    var = os.environ.get("FNV_VAR", "neu_x")
    b = os.path.join(w, "bau", var + "_a", var + ".lst")
    if os.path.exists(b + ".relist") and os.path.getmtime(b + ".relist") >= os.path.getmtime(b):
        b += ".relist"
    o = os.path.join(w, prog + ".lst")
    if not os.path.exists(o):       # adb: the original listing is checked in next to the sources
        o = pfade.ort("userspace", prog, prog + ".lst")
    return o, b


def entfalschen(prog):
    """A1b: a constant word that --vorschlaege took for a code target falls into an instruction: the build listing shows a one-word
    `DW` followed by a label two bytes later (A2: 270A 3020 3400 45A6; A1b: 2538 2D00 2E2C 303A) and makes functions look like `A`.
    Drops those `code` entries from the build map (neu_x.k), re-lists, repeats until none is left, writes neu_x.lst.relist (which
    paths() prefers while it is newer than the .lst).  Returns the dropped addresses.  Only entries below the first libc member
    (neu_x.namen `cuexit`); nothing happens for a listing without such a DW."""
    sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
    import uspace
    d = os.path.dirname(paths(prog)[1])
    var = os.environ.get("FNV_VAR", "neu_x")
    lst = os.path.join(d, var + ".lst")
    kp0, rp = os.path.join(d, var + ".k"), os.path.join(d, var + ".raw")
    kp = kp0
    ends = [int(m.group(1), 16) for m in (re.match(r"^([0-9A-F]{4})\s+\d+\s+cuexit", l) for l in open(os.path.join(d, var + ".namen"))) if m]
    limit = ends[0] if ends else 0x10000
    text = open(lst, errors="replace").read()
    weg = []
    while True:
        # A4: also a two-word `DW %1602,%FFFF` (the first words of a 6-byte instruction, ADDL RR2,#FFFFFFFC in printtrace) before the false entry
        falsch = {int(m.group(3), 16) for m in re.finditer(r"^(?![0-9A-F]{4}  [0-9A-F ]+?\s+DW\s)[^\n]*\n([0-9A-F]{4})  [0-9A-F]{4}(?: [0-9A-F]{4})?\s+DW\s+%[0-9A-F]{4}(,%[0-9A-F]{4})?\s*\n(?:;[^\n]*\n)*L([0-9A-F]{4}):", text, re.M)
                  if int(m.group(1), 16) + (4 if m.group(2) else 2) == int(m.group(3), 16) and int(m.group(1), 16) < limit} - set(weg)
        if not falsch:
            break
        k = [z for z in open(kp).read().split("\n") if not (z.startswith("code ") and int(z.split()[1], 16) in falsch)]
        weg += sorted(falsch)
        open(kp0 + ".relist", "w").write("\n".join(k))
        kp = kp0 + ".relist"
        text = uspace.listing(rp, kp)[0]
        if len(weg) > 200:
            break
    # A3: code that only a jump table reaches (switch targets behind an unconditional jump) shows as `DW` runs inside the own code (below the
    # first libc member the built text is code only): make them code entries, relist, repeat (what `relist` does by hand, but on top of the
    # false entries dropped above).  A run that directly follows a dropped false entry is skipped (it is the constant word, not code).
    luecken = []
    for _ in range(50):
        neu = sorted({a for a in (int(m.group(1), 16) for m in re.finditer(r"^([0-9A-F]{4})  [0-9A-F ]+?\s+DW\s", text, re.M)) if a < limit}
                     - set(luecken) - {w + 2 for w in weg} - {w - 2 for w in weg} - {w - 4 for w in weg})
        if not neu:
            break
        k = open(kp).read() + "".join("code %04X\n" % a for a in neu)
        luecken += neu
        open(kp0 + ".relist", "w").write(k)
        kp = kp0 + ".relist"
        text = uspace.listing(rp, kp)[0]
    if weg or luecken:
        open(lst + ".relist", "w").write(text)
    return weg


def relist(prog, lo, hi):
    sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
    import uspace
    d = pfade.ort("userspace", prog, "work", "bau", "neu_x_a")
    k = open(os.path.join(d, "neu_x.k")).read()
    kp = os.path.join(d, "neu_x.k.relist")
    for _ in range(50):
        open(kp, "w").write(k)
        o, _ = uspace.listing(os.path.join(d, "neu_x.raw"), kp)
        new = [a for a in (int(m.group(1), 16) for m in re.finditer(r"^([0-9A-F]{4})  [0-9A-F ]+?\s+DW\s", o, re.M)) if lo <= a < hi]
        if not new:
            break
        k += "".join("code %04X\n" % a for a in new)
    open(os.path.join(d, "neu_x.lst.relist"), "w").write(o)
    print("gaps left in range:", len(new))


def functions(ins):
    """[(entry, size)]; the last entry runs to the end of the listing and is not meaningful."""
    st = [a for a, t in ins if re.match(r"CALL\s+csv$", t)]
    return [(a, b - a) for a, b in zip(st, st[1:])]


def key(text, limit):
    mn, _, ops = text.partition(" ")
    if mn in ("JR", "JP", "CALL", "DJNZ", "DBJNZ"):
        p = ops.strip().split(",")
        return ("J " if mn in ("JR", "JP") else mn + " ") + (p[0] + ",L" if len(p) > 1 else "L")

    def mask(m):
        v = int(m.group(1), 16)
        return "ADDR" if (v >= limit and v < 0xF000) or v in ENTRIES else m.group(0)

    # `L69A8` has no word boundary between L and the digits: the prefix is an alternative of its own (W7w)
    return mn + " " + re.sub(r"(?:\bL|%|\b)([0-9A-F]{4})\b", mask, ops.strip())


def fdiff(o, b, fo, limit, show):
    """per function of the original: lines whose instruction differs at the same address (needs equal layout up to there)"""
    bd = dict(b)
    mask = lambda t: re.sub(r"[%L][0-9A-F]{4}\b", "A", t)
    tot = 0
    for addr, size in fo:
        n = 0
        for a, t in o:
            if not addr <= a < addr + size:
                continue
            u = bd.get(a)
            if u is None or "DW" in t.split()[:1] + u.split()[:1]:
                continue
            if mask(t) != mask(u):
                n += 1
                if show == addr:
                    print("  %04X  O %-28s B %s" % (a, t, u))
        if n:
            print("%04X size %d: %d differing" % (addr, size, n))
        tot += n
    print("total", tot)
    return 0


def tabelle(prog, o, b, ohne):
    """A1: per-function table original <-> build (see the module docstring)."""
    zeilen = []
    for l in open(pfade.ort("userspace", prog, "v7zuordnung.txt")):
        f = l.split()
        if f and re.match(r"^[0-9A-F]{4}$", f[0]) and len(f) >= 4:
            zeilen.append((int(f[0], 16), int(f[1]), f[2], f[2].split(":")[0][:-2] if ":" in f[2] else ("opset" if f[3] == "eigen" else f[3])))
    namen = os.path.join(os.path.dirname(paths(prog)[1]), os.environ.get("FNV_VAR", "neu_x") + ".namen")
    ends = [int(m.group(1), 16) for m in (re.match(r"^([0-9A-F]{4})\s+\d+\s+cuexit", l) for l in open(namen)) if m]
    if ends:
        fb = [x for x in functions(b) if x[0] < ends[0]]
    else:       # no libc linked (xcc build without libc_alt: undefined libc symbols): the last function ends at its `JP cret`
        fb = functions(b)
        last = [a for a, t in b if re.match(r"CALL\s+csv$", t)][-1]
        jp = [a for a, t in b if a > last and t.startswith("JP") and "cret" in t][0]
        fb.append((last, jp + 4 - last))
    if ohne == "-":     # A5: no module is a placeholder any more: pair all functions in order
        vor, nach, mitte = zeilen, [], []
    else:
        lo = min(y[0] for y in zeilen if y[3] == ohne)
        hi = max(y[0] for y in zeilen if y[3] == ohne)
        vor = [z for z in zeilen if z[0] < lo]
        nach = [z for z in zeilen if z[0] > hi]
        mitte = [z for z in zeilen if z[3] == ohne]
    paare = list(zip(vor, fb[:len(vor)])) + list(zip(nach, fb[len(fb) - len(nach):])) + [(z, None) for z in mitte]
    print("original functions %d, built own functions %d (paired before %d, after %d, without partner %d)" % (len(zeilen), len(fb), len(vor), len(nach), len(mitte)))
    lim = LIMIT.get(prog, 0x4800)
    ENTRIES.update(a for a, _ in functions(o) + functions(b))
    gl = ge = gs = mt = 0
    gleich = []
    print("| Adresse O/B | Modul:Funktion | Byte O/B | Befehle gleich/gesamt | G/A |")
    print("|---|---|---|---|---|")
    mod = {}
    for (a, sz, name, m), bf in sorted(paare, key=lambda x: x[0][0]):
        oi = [(x, t) for x, t in o if a <= x < a + sz]
        e = mod.setdefault(m, [0, 0, 0, 0])
        if bf is None:
            print("| %04X | %s | %d/- | 0/%d | A (placeholder) |" % (a, name, sz, len(oi)))
            mt += len(oi)
            e[1] += 1
            e[2] += len(oi)
            continue
        bi = [(x, t) for x, t in b if bf[0] <= x < bf[0] + bf[1]]
        ko, kb = [key(t, lim) for _, t in oi], [key(t, lim) for _, t in bi]
        sm = difflib.SequenceMatcher(None, ko, kb, autojunk=False)
        eq = sum(blk.size for blk in sm.get_matching_blocks())
        g = ko == kb
        print("| %04X/%04X | %s | %d/%d | %d/%d | %s |" % (a, bf[0], name, sz, bf[1], eq, len(ko), "G" if g else "A"))
        ge += eq
        mt += len(ko)
        gl += g
        gs += 1
        e[0] += g
        e[1] += 1
        e[2] += len(ko)
        e[3] += eq
        if len(bi) and bf[1] == sz:
            gleich.append((name, a, bf[0], sz))
    print()
    # A3: the instruction key masks jump targets and addresses, so two case blocks that swap their targets stay `G` (exform: 'w' and 'W' went to the
    # octal blocks).  Word check over all paired functions of equal size: every differing word must be a relocation (orig - built is one of the few
    # constant shifts: code before/after the missing module, data, bss); a delta that occurs <= 3 times is listed with its function.
    ro = pfade.ort("userspace", prog, "work", prog + ".raw")
    rb = os.path.join(os.path.dirname(paths(prog)[1]), os.environ.get("FNV_VAR", "neu_x") + ".raw")
    if os.path.isfile(ro) and os.path.isfile(rb):
        raw_o, raw_b = open(ro, "rb").read(), open(rb, "rb").read()
        dl, bsp = {}, {}
        for name, ao, ab, sz in gleich:
            for i in range(0, sz, 2):
                if raw_o[ao + i:ao + i + 2] != raw_b[ab + i:ab + i + 2]:
                    d = (int.from_bytes(raw_o[ao + i:ao + i + 2], "big") - int.from_bytes(raw_b[ab + i:ab + i + 2], "big")) & 0xFFFF
                    dl[d] = dl.get(d, 0) + 1
                    bsp.setdefault(d, []).append("%s+%X" % (name, i))
        print("relocation check (differing words of equal-size functions, delta orig-built): " + ", ".join("%04X x%d" % (d, n) for d, n in sorted(dl.items(), key=lambda x: -x[1])))
        for d, n in dl.items():
            if n <= 3:
                print("  rare delta %04X: %s" % (d, " ".join(bsp[d])))
    print("functions G %d of %d paired (+%d placeholders); instructions equal %d of %d (original, all functions)" % (gl, gs, len(mitte), ge, mt))
    for m, (g, n, k, q) in mod.items():
        print("  module %-8s G %d of %d functions, %d of %d instructions equal" % (m, g, n, q, k))
    return 0


def main(argv):
    cmd, prog = argv[1], argv[2]
    if cmd == "tabelle":
        weg = entfalschen(prog)
        if weg:
            print("false code entries dropped from the build map (constant word read as a code target): " + " ".join("%04X" % a for a in weg))
        o, b = (listing(p) for p in paths(prog))
        return tabelle(prog, o, b, argv[3] if len(argv) > 3 else "opset")
    if cmd == "relist":
        relist(prog, int(argv[3], 16), int(argv[4], 16))
        return 0
    if cmd == "snip":
        sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
        import uspace
        d = argv[3]
        src = {os.path.basename(f)[:-2]: open(f, encoding="latin-1").read() for f in sorted(glob.glob(os.path.join(d, "*.c")))}
        hdr = {os.path.basename(f): open(f, "rb").read() for f in glob.glob(pfade.ort("userspace", prog, "*.h"))}
        xa = None
        if "--xcc" in argv:       # W7w: compile with xcc and the program's c2x letters (as the modules of `bau PROG --xcc` with rule sites)
            import pipeline
            xa = pipeline.xcc_einstellung(prog, src)
        fl = "-s" if "--noopt" in argv else "-O -s"     # W7w: --noopt = the c1 output (no c2), to see what c2 starts from
        for n, r in uspace.gast_bauen(os.path.join(d, "w"), src, hdr, flags=fl, asm=True, parallel=2, xcc=xa).items():
            open(os.path.join(d, n + ".s"), "w", encoding="latin-1").write(r["s"] or "")
            print(n, len(r["s"] or ""), r["err"][:200])
        return 0
    o, b = (listing(p) for p in paths(prog))
    fo, fb = functions(o), functions(b)
    if cmd == "fdiff":
        return fdiff(o, b, fo, LIMIT.get(prog, 0x4800), int(argv[3], 16) if len(argv) > 3 else None)
    if cmd == "sizes":
        sm = difflib.SequenceMatcher(None, [s for _, s in fo], [s for _, s in fb], autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                print(tag, "orig", ["%04X:%d" % x for x in fo[i1:i2]], "built", ["%04X:%d" % x for x in fb[j1:j2]])
        return 0
    parts = []
    for ins, fns, addr in ((o, fo, int(argv[3], 16)), (b, fb, int(argv[4], 16))):
        size = dict(fns)[addr]
        parts.append([(a, t) for a, t in ins if addr <= a < addr + size])
    lim = LIMIT.get(prog, 0x4800)
    sm = difflib.SequenceMatcher(None, [key(t, lim) for _, t in parts[0]], [key(t, lim) for _, t in parts[1]], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        print("==", tag)
        for a, t in parts[0][max(i1 - 2, 0):i1]:
            print("    . %04X %s" % (a, t))
        for a, t in parts[0][i1:i2][:20]:
            print("  O %04X %s" % (a, t))
        for a, t in parts[1][j1:j2][:20]:
            print("  B %04X %s" % (a, t))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
