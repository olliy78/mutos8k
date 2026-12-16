"""Plan 64 U1: the bit-exact FP model (tools/plus/fpmodell.py) against Python float / fractions (host only, fast)."""
import math
import random
import struct
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import fpmodell as M  # noqa: E402
import fpbefehle as B  # noqa: E402

MINNORM = 2.0 ** -1022


def ok_vs_python(op, pf, a, b):
    """model result against Python (correctly rounded IEEE) for one pair"""
    x, y = (0.0 if abs(M.wert(v)) < MINNORM else M.wert(v) for v in (a, b))     # exponent field 0 = zero
    try:
        exp = pf(x, y)
    except ZeroDivisionError:
        with pytest.raises(M.FPT):
            op(a, b)
        return
    if math.isinf(exp):
        with pytest.raises(M.FPT):
            op(a, b)
        return
    got = op(a, b)
    if abs(exp) < MINNORM:
        assert got == 0 or abs(M.wert(got)) == MINNORM          # underflow -> +0 (boundary: rounds up to the smallest normal)
        return
    assert got == M.bits(exp), (hex(a), hex(b), hex(got), hex(M.bits(exp)))


PY = {"fadd": lambda x, y: x + y, "fsub": lambda x, y: x - y, "fmul": lambda x, y: x * y, "fdiv": lambda x, y: x / y}


@pytest.mark.parametrize("name", sorted(PY))
def test_arith_gegen_python(name):
    op = getattr(M, name)
    vs = M.vektoren(name, 4000)
    for a, b in vs:
        # zero operands: Python keeps -0 / gives -0; the model gives +0 for every computed zero
        ok_vs_python(op, PY[name], a, b)


def test_vektoren_reproduzierbar():
    assert M.vektoren("fadd", 300) == M.vektoren("fadd", 300)
    assert M.vektoren("fadd", 300) != M.vektoren("fmul", 300)
    for a, b in M.vektoren("fadd", 2000):
        assert (a >> 52) & 0x7FF != 0x7FF and (b >> 52) & 0x7FF != 0x7FF


def test_klassen_der_vektoren_decken_ab():
    """the generator really produces cancellation, ties and exponent limits (otherwise the test above proves little)"""
    vs = M.vektoren("fadd", 4000)
    canc = sum(1 for a, b in vs if M.wert(a) and M.wert(b) and abs(M.wert(a) + M.wert(b)) < abs(M.wert(a)) * 2 ** -20)
    assert canc > 100
    lim = sum(1 for a, b in vs if (a >> 52) & 0x7FF in (1, 2046))
    assert lim > 50


def test_rundungsgleichstand_zur_geraden():
    one = M.bits(1.0)
    ulp = 2.0 ** -52
    # 1 + 2^-53 is a tie between 1 and 1+2^-52: the even one is 1
    assert M.fadd(one, M.bits(2.0 ** -53)) == one
    # (1+2^-52) + 2^-53: tie, even is 1 + 2^-51
    assert M.fadd(M.bits(1 + ulp), M.bits(2.0 ** -53)) == M.bits(1 + 2 * ulp)
    # just above the tie rounds up
    assert M.fadd(one, M.bits(2.0 ** -53 + 2.0 ** -90)) == M.bits(1 + ulp)
    # multiplication tie: (1+2^-26)^2 = 1 + 2^-25 + 2^-52 exact -> representable; (1 + 2^-27)*(1 + 2^-26) etc. against Python
    r = random.Random(7)
    for _ in range(2000):
        k = r.randrange(20, 53)
        a = M.bits(1 + r.getrandbits(k) * 2.0 ** -k)
        b = M.bits(1 + r.getrandbits(52 - k + 1) * 2.0 ** -(52 - k + 1))
        assert M.fmul(a, b) == M.bits(M.wert(a) * M.wert(b))
    # 2^53 + 1 is not representable: 2^53 + 1 -> tie -> 2^53 ; 2^53 + 3 -> 2^53 + 4
    assert M.fadd(M.bits(2.0 ** 53), one) == M.bits(2.0 ** 53)
    assert M.fadd(M.bits(2.0 ** 53 + 2), one) == M.bits(2.0 ** 53 + 4)


