// See fp.h.  Model: mutos-plus/kernel/asm/fpemu.s; the comments name the labels of that file.
#include "fp.h"

namespace fp {
namespace {

struct Fault { int sig; };

inline uint64_t pack(const uint16_t w[4]) {
    return uint64_t(w[0]) << 48 | uint64_t(w[1]) << 32 | uint64_t(w[2]) << 16 | w[3];
}
inline void unpack(uint64_t v, uint16_t w[4]) {
    w[0] = uint16_t(v >> 48); w[1] = uint16_t(v >> 32); w[2] = uint16_t(v >> 16); w[3] = uint16_t(v);
}
inline unsigned expo(uint64_t v) { return unsigned(v >> 52) & 0x7FF; }

// key: a value whose unsigned order is the numeric order; exponent 0 counts as +0
inline uint64_t key(uint64_t v) {
    if (expo(v) == 0) v = 0;
    return (v >> 63) ? ~v : v ^ (1ull << 63);
}

// unp: mantissa with the hidden bit at position 62
inline uint64_t unp(uint64_t v) { return ((v & 0x000FFFFFFFFFFFFFull) | (1ull << 52)) << 10; }

// pak: normalise m (not 0), round to nearest even, put exponent and sign together
uint64_t pak(int16_t e, uint64_t sign, uint64_t m, bool sticky) {
    while (!(m >> 63)) { m <<= 1; e = int16_t(e - 1); }
    if (sticky) m |= 1;
    e = int16_t(e + 1086);
    if (e < 0) return 0;
    if (e > 2046) throw Fault{SIG_FPT};
    unsigned rest = unsigned(m) & 0x7FF;
    m >>= 11;
    if (rest > 0x400 || (rest == 0x400 && (m & 1))) m += 1;
    uint16_t top = uint16_t(m >> 48);
    top = uint16_t(top + uint16_t((e - 1) << 4));
    unsigned x = (top >> 4) & 0x7FF;
    if (x == 0) return 0;
    if (x == 0x7FF) throw Fault{SIG_FPT};
    m = (m & 0x0000FFFFFFFFFFFFull) | uint64_t(top) << 48;
    return m | sign;
}

uint64_t s2d(uint32_t f) {
    unsigned e = (f >> 16) & 0x7F80;
    if (e == 0) return 0;
    if (e == 0x7F80) throw Fault{SIG_FPT};
    uint32_t hi = ((f & 0x7FFFFFFFu) >> 3) + 0x38000000u;
    hi |= f & 0x80000000u;
    uint32_t lo = (f & 7u) << 29;
    return uint64_t(hi) << 32 | lo;
}

uint32_t d2s(uint64_t d) {
    unsigned e = unsigned(d >> 48) & 0x7FF0;
    if (e == 0) return 0;
    if (e == 0x7FF0) throw Fault{SIG_FPT};
    uint32_t v = uint32_t(d >> 32) & 0x7FFFFFFFu;
    if (v < 0x38000000u) return 0;
    v -= 0x38000000u;
    if (v >= 0x0FF00000u) throw Fault{SIG_FPT};
    v <<= 3;
    uint16_t r6 = uint16_t(d >> 16), r7 = uint16_t(d);
    v |= r6 >> 13;
    unsigned rest = r6 & 0x1FFF;
    if (rest > 0x1000 || (rest == 0x1000 && (r7 != 0 || (v & 1)))) v += 1;
    if (v >= 0x7F800000u) throw Fault{SIG_FPT};
    if (v < 0x00800000u) return 0;
    return v | (uint32_t(d >> 32) & 0x80000000u);
}

// fadd (op 0x80), fsub (0x90), fdiv (0xA0), fmul (0xB0): d = d op s
uint64_t arith(unsigned op, uint64_t d, uint64_t s) {
    if (expo(d) == 0x7FF || expo(s) == 0x7FF) throw Fault{SIG_FPT};
    if (op == 0xB0) {
        if (expo(d) == 0 || expo(s) == 0) return 0;
        int16_t e = int16_t(expo(d) + expo(s) - 2106);
        uint64_t sign = (d ^ s) & (1ull << 63);
        unsigned __int128 p = (unsigned __int128)unp(d) * unp(s);
        return pak(e, sign, uint64_t(p >> 64), uint64_t(p) != 0);
    }
    if (op == 0xA0) {
        if (expo(s) == 0) throw Fault{SIG_FPT};
        if (expo(d) == 0) return 0;
        int16_t e = int16_t(int(expo(d)) - int(expo(s)) - 54);
        uint64_t sign = (d ^ s) & (1ull << 63);
        uint64_t rem = unp(d), den = unp(s), q = 0;
        for (int i = 0; i < 55; i++) {
            q <<= 1;
            if (rem >= den) { rem -= den; q += 1; }
            rem <<= 1;
        }
        return pak(e, sign, q, rem != 0);
    }
    if (op == 0x90) s ^= 1ull << 63;
    if (expo(s) == 0) return expo(d) != 0 ? d : 0;
    if (expo(d) == 0) return s;
    uint64_t big = d, small = s;
    if ((d & ~(1ull << 63)) < (s & ~(1ull << 63))) { big = s; small = d; }
    int eb = int(expo(big)), es = int(expo(small));
    uint64_t mb = unp(big), ms = unp(small);
    int diff = eb - es;
    if (diff >= 64) {
        ms = 1;
    } else if (diff) {
        bool lost = (ms & ((1ull << diff) - 1)) != 0;
        ms >>= diff;
        if (lost) ms |= 1;
    }
    if ((big >> 63) == (small >> 63)) mb += ms;
    else {
        mb -= ms;
        if (mb == 0) return 0;
    }
    return pak(int16_t(eb - 1085), big & (1ull << 63), mb, false);
}

struct Insn {
    Env& e;
    uint16_t ip, w0, w1;

