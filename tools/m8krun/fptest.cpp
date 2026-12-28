// fptest IMAGE [COUNT [SEED]]: compare fp.cpp with fpemu.s running in the Z8000 core, on random instructions and operands.
// IMAGE is a MUTOS a.out linked from tests/data/m8krun/fpstub.s (first: address 0 jumps to fpemu, u at C000) and
// mutos-plus/kernel/asm/fpemu.s.  Exit 0: all equal; 1: differences (printed); 2: usage.
#include "core/primitives/z8000.h"
#include "fp.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>

namespace {

constexpr uint16_t U_FPAREA = 0xC000 + 0x15C, OPERAND = 0x8000, FRAME = 0x9100, STACK = 0xF000, DONE = 0xEFF0,
                   INSN = 0x8800;
uint8_t mem[65536], image[65536];

uint16_t rw(uint16_t a) { a &= 0xFFFE; return uint16_t(mem[a] << 8 | mem[a + 1]); }
void ww(uint16_t a, uint16_t v) { a &= 0xFFFE; mem[a] = uint8_t(v >> 8); mem[a + 1] = uint8_t(v); }

std::mt19937_64 rng;
unsigned pick(unsigned n) { return unsigned(rng() % n); }

// doubles with many interesting exponents and mantissas
uint64_t rnd_double() {
    static const int ex[] = {0, 1, 2, 0x380, 0x381, 0x3FE, 0x3FF, 0x400, 0x41D, 0x41E, 0x41F, 0x43C, 0x43D, 0x43E, 0x43F,
                             0x47E, 0x47F, 0x7FD, 0x7FE, 0x7FF};
    uint64_t m = rng() & 0x000FFFFFFFFFFFFFull;
    switch (pick(5)) {
    case 0: m = 0; break;
    case 1: m = 0x000FFFFFFFFFFFFFull; break;
    case 2: m &= ~((1ull << pick(52)) - 1); break;
    case 3: m = (m & ~((1ull << 30) - 1)) | (1ull << 29) | (pick(3) == 0); break;
    }
    int e = pick(2) ? ex[pick(sizeof ex / sizeof *ex)] : pick(2) ? 0x3F0 + int(pick(96)) : int(pick(2048));
    return uint64_t(pick(2)) << 63 | uint64_t(e) << 52 | m;
}

struct Case {
    uint16_t w0, w1, w2;
    uint16_t regs[16];
    uint16_t fcw;
    uint8_t fparea[0x44];
    uint8_t operand[16];
};

Case rnd_case() {
    Case c{};
    static const uint16_t op2[] = {0x8000, 0x8090, 0x4080, 0x4090, 0x40A0, 0x40B0};
    unsigned fd = pick(8), fs = pick(8);
    for (auto& r : c.regs) r = uint16_t(rng());
    c.fcw = uint16_t(0x1000 | (rng() & 0xFC));
    uint64_t prev = rnd_double();
    for (int i = 0; i < 8; i++) {
        uint64_t v = rnd_double();
        if (pick(4) == 0) v = prev ^ (uint64_t(pick(2)) << 63) ^ (pick(2) ? rng() & 7 : 0);   // close values
        prev = v;
        for (int k = 0; k < 8; k++) c.fparea[8 * i + k] = uint8_t(v >> (56 - 8 * k));
    }
    static const uint8_t modes[] = {2, 0, 6, 4};
    c.fparea[0x43] = modes[pick(4)];
    uint64_t m = rnd_double();
    if (pick(4) == 0) {                     // float operand
        uint32_t f = uint32_t(rng());
        if (pick(3) == 0) f = (f & 0x807FFFFFu) | (pick(2) ? 0x7F800000u : 0);
        m = uint64_t(f) << 32 | uint32_t(rng());
    }
    for (int k = 0; k < 8; k++) c.operand[k] = uint8_t(m >> (56 - 8 * k));
    c.w2 = OPERAND;
    switch (pick(6)) {
    case 0:                                 // register-register, compares, fclr, fsetmode
        c.w0 = uint16_t(0x8E00 | fd << 4 | (pick(3) ? 4 : 0));
        switch (pick(5)) {
        case 0: c.w1 = uint16_t(0x4020 | fs << 8); break;
        case 1: c.w1 = pick(2) ? 0x20 : 0; break;
        case 2: c.w0 = 0x8E04; c.w1 = uint16_t(0xC640 | pick(8)); break;
        default: c.w1 = uint16_t(op2[pick(6)] | fs << 8);
        }
        break;
    case 1: {                               // memory forms
        unsigned n = pick(15) + 1;
        bool da = pick(3) == 0, store = pick(3) == 0;
        c.w0 = uint16_t((pick(2) || da ? 0x4F00 : 0x0F00) | (da ? 0 : n << 4) | 4 | (store ? 8 : 0));
        c.w1 = uint16_t((store ? 0x8000 : op2[pick(6)]) | (pick(2) ? 3 : 1) | fs << 8);
        if (da) c.w2 = OPERAND;
        else if ((c.w0 >> 8) == 0x4F) { c.w2 = uint16_t(rng() & 0x3FF); c.regs[n] = uint16_t(OPERAND - c.w2); }
        else c.regs[n] = OPERAND;
        break;
    }
    case 2: {                               // integer -> double and double -> integer
        bool quad = pick(2), load = pick(2);
        unsigned r = quad ? 4 * pick(3) : 2 * pick(7);
        c.w0 = uint16_t(0x8F00 | fd << 4 | (load ? 8 : 0));
        c.w1 = uint16_t((quad ? 0x8023 : 0x8021) | r << 8);
        uint64_t v = rng();
        if (pick(2)) v = uint64_t(int64_t(v) >> pick(64));
        if (pick(8) == 0) v = pick(2) ? 0x8000000080000000ull : uint64_t(0);
        for (int k = 0; k < (quad ? 4 : 2); k++) c.regs[r + k] = uint16_t(v >> (48 - 16 * k));
        break;
    }
    case 3: {                               // fldctl
        unsigned r = 2 * pick(7);
        c.w0 = uint16_t(0x8F50 | (pick(2) ? 8 : 0));
        c.w1 = uint16_t(0xC001 | r << 8);
        break;
    }
    case 4: {                               // random second word
        static const uint8_t first[] = {0x8E, 0x8F, 0x0F, 0x4F};
        c.w0 = uint16_t(first[pick(4)] << 8 | (rng() & 0xFF));
        c.w1 = uint16_t(rng());
        unsigned n = (c.w0 >> 4) & 15;
        if ((c.w0 >> 8) == 0x0F || (c.w0 >> 8) == 0x4F) {
            if (n) { c.regs[n] = OPERAND; c.w2 = 0; }
            c.w1 = uint16_t((c.w1 & 0xC7F2) | 1);
        }
        break;
    }
    default:                                // arithmetic on registers, more of it
        c.w0 = uint16_t(0x8E04 | fd << 4);
        c.w1 = uint16_t(op2[2 + pick(4)] | fs << 8);
        break;
    }
    return c;
}

struct Result {
    int sig = 0;
    unsigned len = 4;
    uint16_t regs[16];
    uint16_t fcw;
    uint8_t fparea[0x44], operand[16];
};

Result reference(Z8000& cpu, const Case& c) {
    memcpy(mem, image, sizeof mem);
    memcpy(mem + U_FPAREA, c.fparea, sizeof c.fparea);
    memcpy(mem + OPERAND, c.operand, sizeof c.operand);
    ww(INSN, c.w0);
    ww(INSN + 2, c.w1);
    ww(INSN + 4, c.w2);
    // the trap frame of trap(): r8..r14 below, r0..r7, sp, xx, FCW, PC segment, PC
    for (int r = 8; r < 15; r++) ww(uint16_t(FRAME - 20 + 2 * (r - 8)), c.regs[r]);
    for (int r = 0; r < 8; r++) ww(uint16_t(FRAME + 2 * r), c.regs[r]);
    ww(FRAME + 16, c.regs[15]);
    ww(FRAME + 20, c.fcw);
    ww(FRAME + 24, INSN + 4);
    ww(STACK, DONE);
    ww(STACK + 2, FRAME);
    ww(STACK + 4, INSN);
    cpu.fcw = 0x4000;                        // first: r15 is banked by the mode
    for (int i = 0; i < 15; i++) cpu.setR(i, 0);
    cpu.setR(15, STACK);
    cpu.pc = 0;
    long steps = 0;
    uint16_t hist[16] = {};
    while (cpu.pc != DONE || cpu.inRepeat()) {
        hist[steps & 15] = uint16_t(cpu.pc);
        cpu.step();
        if (++steps > 100000 || (cpu.pc > 0x1000 && cpu.pc != DONE)) {
            fprintf(stderr, "fptest: the reference does not return (w0 %04x w1 %04x); pc:", c.w0, c.w1);
            for (int i = 0; i < 16; i++) fprintf(stderr, " %04x", hist[(steps + i) & 15]);
            fprintf(stderr, " -> pc %04x r2 %04x r14 %04x r15 %04x [r15-2] %04x\n", cpu.pc, cpu.r(2), cpu.r(14), cpu.r(15), rw(uint16_t(cpu.r(15) - 2)));
            exit(1);
        }
    }
    Result r;
    r.sig = cpu.r(2);
    r.len = unsigned(rw(FRAME + 24) - INSN);
    for (int i = 0; i < 8; i++) r.regs[i] = rw(uint16_t(FRAME + 2 * i));
    for (int i = 8; i < 15; i++) r.regs[i] = rw(uint16_t(FRAME - 20 + 2 * (i - 8)));
    r.regs[15] = rw(FRAME + 16);
    r.fcw = rw(FRAME + 20);
    memcpy(r.fparea, mem + U_FPAREA, sizeof r.fparea);
    memcpy(r.operand, mem + OPERAND, sizeof r.operand);
    return r;
}

struct Ctx { const Case* c; uint8_t op[65536]; };

Result mine(Ctx& x, const Case& c) {
    fp::State st;
    for (int i = 0; i < 8; i++)
        for (int k = 0; k < 4; k++) st.f[i][k] = uint16_t(c.fparea[8 * i + 2 * k] << 8 | c.fparea[8 * i + 2 * k + 1]);
    st.user_hi = uint16_t(c.fparea[0x40] << 8 | c.fparea[0x41]);
    st.user_lo = uint16_t(c.fparea[0x42] << 8 | c.fparea[0x43]);
    memcpy(x.op, image, sizeof x.op);
    memcpy(x.op + OPERAND, c.operand, sizeof c.operand);
    x.c = &c;
    fp::Env e;
    e.st = &st;
    memcpy(e.regs, c.regs, sizeof e.regs);
    e.fcw = c.fcw;
    e.ctx = &x;
    e.fetch = [](void* p, uint16_t a, uint16_t& w) {
        const Case& c = *static_cast<Ctx*>(p)->c;
        w = a == INSN ? c.w0 : a == INSN + 2 ? c.w1 : c.w2;
        return true;
    };
    e.rd = [](void* p, uint16_t a, uint8_t* b, unsigned n) {
        for (unsigned i = 0; i < n; i++) b[i] = static_cast<Ctx*>(p)->op[uint16_t(a + i)];
        return true;
    };
    e.wr = [](void* p, uint16_t a, const uint8_t* b, unsigned n) {
        for (unsigned i = 0; i < n; i++) static_cast<Ctx*>(p)->op[uint16_t(a + i)] = b[i];
        return true;
    };
    Result r;
    r.sig = fp::execute(e, INSN, r.len);
    memcpy(r.regs, e.regs, sizeof r.regs);
    r.fcw = e.fcw;
    for (int i = 0; i < 8; i++)
        for (int k = 0; k < 4; k++) {
            r.fparea[8 * i + 2 * k] = uint8_t(st.f[i][k] >> 8);
            r.fparea[8 * i + 2 * k + 1] = uint8_t(st.f[i][k]);
        }
    r.fparea[0x40] = uint8_t(st.user_hi >> 8);
    r.fparea[0x41] = uint8_t(st.user_hi);
    r.fparea[0x42] = uint8_t(st.user_lo >> 8);
    r.fparea[0x43] = uint8_t(st.user_lo);
    memcpy(r.operand, x.op + OPERAND, sizeof r.operand);
    return r;
}

std::string hex(const uint8_t* p, int n) {
    std::string s;
    char b[4];
    for (int i = 0; i < n; i++) { snprintf(b, sizeof b, "%02x", p[i]); s += b; }
    return s;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) { fprintf(stderr, "usage: fptest IMAGE [COUNT [SEED]]\n"); return 2; }
    FILE* f = fopen(argv[1], "rb");
    uint8_t h[16];
    if (!f || fread(h, 1, 16, f) != 16) { perror(argv[1]); return 2; }
    size_t len = size_t(h[2] << 8 | h[3]) + size_t(h[4] << 8 | h[5]);
    if (fread(image, 1, len, f) != len) { fprintf(stderr, "fptest: %s: short\n", argv[1]); return 2; }
    fclose(f);
    long count = argc > 2 ? atol(argv[2]) : 100000;
    rng.seed(argc > 3 ? strtoull(argv[3], nullptr, 0) : 1);