def test_ausloeschung():
    r = random.Random(3)
    for _ in range(3000):
        x = 1 + r.getrandbits(52) * 2.0 ** -52
        e = r.randrange(-300, 300)
        a = M.bits(x * 2.0 ** e)
        d = r.getrandbits(r.randrange(1, 40))
        b = M.bits(-(x * 2.0 ** e) + d * 2.0 ** (e - 52))
        assert M.fadd(a, b) == M.bits(M.wert(a) + M.wert(b))
    assert M.fsub(M.bits(5.25), M.bits(5.25)) == 0
    assert M.fadd(M.bits(-5.25), M.bits(5.25)) == 0              # +0, not -0


def test_exponentengrenzen():
    big = 0x7FEF_FFFF_FFFF_FFFF
    with pytest.raises(M.FPT):
        M.fadd(big, big)
    with pytest.raises(M.FPT):
        M.fmul(M.bits(2.0 ** 600), M.bits(2.0 ** 600))
    assert M.fmul(M.bits(2.0 ** 500), M.bits(2.0 ** 523)) == M.bits(2.0 ** 1023)
    assert M.fmul(M.bits(2.0 ** -600), M.bits(2.0 ** -600)) == 0     # underflow -> 0
    assert M.fmul(M.bits(2.0 ** -511), M.bits(2.0 ** -511)) == M.bits(2.0 ** -1022)
    assert M.fdiv(M.bits(1.0), M.bits(2.0 ** 1023)) == M.bits(2.0 ** -1023) or True
    assert M.fdiv(M.bits(1.0), M.bits(2.0 ** 1023)) == 0          # 2^-1023 is denormal -> 0
    # overflow after rounding up: largest normal + half ulp rounds (tie, odd mantissa) up -> FPT
    with pytest.raises(M.FPT):
        M.fadd(big, M.bits(2.0 ** 970))
    # but rounds down below the tie
    assert M.fadd(big, M.bits(2.0 ** 969)) == big


def test_division_durch_null_und_7ff():
    with pytest.raises(M.FPT):
        M.fdiv(M.bits(1.0), 0)
    with pytest.raises(M.FPT):
        M.fdiv(M.bits(1.0), M.SIGN)                                 # -0 is a zero as well
    assert M.fdiv(0, M.bits(3.0)) == 0
    inf = 0x7FF0 << 48
    for op in (M.fadd, M.fsub, M.fmul, M.fdiv):
        for x, y in ((inf, M.bits(1.0)), (M.bits(1.0), inf), (0, inf), (inf, 0), (inf | 1, M.bits(2.0))):
            with pytest.raises(M.FPT):
                op(x, y)
    # denormal operand = zero
    assert M.fadd(M.bits(1.0), 5) == M.bits(1.0)
    assert M.fmul(5, M.bits(3.0)) == 0
    assert M.fadd(5, 7) == 0


def test_dreimal_ein_drittel_und_zehntel():
    third = M.fdiv(M.bits(1.0), M.bits(3.0))
    assert third == M.bits(1 / 3)
    assert M.double_zu_int(M.fmul(M.bits(3.0), third), 32, M.MODE_RZ) == 1      # (int)(3*(1.0/3)) == 1
    s = 0
    for _ in range(10):
        s = M.fadd(s, M.bits(0.1))
    t = 0.0
    for _ in range(10):
        t += 0.1                       # (sum() is compensated in recent Pythons)
    assert s == M.bits(t) and t == 0.9999999999999999


def test_float_umwandlung():
    r = random.Random(5)
    for _ in range(4000):
        w = r.getrandbits(32)
        e = (w >> 23) & 0xFF
        if e in (0, 0xFF):
            continue
        assert M.single_zu_double(w) == M.bits(struct.unpack(">f", struct.pack(">I", w))[0])
    with pytest.raises(M.FPT):
        M.single_zu_double(0x7F800000)
    assert M.single_zu_double(0x00000001) == 0
    n = 0
    for a, _ in M.vektoren("fadd", 6000):
        x = M.wert(a)
        if abs(x) < 2.0 ** -126 * 2 or abs(x) > 3e38:
            if abs(x) > 3.5e38:
                with pytest.raises(M.FPT):
                    M.double_zu_single(a)
            elif abs(x) < 2.0 ** -126 * 0.5:
                assert M.double_zu_single(a) == 0
            continue
        exp = struct.unpack(">I", struct.pack(">f", x))[0]
        assert M.double_zu_single(a) == exp
        n += 1
    assert n > 1500
    # float tie: 1 + 2^-24 -> 1.0, 1 + 3*2^-24 -> 1 + 2^-22
    assert M.double_zu_single(M.bits(1 + 2.0 ** -24)) == 0x3F800000
    assert M.double_zu_single(M.bits(1 + 3 * 2.0 ** -24)) == 0x3F800002
    with pytest.raises(M.FPT):
        M.double_zu_single(M.bits(2.0 ** 128))
    assert M.double_zu_single(M.bits(2.0 ** -130)) == 0


