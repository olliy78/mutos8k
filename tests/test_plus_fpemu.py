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

STUFE = int(os.environ.get("FP_STUFE", "2"))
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
