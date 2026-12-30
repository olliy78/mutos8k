// m8krun: options, and the supervisor that plays the role of init: it starts the first guest process, adopts orphans,
// passes host signals on to the process tree and ends with the status of the first process.
#include "m8krun.h"

#include <cerrno>
#include <cstdarg>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <ftw.h>
#include <new>
#include <poll.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

Shared* shm;
Proc* P;
Options opt;

void die(const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    fputs("m8krun: ", stderr);
    vfprintf(stderr, fmt, ap);
    fputc('\n', stderr);
    va_end(ap);
    if (shm) shm->failed = 1;
    exit(125);
}

Lock::Lock() {
    if (pthread_mutex_lock(&shm->lock) == EOWNERDEAD) pthread_mutex_consistent(&shm->lock);
}
Lock::~Lock() { pthread_mutex_unlock(&shm->lock); }

namespace {

const char USAGE[] =
    "usage: m8krun [options] [--] PROGRAM [ARGUMENTS]\n"
    "Runs a MUTOS 8000 (Z8001, UNIX V7) program on the host.\n"
    "  -r DIR             host directory that is \"/\" of the guest (default: $M8KROOT, else an empty root)\n"
    "  -m GUEST=HOST      mount the host directory HOST at GUEST (may be repeated)\n"
    "  -e NAME=VALUE      add to the environment (default: HOME=/ PATH=:/bin:/usr/bin)\n"
    "  --clean-env        no default environment\n"
    "  --time SECONDS     the clock of the guest stands at SECONDS since 1970\n"
    "  --host-tmp         use /tmp and /usr/tmp of the root (default: private ones for this run)\n"
    "  --trace[=FILE]     log the system calls (default: stderr)\n"
    "  --max-steps N      stop a process after N instructions\n"
    "  --em256            memory model of the EM256 kernel (flat 64 KB, no E811/E831)\n"
    "  --help\n"
    "PROGRAM is looked up in the guest (/bin, /usr/bin when it has no \"/\"), then on the host.  The working directory of the\n"
    "host is the one of the guest (below /work when it lies in no mounted directory).  Exit status: that of the program,\n"
    "128+N when signal N ended it, 125 for errors of m8krun itself.\n";

volatile sig_atomic_t fwd_signal = 0, fwd_kill = 0;
int life[2] = {-1, -1};         // pipe whose writing end only the supervisor holds

void sup_handler(int n) {
    if (n == SIGALRM) fwd_kill = 1;
    else if (n != SIGCHLD) fwd_signal = n;
}

int guest_signal(int host) {
    switch (host) {
    case SIGHUP: return S_HUP;
    case SIGINT: return S_INT;
    case SIGQUIT: return S_QUIT;
    case SIGTERM: return S_TRM;
    case SIGALRM: return S_CLK;
    default: return 0;
    }
}

void guest_handler(int n) {
    int s = guest_signal(n);
    if (s) P->me().pending.fetch_or(1u << (s - 1));
    attention = 1;
}

void install(int n, void (*fn)(int)) {
    struct sigaction a = {};
    a.sa_handler = fn;
    sigemptyset(&a.sa_mask);
    sigaction(n, &a, nullptr);
}

bool ignored(int n) {
    struct sigaction a;
    return sigaction(n, nullptr, &a) == 0 && a.sa_handler == SIG_IGN;
}

int rm_one(const char* p, const struct stat*, int, struct FTW*) { return remove(p); }

std::string private_tmp;

void cleanup() {
    if (!private_tmp.empty()) nftw(private_tmp.c_str(), rm_one, 32, FTW_DEPTH | FTW_PHYS);
}

bool read_file(const std::string& path, std::vector<uint8_t>& out) {
    FILE* f = fopen(path.c_str(), "rb");
    if (!f) return false;
    uint8_t buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0 && out.size() < (4u << 20)) out.insert(out.end(), buf, buf + n);
    fclose(f);
    return true;
}

// load the first program: a file of the guest, else a file of the host
void load_first(const std::string& prog, const std::vector<std::string>& args, const std::vector<std::string>& env) {
    std::vector<std::string> tries;
    if (prog.find('/') != std::string::npos) tries = {prog};
    else tries = {"/bin/" + prog, "/usr/bin/" + prog};
    for (auto& t : tries) {
        fs::Node n = fs::resolve(t, P->cwd, P->root, fs::LOOKUP);
        if (n.error || fs::is_dir(n.path)) continue;
        int err = do_exec(t, args, env);
        if (err) die("%s: %s", t.c_str(), err == V_ENOEXEC ? "not a MUTOS program" : err == V_EACCES ? "not executable" :
                     err == V_ENOMEM ? "too big" : err == V_E2BIG ? "argument list too long" : "cannot be executed");
        return;
    }
    struct stat st;
    std::vector<uint8_t> file;
    if (stat(prog.c_str(), &st) || !S_ISREG(st.st_mode) || !read_file(prog, file)) die("%s: not found", prog.c_str());
    const char* slash = strrchr(prog.c_str(), '/');
    int err = load_program(file, st.st_dev, st.st_ino, false, args, env, slash ? slash + 1 : prog);
    if (err) die("%s: %s", prog.c_str(), err == V_ENOEXEC ? "not a MUTOS program" : err == V_ENOMEM ? "too big" :
                 "argument list too long");
}