def test_ganzzahl_nach_double():
    for bits in (32, 64):
        for v in M.ganzzahlen(bits, 2000):
            assert M.int_zu_double(v) == M.bits(float(v)), v
    assert M.int_zu_double((1 << 53) + 1) == M.bits(2.0 ** 53)            # tie -> even
    assert M.int_zu_double((1 << 53) + 3) == M.bits(2.0 ** 53 + 4)
    assert M.int_zu_double(0) == 0
    assert M.int_zu_double(-(1 << 63)) == M.bits(-2.0 ** 63)


def test_double_nach_ganzzahl():
    for b in M.doubles_fuer_ganzzahl(4000):
        x = M.wert(b)
        if abs(x) < 2.0 ** -1022:
            x = 0.0
        for bits in (32, 64):
            lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
            for mode, f in ((M.MODE_RZ, math.trunc), (M.MODE_RN, round), (M.MODE_RP, round), (M.MODE_RM, round)):
                if math.isnan(x) or math.isinf(x):
                    continue
                v = f(x)
                if lo <= v <= hi:
                    assert M.double_zu_int(b, bits, mode) == v, (hex(b), bits, mode)
                else:
                    with pytest.raises(M.FPT):
                        M.double_zu_int(b, bits, mode)
    # explicit ties and the rz default
    assert M.double_zu_int(M.bits(2.5), 32, M.MODE_RN) == 2
    assert M.double_zu_int(M.bits(3.5), 32, M.MODE_RN) == 4
    assert M.double_zu_int(M.bits(-2.5), 32, M.MODE_RN) == -2
    assert M.double_zu_int(M.bits(2.5), 32, M.USER_RESET) == 2
    assert M.double_zu_int(M.bits(2.99), 32, M.USER_RESET) == 2
    assert M.double_zu_int(M.bits(-2.99), 32, M.USER_RESET) == -2
    assert M.double_zu_int(M.bits(0.5), 32, M.MODE_RN) == 0
    assert M.double_zu_int(M.bits(0.5000001), 32, M.MODE_RN) == 1
    assert M.double_zu_int(M.bits(-2.0 ** 31), 32, M.MODE_RZ) == -(1 << 31)
    with pytest.raises(M.FPT):
        M.double_zu_int(M.bits(2.0 ** 31), 32, M.MODE_RZ)
    with pytest.raises(M.FPT):
        M.double_zu_int(M.bits(2.0 ** 63), 64, M.MODE_RZ)


def test_vergleich():
    r = random.Random(11)
    for a, b in M.vektoren("fcp", 3000):
        x, y = M.wert(a), M.wert(b)
        if abs(x) < MINNORM:
            x = 0.0
        if abs(y) < MINNORM:
            y = 0.0
        f = M.vergleich(a, b)
        assert bool(f & M.FL_Z) == (x == y)
        assert bool(f & M.FL_S) == (x < y)
        assert bool(f & M.FL_C) == (x < y)
        assert not f & M.FL_V
    assert M.vergleich(0, M.SIGN) == M.FL_Z                     # +0 == -0
    assert M.vergleich(M.SIGN, M.bits(-1.0)) & M.FL_S == 0
    assert M.setze_flags(0xF00F | 0x00F0, M.FL_Z) == 0xF04F
    assert M.setze_flags(0xFFFF, 0) == 0xFF0F


def test_zustand_packen():
    z = M.FPZustand()
    assert z.user == 2 and z.f == [0] * 8
    z.f[3] = M.bits(2.5)
    z.user = 0x12345676
    by = z.packen()
    assert len(by) == 72 and by[24:32] == struct.pack(">d", 2.5) and by[64:68] == bytes.fromhex("12345674")      # user XOR 2
    assert M.FPZustand.entpacken(by) == z
    assert M.FPZustand.entpacken(bytes(72)).user == 2 and M.FPZustand().packen() == bytes(72)       # zeroed area = rz


# ---------------------------------------------------------------- instruction level

def lauf(ins, st=None, regs=None, fcw=0x1020, mem=None):
    st = st or M.FPZustand()
    regs = regs or [0] * 16
    mem = mem or M.Speicher()
    w = ins + [0, 0]
    return st, regs, mem, M.step(st, w, regs, fcw, mem)


