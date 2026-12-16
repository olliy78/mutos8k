"""Plan 64 U1: bit-exact host model of the kernel floating-point emulator of MUTOS plus (doc/plus/gleitkomma.md, plan 64 3b).

The model defines WHAT the assembler emulator (kernel/plus/, U2/U3) computes; the guest tests compare the emulator with
it word by word.  It is checked against Python float / fractions in tests/test_plus_fpmodell.py.

Rules (owner decisions of plan 64 section 3b):
  * Register = IEEE-754 binary64 bit pattern (int, 64 bit), big endian in memory.  f0..f7; `user` = 32-bit control cell, stored as user XOR 2.
  * Arithmetic (fadd fsub fmul fdiv, float -> double widening, int -> double) rounds to nearest, ties to even (IEEE).
  * Conversion double -> long/quad follows the rounding mode in `user` (low nibble set by fsetmode: rn 0, rz 2, rp 4, rm 6):
    rz (bits 2..1 == 01) truncates, every other mode rounds to nearest/even (rp and rm are NOT implemented separately).
    The state after exec is user == 2 (rz); fldctl moves the cell unchanged.
  * No denormals, no infinity, no NaN: an operand with exponent field 7FF gives SIGFPT, a result whose rounded exponent
    would be >= 7FF (overflow) or division by zero gives SIGFPT, a result below the smallest normal number (underflow)
    gives +0.  An operand with exponent field 0 is a zero (its mantissa is ignored).  Every computed zero is +0.
  * Pure bit moves (fld, fldd, fneg, fclr) never check anything (fneg flips the sign bit, so -0 can arise there).
  * Comparison (fcpfx f(a),f(b) = a - b, fcpzx f = f - 0): sign-magnitude order of the bit pattern, an exponent field of 0 counts as
    +0 (so +0 == -0), no check for 7FF.  Flags: Z = (a == b), S = (a < b), V = 0, C = S, written into bits 7..4 of the saved
    FCW (C=80 Z=40 S=20 V=10); all other FCW bits stay untouched.
  * float (binary32, big endian) only in flds/fadds/..: widened exactly (exponent 0 -> +0, exponent FF -> SIGFPT); stored
    rounded to nearest/even, overflow -> SIGFPT, underflow -> +0.
  * Operand addresses: word accesses ignore bit 0 of the address (as every word access of the CPU, plan 64 3c.4); an address outside the user
    memory gives SIGBUS.  An unknown
    instruction, f8..f15, a misaligned rr/rq register or a non-table form gives SIGINS.  On any signal nothing (register,
    flag, memory) is changed.

Instruction level: `step(st, words, regs, fcw, mem, stufe=3)` -> (status, new_fcw, nwords); stufe 2 = the kernel of plan 64 U2 (moves, compare,
fldctl, fsetmode only: arithmetic and fldil/fldiq are SIGINS), stufe 3 = U3 complete.
"""
import random
import struct

M64 = (1 << 64) - 1
SIGN = 1 << 63
FLAGS = 0xF0
FL_C, FL_Z, FL_S, FL_V = 0x80, 0x40, 0x20, 0x10
MODE_RN, MODE_RZ, MODE_RP, MODE_RM = 0, 2, 4, 6
USER_RESET = MODE_RZ                       # `user` after exec


class FPT(Exception):
    """floating point exception (overflow, division by zero, operand with exponent 7FF) -> SIGFPT"""


class MemFault(Exception):
    """operand address not usable -> SIGBUS"""


class Ins(Exception):
    """not an emulated instruction -> SIGINS"""


# ---------------------------------------------------------------- number format

def zerlege(b):
    """binary64 bits -> (sign, biased exponent 1..2046, 53-bit mantissa with hidden bit); zero -> (0, 0, 0); exponent 7FF -> FPT"""
    e = (b >> 52) & 0x7FF
    if e == 0x7FF:
        raise FPT
    if e == 0:
        return 0, 0, 0
    return b >> 63, e, (b & ((1 << 52) - 1)) | (1 << 52)


