// Host runner for MUTOS overlay programs (plan 68 M4): the Z8000 core of k1520emu (nonsegmented, separate text and
// data), the few system calls the test programs use, a model of the kernel part of the overlays (sc #80H, sendsig and
// sigret save the number) and injection of signals at any instruction boundary inside given text ranges.
//   ovrun [options] PROGRAM [ARG]
//     --range A-B      text addresses that count as injection events (may be repeated)
//     --sweep SIG      run once per event with signal SIG delivered there, compare with the undisturbed run
//     --double D,D..   with --sweep: a second signal D events after the first
//     --zero A,N       at exit the N bytes of data at A (the side table) must be free: word 0 of every 8 bytes
//     --ovcur A        address of ovcur: at exit it must be FFFF or the mapped overlay
//     --no-restore     counter-check: sigret does not restore the overlay number
//     --cache PC       at this instruction r0 (the value read from ovcur) must be FFFF or the mapped overlay
// Exit status: that of the program; 100 on a fault; sweep: 0 if every run matches.
#include "core/primitives/z8000.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <sys/wait.h>
#include <unistd.h>

static std::vector<uint8_t> image;
static uint16_t a_magic, a_text, a_data, a_bss, a_entry, ovlen[16];
static std::vector<std::pair<unsigned, unsigned>> ranges;
static int zero_at = -1, zero_len = 0, ovcur_at = -1, cache_pc = -1;
static std::string arg;
static bool capture = false, restore = true;

struct Fault { std::string why; };

struct Machine {
    Z8000 cpu;
    std::vector<uint8_t> root, data = std::vector<uint8_t>(65536, 0);
    std::vector<uint8_t> ov[16];
    unsigned ovl = 0, handler[32] = {};
    uint16_t f0[4] = {};               // FPU register 0, for the double moves of the compiler
    std::string out, fault;
    long events = 0, skipped = 0, steps = 0;
    long at1 = -1, at2 = -1;
    int injsig = 0, mypid = 100, childpid = 0, delivered = 0;
    pid_t host_child = 0;

    static Z8kConfig cfg() { Z8kConfig c; c.model = Z8kModel::Z8002; c.emitRefreshCycles = false; return c; }
    Machine() : cpu(cfg()) {
        size_t p = 16;
        if (a_magic == 0xE831) p += 32;
        root.assign(image.begin() + p, image.begin() + p + a_text);
        p += a_text;
        if (a_magic == 0xE831)
            for (int k = 1; k < 16; k++) {
                ov[k].assign(image.begin() + p, image.begin() + p + ovlen[k]);
                p += ovlen[k];
            }
        unsigned dorg = (a_magic == 0xE831 || a_magic == 0xE811) ? 0 : a_text;
        if (dorg) memcpy(data.data(), root.data(), root.size());
        memcpy(data.data() + dorg, image.data() + p, a_data);
        cpu.read = [this](const Z8kBusCycle& c) -> uint16_t {
            unsigned a = c.addr & ~1u;
            if (c.isInstructionFetch()) {
                if (a < a_text) return (root[a] << 8) | root[a + 1];
                if (ovl == 0 || a - a_text >= ov[ovl].size()) {
                    fault = "instruction fetch outside root and mapped overlay";
                    return 0x8D07;
                }
                return (ov[ovl][a - a_text] << 8) | ov[ovl][a - a_text + 1];
            }
            return (data[a] << 8) | data[a + 1];
        };
        cpu.write = [this](const Z8kBusCycle& c, uint16_t v) {
            if (c.isInstructionFetch()) { fault = "write to text"; return; }
            if (c.word) { data[c.addr & ~1u] = v >> 8; data[(c.addr & ~1u) + 1] = v & 0xFF; }
            else data[c.addr] = v & 0xFF;
        };
        cpu.setRunState(Z8kRunState{});
        cpu.fcw = Z8000::FCW_SN;
        cpu.pc = a_entry & ~1u;
        // stack as exec leaves it: argc, argv[], 0, envp 0
        unsigned s = 0xFF00;
        const char* av[2] = {"prog", arg.c_str()};
        int ac = arg.empty() ? 1 : 2;
        unsigned at[2];
        for (int i = 0; i < ac; i++) { at[i] = s; strcpy((char*)&data[s], av[i]); s += (strlen(av[i]) + 2) & ~1u; }
        unsigned sp = 0xFE00;
        ww(sp, ac);
        for (int i = 0; i < ac; i++) ww(sp + 2 + 2 * i, at[i]);
        ww(sp + 2 + 2 * ac, 0);
        ww(sp + 4 + 2 * ac, 0);
        cpu.setR(15, sp);
    }
    void ww(unsigned a, unsigned v) { data[a & 0xFFFF] = v >> 8; data[(a + 1) & 0xFFFF] = v & 0xFF; }
    unsigned rw(unsigned a) { return (data[a & 0xFFFF] << 8) | data[(a + 1) & 0xFFFF]; }