    uint16_t be16(const uint8_t* b) { return uint16_t(b[0] << 8 | b[1]); }

    uint16_t* slot_w1() { return e.st->f[(w1 >> 8) & 7]; }

    void regreg() {
        if (w0 & 0x008B) throw Fault{SIG_INS};
        uint16_t* dst = e.st->f[(w0 >> 4) & 7];
        if (!(w0 & 4)) {                    // compares
            uint64_t b;
            if ((w1 & 0xF8FF) == 0x4020) b = key(pack(slot_w1()));
            else if (w1 == 0x20) b = key(0);
            else throw Fault{SIG_INS};
            uint64_t a = key(pack(dst));
            uint16_t fl = a == b ? 0x40 : a < b ? 0xA0 : 0;
            e.fcw = uint16_t((e.fcw & 0xFF0F) | fl);
            return;
        }
        if (w1 == 0) { unpack(0, dst); return; }
        if (w0 == 0x8E04 && (w1 & 0xFFF9) == 0xC640) {      // fsetmode
            e.st->user_lo = uint16_t((e.st->user_lo & 0xFFF0) | ((w1 & 0x0F) ^ 2));
            return;
        }
        if (w1 & 0x080F) throw Fault{SIG_INS};
        uint64_t s = pack(slot_w1());
        unsigned c = w1 & 0xC0F0;
        if (c == 0x8000) unpack(s, dst);
        else if (c == 0x8090) unpack(s ^ (1ull << 63), dst);
        else if (c < 0x4080 || c > 0x40B0) throw Fault{SIG_INS};
        else unpack(arith(c & 0xF0, pack(dst), s), dst);
    }

    void control() {                        // ctl8
        if ((w1 & 0xC0FD) == 0x8021) { intconv(); return; }
        if ((w1 & 0xF0FF) != 0xC001) throw Fault{SIG_INS};
        if ((w0 & 0x00F7) != 0x50) throw Fault{SIG_INS};
        unsigned r = (w1 >> 8) & 0x0F;
        if (r >= 13 || (r & 1)) throw Fault{SIG_INS};
        if (w0 & 8) {
            e.st->user_hi = e.regs[r];
            e.st->user_lo = uint16_t(e.regs[r + 1] ^ 2);
        } else {
            e.regs[r] = e.st->user_hi;
            e.regs[r + 1] = uint16_t(e.st->user_lo ^ 2);
        }
    }