void forward(int sig) {
    for (auto& e : shm->proc)
        if (e.used && !e.xstat_set && e.hostpid > 0) {
            e.pending.fetch_or(1u << (sig - 1));
            kill(e.hostpid, SIGUSR1);
        }
}

// The signals stay blocked except inside sigsuspend(): one that arrives at any other time (also before the loop is
// reached) is then delivered there and cannot be lost between the test of the flags and the wait.
int supervise(pid_t first, bool interactive) {
    int code = 125;
    sigset_t block, open;
    sigemptyset(&block);
    for (int n : {SIGHUP, SIGTERM, SIGALRM, SIGCHLD, SIGINT, SIGQUIT}) sigaddset(&block, n);
    sigprocmask(SIG_BLOCK, &block, nullptr);
    sigemptyset(&open);
    for (int n : {SIGHUP, SIGTERM, SIGALRM, SIGCHLD}) install(n, sup_handler);
    for (int n : {SIGINT, SIGQUIT})
        if (!ignored(n)) install(n, interactive ? SIG_IGN : sup_handler);
    for (;;) {
        int status = 0;
        pid_t h = waitpid(-1, &status, WNOHANG);
        if (h > 0) {
            Lock l;
            for (auto& e : shm->proc)
                if (e.used && e.hostpid == h) {
                    if (h == first) {
                        if (e.xstat_set) code = (e.xstat & 0177) ? 128 + (e.xstat & 0177) : e.xstat >> 8;
                        else {
                            fprintf(stderr, "m8krun: the guest process ended abnormally (host status %04x)\n", status);
                            shm->failed = 1;
                        }
                    }
                    e.used = 0;
                }
            continue;
        }
        if (h < 0 && errno == ECHILD) break;
        if (fwd_signal) {
            int s = guest_signal(fwd_signal);
            fwd_signal = 0;
            forward(s);
            alarm(2);                       // whoever is still there then is killed
        }
        if (fwd_kill) {
            fwd_kill = 0;
            forward(S_KIL);
            alarm(2);                       // again: a process forked meanwhile
        }
        sigsuspend(&open);
    }
    return shm->failed ? 125 : code;
}

}  // namespace

