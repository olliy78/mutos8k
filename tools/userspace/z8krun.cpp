// Plan 71 A2: run a MUTOS user program (nonsegmented a.out, 0407) on the host with the Z8000 core of the emulator project.
// Enough of the V7 system calls for the compiler passes (cpp c0 c1 c2 as ld): the arguments are in r0.. (libc stubs), the result
// comes back in r4 (rr4 for lseek), errors set the carry flag.  No fork/exec.  Exit status = the one of the program; a system
// call that is not implemented, a trap (floating point: no emulator here) or a runaway program ends with 125 and a message.
//
//   z8krun PROG [ARG ...]        Z8KINC=DIR maps the guest directory /usr/include to DIR
#include "core/primitives/z8000.h"

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <unistd.h>
#include <sys/stat.h>

static uint8_t mem[65536];

static uint16_t rw(uint16_t a) { a &= 0xFFFE; return uint16_t(mem[a] << 8 | mem[a + 1]); }
static void ww(uint16_t a, uint16_t v) { a &= 0xFFFE; mem[a] = v >> 8; mem[a + 1] = v & 0xFF; }

static std::string path(uint16_t a) {
    std::string s((const char*)mem + a, strnlen((const char*)mem + a, 65536 - a));
    const char* inc = getenv("Z8KINC");
    if (inc && s.compare(0, 13, "/usr/include/") == 0) s = std::string(inc) + s.substr(12);
    return s;
}

int main(int argc, char** argv) {
    if (argc < 2) { fprintf(stderr, "usage: z8krun PROG [ARG ...]\n"); return 125; }
    FILE* f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 125; }
    uint8_t h[16];
    if (fread(h, 1, 16, f) != 16) return 125;
    auto hw = [&](int i) { return unsigned(h[2 * i] << 8 | h[2 * i + 1]); };
    unsigned text = hw(1), data = hw(2), bss = hw(3), entry = hw(5);
    if ((hw(0) != 0xE807 && hw(0) != 0407) || text + data + bss > 0xF000) { fprintf(stderr, "z8krun: %s: not a MUTOS a.out\n", argv[1]); return 125; }
    if (fread(mem, 1, text + data, f) != text + data) return 125;
    fclose(f);
    uint32_t brk_ = text + data + bss;

    // stack: strings at the top, below them argc, argv[], 0, envp 0
    uint16_t top = 0xFFF0;
    int n = argc - 1;
    std::string args;
    for (int i = 1; i < argc; i++) { args += argv[i]; args += '\0'; }
    if (args.size() > 0x2000) return 125;
    top -= (args.size() + 1) & ~1u;
    memcpy(mem + top, args.data(), args.size());
    uint16_t sp = top - 2 * (n + 3);
    ww(sp, n);
    uint16_t p = top;
    for (int i = 0; i < n; i++) { ww(sp + 2 + 2 * i, p); p += strlen(argv[i + 1]) + 1; }
    ww(sp + 2 + 2 * n, 0);
    ww(sp + 4 + 2 * n, 0);

    Z8000 cpu;
    cpu.read = [&](const Z8kBusCycle& c) -> uint16_t {
        if (c.word) return rw(c.addr);
        return uint16_t(mem[c.addr & 0xFFFE] << 8 | mem[c.addr | 1]);
    };
    cpu.write = [&](const Z8kBusCycle& c, uint16_t d) {
        if (c.word) ww(c.addr, d); else mem[c.addr] = d & 0xFF;
    };
    cpu.reset();
    cpu.step();
    // the reset sequence read its words from 0002/0004: now set the real state
    cpu.fcw = 0x4000;
    for (int i = 0; i < 15; i++) cpu.setR(i, 0);
    cpu.setR(15, sp);
    cpu.pc = entry;
    cpu.pcSeg = 0;

    bool epa = false;       // floating-point (EPU) instructions trap in the guest kernel; there is no emulator here
    cpu.onException = [&](const Z8kExceptionInfo& e) { if (e.kind != Z8kException::SystemCall) epa = true; };
    for (unsigned long long steps = 0; steps < 2000000000ULL; steps++) {
        uint16_t op = rw(cpu.pc);
        if ((op & 0xFF00) != 0x7F00) {
            if (cpu.illegalCount()) { fprintf(stderr, "z8krun: illegal instruction before %04x\n", cpu.pc); return 125; }
            cpu.step();
            if (epa) { fprintf(stderr, "z8krun: trap (floating-point instruction?) at %04x: not supported on the host\n", cpu.lastPc()); return 125; }
            continue;
        }
        cpu.pc += 2;
        uint16_t a0 = cpu.r(0), a1 = cpu.r(1), a2 = cpu.r(2), a3 = cpu.r(3);
        long r = 0;
        errno = 0;
        switch (op & 0xFF) {
        case 1:  return a0 & 0xFF;
        case 3:  r = read(a0, mem + a1, std::min<unsigned>(a2, 65536 - a1)); break;
        case 4:  r = write(a0, mem + a1, std::min<unsigned>(a2, 65536 - a1)); break;
        case 5:  r = open(path(a0).c_str(), a1 & 3); break;
        case 6:  r = close(a0); break;
        case 8:  r = open(path(a0).c_str(), O_RDWR | O_CREAT | O_TRUNC, 0644); break;
        case 9:  r = link(path(a0).c_str(), path(a1).c_str()); break;
        case 10: r = unlink(path(a0).c_str()); break;
        case 13: r = 536457600; break;                              // time: 1987-01-01
        case 15: r = chmod(path(a0).c_str(), a1 & 0777); break;
        case 17:                                                    // brk
            if (a0 >= uint16_t(sp - 0x400)) { r = -1; errno = ENOMEM; } else brk_ = a0;
            break;
        case 19: r = lseek(a0, int32_t(uint32_t(a1) << 16 | a2), a3); break;
        case 20: r = 42; break;                                     // getpid
        case 28: case 18: {                                         // fstat (fd), stat (path): V7 struct stat, 30 bytes
            struct stat st;
            r = (op & 0xFF) == 28 ? fstat(a0, &st) : stat(path(a0).c_str(), &st);
            if (r == 0) {
                memset(mem + a1, 0, 30);
                ww(a1 + 2, st.st_ino & 0xFFFF);
                ww(a1 + 4, S_ISCHR(st.st_mode) ? 020000 | 0644 : 0100000 | 0644);
                ww(a1 + 6, 1);
                ww(a1 + 14, st.st_size >> 16);
                ww(a1 + 16, st.st_size & 0xFFFF);
            }
            break;
        }
        case 60: r = umask(a0); break;
        case 33: r = access(path(a0).c_str(), a1 & 7); break;
        case 48: r = 0; break;                                      // signal: previous = SIG_DFL
        case 54: r = -1; errno = ENOTTY; break;                     // ioctl
        default:
            fprintf(stderr, "z8krun: system call %d not implemented (pc %04x)\n", op & 0xFF, cpu.pc - 2);
            return 125;
        }
        (void)a3;
        if (r == -1 && errno) {
            cpu.setR(4, errno);
            cpu.fcw |= Z8000::F_C;
        } else {
            if ((op & 0xFF) == 19 || (op & 0xFF) == 13) { cpu.setR(4, uint32_t(r) >> 16); cpu.setR(5, r & 0xFFFF); }
            else cpu.setR(4, r & 0xFFFF);
            cpu.fcw &= ~Z8000::F_C;
        }
    }
    fprintf(stderr, "z8krun: step limit\n");
    return 125;
}