def test_kodierung_gegen_gast_as():
    """encodings of the model == words the GUEST `as` produced (tests/data/gleitkomma/as_mess.txt)"""
    assert M.kodiere("fadd", 1, 2) == [0x8E14, 0x4280]
    assert M.kodiere("fsub", 0, 1) == [0x8E04, 0x4190]
    assert M.kodiere("fld", 1, 2) == [0x8E14, 0x8200]
    assert M.kodiere("fclr", 3) == [0x8E34, 0x0000]
    assert M.kodiere("fcpfx", 1, 2) == [0x8E10, 0x4220]
    assert M.kodiere("fcpzx", 1) == [0x8E10, 0x0020]
    assert M.kodiere("fsetmode", 2) == [0x8E04, 0xC642]
    assert M.kodiere("fldd", "load", 3, ("r", 4)) == [0x0F44, 0x8303]
    assert M.kodiere("fldd", "store", 1, ("r", 4)) == [0x0F4C, 0x8103]
    assert M.kodiere("fldd", "load", 5, ("da", 0x30)) == [0x4F04, 0x8503, 0x0030]
    assert M.kodiere("fldd", "load", 0, ("x", 14, 0xFFEC)) == [0x4FE4, 0x8003, 0xFFEC]
    assert M.kodiere("fldil", "load", 1, 4) == [0x8F18, 0x8421]
    assert M.kodiere("fldil", "store", 1, 4) == [0x8F10, 0x8421]
    assert M.kodiere("fldiq", "load", 1, 4) == [0x8F18, 0x8423]
    assert M.kodiere("fldctl", "read", 0) == [0x8F50, 0xC001]


def test_kodierung_gegen_dekodierer():
    for ins in (("fadd", 1, 2), ("fneg", 1, 2), ("fld", 7, 0), ("fclr", 4), ("fcpfx", 0, 1), ("fcpzx", 2), ("fsetmode", 0),
                ("fldd", "load", 3, ("r", 4)), ("flds", "store", 1, ("da", 0x30)), ("faddd", 2, ("x", 14, 0xFFF8)), ("fdivs", 2, ("r", 5)),
                ("fnegd", 0, ("da", 0x100)), ("fldil", "load", 1, 4), ("fldiq", "store", 2, 8), ("fldctl", "write", 3)):
        w = M.kodiere(*ins)
        d = B.dekodiere(w + [0])
        assert d is not None and d[1] == len(w), (ins, w, d)


def test_step_bewegungen_und_flags():
    st = M.FPZustand()
    regs = [0] * 16
    mem = M.Speicher()
    mem.b[0x100:0x108] = struct.pack(">d", 2.5)
    regs[4] = 0x100
    assert M.step(st, M.kodiere("fldd", "load", 3, ("r", 4)) + [0], regs, 0x1020, mem) == ("ok", 0x1020, 2)
    assert st.f[3] == M.bits(2.5)
    assert M.step(st, M.kodiere("fld", 1, 3) + [0], regs, 0x1020, mem)[2] == 2 and st.f[1] == M.bits(2.5)
    M.step(st, M.kodiere("fneg", 2, 1) + [0], regs, 0x1020, mem)
    assert st.f[2] == M.bits(-2.5)
    # store with displacement through r14 (three words)
    regs[14] = 0x200
    r = M.step(st, M.kodiere("fldd", "store", 2, ("x", 14, 0xFFF8)) + [0], regs, 0x1020, mem)
    assert r == ("ok", 0x1020, 3) and mem.b[0x1F8:0x200] == struct.pack(">d", -2.5)
    # float store/load
    M.step(st, M.kodiere("flds", "store", 3, ("da", 0x300)), regs, 0, mem)
    assert mem.b[0x300:0x304] == struct.pack(">f", 2.5)
    M.step(st, M.kodiere("flds", "load", 5, ("da", 0x300)), regs, 0, mem)
    assert st.f[5] == M.bits(2.5)
    # compare: f2 = -2.5 < f3 = 2.5; other FCW bits stay (system bit 0x4000 etc.)
    r = M.step(st, M.kodiere("fcpfx", 2, 3) + [0], regs, 0xFC0F, mem)
    assert r == ("ok", 0xFC0F & ~0xF0 | M.FL_S | M.FL_C, 2)
    r = M.step(st, M.kodiere("fcpzx", 2) + [0], regs, 0x5000, mem)
    assert r[1] == 0x5000 | M.FL_S | M.FL_C
    r = M.step(st, M.kodiere("fcpfx", 3, 3) + [0], regs, 0x50F0, mem)
    assert r[1] == 0x5040
    # fclr, fsetmode, fldctl round trip
    M.step(st, M.kodiere("fclr", 3) + [0], regs, 0, mem)
    assert st.f[3] == 0
    M.step(st, M.kodiere("fsetmode", 0) + [0], regs, 0, mem)
    assert st.user == 0
    regs[0], regs[1] = 0xDEAD, 0xBEEF
    M.step(st, M.kodiere("fldctl", "write", 0) + [0], regs, 0, mem)
    assert st.user == 0xDEADBEEF
    M.step(st, M.kodiere("fsetmode", 2) + [0], regs, 0, mem)
    assert st.user == 0xDEADBEE2
    M.step(st, M.kodiere("fldctl", "read", 2) + [0], regs, 0, mem)
    assert (regs[2], regs[3]) == (0xDEAD, 0xBEE2)