def runde(s, m, e2, sticky=0, frac=52, emin=1, emax=2046, bias=1023):
    """Round the exact value (m + sticky/2) * 2^e2 (m > 0 integer, `sticky` = some further non-zero bits below m's lsb)
    to nearest/even with frac+1 bits; return the sign/exponent/fraction fields (s, biased exponent, fraction) or None for
    underflow (exponent < emin: result 0); overflow (exponent > emax) -> FPT.  m must have >= frac+3 bits when sticky is set."""
    n = m.bit_length()
    sh = n - (frac + 1)
    if sh <= 0:
        q = m << -sh
    else:
        q = m >> sh
        rest = m & ((1 << sh) - 1)
        half = 1 << (sh - 1)
        if rest > half or (rest == half and (sticky or (q & 1))):
            q += 1
        if q >> (frac + 1):                          # carry out of the mantissa
            q >>= 1
            sh += 1
    be = e2 + sh + frac + bias
    if be > emax:
        raise FPT
    if be < emin:
        return None
    return s, be, q & ((1 << frac) - 1)


def packe(s, m, e2, sticky=0):
    r = runde(s, m, e2, sticky)
    if r is None:
        return 0
    return (r[0] << 63) | (r[1] << 52) | r[2]


# ---------------------------------------------------------------- arithmetic

def fadd(a, b):
    """a + b.  Algorithm for the assembler: 64-bit work register, both mantissas << 10, the smaller one shifted right with
    the lost bits OR-ed into bit 0 (sticky), 64-bit add or subtract, normalise, round in `runde`."""
    sa, ea, ma = zerlege(a)
    sb, eb, mb = zerlege(b)
    if mb == 0:
        return a if ma else 0
    if ma == 0:
        return b
    if (ea, ma) < (eb, mb):
        sa, ea, ma, sb, eb, mb = sb, eb, mb, sa, ea, ma
    d = ea - eb
    A = ma << 10
    B = mb << 10
    if d >= 64:
        B = 1
    elif d:
        B = (B >> d) | (1 if B & ((1 << d) - 1) else 0)
    if sa == sb:
        s = A + B
    else:
        s = A - B
        if s == 0:
            return 0
    return packe(sa, s, ea - 1075 - 10)


def fsub(a, b):
    zerlege(b)
    return fadd(a, b ^ SIGN)


def fmul(a, b):
    """a * b: 53 x 53 -> 106 bit product (assembler: 4 x multl), rounded in `runde`"""
    sa, ea, ma = zerlege(a)
    sb, eb, mb = zerlege(b)
    if ma == 0 or mb == 0:
        return 0
    return packe(sa ^ sb, ma * mb, ea + eb - 2 * 1075)


def fdiv(a, b):
    """a / b: 55-bit quotient by restoring division (assembler: 55 iterations), remainder != 0 is the sticky bit"""
    sa, ea, ma = zerlege(a)
    sb, eb, mb = zerlege(b)
    if mb == 0:
        raise FPT
    if ma == 0:
        return 0
    q, r = divmod(ma << 55, mb)
    return packe(sa ^ sb, q, ea - eb - 55, 1 if r else 0)


# ---------------------------------------------------------------- float <-> double

def single_zu_double(w):
    """binary32 bits -> binary64 bits (exact)"""
    e = (w >> 23) & 0xFF
    if e == 0xFF:
        raise FPT
    if e == 0:
        return 0
    return ((w >> 31) << 63) | ((e - 127 + 1023) << 52) | ((w & 0x7FFFFF) << 29)


def double_zu_single(b):
    """binary64 bits -> binary32 bits, rounded to nearest/even; overflow FPT, underflow +0"""
    s, e, m = zerlege(b)
    if m == 0:
        return 0
    r = runde(s, m, e - 1075, frac=23, emin=1, emax=254, bias=127)
    if r is None:
        return 0
    return (r[0] << 31) | (r[1] << 23) | r[2]


# ---------------------------------------------------------------- integers

def int_zu_double(v):
    """signed integer (32 or 64 bit) -> double, nearest/even (exact for 32 bit)"""
    if v == 0:
        return 0
    return packe(1 if v < 0 else 0, abs(v), 0)


def rz_aktiv(user):
    return ((user >> 1) & 3) == 1


def double_zu_int(b, bits, user):
    """double -> signed integer of `bits` (32 = fldil, 64 = fldiq): truncate in mode rz, otherwise nearest/even;
    result outside the range -> FPT"""
    s, e, m = zerlege(b)
    if m == 0:
        return 0
    sh = (1075 - e)                      # value = m * 2^-sh
    if sh <= 0:
        q = m << -sh
    else:
        q = m >> sh
        rest = m & ((1 << sh) - 1)
        half = 1 << (sh - 1)
        if not rz_aktiv(user) and (rest > half or (rest == half and (q & 1))):
            q += 1
    v = -q if s else q
    if not -(1 << (bits - 1)) <= v < (1 << (bits - 1)):
        raise FPT
    return v


