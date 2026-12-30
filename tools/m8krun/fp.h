// Floating point (EPA) emulation of m8krun: the integer implementation of mutos-plus/kernel/asm/fpemu.s, instruction for
// instruction and bit for bit.  It only sees the CPU registers, the per process FP area and a few memory callbacks, so that
// fptest.cpp can compare it against fpemu.s itself running in the Z8000 core.
#pragma once
#include <cstdint>

namespace fp {

// layout of u_fparea (user.h): f0..f7 (8 bytes each, big endian words) at 0, the control register "user" at 0x40
// (stored as user XOR 2, so that a zeroed area means round toward zero)
struct State {
    uint16_t f[8][4] = {};
    uint16_t user_hi = 0, user_lo = 0;   // as stored (XOR 2 applied to the low word)
};

struct Env {
    State* st = nullptr;
    uint16_t regs[16] = {};              // r0..r14 and r15 = user SP
    uint16_t fcw = 0;                    // flags of the user (C Z S P/V are changed by compares)
    void* ctx = nullptr;
    // word of the instruction space; false: not readable
    bool (*fetch)(void* ctx, uint16_t addr, uint16_t& w) = nullptr;
    // data space, byte ranges (false: not accessible; nothing is changed then)
    bool (*rd)(void* ctx, uint16_t addr, uint8_t* buf, unsigned n) = nullptr;
    bool (*wr)(void* ctx, uint16_t addr, const uint8_t* buf, unsigned n) = nullptr;
};

enum { SIG_INS = 4, SIG_FPT = 8, SIG_BUS = 10 };

// The instruction at `ip`.  -> 0 (done) or a signal number.  `len` = bytes the PC of the user advances: 4 or 6 when done,
// 4 when a signal is returned (as the trap frame of the kernel).
int execute(Env& env, uint16_t ip, unsigned& len);

}  // namespace fp