    void result(unsigned r4, bool err = false) {
        cpu.setR(4, r4);
        cpu.fcw = err ? (cpu.fcw | Z8000::F_C) : (cpu.fcw & ~Z8000::F_C);
    }
    // the kernel's sendsig: PC, FCW and the overlay number go to the user stack
    bool deliver(int sig) {
        if (handler[sig] <= 1) return false;
        unsigned sp = (cpu.r(15) - 8) & 0xFFFF;   // frame of sendsig: overlay, FCW, segment, PC
        ww(sp, ovl); ww(sp + 2, cpu.fcw); ww(sp + 4, 0); ww(sp + 6, cpu.pc);
        cpu.setR(15, sp);
        cpu.pc = handler[sig];
        handler[sig] = 0;
        delivered++;
        return true;
    }
    int syscall(unsigned n) {           // returns -1 to go on, else the exit status
        unsigned r0 = cpu.r(0), r1 = cpu.r(1), r2 = cpu.r(2);
        if (n == 0x80) {                // switch overlay: only r0 changes; flags are NOT preserved (worst case)
            if (r0 > 15) throw Fault{"sc #80H: bad overlay number"};
            cpu.setR(0, ovl);
            ovl = r0;
            cpu.fcw ^= Z8000::F_C | Z8000::F_Z | Z8000::F_S;
            return -1;
        }
        switch (n & 077) {
        case 0: {                       // sigret
            unsigned sp = cpu.r(15);
            if (restore) ovl = rw(sp) & 15;
            cpu.fcw = rw(sp + 2); cpu.pc = rw(sp + 6);
            cpu.setR(15, (sp + 8) & 0xFFFF);
            return -1;
        }
        case 1: return r0 & 0xFF;
        case 2: {                       // fork: the child goes on at the next word, the parent one word later
            pid_t p = fork();
            if (p < 0) throw Fault{"fork"};
            if (p == 0) { int par = mypid; mypid = par + 1; result(par); }
            else { host_child = p; childpid = mypid + 1; cpu.pc += 2; result(childpid); }
            return -1;
        }
        case 4: {
            std::string s((const char*)&data[r1], r2);
            if (capture && (r0 == 1 || r0 == 2)) out += s;
            else if (write(r0, s.data(), s.size()) != (ssize_t)s.size()) throw Fault{"write"};
            result(r2);
            return -1;
        }
        case 6: result(0); return -1;
        case 7: {
            int st = 0;
            if (!host_child || waitpid(host_child, &st, 0) != host_child) { result(10, true); return -1; }
            host_child = 0;
            result(childpid);
            cpu.setR(5, WIFEXITED(st) ? WEXITSTATUS(st) << 8 : 9);
            return -1;
        }
        case 17: result(0); return -1;
        case 20: result(mypid); return -1;
        case 37:
            result(0);
            if (handler[r1 & 31] == 0) return 128 + (r1 & 31);
            deliver(r1 & 31);
            return -1;
        case 48: {
            unsigned old = handler[r0 & 31];
            handler[r0 & 31] = r1;
            result(old);
            return -1;
        }
        case 28: case 54: result(25, true); return -1;
        }
        char b[64];
        snprintf(b, sizeof b, "unknown system call %u", n);
        throw Fault{b};
    }

    int run() {
        while (true) {
            if (++steps > 20000000) throw Fault{"no end (hang)"};
            if (!fault.empty()) throw Fault{fault};
            unsigned pc = cpu.pc;
            if (!cpu.inRepeat()) {
                for (auto& r : ranges)
                    if (pc >= r.first && pc < r.second) {
                        if (events == at1 || events == at2) {
                            if (!deliver(injsig)) skipped++;
                        }
                        events++;
                        break;
                    }
                pc = cpu.pc;
                if ((int)pc == cache_pc && pc < a_text && cpu.r(0) != 0xFFFF && cpu.r(0) != ovl)
                    throw Fault{"stale ovcur"};
                const std::vector<uint8_t>* t = &root;
                unsigned off = pc;
                if (pc >= a_text) {
                    if (ovl == 0 || pc - a_text >= ov[ovl].size()) throw Fault{"jump outside root and mapped overlay"};
                    t = &ov[ovl];
                    off = pc - a_text;
                }
                // fld/fst of a double with f0: 4Fr4 (load) / 4Frc (store), 8003, address (indexed by r)
                if ((*t)[off] == 0x4F && (*t)[off + 2] == 0x80 && (*t)[off + 3] == 0x03) {
                    unsigned reg = (*t)[off + 1] >> 4, op = (*t)[off + 1] & 15;
                    unsigned a = ((*t)[off + 4] << 8 | (*t)[off + 5]) + (reg ? cpu.r(reg) : 0);
                    if (op != 4 && op != 12) throw Fault{"floating point instruction"};
                    for (int i = 0; i < 4; i++)
                        if (op == 4) f0[i] = rw(a + 2 * i);
                        else ww(a + 2 * i, f0[i]);
                    cpu.pc += 6;
                    continue;
                }
                if ((*t)[off] == 0x7F) {
                    cpu.pc += 2;
                    int st = syscall((*t)[off + 1]);
                    if (st >= 0) return st;
                    continue;
                }
            }
            cpu.step();
            if (cpu.illegalCount()) throw Fault{"illegal instruction"};
        }
    }
    void check_end() {
        if (zero_at >= 0)
            for (int i = 0; i < zero_len; i += 8)
                if (rw(zero_at + i)) throw Fault{"side table not empty at exit"};
        if (ovcur_at >= 0 && rw(ovcur_at) != 0xFFFF && rw(ovcur_at) != ovl) throw Fault{"ovcur wrong at exit"};
    }
};

