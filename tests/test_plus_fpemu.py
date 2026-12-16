"""Plan 64 U2: the REAL assembler code kernel/plus/fpemu.s (run on the Z8000 core of the emulator project through tools/plus/fphost.py, no MUTOS
boot) against the model tools/plus/fpmodell.py: random instructions of every form (valid and mutated), random state, registers, memory windows and
ranges; compared are the return code, FP state, registers, ps, pc and user memory, bit by bit.  Host only, seconds.  Skips without the emulator
project or g++.  Stage `stufe` = 2: arithmetic and fldil/fldiq are SIGINS (U3 not built yet)."""
import os
import random
import shutil
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import emu  # noqa: E402
import fpmodell as M  # noqa: E402

pytestmark = pytest.mark.skipif(emu.fehlt() or shutil.which("g++") is None, reason="emulator project or g++ missing")

STUFE = int(os.environ.get("FP_STUFE", "3"))
FENSTER = (0x6000, 0x6100)          # user data window of the cases
LESBAR = (0x4000, 0x6100)           # readable (includes the instruction at 0x4000)
SCHREIBBAR = (0x6000, 0x6100)


@pytest.fixture(scope="module")
def maschine(tmp_path_factory):
    import fphost
    return fphost.Maschine(str(tmp_path_factory.mktemp("fpemu")))


def _fp(r):
    st = M.FPZustand()
    for i in range(8):
        st.f[i] = _wert(r)
    st.user = r.choice([2, 2, 0, 0x12345674, r.getrandbits(32)])
    return st


def _wert(r):
    k = r.randrange(10)
    if k >= 8:                                        # near a float rounding tie: 24 bit mantissa, then half an ulp, plus 0 / +-1 unit
        e = r.choice([r.randrange(1023 - 130, 1023 + 130), 1023 - 126, 1023 - 127, 1023 - 127, 1023 + 127, 1023 + 127, 1023 + 128, 1023 - 125])
        m = r.getrandbits(23) | (r.getrandbits(1) * 0 if k == 8 else 0)
        if e == 1023 - 127 and r.getrandbits(1):      # just below the smallest float: mantissa near all ones (rounds up into the smallest normal float)
            m = 0x7FFFFF - r.randrange(0x30000)
        f = m << 29 | 1 << 28
        f += r.choice([0, 0, 0, 1, -1])
        return r.getrandbits(1) << 63 | e << 52 | f & ((1 << 52) - 1)
    if k == 0:
        return 0
    if k == 1:
        return r.getrandbits(64)                      # anything, also exponent 7FF
    if k == 2:
        return M.bits(r.uniform(-1e6, 1e6))
    if k == 3:
        return M.bits(r.choice([1.0, -1.0, 2.5, 1e300, -1e-300, 3.4e38, 1e39, 1e-40, 0.5, 2.0 ** -126, 2.0 ** -127]))
    return M.bits(r.uniform(-100, 100) * 2.0 ** r.randrange(-300, 300))