// The end of the supervisor, SIGKILL included, ends every guest process: the pipe loses its last writer and the kernel
// sends SIGIO (default action: end of the process).  Without it a program in a loop ran on for ever after the timeout of
// a caller.  PR_SET_PDEATHSIG would not do: it also fires when a guest parent ends before its child.  Each process needs
// an open file of its own, because the owner and O_ASYNC belong to that and not to the descriptor.
void lifeline() {
    if (life[1] >= 0) close(life[1]);
    life[1] = -1;
    char name[40];
    snprintf(name, sizeof name, "/proc/self/fd/%d", life[0]);
    int f = open(name, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    if (f < 0) return;                      // no /proc: as before
    close(life[0]);
    life[0] = f;
    sigset_t s;
    sigemptyset(&s);
    sigaddset(&s, SIGIO);
    signal(SIGIO, SIG_DFL);
    sigprocmask(SIG_UNBLOCK, &s, nullptr);
    fcntl(f, F_SETOWN, getpid());
    fcntl(f, F_SETFL, fcntl(f, F_GETFL) | O_ASYNC);
    struct pollfd q = {f, 0, 0};
    if (poll(&q, 1, 0) > 0 && (q.revents & POLLHUP)) raise(SIGKILL);    // it ended before the signal was armed
}

int main(int argc, char** argv) {
    int i = 1;
    if (const char* r = getenv("M8KROOT")) opt.root = r;
    auto value = [&](const char* o) -> const char* {
        if (i + 1 >= argc) die("%s needs a value", o);
        return argv[++i];
    };
    for (; i < argc; i++) {
        std::string a = argv[i];
        if (a == "--") {
            i++;
            break;
        }
        if (a.empty() || a[0] != '-') break;
        if (a == "-r") opt.root = value("-r");
        else if (a == "-m") {
            std::string m = value("-m");
            size_t eq = m.find('=');
            if (eq == std::string::npos || eq == 0 || m[0] != '/') die("-m /GUEST=HOSTDIR expected, not %s", m.c_str());
            opt.mounts.emplace_back(m.substr(0, eq), m.substr(eq + 1));
        } else if (a == "-e") opt.env.push_back(value("-e"));
        else if (a == "--clean-env") opt.clean_env = true;
        else if (a == "--time") {
            opt.have_time = true;
            opt.fixed_time = atol(value("--time"));
        } else if (a == "--host-tmp") opt.host_tmp = true;
        else if (a == "--em256") opt.em256 = true;
        else if (a == "--max-steps") opt.max_steps = strtoull(value("--max-steps"), nullptr, 0);
        else if (a == "--trace") opt.trace_fd = fcntl(2, F_DUPFD_CLOEXEC, 210);
        else if (a.compare(0, 8, "--trace=") == 0) {
            int h = open(a.c_str() + 8, O_WRONLY | O_CREAT | O_TRUNC | O_APPEND, 0666);
            if (h < 0) die("%s: %s", a.c_str() + 8, strerror(errno));
            opt.trace_fd = fcntl(h, F_DUPFD_CLOEXEC, 210);
            close(h);
        } else if (a == "--help" || a == "-h") {
            fputs(USAGE, stdout);
            return 0;
        } else die("unknown option %s (--help)", a.c_str());
    }
    if (i >= argc) {
        fputs(USAGE, stderr);
        return 125;
    }

    void* m = mmap(nullptr, sizeof(Shared), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (m == MAP_FAILED) die("out of memory");
    shm = static_cast<Shared*>(m);
    pthread_mutexattr_t ma;
    pthread_mutexattr_init(&ma);
    pthread_mutexattr_setpshared(&ma, PTHREAD_PROCESS_SHARED);
    pthread_mutexattr_setrobust(&ma, PTHREAD_MUTEX_ROBUST);
    pthread_mutex_init(&shm->lock, &ma);

    bool tmp_mounted = false;
    for (auto& mt : opt.mounts) tmp_mounted = tmp_mounted || mt.first == "/tmp";
    bool private_run = !opt.host_tmp && !tmp_mounted;
    if (private_run) {
        const char* base = getenv("TMPDIR");
        std::string t = std::string(base && *base ? base : "/tmp") + "/m8krun.XXXXXX";
        std::vector<char> buf(t.begin(), t.end());
        buf.push_back(0);
        if (!mkdtemp(buf.data())) die("%s: %s", t.c_str(), strerror(errno));
        private_tmp = buf.data();
        atexit(cleanup);
    }

    P = new Proc;
    fs::init(private_tmp);
    P->root = fs::global_root();
    P->cwd = fs::start_cwd();
    P->cmask = uint16_t(umask(0) & 0777);
    P->start_time = uint32_t(time(nullptr));
    cpu_init(*P);
    fd_init_std();
    tty_init();

    ProcEnt& first = shm->proc[0];
    first.used = 1;
    first.pid = private_run ? 10 : uint16_t(100 + getpid() % 29000);   // private /tmp: the same pids in every run
    first.ppid = 1;
    shm->mpid = first.pid;

    std::vector<std::string> args(argv + i, argv + argc), env;
    if (!opt.clean_env) env = {"HOME=/", "PATH=:/bin:/usr/bin"};
    for (auto& e : opt.env) {
        std::string name = e.substr(0, e.find('=') + 1);
        for (size_t k = 0; k < env.size(); k++)
            if (!name.empty() && env[k].compare(0, name.size(), name) == 0) env.erase(env.begin() + k--);
        env.push_back(e);
    }
    if (ignored(SIGINT)) P->sig[S_INT] = 1;
    if (ignored(SIGQUIT)) P->sig[S_QUIT] = 1;
    load_first(argv[i], args, env);

    signal(SIGPIPE, SIG_IGN);
    prctl(PR_SET_CHILD_SUBREAPER, 1);
    bool interactive = isatty(0) && tcgetpgrp(0) == getpgrp();
    sigset_t old;
    block_signals(&old);
    if (pipe2(life, O_CLOEXEC)) die("pipe: %s", strerror(errno));
    pid_t h = fork();
    if (h < 0) die("fork: %s", strerror(errno));
    if (h == 0) {
        lifeline();
        private_tmp.clear();
        P->me().hostpid = getpid();
        for (int n : {SIGUSR1, SIGCHLD, SIGALRM}) install(n, guest_handler);
        for (int n : {SIGHUP, SIGINT, SIGQUIT, SIGTERM})
            if (!ignored(n)) install(n, guest_handler);
        attention = 1;
        sigprocmask(SIG_SETMASK, &old, nullptr);
        run();
    }
    shm->proc[0].hostpid = h;
    int code = supervise(h, interactive);
    tty_restore();
    return code;
}