static std::string run_once(Machine& m, int& status) {
    try {
        status = m.run();
        m.check_end();
        return "";
    } catch (const Fault& f) {
        char b[200];
        snprintf(b, sizeof b, "%s (pc %04x lastpc %04x overlay %u)", f.why.c_str(), m.cpu.pc, m.cpu.lastPc(), m.ovl);
        status = 100;
        return b;
    }
}

int main(int argc, char** argv) {
    const char* file = nullptr;
    int sweep = 0;
    std::vector<long> second;
    for (int i = 1; i < argc; i++) {
        std::string a = argv[i];
        auto next = [&]() { return std::string(argv[++i]); };
        if (a == "--range") { std::string v = next(); ranges.push_back({std::stoul(v), std::stoul(v.substr(v.find('-') + 1))}); }
        else if (a == "--sweep") sweep = std::stoi(next());
        else if (a == "--double") { std::string v = next(); for (size_t p = 0; p < v.size(); p = v.find(',', p) == std::string::npos ? v.size() : v.find(',', p) + 1) second.push_back(std::stol(v.substr(p))); }
        else if (a == "--zero") { std::string v = next(); zero_at = std::stoi(v); zero_len = std::stoi(v.substr(v.find(',') + 1)); }
        else if (a == "--ovcur") ovcur_at = std::stoi(next());
        else if (a == "--cache") cache_pc = std::stoi(next());
        else if (a == "--no-restore") restore = false;
        else if (!file) file = argv[i];
        else arg = a;
    }
    FILE* f = file ? fopen(file, "rb") : nullptr;
    if (!f) { fprintf(stderr, "usage: ovrun [options] PROGRAM [ARG]\n"); return 2; }
    int c;
    while ((c = getc(f)) != EOF) image.push_back(c);
    fclose(f);
    auto w = [&](size_t p) { return uint16_t((image.at(p) << 8) | image.at(p + 1)); };
    a_magic = w(0); a_text = w(2); a_data = w(4); a_bss = w(6); a_entry = w(10);
    if (a_magic == 0xE831)
        for (int k = 1; k < 16; k++) ovlen[k] = w(16 + 2 * k);
    int status = 0;
    if (!sweep) {
        Machine m;
        std::string err = run_once(m, status);
        if (!err.empty()) fprintf(stderr, "FAULT %s\n", err.c_str());
        fprintf(stderr, "events %ld delivered %d\n", m.events, m.delivered);
        return status;
    }
    capture = true;
    Machine base;
    int st0;
    std::string err = run_once(base, st0);
    if (!err.empty()) { fprintf(stderr, "FAULT baseline: %s\n", err.c_str()); return 100; }
    fputs(base.out.c_str(), stdout);
    long n = base.events, runs = 0, bad = 0, skipped = 0, delivered = 0;
    std::vector<long> ds = second.empty() ? std::vector<long>{0} : second;
    for (long i = 0; i < n; i++)
        for (long d : ds) {
            Machine m;
            m.injsig = sweep;
            m.at1 = i;
            m.at2 = d ? i + d : -1;
            int st;
            std::string e = run_once(m, st);
            runs++;
            skipped += m.skipped;
            delivered += m.delivered;
            std::string got = m.out;
            // with the handler that longjmps to main the lines before the signal are repeated
            size_t r = got.find("recovered 6\n");
            if (arg == "j" && r != std::string::npos) got = got.substr(r + 12);
            if (e.empty() && st == st0 && got == base.out) continue;
            if (++bad <= 10)
                printf("BAD event %ld second %ld status %d %s output:\n%s", i, d, st, e.c_str(), m.out.c_str());
        }
    printf("sweep events %ld runs %ld delivered %ld skipped %ld bad %ld\n", n, runs, delivered, skipped, bad);
    return bad ? 1 : 0;
}