    Z8000 cpu;
    cpu.read = [](const Z8kBusCycle& c) -> uint16_t { return rw(c.addr); };
    cpu.write = [](const Z8kBusCycle& c, uint16_t d) { if (c.word) ww(c.addr, d); else mem[c.addr] = uint8_t(d); };
    cpu.reset();
    cpu.step();

    static Ctx ctx;
    long bad = 0, sigs[16] = {};
    for (long n = 0; n < count; n++) {
        Case c = rnd_case();
        Result a = reference(cpu, c), b = mine(ctx, c);
        sigs[a.sig & 15]++;
        bool same = a.sig == b.sig && a.len == b.len && a.fcw == b.fcw && !memcmp(a.regs, b.regs, sizeof a.regs) &&
                    !memcmp(a.fparea, b.fparea, sizeof a.fparea) && !memcmp(a.operand, b.operand, sizeof a.operand);
        if (!same && ++bad <= 10) {
            printf("case %ld: w0 %04x w1 %04x w2 %04x\n  signal %d/%d  len %u/%u  fcw %04x/%04x\n", n, c.w0, c.w1, c.w2,
                   a.sig, b.sig, a.len, b.len, a.fcw, b.fcw);
            printf("  in  %s user %s mem %s\n", hex(c.fparea, 64).c_str(), hex(c.fparea + 64, 4).c_str(), hex(c.operand, 8).c_str());
            printf("  ref %s mem %s\n  got %s mem %s\n", hex(a.fparea, 68).c_str(), hex(a.operand, 8).c_str(),
                   hex(b.fparea, 68).c_str(), hex(b.operand, 8).c_str());
            for (int i = 0; i < 16; i++)
                if (a.regs[i] != b.regs[i]) printf("  r%d: %04x/%04x\n", i, a.regs[i], b.regs[i]);
        }
    }
    printf("%ld cases, %ld differences; signals: done %ld, SIGINS %ld, SIGFPT %ld, SIGBUS %ld\n", count, bad, sigs[0], sigs[4],
           sigs[8], sigs[10]);
    return bad ? 1 : 0;
}
