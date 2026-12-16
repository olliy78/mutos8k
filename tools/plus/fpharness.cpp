// Plan 64 U2: host harness that runs the REAL assembler code of kernel/plus/fpemu.s on the Z8000 core of the emulator project
// (only its headers/sources are used; nothing there is changed).  tools/plus/fphost.py builds and drives it.
//
//   fpharness CODE.bin
//     CODE.bin = image of the assembled module at address 0 (nonsegmented), entry offsets in the first two words:
//                word 0 = entry of _fpemu, word 1 = address of the _copyin stub, word 2 = of the _copyout stub (never executed:
//                the harness emulates both, with the semantics of kernel/plus/low.s: word copies, bit 0 of the address ignored,
//                -1 on a fault with the words before the fault copied, r0..r7 scrambled afterwards).
//   stdin: one case per line (hex), see fphost.py; stdout: one result line per case.
#include "core/primitives/z8000.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

static uint8_t mem[65536];
static const uint16_t RP = 0xF000;       // trap frame (&r0)
static const uint16_t UFP = 0xFD5C;      // u_fparea
static const uint16_t STACK = 0xFFF0;
static const uint16_t IP = 0x4000;       // user instruction address
static const uint16_t RET = 0x00F0;      // return address marker
static uint16_t entry, copyin_a, copyout_a;
static uint16_t rlo, rhi, wlo, whi;      // readable / writable user range [lo, hi)

static uint16_t rw(uint16_t a) { a &= 0xFFFE; return uint16_t(mem[a] << 8 | mem[a + 1]); }
static void ww(uint16_t a, uint16_t v) { a &= 0xFFFE; mem[a] = v >> 8; mem[a + 1] = v & 0xFF; }

static bool inr(uint16_t a, uint16_t lo, uint16_t hi) { uint16_t w = a & 0xFFFE; return w >= lo && uint32_t(w) + 2 <= hi; }

static std::string hexw(const uint8_t* p, int n) {
    char b[3]; std::string s;
    for (int i = 0; i < n; i++) { snprintf(b, 3, "%02X", p[i]); s += b; }
    return s;
}
static void unhex(const std::string& s, uint8_t* p) {
    for (size_t i = 0; i + 1 < s.size(); i += 2) p[i / 2] = uint8_t(strtol(s.substr(i, 2).c_str(), nullptr, 16));
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    FILE* f = fopen(argv[1], "rb");
    if (!f) return 2;
    size_t n = fread(mem + 0x100, 1, 0x3000, f);       // image at 0x100: three words (absolute entry of _fpemu, _copyin, _copyout), then the code
    fclose(f);
    (void)n;
    entry = rw(0x100); copyin_a = rw(0x102); copyout_a = rw(0x104);

    Z8000 cpu;
    cpu.read = [&](const Z8kBusCycle& c) -> uint16_t {
        if (c.word) return rw(c.addr);
        return uint16_t(mem[c.addr & 0xFFFE] << 8 | mem[c.addr | 1]);
    };
    cpu.write = [&](const Z8kBusCycle& c, uint16_t d) {
        if (c.word) ww(c.addr, d); else mem[c.addr] = d & 0xFF;
    };
    ww(2, 0x4000);                      // reset sequence: FCW (system, nonsegmented), PC
    ww(4, entry);
    cpu.reset();
    cpu.step();
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::istringstream is(line);
        std::string fp, regs, insn, win;
        unsigned ps, pc, wa, wl;
        is >> fp >> regs >> std::hex >> ps >> pc >> insn >> rlo >> rhi >> wlo >> whi >> wa >> wl >> win;
        // memory: clear the user and u/frame areas, then fill
        memset(mem + 0x4000, 0, 0xC000);
        unhex(fp, mem + UFP);
        uint8_t r[32];
        unhex(regs, r);
        // frame: r0..r7 at RP+0.., r8..r14 at RP-20.., r15 (sp) at RP+16
        for (int i = 0; i < 16; i++) {
            uint16_t v = uint16_t(r[2 * i] << 8 | r[2 * i + 1]);
            uint16_t a = i < 8 ? RP + 2 * i : (i < 15 ? RP - 20 + 2 * (i - 8) : RP + 16);
            ww(a, v);
        }
        ww(RP + 20, ps);
        ww(RP + 24, pc);
        unhex(insn, mem + IP);
        if (!win.empty() && win != "-") unhex(win, mem + wa);
        // call: push ip, rp, return address
        uint16_t sp = STACK;
        sp -= 2; ww(sp, IP);
        sp -= 2; ww(sp, RP);
        sp -= 2; ww(sp, RET);
        cpu.fcw = 0x4000;
        for (int i = 0; i < 15; i++) cpu.setR(i, 0xBAD0 + i);
        cpu.setR(15, sp);
        cpu.pc = entry;
        cpu.pcSeg = 0;
        uint16_t spmin = sp;
        long steps = 0;
        bool ok = true;
        while (cpu.pc != RET) {
            if (cpu.pc == copyin_a || cpu.pc == copyout_a) {
                bool in = cpu.pc == copyin_a;
                uint16_t s = cpu.r(15);
                uint16_t ret = rw(s), a1 = rw(s + 2), a2 = rw(s + 4), cnt = rw(s + 6);
                uint16_t from = a1, to = a2;
                uint16_t res = 0;
                for (int k = 0; k < cnt / 2; k++) {
                    uint16_t src = uint16_t(from + 2 * k), dst = uint16_t(to + 2 * k);
                    if (in ? !inr(src, rlo, rhi) : !inr(dst, wlo, whi)) { res = 0xFFFF; break; }
                    ww(dst, rw(src));
                }
                for (int i = 0; i < 8; i++) cpu.setR(i, 0xDEA0 + i);   // scramble the scratch registers
                cpu.setR(2, res);
                cpu.setR(15, s + 2);
                cpu.pc = ret;
                continue;
            }
            cpu.step();
            if (cpu.r(15) < spmin) spmin = cpu.r(15);
            if (++steps > 200000) { ok = false; break; }
        }
        // result
        uint8_t o[32];
        for (int i = 0; i < 16; i++) {
            uint16_t a = i < 8 ? RP + 2 * i : (i < 15 ? RP - 20 + 2 * (i - 8) : RP + 16);
            uint16_t v = rw(a);
            o[2 * i] = v >> 8; o[2 * i + 1] = v & 0xFF;
        }
        int callee = 1;                                   // r8..r14 and the stack pointer must be as before
        for (int i = 8; i < 15; i++) if (cpu.r(i) != 0xBAD0 + i) callee = 0;
        if (cpu.r(15) != STACK - 4) callee = 0;
        char b[64];
        snprintf(b, sizeof b, "%s %04X %04X %04X %04X %ld %d ", ok ? "ok" : "hang", cpu.r(2), rw(RP + 20), rw(RP + 24), uint16_t(STACK - spmin), steps, callee);
        std::cout << b << hexw(mem + UFP, 144) << " " << hexw(o, 32) << " " << (wl ? hexw(mem + wa, wl) : std::string("-")) << "\n";
        // callee-saved registers must come back unchanged
        std::cout.flush();
        (void)cpu;
    }
    return 0;
}
