// The run loop: Z8000 core of the emulator project, traps and signals as trap.c, sig.c and machdep.c of the kernel.
#include "m8krun.h"

#include <cerrno>
#include <cstring>
#include <sys/wait.h>
#include <unistd.h>

volatile sig_atomic_t attention = 0;

static constexpr uint16_t USERFCW = 0x1000, STEPBIT = 0x0800, FCWFLAG = 0x00FC;

Proc::Proc() : cpu([] {
    Z8kConfig c;
    c.emitRefreshCycles = false;
    return c;
}()) {}

static inline uint16_t bus_read(Proc& p, const Z8kBusCycle& c) {
    if (c.system) return 0;                                 // the trap sequence of the core: there is no system side
    bool instr = c.st == Z8kStatus::MemInstr || c.st == Z8kStatus::MemInstrFirst;
    if (!instr && c.st != Z8kStatus::MemData && c.st != Z8kStatus::MemStack) return 0;
    const Page& pg = (instr ? p.img.I : p.img.D)[c.addr >> 12];
    if (!pg.p) {
        p.segfault = 1;
        attention = 1;
        return 0;
    }
    if (pg.warn) {
        p.warnpage = c.addr >> 12;
        attention = 1;
    }
    unsigned o = c.addr & 0x0FFE;
    return uint16_t(pg.p[o] << 8 | pg.p[o + 1]);
}

void cpu_init(Proc& p) {
    Proc* pp = &p;
    p.cpu.read = [pp](const Z8kBusCycle& c) -> uint16_t { return bus_read(*pp, c); };
    p.cpu.write = [pp](const Z8kBusCycle& c, uint16_t d) {
        if (c.system || (c.st != Z8kStatus::MemData && c.st != Z8kStatus::MemStack)) return;
        const Page& pg = pp->img.D[c.addr >> 12];
        if (!pg.p || !pg.w) {                               // the access is suppressed, SIGSEG
            pp->segfault = 1;
            attention = 1;
            return;
        }
        if (pg.warn) {
            pp->warnpage = c.addr >> 12;
            attention = 1;
        }
        if (c.word) {
            unsigned o = c.addr & 0x0FFE;
            pg.p[o] = uint8_t(d >> 8);
            pg.p[o + 1] = uint8_t(d);
        } else {
            pg.p[c.addr & 0x0FFF] = uint8_t(d);
        }
    };
    p.cpu.onException = [pp](const Z8kExceptionInfo& e) {
        if (e.kind == Z8kException::Reset) return;
        pp->exc = int(e.kind) + 1;
        pp->excinfo = e;
        attention = 1;
    };
    std::vector<uint8_t> zero(16);
    p.cpu.reset();
    p.img.data.assign(65536, 0);
    for (int i = 0; i < 16; i++) p.img.I[i] = p.img.D[i] = Page{p.img.data.data() + (i << 12), true, false};
    p.cpu.step();                                           // the reset sequence
    p.segfault = 0;
    attention = 0;
}

void block_signals(sigset_t* old) {
    sigset_t s;
    sigemptyset(&s);
    for (int n : {SIGUSR1, SIGALRM, SIGINT, SIGQUIT, SIGTERM, SIGHUP, SIGCHLD}) sigaddset(&s, n);
    sigprocmask(SIG_BLOCK, &s, old);
}

void post_signal(int slot, int sig) {
    ProcEnt& e = shm->proc[slot];
    if (sig <= 0 || sig >= NSIG7) return;
    e.pending.fetch_or(1u << (sig - 1));
    if (slot == P->slot) attention = 1;
    else if (e.hostpid > 0) kill(e.hostpid, SIGUSR1);
}

void psignal(int sig) { post_signal(P->slot, sig); }

static int fsig(uint32_t pending) {
    for (int i = 1; i < NSIG7; i++)
        if (pending & (1u << (i - 1))) return i;
    return 0;
}

