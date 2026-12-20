"""Plan 64 S1: decoder for the EPA (extended instruction) words of MUTOS code -- host only, no emulator needed.

The table of mnemonics and second words is taken from the reconstructed `as` (userspace/as/as_tabd.h, the FP rows between
`CPL` and `CPD`, plus the rows after `INB`); the field layout of the first word follows `encode()` in userspace/as/as_code.c
(classes 101..119) and `opclass()` in as_misc.c.  The decoder is checked in tests/test_plus_fpbefehle.py (round trip over
encode/decode) and against the guest `as` (doc/plus/gleitkomma.md section 1).

First word  = (mode | 0x0E/0x0F) << 8 | a << 4 | b          mode: 00 @Rn, 40 DA/X (one address word follows), 80 register
  0E (reg,reg internal): b = 4: a = destination f-reg, second word = func | src << 8  (the size nibble is 0)
                         b = 0: FCPF/FCPFX/FREMSTEP f(a),f(src) and FCPZ/FCPZX f(a)
  0F (data transfer):    b = 8 / 0   8F: load f(a) <- Rn / store Rn <- f(a)   (second word: func|size | Rn << 8)
                         b = 4 / C   0F, 4F: load f <- mem / store mem <- f  (a = Rn or index register, second word: func|size | f << 8)
Second word = class(8000 | 4000 | C000 | 0) | func << 4 | size, size 1 = single (S, L), 3 = double (D, Q), 4 = default.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import re
import struct

HIER = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HIER))
TABD = pfade.ort("userspace", "as", "as_tabd.h")

SIZE = {1: "S", 3: "D", 4: ""}
SIZE_I = {1: "L", 3: "Q"}
MODE = {0: "rn", 2: "rz", 4: "rp", 6: "rm"}
CTL = {5: "user"}


def tabelle():
    """FP rows of as_tabd.h: {name: (cls, count, w1)} (only the mnemonics starting with F, excluding FADE-like non FP)."""
    t = {}
    for z in open(TABD):
        m = re.match(r'\s*\{ "(F[A-Z]+|#)", \{ (0x[0-9A-F]+), (0x[0-9A-F]+), (0x[0-9A-F]+), 0x[0-9A-F]+, 0x[0-9A-F]+, (0x[0-9A-F]+) \} \}', z)
        if not m:
            continue
        name = m.group(1)
        if name == "#":
            continue
        v = int(m.group(2), 16)
        t[name] = (v >> 8, v & 0xFF, int(m.group(5), 16))
    return t


T = tabelle()
# EPU-only families: key = second word & 0xF0F0 (class and function; register and size nibble removed)
_FAM = {}
for _n, (_c, _k, _w) in T.items():
    if _n in ("FSETMODE", "FSETTRAP", "FRESTRAP", "FLDCTL", "FCLR"):
        continue
    _FAM.setdefault(_w & 0xF0F0, set()).add(_n)


def _fam(w1):
    """mnemonic stem for the function field of a second word (size suffix removed), or None"""
    k = w1 & 0xF0F0
    # choose the shortest name of the family: FADD for FADD/FADDS/FADDD; FLDI for FLDIL/FLDIQ; FLDT for FLDTL/FLDTQ
    ns = sorted(_FAM.get(k, ()), key=lambda x: (len(x), x))
    return ns


def stamm(w1):
    k = w1 & 0xF0F0
    ns = _fam(w1)
    if not ns:
        return None
    n = ns[0]
    for pre in ("FLDIL", "FLDTL"):
        if n == pre:
            return n[:-1]          # FLDI, FLDT: suffix L/Q follows from the size nibble
    return n


def _suffix(stem, size):
    if stem in ("FLDI", "FLDT"):
        return SIZE_I.get(size, "?")
    if stem in ("FCPF", "FCPFX", "FREMSTEP", "FCPZ", "FCPZX"):
        return ""
    return SIZE.get(size, "?%d" % size)


def freg(n):
    return "f%d" % n


def dekodiere(w):
    """words (list of ints) at the start of an EPA instruction -> (text, number of words), or None if not an EPA word.
    The text is in the dialect of the MUTOS `as`; an address word is shown as `addr`/`disp(r)`."""
    w0 = w[0]
    h = w0 >> 8
    if h not in (0x0E, 0x0F, 0x4E, 0x4F, 0x8E, 0x8F) or len(w) < 2:
        return None
    w1 = w[1]
    a = (w0 >> 4) & 15
    b = w0 & 15
    c = (w1 >> 8) & 15
    if h == 0x8E:
        if b == 4 and w1 == 0:
            return "fclr\t%s" % freg(a), 2
        if w0 == 0x8E04 and (w1 & 0xFFF0) == 0xC640:
            return "fsetmode\t%s" % MODE.get(w1 & 0xF, "%%%X" % (w1 & 0xF)), 2
        if (w0 & 0xFFF0) == 0x8E20 and (w1 & 0xF0F0) in (0xC030, 0xC020):
            return ("fsettrap" if (w1 & 0xF0F0) == 0xC030 else "frestrap") + "\t%%%X" % (w1 & 0x0F0F), 2    # exception mask, as.h names INV=1 FOV=2 UN=4 DZ=8
        if b == 4:
            s = stamm(w1)
            if s is None or w1 & 0xF:
                return None
            return "%s\t%s,%s" % (s.lower(), freg(a), freg(c)), 2
        if b == 0:
            k = w1 & 0xF0F0
            if k == 0x4010:
                return "fcpf\t%s,%s" % (freg(a), freg(c)), 2
            if k == 0x4020:
                return "fcpfx\t%s,%s" % (freg(a), freg(c)), 2
            if k == 0x40C0:
                return "fremstep\t%s,%s" % (freg(a), freg(c)), 2
            if w1 == 0x0010:
                return "fcpz\t%s" % freg(a), 2
            if w1 == 0x0020:
                return "fcpzx\t%s" % freg(a), 2
        return None
    s = stamm(w1) if (w1 & 0xF000) != 0xC000 else None
    size = w1 & 0xF
    if h == 0x8F:
        if (w1 & 0xF0FF) == 0xC001:             # FLDCTL: control register in a, CPU register in c
            return ("fldctl\t%s,rr%d" % (CTL.get(a, "ctl%d" % a), c) if b == 8 else "fldctl\trr%d,%s" % (c, CTL.get(a, "ctl%d" % a))), 2
        if s is None:
            return None
        if s in ("FLDI", "FLDT"):
            reg = ("rr%d" if size == 1 else "rq%d") % c
        else:
            reg = "r%d" % c
        nm = (s + _suffix(s, size)).lower()
        if b == 8:
            return "%s\t%s,%s" % (nm, freg(a), reg), 2
        if b == 0:
            return "%s\t%s,%s" % (nm, reg, freg(a)), 2
        return None
    # 0F / 4F: memory transfer
    if s is None and (w1 & 0xF0FF) != 0xC001:
        return None
    nm = (s + _suffix(s, size)).lower()
    if h == 0x0F:
        mem = "@r%d" % a
        n = 2
    elif h == 0x4F:
        if len(w) < 3:
            return None
        n = 3
        mem = ("%%%X" % w[2]) if a == 0 else "%%%04X(r%d)" % (w[2], a)
    else:
        return None
    if b == 4:
        return "%s\t%s,%s" % (nm, freg(c), mem), n
    if b == 0xC:
        return "%s\t%s,%s" % (nm, mem, freg(c)), n
    return None


def lade_libc(pfad):
    sys.path.insert(0, os.path.join(REPO, "tools", "kernel"))
    import objformat as O
    return O.Archiv.lesen(open(pfad, "rb").read())


def libc_epa(pfad, z8kdis):
    """EPA instructions of every member of a libc.a, found by the z8kdis code trace (entries 0 and every text symbol, so
    data words are not taken for code): [(member, offset, words, text)]"""
    import subprocess
    import tempfile
    sys.path.insert(0, os.path.join(REPO, "tools", "kernel"))
    import objformat as O
    erg = []
    for m in lade_libc(pfad).mitglieder:
        o = m.objekt()
        nm = m.name.decode("latin-1")[:-2]
        args = []
        for e in sorted({0} | {s.wert for s in o.syms if s.basistyp == O.N_TEXT}):
            args += ["--entry", "%X" % e]
        with tempfile.NamedTemporaryFile(suffix=".bin") as f:
            f.write(o.text)
            f.flush()
            r = subprocess.run([z8kdis] + args + [f.name], capture_output=True, text=True)
        for z in r.stdout.splitlines():
            mm = re.match(r"([0-9A-F]{4})  ((?:[0-9A-F]{4} ?)+)\s+(EXT[048][EF])\b", z)
            if mm:
                ws = [int(x, 16) for x in mm.group(2).split()]
                d = dekodiere(ws)
                erg.append((nm, int(mm.group(1), 16), ws, d[0] if d else None))
    return erg


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "libc":      # fpbefehle.py libc LIBC.A Z8KDIS
        for nm, off, ws, t in libc_epa(sys.argv[2], sys.argv[3]):
            print("%s\t%04X\t%s\t%s" % (nm, off, " ".join("%04X" % w for w in ws), (t or "?").replace("\t", " ")))
    else:
        for n, v in sorted(T.items()):
            print(n, v)
