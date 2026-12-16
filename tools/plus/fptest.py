"""Plan 64 U2/U3: expected output of the guest test program userspace/kregress/src/kfp.c, computed with the model tools/plus/fpmodell.py.

kfp.c generates its cases with a small LCG and prints one line per case: name, index, status (signal number or 0) and a 32 bit hash over the
result (FP state, registers, flags, operand memory).  This file repeats the generator (LCG, gdbl, gflt, gins, graw, the order of every random
call!) in Python, runs each case through the model and prints the same lines.  Change both together.

  fptest.py soll [--stufe 2|3]      expected output (stdout); stufe 2 = kernel of U2 (moves only), 3 = with arithmetic (U3)
  fptest.py fall NAME INDEX         details of one case (inputs, instruction, model result), for debugging a differing hash
"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import fpmodell as M  # noqa: E402

NCASE, NRAW = 1500, 300
B = 0x6000            # the address the model gives to `fpmem` (only relative offsets matter)
NOP = 0x8D07


class Gen:
    def __init__(self, seed=64, fkind=-1, fsub=-1):
        self.seed = seed
        self.fkind = fkind          # group mode: forced instruction kind and forced operation / direction (-1 = random)
        self.fsub = fsub

    def pick(self, m):
        return self.fsub if self.fsub >= 0 else self.rn(m)

    def rnd(self):
        self.seed = (self.seed * 69069 + 1) & 0xFFFFFFFF
        return (self.seed >> 16) & 0xFFFF

    def rn(self, n):
        return (self.rnd() & 0x7FFF) % n


def gdbl(g):
    c = g.rn(8)
    if c == 0:
        return [(g.rnd() & 1) << 15, 0, 0, 0]
    if c == 1:
        return [g.rnd() for _ in range(4)]
    if c <= 4:
        e = 1003 + g.rn(41)
    elif c == 5:
        e = 895 + g.rn(260)
    elif c == 6:
        e = 897 + g.rn(254)
    else:
        e = 1 + g.rn(2046)
    s = g.rnd() & 0x8000
    m = g.rnd() & 15
    w = [s | (e << 4) | m, g.rnd(), 0, 0]
    if c == 5:
        w[2] = (g.rnd() & 0xE000) | 0x1000
        w[3] = int(g.rn(4) == 0)
    elif c == 6:
        w[2] = g.rnd() & 0xE000
    else:
        w[2] = g.rnd()
        w[3] = g.rnd()
    return w


def gflt(g):
    c = g.rn(8)
    e = 0 if c == 0 else 255 if c <= 2 else 1 + g.rn(254)
    s = g.rnd() & 0x8000
    m = g.rnd() & 0x7F
    return [s | (e << 7) | m, g.rnd()]


class Fall:
    pass


def mem(g, f, b, w1):
    form = g.rn(3)
    n = 1 + g.rn(14)
    u = g.rn(4)
    ea = B + 8 + g.rn(2) if u == 0 else B + g.rn(9)
    f.ins[1] = w1
    if form == 0:
        f.fpreg[n] = ea
        f.skipreg = n
        f.ins[0] = 0x0F00 | (n << 4) | b
        f.nw = 2
    elif form == 1:
        f.ins[0] = 0x4F00 | b
        f.ins[2] = ea
        f.nw = 3
    else:
        f.ins[0] = 0x4F00 | (n << 4) | b
        f.ins[2] = (ea - f.fpreg[n]) & 0xFFFF
        f.nw = 3


def gins(g, f):
    k = g.fkind if g.fkind >= 0 else g.rn(19)
    a = g.rn(8)
    b = g.rn(8)
    f.nw = 2
    f.ins = [0, 0, NOP]
    f.skipreg = 0
    ins = f.ins
    f.kind = k
    if k == 0:
        ins[0], ins[1] = 0x8E04 | (a << 4), 0x8000 | (b << 8)
    elif k == 1:
        ins[0], ins[1] = 0x8E04 | (a << 4), 0x8090 | (b << 8)
    elif k == 2:
        ins[0], ins[1] = 0x8E04 | (a << 4), 0
    elif k == 3:
        ins[0], ins[1] = 0x8E00 | (a << 4), 0x4020 | (b << 8)
    elif k == 4:
        ins[0], ins[1] = 0x8E00 | (a << 4), 0x0020
    elif k == 5:
        ins[0], ins[1] = 0x8E04, 0xC640 | (2 * g.rn(4))
    elif k == 6:
        c = 2 * g.rn(7)
        ins[0], ins[1] = 0x8F50, 0xC001 | (c << 8)
    elif k == 7:
        c = 2 * g.rn(7)
        ins[0], ins[1] = 0x8F58, 0xC001 | (c << 8)
    elif k == 8:
        fl = g.pick(2)
        mem(g, f, 4, (0x8003 if fl else 0x8001) | (a << 8))
    elif k == 9:
        fl = g.pick(2)
        mem(g, f, 0xC, (0x8003 if fl else 0x8001) | (a << 8))
    elif k == 10:
        fl = g.pick(2)
        mem(g, f, 4, (0x8093 if fl else 0x8091) | (a << 8))
    elif k == 11:
        op = g.pick(4)
        mem(g, f, 4, 0x4083 + (op << 4) + (a << 8))
    elif k == 12:
        op = g.pick(4)
        mem(g, f, 4, 0x4081 + (op << 4) + (a << 8))
    elif k == 13:
        op = g.pick(4)
        ins[0], ins[1] = 0x8E04 | (a << 4), 0x4080 + (op << 4) + (b << 8)
    elif k == 14:
        n = 2 * g.rn(7)
        fl = g.pick(2)
        ins[0], ins[1] = 0x8F00 | (a << 4) | (8 if fl else 0), 0x8021 | (n << 8)
    elif k == 15:
        n = 4 * g.rn(3)
        fl = g.pick(2)
        ins[0], ins[1] = 0x8F00 | (a << 4) | (8 if fl else 0), 0x8023 | (n << 8)
    elif k == 16:
        ins[0], ins[1] = 0x8E04 | (a << 4), 0x80A0 | (b << 8)
    elif k == 17:
        ins[0], ins[1] = 0x8E24 | (a << 4), 0xC031 | (b << 8)
    elif k == 18:
        ins[0], ins[1] = 0x8E04 | (a << 4), 0x80D0 | (b << 8)


def graw(g, f):
    hs = [0x8E, 0x8F, 0x0E, 0x4E]
    h = hs[g.rn(4)]
    f.ins = [(h << 8) | (g.rnd() & 0xFF), g.rnd(), g.rnd()]
    f.nw = 3 if h == 0x4E else 2
    f.skipreg = 0
    f.kind = "raw"


def mkfall(g, raw):
    f = Fall()
    f.fpin = []
    for _ in range(8):
        f.fpin += gdbl(g)
    i = g.rn(4)
    u = [0, 2 if i == 0 else 0 if i == 1 else 6 if i == 3 else 0]
    if i == 2:
        u = [g.rnd(), g.rnd()]
    f.fpin += u + [0, 0]
    f.fpreg = [0] * 16
    for i in range(1, 15):
        f.fpreg[i] = g.rnd()
    f.fpmem = gdbl(g) + gflt(g)
    f.fpmem += [g.rnd() for _ in range(6)]
    f.flags = g.rn(16)
    f.skipreg = 0
    if raw:
        graw(g, f)
    else:
        gins(g, f)
    return f


def mix(h, w):
    return (((h << 5) | (h >> 27)) & 0xFFFFFFFF) ^ (w & 0xFFFFFFFF)


def wort64(w):
    return (w[0] << 48) | (w[1] << 32) | (w[2] << 16) | w[3]


def rechne(f, stufe):
    """-> (status, hash) of the model for the case"""
    st = M.FPZustand()
    st.f = [wort64(f.fpin[4 * i:4 * i + 4]) for i in range(8)]
    st.user = (f.fpin[32] << 16) | f.fpin[33]
    regs = list(f.fpreg)
    mm = M.Speicher(lesbar=[(B, B + 24)], schreibbar=[(B, B + 24)])
    for i, w in enumerate(f.fpmem):
        mm.b[B + 2 * i:B + 2 * i + 2] = w.to_bytes(2, "big")
    stat, fcw, n = M.step(st, f.ins, regs, f.flags << 4, mm, stufe=stufe)
    sig = {"ok": 0, "SIGINS": 4, "SIGFPT": 8, "SIGBUS": 10}[stat]
    h = 0
    h = mix(h, sig)
    for i in range(8):
        for j in range(4):
            h = mix(h, (st.f[i] >> (48 - 16 * j)) & 0xFFFF)
    h = mix(h, (st.user >> 16) & 0xFFFF)
    h = mix(h, st.user & 0xFFFF)
    h = mix(h, 0)
    h = mix(h, 0)
    for i in range(1, 15):
        h = mix(h, 0 if (sig or i == f.skipreg) else regs[i])
    h = mix(h, 0 if sig else fcw & 0xF0)
    for i in range(12):
        h = mix(h, int.from_bytes(mm.b[B + 2 * i:B + 2 * i + 2], "big"))
    return sig, h


def zeilen(stufe=3):
    g = Gen()
    z = ["odd: ok"]
    for i in range(NCASE):
        sig, h = rechne(mkfall(g, False), stufe)
        z.append("c %d %d %08X" % (i, sig, h))
    for i in range(NRAW):
        sig, h = rechne(mkfall(g, True), stufe)
        z.append("r %d %d %08X" % (i, sig, h))
    z += ["fork_child: ok", "fork_parent: ok", "exec: ok", "switch_child: ok", "switch_parent: ok", "end: ok"]
    return z


def gruppe(kind, sub, n, stufe=3):
    """expected output of `kfq g KIND SUB N`: chunk lines of 250 cases (counts of done / SIGINS / other signals and a hash of the case hashes)"""
    g = Gen(1000 + kind * 16 + sub, kind, sub)
    z = []
    for ci in range((n + 249) // 250):
        sg = [0, 0, 0]
        hh = 0
        for i in range(250):
            if ci * 250 + i >= n:
                break
            sig, h = rechne(mkfall(g, False), stufe)
            sg[0 if sig == 0 else 1 if sig == 4 else 2] += 1
            hh = mix(hh, h)
        z.append("g%d_%d chunk %d done %d sigins %d other %d %08X" % (kind, sub, ci, sg[0], sg[1], sg[2], hh))
    z.append("end: ok")
    return z


# the heavy groups of stage 3 of the test (job fpa): (name, kind, sub): per instruction N_GRUPPE cases
N_GRUPPE = 2000
GRUPPEN = [("%s%s" % (fam, op), kind, i)
           for fam, kind in (("r", 13), ("d", 11), ("s", 12))
           for i, op in enumerate(("fadd", "fsub", "fdiv", "fmul"))] + [("il_st", 14, 0), ("il_ld", 14, 1), ("iq_st", 15, 0), ("iq_ld", 15, 1)]


def fall_zeigen(name, index, stufe):
    g = Gen()
    for i in range(NCASE + NRAW):
        raw = i >= NCASE
        f = mkfall(g, raw)
        if (name == "r") == raw and index == (i - NCASE if raw else i):
            print("kind", f.kind, "words", ["%04X" % w for w in f.ins[:f.nw]], "flags %X" % f.flags, "skipreg", f.skipreg)
            for k in range(8):
                print(" f%d %016X" % (k, wort64(f.fpin[4 * k:4 * k + 4])))
            print(" user %08X" % ((f.fpin[32] << 16) | f.fpin[33]), "regs", ["%04X" % x for x in f.fpreg[1:15]])
            print(" mem", ["%04X" % x for x in f.fpmem])
            print(" model:", rechne(f, stufe))
            return


if __name__ == "__main__":
    stufe = 3
    a = sys.argv[1:]
    if "--stufe" in a:
        i = a.index("--stufe")
        stufe = int(a[i + 1])
        del a[i:i + 2]
    if a and a[0] == "soll":
        print("\n".join(zeilen(stufe)))
    elif a and a[0] == "gruppe":
        print("\n".join(gruppe(int(a[1]), int(a[2]), int(a[3]), stufe)))
    elif a and a[0] == "fall":
        fall_zeigen(a[1], int(a[2]), stufe)