// issig(): the lowest pending signal that is not ignored (ignored ones are dropped); traced processes see all
bool signal_pending() {
    ProcEnt& me = P->me();
    for (;;) {
        int n = fsig(me.pending.load());
        if (!n) return false;
        if (!(P->sig[n] & 1) || me.traced) return true;
        me.pending.fetch_and(~(1u << (n - 1)));
    }
}

void guest_exit(uint16_t status) {
    close_all();
    ProcEnt& me = P->me();
    {
        Lock l;
        me.xstat = status;
        me.xstat_set = 1;
        me.utime = P->utime + P->cutime;
        me.stime = P->cstime;
        me.text_dev = me.text_ino = 0;
        for (auto& e : shm->proc)
            if (e.used && e.ppid == me.pid) e.ppid = 1;
    }
    _exit(status >> 8);
}

void sendsig(uint16_t handler, int sig) {
    Z8000& c = P->cpu;
    uint16_t sp = uint16_t(c.r(15) - 8);
    grow(sp >> 12);
    uint16_t first = P->img.overlays ? uint16_t(P->img.curov) : P->ident;
    bool ok = sword(uint16_t(sp + 6), c.pc) && sword(uint16_t(sp + 4), 0x0100) && sword(uint16_t(sp + 2), c.fcw) &&
              sword(sp, first) && (sp & 0xFFFE) <= 0xFFF8;
    if (!ok && !opt.em256) {
        uint16_t n = S_SEG;
        if (write_core()) n += 0200;
        guest_exit(n);
    }
    check_warn();
    (void)sig;
    c.setR(15, sp);
    c.pc = handler;
}

void sigret() {
    Z8000& c = P->cpu;
    uint16_t sp = c.r(15), f[4] = {0, 0, 0, 0};
    bool ok = true;
    for (int i = 0; i < 4; i++) ok = gword(uint16_t(sp + 2 * i), f[i]) && ok;
    if (!opt.em256) {
        if ((sp & 1) || sp > 0xFFF8 || !ok) {
            psignal(S_SEG);
            return;
        }
        if (P->img.overlays) {
            unsigned k = f[0] & 15;
            if (k && !P->img.ovpages[k]) {
                psignal(S_SEG);
                return;
            }
            P->img.curov = k;
            image_map(P->img, false);
        }
    }
    c.fcw = uint16_t(USERFCW | (c.fcw & STEPBIT) | (f[1] & FCWFLAG));
    c.pc = uint16_t(f[3] & ~1);
    c.setR(15, uint16_t(sp + 8));
}

// psig()
void handle_signals() {
    ProcEnt& me = P->me();
    while (signal_pending()) {
        if (me.traced) ptrace_stop();
        int n = fsig(me.pending.load());
        if (!n) return;
        me.pending.fetch_and(~(1u << (n - 1)));
        uint16_t h = P->sig[n];
        if (n == S_KIL) h = 0;
        if (h != 0) {
            if (h & 1) continue;                            // a traced process that was continued with an ignored signal
            if (n != S_INS && n != S_TRC) P->sig[n] = 0;
            sendsig(h, n);
            return;
        }
        uint16_t st = uint16_t(n);
        switch (n) {
        case S_QUIT: case S_INS: case S_TRC: case S_IOT: case S_EMT: case S_FPT: case S_BUS: case S_SEG: case S_SYS:
            if (write_core()) st += 0200;
        }
        guest_exit(st);
    }
}

static void tick() {
    P->budget = TICK_INSNS;
    P->utime++;
    if (P->prof.scale) {                                    // addupc()
        uint16_t off = uint16_t((P->cpu.pc - P->prof.off) & 0xFFFF) >> 1;
        int32_t prod = int32_t(int16_t(off)) * int32_t(int16_t(P->prof.scale >> 1));
        uint16_t i = uint16_t((uint16_t(prod >> 14) + 1) & ~1);
        if (int16_t(i) < int16_t(P->prof.size)) {
            uint16_t v;
            uint16_t a = uint16_t(P->prof.base + i);
            if (gword(a, v)) sword(a, uint16_t(v + 1));
            else P->prof.scale = 0;
        }
    }
}