    void intconv() {                        // ili / ist
        if (w0 & 0x0087) throw Fault{SIG_INS};
        uint16_t* dst = e.st->f[(w0 >> 4) & 7];
        bool quad = (w1 & 2) != 0;
        unsigned r = (w1 >> 8) & 0x0F;
        if (r > (quad ? 8u : 12u) || (r & (quad ? 3u : 1u))) throw Fault{SIG_INS};
        if (w0 & 8) {                       // integer -> double
            uint64_t v;
            if (quad) v = pack(&e.regs[r]);
            else v = uint64_t(int64_t(int32_t(uint32_t(e.regs[r]) << 16 | e.regs[r + 1])));
            if (v) {
                uint64_t sign = v & (1ull << 63);
                if (sign) v = 0 - v;
                v = pak(0, sign, v, false);
            }
            unpack(v, dst);
            return;
        }
        uint64_t d = pack(dst), m = 0;      // double -> integer
        bool neg = false;
        if (expo(d) == 0x7FF) throw Fault{SIG_FPT};
        if (expo(d) != 0) {
            m = unp(d);
            neg = (d >> 63) != 0;
            int sh = 1085 - int(expo(d));
            if (sh < -1) throw Fault{SIG_FPT};
            if (sh < 0) {
                m <<= 1;
            } else if (sh >= 64) {
                m = 0;
            } else {
                bool guard = false, sticky = false;
                for (int i = 0; i < sh; i++) {
                    sticky = sticky || guard;
                    guard = (m & 1) != 0;
                    m >>= 1;
                }
                if ((e.st->user_lo & 6) && guard && (sticky || (m & 1))) m += 1;
            }
        }
        if (!quad) {
            if (m >> 32) throw Fault{SIG_FPT};
            m <<= 32;
        }
        if (m >> 63) {
            if (!neg || m != (1ull << 63)) throw Fault{SIG_FPT};
        }
        if (neg) m = 0 - m;
        e.regs[r] = uint16_t(m >> 48);
        e.regs[r + 1] = uint16_t(m >> 32);
        if (quad) {
            e.regs[r + 2] = uint16_t(m >> 16);
            e.regs[r + 3] = uint16_t(m);
        }
    }

    void memory() {                         // mem
        uint16_t addr = 0;
        if ((w0 >> 8) == 0x4F && !e.fetch(e.ctx, uint16_t(ip + 4), addr)) throw Fault{SIG_BUS};
        unsigned n = (w0 >> 4) & 0x0F;
        if (n == 0) {
            if (!(w0 & 0x4000)) throw Fault{SIG_INS};
        } else addr = uint16_t(addr + e.regs[n]);
        if ((w0 & 7) != 4) throw Fault{SIG_INS};
        if ((w1 & 0x080D) != 1) throw Fault{SIG_INS};
        uint16_t* reg = slot_w1();
        unsigned c = w1 & 0xC0F0;
        bool store = (w0 & 8) != 0;
        if (c != 0x8000) {
            if (store) throw Fault{SIG_INS};
            if (c != 0x8090 && (c < 0x4080 || c > 0x40B0)) throw Fault{SIG_INS};
        }
        unsigned len = (w1 & 2) ? 8 : 4;
        uint8_t b[8];
        if (!store) {
            if (!e.rd(e.ctx, addr, b, len)) throw Fault{SIG_BUS};
            uint64_t v;
            if (len == 8) v = uint64_t(be16(b)) << 48 | uint64_t(be16(b + 2)) << 32 | uint64_t(be16(b + 4)) << 16 | be16(b + 6);
            else v = s2d(uint32_t(be16(b)) << 16 | be16(b + 2));
            if (w1 & 0x4000) unpack(arith(c & 0xF0, pack(reg), v), reg);
            else unpack((w1 & 0x10) ? v ^ (1ull << 63) : v, reg);
            return;
        }
        uint64_t v = pack(reg);
        if (len == 4) v = uint64_t(d2s(v)) << 32;
        for (unsigned i = 0; i < len; i++) b[i] = uint8_t(v >> (56 - 8 * i));
        if (!e.wr(e.ctx, addr, b, len)) throw Fault{SIG_BUS};
    }
};

}  // namespace

int execute(Env& env, uint16_t ip, unsigned& len) {
    len = 4;
    Insn i{env, ip, 0, 0};
    if (!env.fetch(env.ctx, ip, i.w0) || !env.fetch(env.ctx, uint16_t(ip + 2), i.w1)) return SIG_BUS;
    try {
        switch (i.w0 >> 8) {
        case 0x8E: i.regreg(); break;
        case 0x8F: i.control(); break;
        case 0x0F: case 0x4F: i.memory(); break;
        default: return SIG_INS;
        }
    } catch (const Fault& f) {
        return f.sig;
    }
    if (i.w0 & 0x4000) len = 6;
    return 0;
}

}  // namespace fp