# ---------------------------------------------------------------- compare

def schluessel(b):
    e = (b >> 52) & 0x7FF
    if e == 0:
        return 0
    m = b & (SIGN - 1)
    return -m if b >> 63 else m


def vergleich(a, b):
    """flag nibble (bits 7..4 of the FCW) for a - b"""
    ka, kb = schluessel(a), schluessel(b)
    f = 0
    if ka == kb:
        f |= FL_Z
    if ka < kb:
        f |= FL_S | FL_C
    return f


def setze_flags(fcw, f):
    return (fcw & ~FLAGS & 0xFFFF) | f


# ---------------------------------------------------------------- state

class FPZustand:
    """f0..f7 (64-bit patterns) and `user` (the value the program sees; 2 after exec).  Packed layout of u_fparea: f0..f7 big endian (64 bytes),
    the cell `user XOR 2` (4 bytes: a zeroed area means mode rz), 4 bytes reserve = 72 bytes (plan 64 3c.1)."""

    def __init__(self):
        self.f = [0] * 8
        self.user = USER_RESET

    def kopie(self):
        z = FPZustand()
        z.f = list(self.f)
        z.user = self.user
        return z

    def packen(self):
        return struct.pack(">8QI4x", *self.f, self.user ^ USER_RESET)

    @classmethod
    def entpacken(cls, by):
        t = struct.unpack(">8QI4x", by)
        z = cls()
        z.f = list(t[:8])
        z.user = t[8] ^ USER_RESET
        return z

    def __eq__(self, o):
        return self.f == o.f and self.user == o.user


# ---------------------------------------------------------------- instruction level

