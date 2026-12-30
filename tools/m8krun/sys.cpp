// The system calls of mutos-plus/kernel/conf/sysent.c.  Arguments in r0..r3, results in r4 (rr4), errors set the carry flag
// and return the V7 error number in r4.
#include "m8krun.h"

#include <algorithm>
#include <cerrno>
#include <cstring>
#include <ctime>
#include <fcntl.h>
#include <poll.h>
#include <set>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

int v7errno(int e) {
    if (e >= 1 && e <= 34) return e;        // the numbers of Linux are those of V7 up to ERANGE
    switch (e) {
    case ENOTEMPTY: return V_EEXIST;
    case ENAMETOOLONG: case ELOOP: return V_ENOENT;
    case EDQUOT: return V_ENOSPC;
    default: return V_EIO;
    }
}

namespace {

struct Ret {
    int err = 0;
    int n = 0;                              // registers set: 0, 1 (r4) or 2 (r4, r5)
    uint16_t v4 = 0, v5 = 0;
    void one(uint16_t a) { n = 1; v4 = a; }
    void two(uint16_t a, uint16_t b) { n = 2; v4 = a; v5 = b; }
    void lng(uint32_t v) { two(uint16_t(v >> 16), uint16_t(v)); }
};

constexpr uint16_t IFMT = 0170000, IFDIR = 0040000, IFREG = 0100000;

bool suser(Ret& r) {
    if (P->euid == 0) return true;
    r.err = V_EPERM;
    return false;
}

int fetch_string(uint16_t a, std::string& s) {
    s.clear();
    for (;;) {
        uint8_t c;
        if (!gread(a++, &c, 1)) return V_EFAULT;
        if (!c) return 0;
        s += char(c);
        if (s.size() > 8192) return V_E2BIG;
    }
}

fs::Node namei(uint16_t a, fs::Lookup how, Ret& r, std::string* name = nullptr) {
    std::string s;
    fs::Node n;
    if ((r.err = fetch_string(a, s))) return n;
    if (name) *name = s;
    n = fs::resolve(s, P->cwd, P->root, how);
    r.err = n.error;
    return n;
}

int move_high(int h) {
    if (h < 0) return h;
    int x = fcntl(h, F_DUPFD_CLOEXEC, 100);
    close(h);
    return x;
}

Fd* getf(uint16_t n, Ret& r) {
    if (n < NOFILE && P->fd[n].h >= 0) return &P->fd[n];
    r.err = V_EBADF;
    return nullptr;
}

int ufalloc(Ret& r) {
    for (int i = 0; i < NOFILE; i++)
        if (P->fd[i].h < 0) return i;
    r.err = V_EMFILE;
    return -1;
}

bool text_busy(const struct stat& st) {
    for (auto& e : shm->proc)
        if (e.used && !e.xstat_set && e.text_ino == uint64_t(st.st_ino) && e.text_dev == uint64_t(st.st_dev)) return true;
    return false;
}

bool allowed(const fs::Stat& st, uint16_t uid, uint16_t gid, unsigned bit) {
    if (uid == 0) return true;
    unsigned m = bit;
    if (uid != st.uid) {
        m >>= 3;
        if (gid != st.gid) m >>= 3;
    }
    return (st.mode & m) != 0;
}

// the guest mode of a host object; bits the host file must not get (set-id) or must keep (owner rw) live in the table
void set_mode(const std::string& host, unsigned mode, bool isdir) {
    mode &= 07777;
    unsigned keep = isdir ? 0700 : 0600;
    if (chmod(host.c_str(), (mode & 0777) | keep)) return;
    struct stat st;
    if (stat(host.c_str(), &st)) return;
    InoEnt* e = fs::ino_ent(uint64_t(st.st_dev), uint64_t(st.st_ino));
    e->mode = uint16_t(mode);
    e->has_mode = mode != (st.st_mode & 0777);
}

void new_inode(const std::string& host, unsigned mode, bool isdir) {
    struct stat st;
    if (stat(host.c_str(), &st)) return;
    InoEnt* e = fs::ino_ent(uint64_t(st.st_dev), uint64_t(st.st_ino));
    e->uid = P->euid;
    e->gid = P->egid;
    e->has_mode = 0;
    set_mode(host, mode, isdir);
}

int dir_fd(const fs::Path& p) {
    int h = move_high(memfd_create("v7dir", 0));
    std::string d = fs::dir_bytes(p);
    if (h >= 0 && pwrite(h, d.data(), d.size(), 0) != ssize_t(d.size())) {
        close(h);
        return -1;
    }
    return h;
}

// the directory is read from its start: take the current contents
void dir_refresh(Fd& f) {
    if (lseek(f.h, 0, SEEK_CUR) != 0) return;
    std::string d = fs::dir_bytes(f.path);
    if (ftruncate(f.h, 0) == 0 && pwrite(f.h, d.data(), d.size(), 0) != ssize_t(d.size())) return;
}

// open the resolved object with f_flag `rw` (1 read, 2 write)
void open_node(const fs::Node& n, int rw, bool trunc, Ret& r) {
    int fd = ufalloc(r);
    if (fd < 0) return;
    Fd f;
    f.path = n.path;
    int flags = rw == 1 ? O_RDONLY : rw == 2 ? O_WRONLY : O_RDWR;
    const fs::Elem& e = n.elem();
    int h = -1;
    if (e.kind == fs::DEV) {
        if (e.name == "null") {
            h = open("/dev/null", flags);
            f.kind = FD_NULL;
        } else {
            h = open("/dev/tty", flags | O_NOCTTY);
            f.kind = FD_TTY;
            if (h < 0 && e.name == "console") {
                h = dup(2);
                f.kind = isatty(h) ? FD_TTY : FD_CHAR;
            }
            if (h < 0) errno = ENXIO;
        }
    } else if (fs::is_dir(n.path)) {
        if (rw & 2) {
            r.err = V_EISDIR;
            return;
        }
        h = dir_fd(n.path);
        f.kind = FD_DIR;
    } else {
        struct stat st;
        if (lstat(e.host.c_str(), &st)) {
            r.err = v7errno(errno);
            return;
        }
        if (!S_ISREG(st.st_mode)) {
            r.err = V_ENXIO;
            return;
        }
        if ((rw & 2) && text_busy(st)) {
            r.err = V_ETXTBSY;
            return;
        }
        h = open(e.host.c_str(), flags | O_NOFOLLOW | (trunc ? O_TRUNC : 0));
        f.kind = FD_FILE;
    }
    if (h < 0) {
        r.err = v7errno(errno);
        return;
    }
    f.h = h >= 100 ? h : move_high(h);
    if (rw == 0) {                          // open(f, 3): a descriptor that can neither read nor write
        close(f.h);
        f.h = move_high(open("/dev/null", O_PATH));
    }
    P->fd[fd] = f;
    r.one(uint16_t(fd));
}

void do_open(uint16_t name, unsigned mode, Ret& r) {
    fs::Node n = namei(name, fs::LOOKUP, r);
    if (r.err) return;
    int rw = int((mode + 1) & 3);
    fs::Stat st;
    if (!fs::stat_path(n.path, st)) {
        r.err = V_ENOENT;
        return;
    }
    if (((rw & 1) && !allowed(st, P->euid, P->egid, 0400)) || ((rw & 2) && !allowed(st, P->euid, P->egid, 0200))) {
        r.err = V_EACCES;
        return;
    }
    open_node(n, rw, false, r);
}

void do_creat(uint16_t name, unsigned mode, Ret& r) {
    fs::Node n = namei(name, fs::CREATE, r);
    if (r.err) return;
    if (n.exists) {
        fs::Stat st;
        fs::stat_path(n.path, st);
        if (!allowed(st, P->euid, P->egid, 0200)) {
            r.err = V_EACCES;
            return;
        }
        open_node(n, 2, n.elem().kind == fs::HOST, r);
        return;
    }
    int fd = ufalloc(r);
    if (fd < 0) return;
    std::string host = n.host_new();
    int h = open(host.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
    if (h < 0) {
        r.err = v7errno(errno);
        return;
    }
    new_inode(host, (mode & 06777) & ~P->cmask, false);
    Fd f;
    f.h = move_high(h);
    f.kind = FD_FILE;
    f.path = n.path;
    fs::Elem e = n.elem();
    e.name = n.name;
    e.host = host;
    f.path.push_back(e);
    P->fd[fd] = f;
    r.one(uint16_t(fd));
}

// wait until `h` is ready; a guest signal ends the wait with EINTR
int block_for(int h, short events) {
    sigset_t old;
    block_signals(&old);
    int err = 0;
    for (;;) {
        if (signal_pending()) {
            err = V_EINTR;
            break;
        }
        struct pollfd pf = {h, events, 0};
        int n = ppoll(&pf, 1, nullptr, &old);
        if (n > 0 || (n < 0 && errno != EINTR)) break;
    }
    sigprocmask(SIG_SETMASK, &old, nullptr);
    return err;
}

void do_read(Fd& f, uint16_t buf, unsigned count, Ret& r) {
    static uint8_t tmp[65536];
    if (f.kind == FD_DIR) dir_refresh(f);
    ssize_t n;
    for (;;) {
        if (f.kind == FD_PIPE || f.kind == FD_TTY || f.kind == FD_CHAR)
            if ((r.err = block_for(f.h, POLLIN))) return;
        n = read(f.h, tmp, count);
        if (n >= 0) break;
        if (errno != EINTR && errno != EAGAIN) {
            r.err = v7errno(errno);
            return;
        }
        if (signal_pending()) {
            r.err = V_EINTR;
            return;
        }
    }
    if (n > 0 && !gwrite(buf, tmp, unsigned(n))) r.err = V_EFAULT;
    else r.one(uint16_t(n));
}

void do_write(Fd& f, uint16_t buf, unsigned count, Ret& r) {
    static uint8_t tmp[65536];
    if (!gread(buf, tmp, count)) {
        r.err = V_EFAULT;
        return;
    }
    unsigned done = 0;
    while (done < count) {
        unsigned chunk = count - done;
        if (f.kind == FD_PIPE) {
            chunk = std::min(chunk, 4096u);
            if ((r.err = block_for(f.h, POLLOUT))) return;
        }
        ssize_t n = write(f.h, tmp + done, chunk);
        if (n < 0) {
            if (errno == EINTR || errno == EAGAIN) {
                if (signal_pending()) {
                    r.err = V_EINTR;
                    return;
                }
                continue;
            }
            if (errno == EPIPE) psignal(S_PIPE);
            r.err = v7errno(errno);
            return;
        }
        done += unsigned(n);
    }
    r.one(uint16_t(done));
}

bool guest_stat(const Fd& f, fs::Stat& st) {
    struct stat h;
    if (fstat(f.h, &h)) return false;
    switch (f.kind) {
    case FD_DIR:
        return fs::stat_path(f.path, st);
    case FD_TTY: case FD_CHAR:
        st = fs::Stat();
        st.ino = 3;
        st.mode = 020000 | 0622;
        return true;
    case FD_NULL:
        st = fs::Stat();
        st.ino = 5;
        st.mode = 020000 | 0666;
        st.rdev = 0x202;
        return true;
    case FD_PIPE: {
        fs::host_stat_to_guest(h, st, 0x100);
        st.mode = IFREG;
        st.nlink = 0;
        int n = 0;
        ioctl(f.h, FIONREAD, &n);
        st.size = uint32_t(n);
        return true;
    }
    default:
        fs::host_stat_to_guest(h, st, f.path.empty() ? 0x101 : f.path.back().dev);
        return true;
    }
}

void put_stat(const fs::Stat& s, uint16_t addr, Ret& r) {
    uint8_t b[30];
    auto w = [&](int o, uint16_t v) { b[o] = uint8_t(v >> 8); b[o + 1] = uint8_t(v); };
    auto l = [&](int o, uint32_t v) { w(o, uint16_t(v >> 16)); w(o + 2, uint16_t(v)); };
    w(0, s.dev); w(2, s.ino); w(4, s.mode); w(6, s.nlink); w(8, s.uid); w(10, s.gid); w(12, s.rdev);
    l(14, s.size); l(18, s.atime); l(22, s.mtime); l(26, s.ctime);
    if (!gwrite(addr, b, sizeof b)) r.err = V_EFAULT;
}

void do_seek(Fd& f, int32_t off, unsigned base, Ret& r) {
    if (f.kind == FD_PIPE) {
        r.err = V_ESPIPE;
        return;
    }
    if (f.kind != FD_FILE && f.kind != FD_DIR) {
        r.lng(uint32_t(off));
        return;
    }
    if (f.kind == FD_DIR) dir_refresh(f);
    if (base == 1) off = int32_t(uint32_t(off) + uint32_t(lseek(f.h, 0, SEEK_CUR)));
    else if (base == 2) {
        struct stat st;
        fstat(f.h, &st);
        off = int32_t(uint32_t(off) + uint32_t(st.st_size));
    }
    if (off < 0) {
        r.err = V_EINVAL;
        off = 0;
    }
    if (lseek(f.h, off, SEEK_SET) < 0) r.err = v7errno(errno);
    else r.lng(uint32_t(off));
}

// ------------------------------------------------------------------------------------------------------- processes
void do_fork(Ret& r) {
    ProcEnt& me = P->me();
    int slot = -1, used = 0;
    uint16_t pid = 0;
    {
        Lock l;
        for (int i = 0; i < NPROC_TAB; i++)
            if (shm->proc[i].used) used++;
            else if (slot < 0) slot = i;
        if (slot >= 0 && used < NPROC_TREE) {
            bool taken = true;
            while (taken) {
                if (++shm->mpid >= 30000) shm->mpid = 2;
                pid = shm->mpid;
                taken = false;
                for (auto& e : shm->proc) taken = taken || (e.used && e.pid == pid);
            }
            ProcEnt& e = shm->proc[slot];
            e.used = 1;
            e.hostpid = 0;
            e.pid = pid;
            e.ppid = me.pid;
            e.pending = 0;
            e.xstat_set = 0;
            e.utime = e.stime = 0;
            e.text_dev = me.text_dev;
            e.text_ino = me.text_ino;
            e.traced = 0;
            e.waited = 0;
            e.ip_req = 0;
        } else {
            slot = -1;
        }
    }
    if (slot < 0) {
        r.err = V_EAGAIN;
        P->cpu.pc = uint16_t(P->cpu.pc + 2);
        return;
    }
    fflush(nullptr);
    sigset_t old;
    block_signals(&old);
    pid_t h = fork();
    if (h == 0) {                           // child: resumes behind the sc with the pid of the parent
        lifeline();
        uint16_t parent = me.pid;
        P->slot = slot;
        P->me().hostpid = getpid();
        P->utime = P->cutime = P->cstime = 0;
        P->start_time = uint32_t(time(nullptr));
        alarm(0);
        attention = 1;
        sigprocmask(SIG_SETMASK, &old, nullptr);
        r.one(parent);
        return;
    }
    sigprocmask(SIG_SETMASK, &old, nullptr);
    P->cpu.pc = uint16_t(P->cpu.pc + 2);    // the parent skips the jump of the stub
    if (h < 0) {
        shm->proc[slot].used = 0;
        r.err = V_EAGAIN;
        return;
    }
    shm->proc[slot].hostpid = h;
    r.one(pid);
}

void do_wait(Ret& r) {
    ProcEnt& me = P->me();
    sigset_t old;
    block_signals(&old);
    for (;;) {
        int status = 0;
        pid_t h = waitpid(-1, &status, WNOHANG);
        if (h > 0) {
            Lock l;
            ProcEnt* e = nullptr;
            for (auto& x : shm->proc)
                if (x.used && x.hostpid == h) e = &x;
            if (!e) continue;
            uint16_t st = e->xstat_set ? e->xstat : uint16_t(S_KIL);
            r.two(e->pid, st);
            P->cutime += e->utime;
            P->cstime += e->stime;
            e->used = 0;
            break;
        }
        bool stopped = false;
        for (auto& x : shm->proc)
            if (x.used == 2 && x.ppid == me.pid && !x.waited) {
                x.waited = 1;
                r.two(x.pid, uint16_t(x.stopsig << 8 | 0177));
                stopped = true;
                break;
            }
        if (stopped) break;
        if (h < 0 && errno == ECHILD) {
            r.err = V_ECHILD;
            break;
        }
        if (signal_pending()) {
            r.err = V_EINTR;
            break;
        }
        sigsuspend(&old);
    }
    sigprocmask(SIG_SETMASK, &old, nullptr);
}

void do_pause(Ret& r) {
    sigset_t old;
    block_signals(&old);
    while (!signal_pending()) sigsuspend(&old);
    sigprocmask(SIG_SETMASK, &old, nullptr);
    r.err = V_EINTR;
}

void do_kill(uint16_t pid, int sig, Ret& r) {
    bool all = pid == 0 || (pid == 0xFFFF && P->euid == 0);
    int found = 0;
    for (int i = 0; i < NPROC_TAB; i++) {
        ProcEnt& e = shm->proc[i];
        if (!e.used || (!all && e.pid != pid)) continue;
        found++;
        if (!e.xstat_set) post_signal(i, sig);
    }
    if (!found) r.err = V_ESRCH;
}

int fetch_vector(uint16_t va, std::vector<std::string>& out, size_t& total) {
    if (!va) return 0;
    for (;;) {
        uint16_t p;
        if (!gword(va, p)) return V_EFAULT;
        va = uint16_t(va + 2);
        if (!p) return 0;
        if (p == 0xFFFF) return V_EFAULT;
        std::string s;
        int e = fetch_string(p, s);
        if (e) return e;
        total += s.size() + 1;
        if (total >= NCARGS) return V_E2BIG;
        out.push_back(s);
    }
}

// true: the image was replaced
bool do_execv(uint16_t name, uint16_t argv, uint16_t envp, Ret& r) {
    std::string path;
    if ((r.err = fetch_string(name, path))) return false;
    std::vector<std::string> args, env;
    size_t total = 0;
    if (argv) {
        if ((r.err = fetch_vector(argv, args, total))) return false;
        if ((r.err = fetch_vector(envp, env, total))) return false;
    }
    r.err = do_exec(path, args, env);
    return r.err == 0;
}

void do_break(uint16_t a, Ret& r) {
    Image& im = P->img;
    unsigned db = im.db;
    unsigned sp = P->cpu.r(15);
    if (a > ((db + im.udsize) << 8) && a > uint16_t(sp - 0x200)) {
        r.err = V_ENOMEM;
        return;
    }
    int n = int((unsigned(a) + 255) >> 8) - int(db);
    if (n < 0) n = 0;
    int d = n - int(im.udsize);
    if (im.dsize != 256 - db || im.ssize != 0) {
        unsigned pg = (unsigned(n) + 15) & ~15u;
        unsigned old = im.dsize;
        if (im.ssize && db + pg + im.ssize + 16 > 256) {
            im.dsize = 256 - db;
            im.ssize = 0;
        } else {
            im.dsize = pg;
        }
        if (im.dsize < old)                 // released pages come back cleared
            memset(&im.data[(db + im.dsize) << 8], 0, size_t(old - im.dsize) << 8);
    }
    if (d > 0) memset(&im.data[(db + im.udsize) << 8], 0, size_t(d) << 8);
    im.udsize = unsigned(n);
    image_map(im, opt.em256);
}

// ------------------------------------------------------------------------------------------------------- ptrace
void do_ptrace(uint16_t req, uint16_t pid, uint16_t addr, uint16_t data, Ret& r) {
    if (int16_t(req) <= 0) {
        P->me().traced = 1;
        return;
    }
    ProcEnt* c = nullptr;
    for (auto& e : shm->proc)
        if (e.used == 2 && e.pid == pid && e.ppid == P->me().pid) c = &e;
    if (!c) {
        r.err = V_ESRCH;
        return;
    }
    c->ip_addr = addr;
    c->ip_data = data;
    c->waited = 0;
    c->ip_req = req;
    kill(c->hostpid, SIGUSR1);
    while (c->ip_req.load() > 0) {
        if (c->xstat_set || kill(c->hostpid, 0)) break;
        if (req == 7 || req == 9 || req == 8) usleep(100);
        else usleep(50);
    }
    if (c->ip_req.load() < 0) {
        r.err = V_EIO;
        c->ip_req = 0;
    }
    r.one(c->ip_data);
}

// ------------------------------------------------------------------------------------------------------- trace
const char* const NAMES[64] = {
    "sigret", "exit", "fork", "read", "write", "open", "close", "wait", "creat", "link", "unlink", "exec", "chdir", "time",
    "mknod", "chmod", "chown", "break", "stat", "seek", "getpid", "mount", "umount", "setuid", "getuid", "stime", "ptrace",
    "alarm", "fstat", "pause", "utime", "nosys31", "nosys32", "access", "nice", "ftime", "sync", "kill", "switch", "setpgrp",
    "nosys40", "dup", "pipe", "times", "profil", "nosys45", "setgid", "getgid", "signal", "nosys49", "nosys50", "nosys51",
    "nosys52", "nosys53", "ioctl", "nosys55", "nosys56", "nosys57", "nosys58", "exece", "umask", "chroot", "nosys62",
    "nosys63"};

std::string trace_head(unsigned n, const uint16_t a[4]) {
    char buf[256];
    std::string s;
    bool path = n == 5 || n == 8 || n == 9 || n == 10 || n == 11 || n == 12 || n == 14 || n == 15 || n == 16 || n == 18 ||
                n == 33 || n == 30 || n == 59 || n == 61;
    if (path && fetch_string(a[0], s) == 0) s = " \"" + s + "\"";
    else s.clear();
    if (n == 9) {
        std::string t;
        if (fetch_string(a[1], t) == 0) s += " \"" + t + "\"";
    }
    snprintf(buf, sizeof buf, "%u %s(%04x,%04x,%04x,%04x)%s", P->me().pid, NAMES[n], a[0], a[1], a[2], a[3], s.c_str());
    return buf;
}

}  // namespace

void close_all() {
    for (auto& f : P->fd)
        if (f.h >= 0) {
            close(f.h);
            f = Fd();
        }
}

void fd_init_std() {
    for (int i = 0; i < 3; i++) {
        struct stat st;
        if (fstat(i, &st)) continue;
        Fd f;
        f.h = fcntl(i, F_DUPFD_CLOEXEC, 100);
        if (isatty(i)) f.kind = FD_TTY;
        else if (S_ISFIFO(st.st_mode) || S_ISSOCK(st.st_mode)) f.kind = FD_PIPE;
        else if (S_ISCHR(st.st_mode)) f.kind = st.st_rdev == 0x103 ? FD_NULL : FD_CHAR;
        else f.kind = FD_FILE;
        P->fd[i] = f;
    }
}

// sig.c stop() and procxmt(): a traced process waits for the requests of its parent
void ptrace_stop() {
    ProcEnt& me = P->me();
    for (;;) {
        ProcEnt* parent = nullptr;
        for (auto& e : shm->proc)
            if (e.used && e.pid == me.ppid) parent = &e;
        int sig = 0;
        for (int i = 1; i < NSIG7 && !sig; i++)
            if (me.pending.load() & (1u << (i - 1))) sig = i;
        if (!parent || me.ppid == 1) guest_exit(uint16_t(sig));
        sigset_t old;
        block_signals(&old);
        me.stopsig = uint16_t(sig);
        me.waited = 0;
        me.used = 2;
        kill(parent->hostpid, SIGCHLD);
        while (me.ip_req.load() <= 0 && me.ppid != 1) {
            struct timespec ts = {0, 200000000};
            sigset_t open = old;
            ppoll(nullptr, 0, &ts, &open);
        }
        sigprocmask(SIG_SETMASK, &old, nullptr);
        if (me.ppid == 1) guest_exit(uint16_t(sig));
        me.used = 1;
        unsigned req = unsigned(me.ip_req.load());
        uint16_t a = me.ip_addr, v = me.ip_data;
        bool ok = true;
        switch (req) {
        case 1: case 2: {
            uint16_t w = 0;
            ok = req == 1 ? gfetch(a, w) : gword(a, w);
            me.ip_data = w;
            break;
        }
        case 3: {
            uint8_t u[1024];
            make_u(u);
            ok = a < 1024;
            if (ok) me.ip_data = uint16_t(u[a & ~1] << 8 | u[(a & ~1) + 1]);
            break;
        }
        case 4: {                           // the text of this process is its own copy
            const Page& pg = P->img.I[a >> 12];
            ok = pg.p != nullptr;
            if (ok) {
                pg.p[a & 0x0FFE] = uint8_t(v >> 8);
                pg.p[(a & 0x0FFE) + 1] = uint8_t(v);
            }
            break;
        }
        case 5:
            ok = sword(a, v);
            break;
        case 6:
            ok = u_write_allowed(a);
            if (ok) u_poke(a, v);
            break;
        case 7: case 9:
            if (int16_t(a) != 1) P->cpu.pc = a;
            me.pending = 0;
            if (v) psignal(v);
            if (req == 9) {                 // single step: SIGTRC behind one instruction
                P->single_step = true;
                P->budget = 2;
            }
            me.ip_req = 0;
            return;
        case 8:
            me.ip_req = 0;
            guest_exit(uint16_t(sig));
        default:
            ok = false;
        }
        me.ip_req = ok ? 0 : -1;
    }
}

// trap.c case 6+USER
void syscall_entry(unsigned code) {
    Z8000& c = P->cpu;
    if (!opt.em256 && code == 0x80) {       // switch the overlay (text.c ovsw)
        unsigned n = c.r(0);
        Image& im = P->img;
        if (!im.overlays || (n && (n > 15 || !im.ovpages[n]))) {
            psignal(S_SEG);
            return;
        }
        c.setR(0, uint16_t(im.curov));
        im.curov = n;
        image_map(im, false);
        return;
    }
    unsigned n = code & 077;
    c.fcw = uint16_t(c.fcw & ~Z8000::F_C);
    if (n == 0) {
        sigret();
        return;
    }
    uint16_t a[4] = {c.r(0), c.r(1), c.r(2), c.r(3)};
    Ret r;
    std::string head;
    if (opt.trace_fd >= 0) {
        head = trace_head(n, a);
        if (n == 1 || n == 11 || n == 59) dprintf(opt.trace_fd, "%s\n", head.c_str());
    }
    switch (n) {
    case 1:                                 // exit
        guest_exit(uint16_t((a[0] & 0377) << 8));
    case 2: do_fork(r); break;
    case 3: if (Fd* f = getf(a[0], r)) do_read(*f, a[1], a[2], r); break;
    case 4: if (Fd* f = getf(a[0], r)) do_write(*f, a[1], a[2], r); break;
    case 5: do_open(a[0], a[1], r); break;
    case 6:
        if (Fd* f = getf(a[0], r)) {
            close(f->h);
            *f = Fd();
        }
        break;
    case 7: do_wait(r); break;
    case 8: do_creat(a[0], a[1], r); break;
    case 9: {                               // link
        std::string from, to;
        fs::Node src = namei(a[0], fs::LOOKUP, r, &from);
        if (r.err) break;
        bool isdir = fs::is_dir(src.path);
        if (isdir && !suser(r)) break;
        fs::Node dst = namei(a[1], fs::CREATE, r);
        if (r.err) break;
        if (dst.exists) {                   // mkdir links "." and ".." which the host directory already has
            if (!(isdir && (dst.last == "." || dst.last == ".."))) r.err = V_EEXIST;
            break;
        }
        if (src.elem().kind != fs::HOST || dst.elem().kind != fs::HOST || src.elem().dev != dst.elem().dev) {
            r.err = V_EXDEV;
            break;
        }
        if (isdir) {                        // mv of a directory: link + unlink becomes a rename
            if (fs::is_mount_point(src.path)) r.err = V_EBUSY;
            else if (rename(src.elem().host.c_str(), dst.host_new().c_str())) r.err = v7errno(errno);
            else P->moved.insert(from);
        } else if (link(src.elem().host.c_str(), dst.host_new().c_str())) {
            r.err = v7errno(errno);
        }
        break;
    }
    case 10: {                              // unlink
        std::string name;
        fs::Node x = namei(a[0], fs::REMOVE, r, &name);
        if (r.err == V_ENOENT && P->moved.count(name)) {
            P->moved.erase(name);
            r.err = 0;
            break;
        }
        if (r.err) break;
        bool isdir = fs::is_dir(x.path);
        if (isdir && !suser(r)) break;
        if (x.last == "." || x.last == "..") break;     // rmdir: the host directory keeps them until it is removed
        if (x.elem().kind != fs::HOST) {
            r.err = V_EROFS;
            break;
        }
        if (fs::is_mount_point(x.path)) {
            r.err = V_EBUSY;
            break;
        }
        struct stat st;
        if (!isdir && lstat(x.elem().host.c_str(), &st) == 0 && st.st_nlink == 1 && text_busy(st)) {
            r.err = V_ETXTBSY;
            break;
        }
        if (isdir ? rmdir(x.elem().host.c_str()) : unlink(x.elem().host.c_str())) r.err = v7errno(errno);
        break;
    }
    case 11: if (do_execv(a[0], a[1], 0, r)) return; break;
    case 59: if (do_execv(a[0], a[1], a[2], r)) return; break;
    case 12: case 61: {                     // chdir, chroot
        if (n == 61 && !suser(r)) break;
        fs::Node x = namei(a[0], fs::LOOKUP, r);
        if (r.err) break;
        fs::Stat st;
        if (!fs::is_dir(x.path)) r.err = V_ENOTDIR;
        else if (!fs::stat_path(x.path, st) || !allowed(st, P->euid, P->egid, 0100)) r.err = V_EACCES;
        else (n == 12 ? P->cwd : P->root) = x.path;
        break;
    }
    case 13:                                // time
        r.lng(opt.have_time ? uint32_t(opt.fixed_time) : uint32_t(time(nullptr)));
        break;
    case 14: {                              // mknod
        if (!suser(r)) break;
        fs::Node x = namei(a[0], fs::CREATE, r);
        if (r.err) break;
        if (x.exists) {
            r.err = V_EEXIST;
            break;
        }
        unsigned type = a[1] & IFMT;
        std::string host = x.host_new();
        if (type == IFDIR) {
            if (mkdir(host.c_str(), 0700)) r.err = v7errno(errno);
            else new_inode(host, (a[1] & 07777) & ~P->cmask, true);
        } else if (type == 0 || type == IFREG) {
            int h = open(host.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600);
            if (h < 0) r.err = v7errno(errno);
            else {
                close(h);
                new_inode(host, (a[1] & 07777) & ~P->cmask, false);
            }
        } else {
            r.err = V_EPERM;                // no device nodes on the host
        }
        break;
    }
    case 15: case 16: case 30: {            // chmod, chown, utime
        if (n == 16 && !suser(r)) break;
        fs::Node x = namei(a[0], fs::LOOKUP, r);
        if (r.err) break;
        fs::Stat st;
        fs::stat_path(x.path, st);
        if (P->euid != st.uid && !suser(r)) break;
        if (x.elem().kind != fs::HOST) {
            r.err = V_EROFS;
            break;
        }
        struct stat h;
        if (stat(x.elem().host.c_str(), &h)) {
            r.err = v7errno(errno);
            break;
        }
        if (n == 15) {
            unsigned mode = a[1] & 07777;
            if (P->euid) mode &= ~01000u;
            set_mode(x.elem().host, mode, S_ISDIR(h.st_mode));
        } else if (n == 16) {
            InoEnt* e = fs::ino_ent(uint64_t(h.st_dev), uint64_t(h.st_ino));
            e->uid = a[1];
            e->gid = a[2];
        } else {
            uint8_t b[8];
            if (!gread(a[1], b, 8)) {
                r.err = V_EFAULT;
                break;
            }
            struct timespec ts[2] = {};
            for (int i = 0; i < 2; i++)
                ts[i].tv_sec = int32_t(uint32_t(b[4 * i]) << 24 | b[4 * i + 1] << 16 | b[4 * i + 2] << 8 | b[4 * i + 3]);
            if (utimensat(AT_FDCWD, x.elem().host.c_str(), ts, 0)) r.err = v7errno(errno);
        }
        break;
    }
    case 17: do_break(a[0], r); break;
    case 18: {                              // stat
        fs::Node x = namei(a[0], fs::LOOKUP, r);
        if (r.err) break;
        fs::Stat st;
        if (!fs::stat_path(x.path, st)) r.err = V_ENOENT;
        else put_stat(st, a[1], r);
        break;
    }
    case 28:                                // fstat
        if (Fd* f = getf(a[0], r)) {
            fs::Stat st;
            if (!guest_stat(*f, st)) r.err = V_EBADF;
            else put_stat(st, a[1], r);
        }
        break;
    case 19: if (Fd* f = getf(a[0], r)) do_seek(*f, int32_t(uint32_t(a[1]) << 16 | a[2]), a[3], r); break;
    case 20: r.two(P->me().pid, P->me().ppid); break;
    case 21: case 22: {                     // mount, umount: there are no block devices
        fs::Node x = namei(a[0], fs::LOOKUP, r);
        // getmdev(): not a block device; a file or directory also gets ENXIO from the major number in its block list
        fs::Stat st;
        if (!r.err) r.err = fs::stat_path(x.path, st) && (st.mode & IFMT) == 020000 ? V_ENOTBLK : V_ENXIO;
        break;
    }
    case 23:                                // setuid
        if (P->uid == a[0] || suser(r)) P->uid = P->euid = a[0];
        break;
    case 24: r.two(P->uid, P->euid); break;
    case 25: r.err = V_EPERM; break;        // stime: the clock of the host is not set
    case 26: do_ptrace(a[0], a[1], a[2], a[3], r); break;
    case 27: r.one(uint16_t(alarm(a[0]))); break;
    case 29: do_pause(r); break;
    case 33: {                              // access
        fs::Node x = namei(a[0], fs::LOOKUP, r);
        if (r.err) break;
        fs::Stat st;
        fs::stat_path(x.path, st);
        for (unsigned bit : {4u, 2u, 1u})
            if ((a[1] & bit) && !allowed(st, P->uid, P->gid, bit << 6)) r.err = V_EACCES;
        break;
    }
    case 34: {                              // nice
        int inc = int16_t(a[0]);
        if (inc < 0 && P->euid) inc = 0;
        errno = 0;
        if (inc > 0 && nice(inc) == -1 && errno) errno = 0;
        break;
    }
    case 35: {                              // ftime
        struct timespec ts;
        clock_gettime(CLOCK_REALTIME, &ts);
        uint32_t t = opt.have_time ? uint32_t(opt.fixed_time) : uint32_t(ts.tv_sec);
        unsigned ms = opt.have_time ? 0 : unsigned(ts.tv_nsec / 20000000) * 20;
        uint8_t b[10] = {uint8_t(t >> 24), uint8_t(t >> 16), uint8_t(t >> 8), uint8_t(t), uint8_t(ms >> 8), uint8_t(ms),
                         0, 0, 0, 0};
        if (!gwrite(a[0], b, sizeof b)) r.err = V_EFAULT;
        break;
    }
    case 36: break;                         // sync: the host writes back itself
    case 37: do_kill(a[0], int16_t(a[1]), r); break;
    case 38: case 39: break;                // nullsys
    case 41: {                              // dup, dup2
        uint16_t fd = a[0] & 077;
        Fd* f = getf(fd, r);
        if (!f) break;
        int i;
        if (!(a[0] & 0100)) {
            if ((i = ufalloc(r)) < 0) break;
        } else {
            i = int16_t(a[1]);
            if (i < 0 || i >= NOFILE) {
                r.err = V_EBADF;
                break;
            }
        }
        if (i != fd) {
            if (P->fd[i].h >= 0) close(P->fd[i].h);
            P->fd[i] = *f;
            P->fd[i].h = fcntl(f->h, F_DUPFD_CLOEXEC, 100);
            P->fd[i].cloexec = false;
        }
        r.one(uint16_t(i));
        break;
    }
    case 42: {                              // pipe
        int rd = ufalloc(r);
        if (rd < 0) break;
        int wr = -1;
        for (int i = rd + 1; i < NOFILE; i++)
            if (P->fd[i].h < 0) {
                wr = i;
                break;
            }
        int h[2];
        if (wr < 0) r.err = V_EMFILE;
        else if (pipe(h)) r.err = v7errno(errno);
        else {
            fcntl(h[0], F_SETPIPE_SZ, 4096);
            P->fd[rd].h = move_high(h[0]);
            P->fd[wr].h = move_high(h[1]);
            P->fd[rd].kind = P->fd[wr].kind = FD_PIPE;
            r.two(uint16_t(rd), uint16_t(wr));
        }
        break;
    }
    case 43: {                              // times
        uint32_t t[4] = {P->utime, 0, P->cutime, P->cstime};
        uint8_t b[16];
        for (int i = 0; i < 4; i++)
            for (int k = 0; k < 4; k++) b[4 * i + k] = uint8_t(t[i] >> (24 - 8 * k));
        if (!gwrite(a[0], b, sizeof b)) r.err = V_EFAULT;
        break;
    }
    case 44: P->prof = {a[0], a[1], a[2], a[3]}; break;
    case 46:
        if (P->gid == a[0] || suser(r)) P->gid = P->egid = a[0];
        break;
    case 47: r.two(P->gid, P->egid); break;
    case 48: {                              // signal
        uint16_t s = a[0];
        if (s == 0 || s >= NSIG7 || s == S_KIL) {
            r.err = V_EINVAL;
            break;
        }
        r.one(P->sig[s]);
        P->sig[s] = a[1];
        P->me().pending.fetch_and(~(1u << (s - 1)));
        break;
    }
    case 54:                                // ioctl
        if (Fd* f = getf(a[0], r)) {
            if (a[1] == (('f' << 8) | 1)) f->cloexec = true;
            else if (a[1] == (('f' << 8) | 2)) f->cloexec = false;
            else if (f->kind == FD_TTY) r.err = tty_ioctl(f->h, a[1], a[2]);
            else if (f->kind == FD_NULL) r.err = V_ENODEV;
            else r.err = V_ENOTTY;
        }
        break;
    case 60:
        r.one(P->cmask);
        P->cmask = a[0] & 0777;
        break;
    default:                                // nosys
        r.err = V_EINVAL;
        break;
    }
    if (r.err) {
        c.setR(4, uint16_t(r.err));
        c.setR(5, 0);
        c.fcw = uint16_t(c.fcw | Z8000::F_C);
    } else {
        if (r.n > 0) c.setR(4, r.v4);
        if (r.n > 1) c.setR(5, r.v5);
    }
    if (opt.trace_fd >= 0) {
        if (r.err) dprintf(opt.trace_fd, "%s = error %d\n", head.c_str(), r.err);
        else dprintf(opt.trace_fd, "%s = %04x,%04x\n", head.c_str(), c.r(4), c.r(5));
    }
}