static bool fp_fetch(void*, uint16_t a, uint16_t& w) {
    if (!gfetch(a, w)) w = 0;
    return true;
}
static bool fp_rd(void*, uint16_t a, uint8_t* b, unsigned n) { return gread(a, b, n); }
static bool fp_wr(void*, uint16_t a, const uint8_t* b, unsigned n) { return gwrite(a, b, n); }

static void epa() {
    Z8000& c = P->cpu;
    fp::Env env;
    env.st = &P->fps;
    for (int i = 0; i < 16; i++) env.regs[i] = c.r(i);
    env.fcw = c.fcw;
    env.fetch = fp_fetch;
    env.rd = fp_rd;
    env.wr = fp_wr;
    uint16_t ip = c.pc;
    unsigned len;
    int sig = fp::execute(env, ip, len);
    c.pc = uint16_t(ip + len);
    if (sig == 0) {
        for (int i = 0; i < 16; i++) c.setR(i, env.regs[i]);
        c.fcw = env.fcw;
    } else {
        psignal(sig);
    }
    check_warn();
}

// everything that interrupts the straight line of instructions
static void service() {
    attention = 0;
    Z8000& c = P->cpu;
    if (c.inRepeat()) {                                     // finish the repeated instruction first
        attention = 1;
        return;
    }
    if (P->exc) {
        Z8kException k = Z8kException(P->exc - 1);
        P->exc = 0;
        c.fcw = P->excinfo.oldFcw;
        c.pc = P->excinfo.savedPc;
        c.pcSeg = 0;
        P->ident = P->excinfo.id;
        if (k == Z8kException::Privileged)
            psignal(P->ident == 0x7C06 ? S_TRC : P->ident == 0x7C04 ? S_EMT : P->ident == 0x7C05 ? S_IOT : S_INS);
        else
            psignal(S_INS);
    }
    if (P->segfault) {
        P->segfault = 0;
        psignal(S_SEG);
    }
    check_warn();
    handle_signals();
}

void run() {
    Z8000& c = P->cpu;
    for (;;) {
        if (__builtin_expect(attention != 0, 0)) service();
        if (__builtin_expect(--P->budget == 0, 0)) {
            P->steps += TICK_INSNS;
            if (opt.max_steps && P->steps >= opt.max_steps) {
                fprintf(stderr, "m8krun: step limit of %llu instructions reached (%s, pc %04x)\n", opt.max_steps,
                        P->exname.c_str(), c.pc);
                shm->failed = 1;
                guest_exit(S_KIL);
            }
            if (__builtin_expect(P->single_step, 0)) {
                P->single_step = false;
                P->budget = TICK_INSNS;
                psignal(S_TRC);
            } else {
                tick();
            }
            if (attention) continue;
        }
        if (__builtin_expect(c.inRepeat(), 0)) {
            c.step();
            continue;
        }
        const Page& pg = P->img.I[c.pc >> 12];
        if (__builtin_expect(!pg.p, 0)) {
            psignal(S_SEG);
            P->segfault = 0;
            handle_signals();
            if (P->img.I[c.pc >> 12].p) continue;
            guest_exit(S_SEG);                              // the handler lies outside the program
        }
        unsigned o = c.pc & 0x0FFE;
        unsigned hi = pg.p[o];
        if (__builtin_expect(hi == 0x7F, 0)) {              // sc
            unsigned n = pg.p[o + 1];
            P->ident = uint16_t(0x7F00 | n);
            c.pc = uint16_t(c.pc + 2);
            syscall_entry(n);
            check_warn();
            attention = 0;
            handle_signals();
            continue;
        }
        if (__builtin_expect((hi & 0x0E) == 0x0E && (hi & 0x30) == 0 && hi < 0x90, 0) &&
            (hi == 0x0E || hi == 0x0F || hi == 0x4E || hi == 0x4F || hi == 0x8E || hi == 0x8F)) {
            P->ident = uint16_t(hi << 8 | pg.p[o + 1]);
            epa();
            continue;
        }
        c.step();
    }
}