def _worte(r):
    """instruction words: mostly valid forms (random operands), some mutated, some random"""
    f = r.randrange(0, 8)
    a = r.randrange(8)
    b = r.randrange(8)
    k = r.randrange(17)
    mem = lambda: r.choice([("r", r.randrange(1, 16)), ("da", r.randrange(0x5FF0, 0x6110)), ("x", r.randrange(1, 16), r.randrange(0x10000))])
    if k == 0:
        w = M.kodiere("fld", a, b)
    elif k == 1:
        w = M.kodiere("fneg", a, b)
    elif k == 2:
        w = M.kodiere("fclr", a)
    elif k == 3:
        w = M.kodiere("fcpfx", a, b)
    elif k == 4:
        w = M.kodiere("fcpzx", a)
    elif k == 5:
        w = M.kodiere("fsetmode", r.choice([0, 2, 4, 6, 1, 3, 8]))
    elif k == 6:
        w = M.kodiere("fldctl", r.choice(["read", "write"]), r.randrange(16))
    elif k == 7:
        w = M.kodiere(r.choice(["fldd", "flds"]), "load", a, mem())
    elif k == 8:
        w = M.kodiere(r.choice(["fldd", "flds"]), "store", a, mem())
    elif k == 9:
        w = M.kodiere(r.choice(["fnegd", "fnegs"]), a, mem())
    elif k == 10:
        w = M.kodiere(r.choice(["faddd", "fsubs", "fmuld", "fdivs"]), a, mem())
    elif k == 11:
        w = M.kodiere(r.choice(["fadd", "fsub", "fmul", "fdiv"]), a, b)
    elif k == 12:
        w = M.kodiere(r.choice(["fldil", "fldiq"]), r.choice(["load", "store"]), a, r.randrange(16))
    else:
        w = [r.choice([0x8E04, 0x8E00, 0x8F10, 0x0F44, 0x4F04, 0x8E14, 0x8F50, 0x8F58, 0x4FE4]) | r.getrandbits(8) << 4 & 0x00F0, r.getrandbits(16)]
        if k == 14:
            w = [r.getrandbits(16), r.getrandbits(16)]
        if k == 15:
            w = [r.choice([0x0F, 0x4F, 0x8E, 0x8F, 0x0E, 0x4E]) << 8 | r.getrandbits(8), r.choice([0x8000, 0x8003, 0x8001, 0x4083, 0x8093, 0x0000, 0x0020, 0x4020, 0xC640, 0xC001]) | r.getrandbits(12) << 4 & 0x0F00 | r.randrange(4)]
        if len(w) == 2 and (w[0] >> 8) in (0x4F, 0x4E):
            w.append(r.randrange(0x10000))
    if r.randrange(6) == 0:                        # mutation: flip one bit
        w[r.randrange(len(w))] ^= 1 << r.randrange(16)
    return w + [r.randrange(0x10000)] * (3 - len(w)) if len(w) < 3 else w


def _fall(r):
    st = _fp(r)
    regs = [r.choice([r.randrange(0x5FC0, 0x6140), r.getrandbits(16), 0]) for _ in range(16)]
    regs[15] = r.randrange(0x10000)
    ps = r.getrandbits(16)
    pc = r.randrange(0, 0x10000, 2)
    w = _worte(r)
    win = bytes(r.getrandbits(8) for _ in range(64))
    wa = FENSTER[0] + r.randrange(0, 0x60, 2)
    # window content also at the bases the instruction may use
    return st, regs, ps, pc, w, (wa, win), r.choice([LESBAR, LESBAR, (0x4000, 0x6000 + r.randrange(0, 0x100))])


def _modell(st, regs, ps, pc, w, win, lesbar, schreibbar):
    mem = M.Speicher(lesbar=[lesbar], schreibbar=[schreibbar])
    wa, wb = win
    mem.b[wa:wa + len(wb)] = wb
    s2, r2 = st.kopie(), list(regs)
    stat, fcw, n = M.step(s2, w, r2, ps, mem, stufe=STUFE)
    return stat, s2, r2, fcw, (pc + 2 if n == 3 else pc), bytes(mem.b[wa:wa + len(wb)])


def test_asm_gegen_modell(maschine):
    import fphost
    r = random.Random(64)
    faelle, soll = [], []
    for _ in range(12000):
        st, regs, ps, pc, w, win, lesbar = _fall(r)
        schreibbar = (max(lesbar[0], SCHREIBBAR[0]), min(lesbar[1], SCHREIBBAR[1])) if lesbar != LESBAR else SCHREIBBAR
        # harness ranges: readable = lesbar, writable = schreibbar (the model needs read AND write for stores)
        faelle.append(fphost.fall(st, regs, ps, pc, w, win, lesbar=lesbar, schreibbar=schreibbar))
        soll.append((st, regs, ps, pc, w, win, _modell(st, regs, ps, pc, w, win, lesbar, schreibbar)))
    erg = maschine.lauf(faelle)
    zaehl = {}
    for z, (st, regs, ps, pc, w, win, (stat, s2, r2, fcw, pc2, mem2)) in zip(erg, soll):
        e = fphost.ergebnis(z)
        zaehl[stat] = zaehl.get(stat, 0) + 1
        ctx = (stat, [hex(x) for x in w], z[:40])
        assert e["status"] == "ok" and e["callee"], ctx
        assert fphost.SIG.get(e["rc"]) == stat, ctx + (hex(e["rc"]),)
        assert e["fp"] == s2, ctx
        assert e["regs"] == r2, ctx
        assert e["ps"] == fcw and e["pc"] == pc2, ctx + (hex(e["ps"]), hex(fcw), hex(e["pc"]), hex(pc2))
        assert e["mem"] == mem2, ctx
    # every outcome class must really occur, otherwise the comparison proves little
    assert zaehl.get("ok", 0) > 800 and zaehl.get("SIGINS", 0) > 800 and zaehl.get("SIGBUS", 0) > 50 and zaehl.get("SIGFPT", 0) > 20, zaehl