class Speicher:
    """test memory of the user program: bytearray, `lesbar` / `schreibbar` = lists of (start, end) ranges.  Like every word access of a
    program (the CPU clears bit 0 of the address, measured/documented: plan 64 3c.4) and like fuword/copyin, an access of n bytes at
    address a is n/2 word accesses at (a & ~1) + 2k (16-bit wrap); each word is checked against the ranges.  Stores need read AND write
    access to all words (the kernel probes by reading first), so nothing is written on a fault."""

    def __init__(self, size=0x10000, lesbar=None, schreibbar=None):
        self.b = bytearray(size)
        self.lesbar = lesbar if lesbar is not None else [(0, size)]
        self.schreibbar = schreibbar if schreibbar is not None else [(0, size)]

    @staticmethod
    def _worte(a, n):
        return [(a + 2 * k) & 0xFFFE for k in range(n // 2)]

    @staticmethod
    def _ok(bereiche, w):
        return any(s <= w and w + 2 <= e for s, e in bereiche)

    def lesen(self, a, n):
        ws = self._worte(a, n)
        if not all(self._ok(self.lesbar, w) for w in ws):
            raise MemFault
        return b"".join(bytes(self.b[w:w + 2]) for w in ws)

    def pruefen_schreiben(self, a, n):
        ws = self._worte(a, n)
        if not all(self._ok(self.lesbar, w) and self._ok(self.schreibbar, w) for w in ws):
            raise MemFault

    def schreiben(self, a, by):
        self.pruefen_schreiben(a, len(by))
        for k, w in enumerate(self._worte(a, len(by))):
            self.b[w:w + 2] = by[2 * k:2 * k + 2]


ARITH = {0x8: fadd, 0x9: fsub, 0xA: fdiv, 0xB: fmul}


def _rr(regs, n, quad):
    k = 4 if quad else 2
    if n % k or n + k > 16:
        raise Ins
    v = 0
    for i in range(k):
        v = (v << 16) | (regs[n + i] & 0xFFFF)
    return v


def _rr_setzen(regs, n, quad, v):
    k = 4 if quad else 2
    for i in range(k):
        regs[n + i] = (v >> (16 * (k - 1 - i))) & 0xFFFF


def step(st, words, regs, fcw, mem, stufe=3):
    """Emulate one EPA instruction (what the kernel hook does).  `st` = FPZustand, `words` = instruction words (at least 3
    given, the instruction length is determined here), `regs` = CPU registers r0..r15 (list of 16 ints, r15 = user stack pointer),
    `fcw` = saved flag word, `mem` = Speicher.
    Returns (status, fcw', nwords): status 'ok' / 'SIGFPT' / 'SIGINS' / 'SIGBUS'.  nwords = length of the instruction in words
    (the kernel advances the saved PC by that).  On a status other than 'ok' st, regs, fcw and mem are unchanged; on 'ok' they are updated.
    """
    s2 = st.kopie()
    r2 = list(regs)
    ops = []                                    # deferred memory writes
    try:
        n, f2 = _step(s2, words, r2, fcw, mem, ops, stufe)
        for a, by in ops:
            mem.pruefen_schreiben(a, len(by))
    except FPT:
        return "SIGFPT", fcw, 0
    except MemFault:
        return "SIGBUS", fcw, 0
    except Ins:
        return "SIGINS", fcw, 0
    for a, by in ops:
        mem.schreiben(a, by)
    st.f, st.user = s2.f, s2.user
    regs[:] = r2
    return "ok", f2, n


def _step(st, w, regs, fcw, mem, ops, stufe):
    w0, w1 = w[0], w[1]
    h = w0 >> 8
    a = (w0 >> 4) & 15
    b = w0 & 15
    c = (w1 >> 8) & 15
    cls = w1 & 0xC000
    fn = (w1 >> 4) & 15
    size = w1 & 15

    def freg(n):
        if n > 7:
            raise Ins
        return n

    if h == 0x8E:
        if b == 4:
            if w1 == 0:                                          # fclr
                st.f[freg(a)] = 0
                return 2, fcw
            if w0 == 0x8E04 and (w1 & 0xFFF0) == 0xC640 and (w1 & 0xF) in (0, 2, 4, 6):   # fsetmode
                st.user = (st.user & ~0xF & 0xFFFFFFFF) | (w1 & 0xF)
                return 2, fcw
            if size != 0 or cls == 0xC000:
                raise Ins
            fa, fs = freg(a), freg(c)
            if cls == 0x8000 and fn == 0:                        # fld f,f
                st.f[fa] = st.f[fs]
            elif cls == 0x8000 and fn == 9:                      # fneg f,f
                st.f[fa] = st.f[fs] ^ SIGN
            elif cls == 0x4000 and fn in ARITH and stufe >= 3:
                st.f[fa] = ARITH[fn](st.f[fa], st.f[fs])
            else:
                raise Ins
            return 2, fcw
        if b == 0:
            if (w1 & 0xF0F0) == 0x4020 and (w1 & 0xF) == 0:      # fcpfx f,f
                return 2, setze_flags(fcw, vergleich(st.f[freg(a)], st.f[freg(c)]))
            if w1 == 0x0020:                                     # fcpzx f
                return 2, setze_flags(fcw, vergleich(st.f[freg(a)], 0))
        raise Ins
    if h == 0x8F:
        if (w1 & 0xF0FF) == 0xC001 and a == 5 and b in (0, 8):   # fldctl
            if c % 2 or c > 12:                      # rr14 (r14 + stack pointer) is not contiguous in the frame: not supported
                raise Ins
            if b == 0:
                _rr_setzen(regs, c, False, st.user)
            else:
                st.user = _rr(regs, c, False)
            return 2, fcw
        if stufe >= 3 and cls == 0x8000 and fn == 2 and size in (1, 3) and b in (0, 8):   # fldil / fldiq (U3)
            quad = size == 3
            fa = freg(a)
            if c > (8 if quad else 12) or c % (4 if quad else 2):      # rr: even, <= 12; rq: multiple of 4, <= 8 (rr14/rq12 reach r15, which is not contiguous in the frame)
                raise Ins
            if b == 8:
                st.f[fa] = int_zu_double(_signed(_rr(regs, c, quad), 64 if quad else 32))
            else:
                v = double_zu_int(st.f[fa], 64 if quad else 32, st.user)
                _rr(regs, c, quad)               # alignment check
                _rr_setzen(regs, c, quad, v & ((1 << (64 if quad else 32)) - 1))
            return 2, fcw
        raise Ins
    if h in (0x0F, 0x4F) and b in (4, 0xC):
        ext = h == 0x4F
        n = 3 if ext else 2
        if ext:
            addr = (w[2] + (regs[a] if a else 0)) & 0xFFFF
        else:
            if a == 0:
                raise Ins
            addr = regs[a]
        fa = freg(c)
        dbl = size == 3
        if size not in (1, 3):
            raise Ins
        load = b == 4
        if cls == 0x8000 and fn == 0:                            # fldd/flds
            if load:
                st.f[fa] = (_ld(mem, addr, dbl))
            else:
                v = st.f[fa]
                ops.append((addr, struct.pack(">Q", v) if dbl else struct.pack(">I", double_zu_single(v))))
            return n, fcw
        if load and cls == 0x8000 and fn == 9:                   # fnegd/fnegs
            st.f[fa] = _ld(mem, addr, dbl) ^ SIGN
            return n, fcw
        if load and cls == 0x4000 and fn in ARITH and stufe >= 3:   # faddd ... fdivs (U3)
            st.f[fa] = ARITH[fn](st.f[fa], _ld(mem, addr, dbl))
            return n, fcw
    raise Ins


def _signed(v, bits):
    return v - (1 << bits) if v >> (bits - 1) else v


def _ld(mem, addr, dbl):
    if dbl:
        return struct.unpack(">Q", mem.lesen(addr, 8))[0]
    return single_zu_double(struct.unpack(">I", mem.lesen(addr, 4))[0])


# ---------------------------------------------------------------- encoding helpers (for tests and vector generators)

def kodiere(name, *args):
    """words of an instruction.  Forms: ('fld', fd, fs) ('fadd'|'fsub'|'fmul'|'fdiv'|'fneg', fd, fs) ('fclr', f) ('fcpfx', fa, fb) ('fcpzx', f)
    ('fsetmode', m) ('fldctl', 'read'|'write', rn) ('fldil'|'fldiq', 'load'|'store', f, rn) ('fldd'|'flds', 'load'|'store', f, mem)
    ('faddd', f, mem) ... ('fnegd', f, mem); mem = ('r', n) | ('da', addr) | ('x', n, disp)."""
    ar = {"fadd": 8, "fsub": 9, "fdiv": 0xA, "fmul": 0xB}
    if name in ("fld", "fneg") or name in ar:
        fd, fs = args
        cl, fn = {"fld": (0x8000, 0), "fneg": (0x8000, 9)}.get(name) or (0x4000, ar[name])
        return [0x8E04 | fd << 4, cl | fn << 4 | fs << 8]
    if name == "fclr":
        return [0x8E04 | args[0] << 4, 0]
    if name == "fcpfx":
        return [0x8E00 | args[0] << 4, 0x4020 | args[1] << 8]
    if name == "fcpzx":
        return [0x8E00 | args[0] << 4, 0x0020]
    if name == "fsetmode":
        return [0x8E04, 0xC640 | args[0]]
    if name == "fldctl":
        return [0x8F50 if args[0] == "read" else 0x8F58, 0xC001 | args[1] << 8]
    if name in ("fldil", "fldiq"):
        sz = 1 if name == "fldil" else 3
        mode, f, rn = args
        return [0x8F00 | f << 4 | (8 if mode == "load" else 0), 0x8020 | sz | rn << 8]
    sz = 3 if name.endswith("d") else 1
    base = name[:-1]
    cl, fn = {"fld": (0x8000, 0), "fneg": (0x8000, 9)}.get(base) or (0x4000, ar[base])
    if base in ("fld",):
        mode, f, m = args
    else:
        mode, (f, m) = "load", args
    w1 = cl | fn << 4 | sz | f << 8
    b = 4 if mode == "load" else 0xC
    if m[0] == "r":
        return [0x0F00 | m[1] << 4 | b, w1]
    if m[0] == "da":
        return [0x4F00 | b, w1, m[1]]
    return [0x4F00 | m[1] << 4 | b, w1, m[2]]


# ---------------------------------------------------------------- test vectors

def _zufall_double(r):
    """one random double bit pattern from a mix of classes (normal range, near 1, huge/tiny exponents, round numbers, zero)"""
    k = r.randrange(12)
    if k == 0:
        return 0
    if k == 1:
        return r.getrandbits(1) << 63                  # +0 or -0
    s = r.getrandbits(1) << 63
    if k <= 5:
        e = r.randrange(1023 - 20, 1023 + 21)
    elif k <= 7:
        e = r.randrange(1, 2047)
    elif k == 8:
        e = r.choice([1, 2, 3, 2045, 2046, 1023, 1022, 1024])
    else:
        e = r.randrange(1023 - 70, 1023 + 71)
    f = r.getrandbits(52)
    if k == 10:                            # few significant bits (ties likely)
        f = r.getrandbits(r.randrange(1, 8)) << (52 - 8)
    if k == 11:                            # many trailing ones / zeros
        f = r.choice([0, (1 << 52) - 1, 1, 1 << 51])
    return s | e << 52 | f


def vektoren(op, n=2000, seed=64):
    """reproducible operand pairs (a, b) for a binary operation (bit patterns); the first entries are fixed edge cases,
    the rest random.  No operand has exponent 7FF."""
    r = random.Random("%s:%d" % (op, seed))
    eins, zwei, halb = 0x3FF0 << 48, 0x4000 << 48, 0x3FE0 << 48
    rand = [(eins, eins), (eins, zwei), (zwei, eins), (eins, halb), (0, eins), (eins, 0), (0, 0), (eins, eins ^ SIGN),
            (0x7FEF_FFFF_FFFF_FFFF, 0x7FEF_FFFF_FFFF_FFFF), (0x0010_0000_0000_0000, 0x0010_0000_0000_0000),
            (0x0010_0000_0000_0000, 0x3FF0_0000_0000_0000), (0x4340 << 48, eins), (0x4340 << 48 | 1, eins),
            (0x3CA0 << 48, eins), (0x3FF0 << 48 | 1, eins ^ SIGN)]
    out = list(rand)
    while len(out) < n:
        a = _zufall_double(r)
        k = r.randrange(6)
        if k == 0:                         # close to a: cancellation
            b = a ^ SIGN ^ r.getrandbits(r.randrange(1, 12))
        elif k == 1:                       # small exponent difference
            b = (a & ~(0x7FF << 52)) | max(1, min(2046, ((a >> 52) & 0x7FF) + r.randrange(-3, 4))) << 52
            b = b ^ (r.getrandbits(1) << 63) ^ r.getrandbits(3)
        else:
            b = _zufall_double(r)
        out.append((a, b))
    return out[:n]


def ganzzahlen(bits, n=1000, seed=64):
    r = random.Random("int%d:%d" % (bits, seed))
    out = [0, 1, -1, 2, -2, (1 << (bits - 1)) - 1, -(1 << (bits - 1)), (1 << 24) + 1, (1 << 53) + 1, -(1 << 53) - 1, 12345]
    out = [v for v in out if -(1 << (bits - 1)) <= v < (1 << (bits - 1))]
    while len(out) < n:
        k = r.randrange(bits)
        v = r.getrandbits(k + 1)
        out.append(-v if r.getrandbits(1) else v)
    return [max(-(1 << (bits - 1)), min((1 << (bits - 1)) - 1, v)) for v in out[:n]]


def doubles_fuer_ganzzahl(n=1000, seed=64):
    """doubles around integer values and halves (ties!) for double -> long/quad"""
    r = random.Random("d2i:%d" % seed)
    out = []
    while len(out) < n:
        k = r.randrange(5)
        if k == 0:
            v = r.randrange(-(1 << 31), 1 << 31) + r.choice([0, 0.5, 0.25, 0.75, -0.5])
            b = struct.unpack(">Q", struct.pack(">d", v))[0]
        elif k == 1:
            b = _zufall_double(r)
        elif k == 2:
            v = r.randrange(-(1 << 60), 1 << 60) * r.choice([1, 0.5, 0.25])
            b = struct.unpack(">Q", struct.pack(">d", float(v)))[0]
        else:
            e = r.randrange(1010, 1090)
            b = r.getrandbits(1) << 63 | e << 52 | r.getrandbits(52)
        out.append(b)
    return out


def bits(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def wert(b):
    return struct.unpack(">d", struct.pack(">Q", b))[0]


def wv(words, label=None):
    """as source lines with WV data words (4 per line)"""
    z = []
    for i in range(0, len(words), 4):
        z.append("\tWV " + ";WV ".join("%%%04X" % (w & 0xFFFF) for w in words[i:i + 4]))
    return ("%s:\n" % label if label else "") + "\n".join(z)


def doppel_worte(b):
    return [(b >> 48) & 0xFFFF, (b >> 32) & 0xFFFF, (b >> 16) & 0xFFFF, b & 0xFFFF]