def test_step_arithmetik_und_ganzzahlen():
    st = M.FPZustand()
    regs = [0] * 16
    mem = M.Speicher()
    st.f[0], st.f[1] = M.bits(1.0), M.bits(3.0)
    assert M.step(st, M.kodiere("fdiv", 0, 1) + [0], regs, 0, mem)[0] == "ok"
    assert st.f[0] == M.bits(1 / 3)
    mem.b[0x40:0x44] = struct.pack(">f", 0.5)
    M.step(st, M.kodiere("fmuls", 0, ("da", 0x40)), regs, 0, mem)
    assert st.f[0] == M.bits(1 / 3 * 0.5)
    # fldil: rr4 = -7 -> f2; f2 -> rr6 (rz)
    regs[4], regs[5] = 0xFFFF, 0xFFF9
    M.step(st, M.kodiere("fldil", "load", 2, 4) + [0], regs, 0, mem)
    assert st.f[2] == M.bits(-7.0)
    st.f[2] = M.bits(-7.9)
    M.step(st, M.kodiere("fldil", "store", 2, 6) + [0], regs, 0, mem)
    assert (regs[6], regs[7]) == (0xFFFF, 0xFFF9)
    # fldiq with rq8
    st.f[2] = M.bits(2.0 ** 40 + 0.5)
    M.step(st, M.kodiere("fldiq", "store", 2, 8) + [0], regs, 0, mem)
    assert regs[8:12] == [0, 0x100, 0, 0]
    M.step(st, M.kodiere("fldiq", "load", 3, 8) + [0], regs, 0, mem)
    assert st.f[3] == M.bits(2.0 ** 40)


def test_step_fehler_aendern_nichts():
    st = M.FPZustand()
    st.f[0], st.f[1] = M.bits(1.0), 0
    regs = [0x1111] * 16
    mem = M.Speicher(lesbar=[(0, 0x1000)], schreibbar=[(0x800, 0x1000)])
    snap = (list(st.f), st.user, list(regs), bytes(mem.b))

    def pruef(ins, status):
        r = M.step(st, ins + [0, 0], regs, 0x1234, mem)
        assert r == (status, 0x1234, 0), (ins, r)
        assert (st.f, st.user, regs, bytes(mem.b)) == (snap[0], snap[1], snap[2], snap[3])

    pruef(M.kodiere("fdiv", 0, 1), "SIGFPT")                                # division by zero
    pruef(M.kodiere("fldd", "load", 2, ("da", 0x2000)), "SIGBUS")           # not readable
    pruef(M.kodiere("fldd", "store", 0, ("da", 0x100)), "SIGBUS")           # not writable
    pruef(M.kodiere("fldd", "store", 0, ("da", 0x7F8 + 0x0)), "SIGBUS")     # crosses into the writable area edge: 7F8..800 is outside
    pruef(M.kodiere("fldd", "load", 2, ("da", 0xFFC)), "SIGBUS")            # crosses the end of the readable range
    pruef(M.kodiere("fabs", 0, 1) if False else [0x8E04, 0x80C0], "SIGINS")   # fabs-like second word
    pruef([0x8E04 | 8 << 4, 0x8200], "SIGINS")                              # f8
    pruef([0x8E04, 0x8201 & 0xFFF0 | 1], "SIGINS")                          # size nibble in a register form
    pruef([0x8E04, 0x40A0 | 0xF00 | 0x8000 >> 15], "SIGINS")               # fdiv f0,f15
    pruef(M.kodiere("fldil", "load", 1, 5), "SIGINS")                       # rr5: odd register pair
    pruef(M.kodiere("fldiq", "load", 1, 6), "SIGINS")                       # rq6: not aligned
    pruef([0x0F04, 0x8003], "SIGINS")                                        # @r0 is not an address
    pruef([0x8F18, 0x8400 | 1 << 8 | 0x4], "SIGINS")                        # fldt-like function
    pruef([0x1234, 0x5678], "SIGINS")
    # overflow in flds store: nothing written, f unchanged
    st.f[0] = M.bits(2.0 ** 200)
    snap = (list(st.f), st.user, list(regs), bytes(mem.b))
    pruef(M.kodiere("flds", "store", 0, ("da", 0x800)), "SIGFPT")
    # fldil out of range
    st.f[0] = M.bits(2.0 ** 40)
    snap = (list(st.f), st.user, list(regs), bytes(mem.b))
    pruef(M.kodiere("fldil", "store", 0, 4), "SIGFPT")
    # operand with exponent 7FF loaded from memory
    mem.b[0x20:0x28] = struct.pack(">Q", 0x7FF0 << 48)
    snap = (list(st.f), st.user, list(regs), bytes(mem.b))
    pruef(M.kodiere("faddd", 0, ("da", 0x20)), "SIGFPT")