def test_groesse_und_stapel(maschine):
    import fphost
    n = maschine.syms["FPEND"] - maschine.syms["_FPEMU"]
    assert 0 < n < 2048, n


def test_asm_flds_grenzen_gegen_modell(maschine):
    """targeted: `flds` stores of doubles at the edges of the float format (rounding ties, the smallest and largest float, overflow, underflow)"""
    import fphost
    r = random.Random(11)
    faelle, soll = [], []
    for _ in range(4000):
        st = M.FPZustand()
        for i in range(8):
            e = r.choice([896, 896, 897, 1150, 1150, 1151, 1023, r.randrange(890, 1160)])
            m = r.choice([0x7FFFFF - r.randrange(0x30000), 0x7FFFFF, 0, r.getrandbits(23)])
            f = m << 29 | r.choice([1 << 28, (1 << 28) + 1, (1 << 28) - 1, 0, r.getrandbits(29)])
            st.f[i] = r.getrandbits(1) << 63 | e << 52 | f
        a = r.randrange(8)
        w = M.kodiere("flds", "store", a, ("da", 0x6000 + 2 * r.randrange(8)))
        regs = [0] * 16
        ps = r.getrandbits(16)
        pc = 0x0100
        win = (0x6000, bytes(range(64)))
        faelle.append(fphost.fall(st, regs, ps, pc, w, win, lesbar=LESBAR, schreibbar=SCHREIBBAR))
        soll.append((st, regs, ps, pc, w, win, _modell(st, regs, ps, pc, w, win, LESBAR, SCHREIBBAR)))
    n = {}
    for z, (st, regs, ps, pc, w, win, (stat, s2, r2, fcw, pc2, mem2)) in zip(maschine.lauf(faelle), soll):
        e = fphost.ergebnis(z)
        n[stat] = n.get(stat, 0) + 1
        assert fphost.SIG.get(e["rc"]) == stat and e["fp"] == s2 and e["mem"] == mem2 and e["pc"] == pc2, (stat, [hex(x) for x in w], z[:30])
    assert n.get("ok", 0) > 1500 and n.get("SIGFPT", 0) > 300, n


# ---------------------------------------------------------------- U3: arithmetic and conversions, targeted vectors (stage 3 only)

def _lauf_faelle(maschine, faelle):
    """faelle: list of (st, regs, ps, pc, words, window); -> list of mismatch descriptions and a status counter"""
    import fphost
    zeilen = [fphost.fall(st, regs, ps, pc, w, win, lesbar=LESBAR, schreibbar=SCHREIBBAR) for st, regs, ps, pc, w, win in faelle]
    n, bad = {}, []
    for z, (st, regs, ps, pc, w, win) in zip(maschine.lauf(zeilen), faelle):
        stat, s2, r2, fcw, pc2, mem2 = _modell(st, regs, ps, pc, w, win, LESBAR, SCHREIBBAR)
        e = fphost.ergebnis(z)
        n[stat] = n.get(stat, 0) + 1
        if not (e["status"] == "ok" and e["callee"] and fphost.SIG.get(e["rc"]) == stat and e["fp"] == s2 and e["regs"] == r2 and e["ps"] == fcw
                and e["pc"] == pc2 and e["mem"] == mem2):
            bad.append((stat, [hex(x) for x in w], z[:60]))
    return bad, n