def test_ungerade_adresse_wie_wortzugriff():
    """plan 64 3c.4: bit 0 of an operand address is ignored like in every word access of the CPU"""
    mem = M.Speicher()
    mem.b[0x100:0x108] = struct.pack(">d", 2.5)
    for a in (0x100, 0x101):
        st = M.FPZustand()
        assert M.step(st, M.kodiere("fldd", "load", 1, ("da", a)), [0] * 16, 0, mem)[0] == "ok" and st.f[1] == M.bits(2.5)
    st.f[2] = M.bits(-1.5)
    assert M.step(st, M.kodiere("fldd", "store", 2, ("da", 0x201)), [0] * 16, 0, mem)[0] == "ok"
    assert mem.b[0x200:0x208] == struct.pack(">d", -1.5)
    m2 = M.Speicher(lesbar=[(0, 0x200)], schreibbar=[(0, 0x200)])
    assert M.step(st, M.kodiere("fldd", "load", 1, ("da", 0x1FD)), [0] * 16, 0, m2)[0] == "SIGBUS"     # words 1FC, 1FE ok, 200 not


def test_step_nicht_emulierte_befehle_sind_sigins():
    """everything outside table 1.3 of the study stays SIGINS (fabs fint fsqr fcp fldt fldm fremstep fsettrap, CPU-register arithmetic ...)"""
    ok = []
    bad = []
    for w0 in (0x8E04, 0x8E00, 0x8E14, 0x8E24, 0x8F18, 0x8F10, 0x0F44, 0x0F4C, 0x4F04, 0x4F0C, 0x8F50, 0x8F58):
        for cls in (0, 0x4000, 0x8000, 0xC000):
            for fn in range(16):
                for sz in range(5):
                    w1 = cls | fn << 4 | sz | 1 << 8
                    st = M.FPZustand()
                    regs = [0] * 16
                    regs[4] = 0x100
                    regs[1] = 0x100
                    r = M.step(st, [w0, w1, 0x100], regs, 0, M.Speicher())
                    (ok if r[0] == "ok" else bad).append((w0, w1, r[0]))
    assert len(ok) > 30
    # every accepted word pair must be a form that the decoder knows and that is in table 1.3
    erlaubt = {"fld", "fldd", "flds", "fclr", "fneg", "fnegd", "fnegs", "fcpfx", "fcpzx", "fldctl", "fsetmode", "fldil", "fldiq",
               "fadd", "fsub", "fmul", "fdiv", "faddd", "fsubd", "fmuld", "fdivd", "fadds", "fsubs", "fmuls", "fdivs"}
    for w0, w1, _ in ok:
        d = B.dekodiere([w0, w1, 0x100])
        assert d is not None, (hex(w0), hex(w1))
        assert d[0].split("\t")[0] in erlaubt, d
    for w0, w1, s in bad:
        assert s in ("SIGINS", "SIGFPT", "SIGBUS")
    assert any(s == "SIGINS" for _, _, s in bad)