def _fl_wort(r):
    """a random float bit pattern: mostly normal, some exponent 0 / FF, ties for the narrowing are not needed here"""
    e = r.choice([0, 255] + [r.randrange(1, 255)] * 6)
    return r.getrandbits(1) << 31 | e << 23 | r.getrandbits(23)


ARITH_OPS = ("fadd", "fsub", "fmul", "fdiv")
N_ARITH = 2000


def faelle_reg(op, n=N_ARITH):
    r = random.Random("reg" + op)
    faelle = []
    for a, b in M.vektoren(op, n):
        st = M.FPZustand()
        st.f[0], st.f[1] = a, b
        fa, fb = r.choice([(0, 1), (3, 5), (7, 2), (4, 4)])
        if fa == fb:
            st.f[fa] = a
        else:
            st.f[fa], st.f[fb] = a, b
        faelle.append((st, [0] * 16, r.getrandbits(16), 0x100, M.kodiere(op, fa, fb), (0x6000, bytes(64))))
    if op in ("fadd", "fsub"):                             # sparse small operands: exact ties and sticky bits after the alignment (d = 2..62)
        for _ in range(n // 3):
            ea = r.randrange(80, 1900)
            a = r.getrandbits(1) << 63 | ea << 52 | (r.getrandbits(52) if r.getrandbits(1) else 0)
            b = r.getrandbits(1) << 63 | (ea - r.randrange(2, 63)) << 52 | sum(1 << r.randrange(52) for _ in range(r.randrange(0, 4)))
            st = M.FPZustand()
            st.f[0], st.f[1] = a, b
            faelle.append((st, [0] * 16, 0x1000, 0x100, M.kodiere(op, 0, 1), (0x6000, bytes(64))))
    for k in range(n // 10):                               # exponent 7FF in one operand (SIGFPT), denormal operands (= 0)
        st = M.FPZustand()
        st.f[0] = r.choice([0x7FF0 << 48, 0xFFF0 << 48 | 1, 0x7FF8 << 48, 5, M.SIGN | 7, 0, M.SIGN, M.bits(1.5)])
        st.f[1] = r.choice([0x7FF0 << 48, 5, M.bits(2.0), 0, M.SIGN, M.bits(-3.25)])
        faelle.append((st, [0] * 16, 0x1234, 0x100, M.kodiere(op, 0, 1), (0x6000, bytes(64))))
    return faelle


def faelle_mem(op, groesse, n=N_ARITH):
    r = random.Random("mem" + op + groesse)
    faelle = []
    for a, b in M.vektoren(op, n):
        st = M.FPZustand()
        fa = r.randrange(8)
        st.f[fa] = a
        ea = 0x6000 + 2 * r.randrange(8)
        by = b.to_bytes(8, "big") if groesse == "d" else _fl_wort(r).to_bytes(4, "big") + bytes(4)
        m = r.choice([("r", 1 + r.randrange(14)), ("da", ea), ("x", 1 + r.randrange(14), 0)])
        regs = [r.getrandbits(16) for _ in range(16)]
        if m[0] == "r":
            regs[m[1]] = ea
        elif m[0] == "x":
            m = ("x", m[1], (ea - regs[m[1]]) & 0xFFFF)
        faelle.append((st, regs, r.getrandbits(16), 0x100, M.kodiere(op + groesse, fa, m), (0x6000, by + bytes(range(56)))))
    return faelle


def faelle_i2d(quad, n=N_ARITH):
    r = random.Random("i2d%d" % quad)
    bits = 64 if quad else 32
    faelle = []
    for v in M.ganzzahlen(bits, n):
        st = M.FPZustand()
        fa = r.randrange(8)
        st.f[fa] = r.getrandbits(64)
        k = r.choice([0, 4, 8]) if quad else 2 * r.randrange(7)
        regs = [r.getrandbits(16) for _ in range(16)]
        u = v & ((1 << bits) - 1)
        for i in range(bits // 16):
            regs[k + i] = (u >> (bits - 16 * (i + 1))) & 0xFFFF
        faelle.append((st, regs, r.getrandbits(16), 0x100, M.kodiere("fldiq" if quad else "fldil", "load", fa, k), (0x6000, bytes(64))))
    return faelle


def faelle_d2i(quad, n=N_ARITH):
    r = random.Random("d2i%d" % quad)
    bits = 64 if quad else 32
    ds = M.doubles_fuer_ganzzahl(n)
    for v in (-(1 << (bits - 1)), (1 << (bits - 1)) - 1, 1 << (bits - 1), -(1 << (bits - 1)) - 1, 0, 1, -1):
        ds.append(M.bits(float(v)))
    for h in (0.5, 1.5, 2.5, -0.5, -1.5, -2.5, 0.49999999999999994, 0.5000000000000001, 4503599627370495.5, 0.25):
        ds.append(M.bits(h))
    ds += [0x7FF0 << 48, 5, M.SIGN | 9, M.SIGN]
    faelle = []
    for b in ds:
        st = M.FPZustand()
        fa = r.randrange(8)
        st.f[fa] = b
        st.user = r.choice([2, 2, 0, 4, 6, 0x12345670, 0x12345672])
        k = r.choice([0, 4, 8]) if quad else 2 * r.randrange(7)
        regs = [r.getrandbits(16) for _ in range(16)]
        faelle.append((st, regs, r.getrandbits(16), 0x100, M.kodiere("fldiq" if quad else "fldil", "store", fa, k), (0x6000, bytes(64))))
    return faelle


@pytest.mark.skipif(STUFE < 3, reason="arithmetic is stage 3 (U3)")
@pytest.mark.parametrize("op", ARITH_OPS)
def test_asm_arith_register_form(maschine, op):
    """fadd/fsub/fmul/fdiv f,f: 2000 pairs of M.vektoren (ties, cancellation, exponent limits, zeros) plus 200 cases with 7FF / denormal operands"""
    bad, n = _lauf_faelle(maschine, faelle_reg(op))
    assert not bad, bad[:3]
    assert n.get("ok", 0) > 1500 and n.get("SIGFPT", 0) > 30, n


@pytest.mark.skipif(STUFE < 3, reason="arithmetic is stage 3 (U3)")
@pytest.mark.parametrize("op", ARITH_OPS)
@pytest.mark.parametrize("groesse", ("d", "s"))
def test_asm_arith_speicherform(maschine, op, groesse):
    """faddd/fsubd/fmuld/fdivd (double operand) and fadds/... (float operand, widened) with @Rn, DA and x(Rn): 2000 pairs each"""
    bad, n = _lauf_faelle(maschine, faelle_mem(op, groesse))
    assert not bad, bad[:3]
    assert n.get("ok", 0) > 1000, n          # measured 1120..2000 (division: zero divisors and overflow are SIGFPT)


@pytest.mark.skipif(STUFE < 3, reason="conversions are stage 3 (U3)")
@pytest.mark.parametrize("quad", (False, True))
def test_asm_ganzzahl_nach_double(maschine, quad):
    """fldil / fldiq f,rr/rq: 2000 integers including the limits, all allowed register numbers"""
    bad, nn = _lauf_faelle(maschine, faelle_i2d(quad))
    assert not bad, bad[:3]
    assert nn == {"ok": N_ARITH}, nn


@pytest.mark.skipif(STUFE < 3, reason="conversions are stage 3 (U3)")
@pytest.mark.parametrize("quad", (False, True))
def test_asm_double_nach_ganzzahl(maschine, quad):
    """fldil / fldiq rr/rq,f: doubles around integers, ties (.5), the limits, 7FF; the rounding modes rz / rn (user cell); overflow = SIGFPT"""
    bad, nn = _lauf_faelle(maschine, faelle_d2i(quad))
    assert not bad, bad[:3]
    assert nn.get("ok", 0) > 1000 and nn.get("SIGFPT", 0) > 20, nn


@pytest.mark.skipif(STUFE < 3, reason="conversions are stage 3 (U3)")
def test_asm_ganzzahl_register_grenzen(maschine):
    """rr14 / rq12 / odd or misaligned register numbers are SIGINS (the frame has r14 and r15 apart); SIGINS wins over SIGFPT"""
    faelle = []
    for quad in (False, True):
        for k in range(16):
            for mode in ("load", "store"):
                st = M.FPZustand()
                st.f[1] = M.bits(2.0 ** 70)               # would be SIGFPT as a store
                faelle.append((st, [7] * 16, 0x1000, 0x100, M.kodiere("fldiq" if quad else "fldil", mode, 1, k), (0x6000, bytes(64))))
    bad, nn = _lauf_faelle(maschine, faelle)
    assert not bad, bad[:3]
    assert nn.get("SIGINS", 0) > 40 and nn.get("ok", 0) > 5, nn


# ---------------------------------------------------------------- deliberately spoiled assembler: every one must turn the comparison red

# (name, vector set, old text, new text); the vector sets are the cases above reduced to 600
MUTANTEN = [
    ("fadd: add becomes subtract", ("reg", "fadd"), "\taddl\trr6,rr2\n", "\tsubl\trr6,rr2\n"),
    ("fsub: sign of the subtrahend not flipped", ("reg", "fsub"), "\tcp\tr12,#%90\n\tjr\tne,ad\n\txor\tr4,#%8000\n", "\tcp\tr12,#%90\n\tjr\tne,ad\n\txor\tr4,#%0000\n"),
    ("fmul: one iteration too few", ("reg", "fmul"), "\tld\tr12,#64\nml1:", "\tld\tr12,#63\nml1:"),
    ("fdiv: quotient bit not set", ("reg", "fdiv"), "\tinc\tr11,#1\ndn:", "\tinc\tr11,#2\ndn:"),
    ("fdiv: one iteration too few", ("reg", "fdiv"), "\tld\tr12,#55\n", "\tld\tr12,#54\n"),
    ("fadd: alignment sticky bit lost", ("reg", "fadd"), "\tldk\tr11,#1\nal4:", "\tclr\tr11\nal4:"),
    # (not listed: "sticky for d >= 64 lost" -- equivalent: a lone bit 0 never changes the rounding of X +- tiny, shown by the model comparison)
    ("pack: tie goes up always", ("reg", "fmul"), "\tbit\tr3,#0\n\tjr\teq,pk6\npk5:", "\tbit\tr3,#1\n\tjr\teq,pk6\npk5:"),
    ("pack: sticky of fmul/fdiv not applied", ("reg", "fdiv"), "\tor\tr3,#1\npk3:", "\tor\tr3,#0\npk3:"),
    ("fldil: negative integers not negated", ("i2d", False), "\ttest\tr13\n\tjr\teq,il4\n", "\ttest\tr13\n\tjr\tne,il4\n"),
    ("fldiq to integer: tie not rounded to even", ("d2i", True), "\tbit\tr3,#0\n\tjr\teq,iq5\niq4:", "\tbit\tr3,#1\n\tjr\teq,iq5\niq4:"),
    ("fldil to integer: range check of the minimum", ("d2i", False), "\tsub\tr4,#%8000\n", "\tsub\tr4,#%8001\n"),
    ("fldil to integer: round mode ignored (always truncate)", ("d2i", False), "\tand\tr7,#6\n\tjr\teq,iq5\n", "\tand\tr7,#0\n\tjr\teq,iq5\n"),
]


def _mutanten_faelle(satz):
    art, a = satz[0], satz[1]
    if art == "reg":
        return faelle_reg(a, 600)
    if art == "i2d":
        return faelle_i2d(a, 600)
    return faelle_d2i(a, 600)


@pytest.mark.skipif(STUFE < 3, reason="stage 3 (U3)")
@pytest.mark.parametrize("name,satz,alt,neu", MUTANTEN, ids=[m[0] for m in MUTANTEN])
def test_mutanten_werden_rot(tmp_path, name, satz, alt, neu):
    import fphost
    quelle = open(fphost.QUELLE).read()
    assert quelle.count(alt) == 1, "mutation site not unique/found: %r" % alt
    gut = fphost.Maschine(str(tmp_path / "gut"))
    faelle = _mutanten_faelle(satz)
    assert not _lauf_faelle(gut, faelle)[0]
    schlecht = fphost.Maschine(str(tmp_path / "schlecht"), quelle.replace(alt, neu, 1))
    bad, _ = _lauf_faelle(schlecht, faelle)
    assert bad, "the spoiled assembler was not detected: " + name
