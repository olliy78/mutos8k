// m8krun -- run MUTOS 8000 programs (Z8001, UNIX V7) directly on the host.  Plan 72.
// Common declarations.  The behaviour of reference is the mutos-plus kernel (mutos-plus/kernel/c), EM1024 form.
#pragma once
#include "core/primitives/z8000.h"
#include "fp.h"

#include <atomic>
#include <csignal>
#include <set>
#include <cstdint>
#include <cstdio>
#include <pthread.h>
#include <string>
#include <sys/stat.h>
#include <sys/types.h>
#include <vector>

// ---------------------------------------------------------------------------------------------------- V7 constants
enum V7Err {
    V_EPERM = 1, V_ENOENT, V_ESRCH, V_EINTR, V_EIO, V_ENXIO, V_E2BIG, V_ENOEXEC, V_EBADF, V_ECHILD, V_EAGAIN, V_ENOMEM,
    V_EACCES, V_EFAULT, V_ENOTBLK, V_EBUSY, V_EEXIST, V_EXDEV, V_ENODEV, V_ENOTDIR, V_EISDIR, V_EINVAL, V_ENFILE,
    V_EMFILE, V_ENOTTY, V_ETXTBSY, V_EFBIG, V_ENOSPC, V_ESPIPE, V_EROFS, V_EMLINK, V_EPIPE
};
enum V7Sig {
    S_HUP = 1, S_INT, S_QUIT, S_INS, S_TRC, S_IOT, S_EMT, S_FPT, S_KIL, S_BUS, S_SEG, S_SYS, S_PIPE, S_CLK, S_TRM, NSIG7 = 17
};
constexpr int NOFILE = 20, NCARGS = 5120, DIRSIZ = 14, NPROC_TREE = 47, NPROC_TAB = 64;
constexpr int TICK_INSNS = 8000;            // instructions per clock tick (1/50 s of a 4 MHz U8001, roughly)

int v7errno(int host_errno);

// ---------------------------------------------------------------------------------------------------- shared state
// One anonymous shared mapping, made by the supervisor and inherited by every guest process (fork).
struct ProcEnt {
    int32_t used;                           // 0 free, 1 running, 2 stopped (traced)
    int32_t hostpid;
    uint16_t pid, ppid;
    std::atomic<uint32_t> pending;          // bit n-1: signal n
    uint16_t xstat;
    uint16_t xstat_set;
    uint32_t utime, stime;                  // ticks, including the waited children (at exit)
    uint64_t text_dev, text_ino;            // shared text in use (ETXTBSY)
    // ptrace
    int32_t traced, waited;
    std::atomic<int32_t> ip_req;            // request of the parent (0: none, -1: error)
    uint16_t ip_addr, ip_data, stopsig;
};
struct InoEnt {
    uint64_t dev, ino;
    uint32_t used;
    uint16_t uid, gid, mode;                // overrides: chown, chmod bits the host must not carry
    uint16_t has_mode;
};
struct TtyState {                           // struct ttiocb + struct tc of the guest
    uint8_t ispeed, ospeed, erase, kill;
    uint16_t flags;
    uint8_t dly[4], width, length;
    uint8_t tc[6];
    int32_t changed;
};
constexpr uint32_t INO_SLOTS = 65536;
struct Shared {
    pthread_mutex_t lock;
    uint16_t mpid;
    ProcEnt proc[NPROC_TAB];
    std::atomic<int32_t> failed;            // m8krun itself failed in a guest process
    TtyState tty;
    InoEnt ino[INO_SLOTS];
};
extern Shared* shm;
struct Lock {
    Lock();
    ~Lock();
};

// ---------------------------------------------------------------------------------------------------- options
struct Options {
    std::string root;                       // host directory of guest "/" ("" : empty virtual root)
    std::vector<std::pair<std::string, std::string>> mounts;
    std::vector<std::string> env;
    bool clean_env = false;
    bool have_time = false;
    long fixed_time = 0;
    bool em256 = false;
    bool host_tmp = false;
    unsigned long long max_steps = 0;
    int trace_fd = -1;
};
extern Options opt;

[[noreturn]] void die(const char* fmt, ...);   // error of m8krun itself: message, exit 125

// ---------------------------------------------------------------------------------------------------- file names (fs.cpp)
namespace fs {

enum Kind { NONE, HOST, VDIR, DEV };
struct Elem {                               // one directory level of a resolved path
    std::string name;                       // guest name
    std::string host;                       // host path (HOST)
    Kind kind = VDIR;
    int dev = 0;                            // guest device number (one per mounted directory)
};
using Path = std::vector<Elem>;             // [0] is the global root

struct Node {
    Path path;                              // the object itself (or, when it does not exist, its parent)
    bool exists = false;
    std::string name;                       // name to create (truncated to 14) when !exists
    std::string last;                       // last component as looked up ("." / ".." / name)
    int error = 0;                          // V7 errno
    const Elem& elem() const { return path.back(); }
    std::string host_new() const;           // host path of the object to create
};

struct Stat {                               // V7 struct stat
    uint16_t dev = 0, ino = 0, mode = 0, nlink = 1, uid = 0, gid = 0, rdev = 0;
    uint32_t size = 0, atime = 0, mtime = 0, ctime = 0;
};

enum Lookup { LOOKUP = 0, CREATE = 1, REMOVE = 2 };

void init(const std::string& tmpdir);       // build the name space of the options
Path start_cwd();
Path global_root();
Node resolve(const std::string& path, const Path& cwd, const Path& root, Lookup how, bool need_access = true);
bool stat_path(const Path& p, Stat& st);
uint16_t ino_of(uint64_t dev, uint64_t ino);
InoEnt* ino_ent(uint64_t dev, uint64_t ino);
void host_stat_to_guest(const struct stat& h, Stat& st, int gdev);
std::string dir_bytes(const Path& p);       // the V7 directory (16 byte entries)
bool is_dir(const Path& p);
bool is_mount_point(const Path& p);

}  // namespace fs

// ---------------------------------------------------------------------------------------------------- the process
enum FdKind { FD_FILE, FD_DIR, FD_PIPE, FD_TTY, FD_NULL, FD_CHAR };
struct Fd {
    int h = -1;                             // host descriptor (-1: closed)
    bool cloexec = false;
    FdKind kind = FD_FILE;
    fs::Path path;                          // directories
};

struct Page {
    uint8_t* p = nullptr;                   // 4 KB (nullptr: not valid)
    bool w = false, warn = false;
};

struct Image {                              // the address space of a program
    uint16_t magic = 0;
    bool sep = false;                       // separate instruction space (E811, E831)
    std::vector<uint8_t> data;              // 64 KB data space (E807/E810: the only one)
    std::vector<uint8_t> text;              // separate instruction space: root and all overlays
    Page I[16], D[16];
    unsigned db = 0;                        // clicks of the shared text below the data (E810)
    unsigned tsize = 0;                     // clicks of the text piece
    unsigned udsize = 0;                    // u_dsize: clicks of data as the program knows it
    unsigned dsize = 0, ssize = 0;          // p_dsize, p_ssize: clicks of the data and the stack piece
    unsigned rootpages = 0, ovpages[16] = {};
    unsigned curov = 0;
    bool overlays = false;
};

struct Proc {
    Z8000 cpu;
    Image img;
    int slot = 0;                           // entry in shm->proc
    Fd fd[NOFILE];
    fs::Path cwd, root;
    uint16_t uid = 0, euid = 0, gid = 1, egid = 1;       // as after the login of root
    uint16_t cmask = 0;
    uint16_t sig[NSIG7] = {};               // u_signal
    fp::State fps;
    struct { uint16_t base, size, off, scale; } prof = {0, 0, 0, 0};
    uint16_t ex[20] = {};
    std::string exname;
    uint16_t ident = 0;                     // identifier of the last trap (first word of a signal frame)
    uint32_t utime = 0, cutime = 0, cstime = 0, start_time = 0;
    unsigned long long steps = 0;
    unsigned budget = TICK_INSNS;
    int segfault = 0;                       // an invalid access of the running instruction
    int warnpage = -1;                      // the warning page of the stack was touched
    int exc = 0;                            // exception of the core (Z8kException + 1)
    Z8kExceptionInfo excinfo;
    bool single_step = false;
    std::set<std::string> moved;            // directories renamed by link(): their unlink() succeeds
    Proc();
    ProcEnt& me() { return shm->proc[slot]; }
};
extern Proc* P;
extern volatile sig_atomic_t attention;

// cpu.cpp
void cpu_init(Proc& p);
[[noreturn]] void run();
void post_signal(int slot, int sig);
void psignal(int sig);                      // to the current process
bool signal_pending();                      // drops ignored signals
void handle_signals();
void sendsig(uint16_t handler, int sig);
void sigret();
[[noreturn]] void guest_exit(uint16_t status);
void block_signals(sigset_t* old);

// mem.cpp
void image_map(Image& im, bool em256);      // sureg
bool gread(uint16_t addr, void* buf, unsigned n);       // data space; false: fault
bool gwrite(uint16_t addr, const void* buf, unsigned n);
bool gfetch(uint16_t addr, uint16_t& w);                // instruction space
bool gword(uint16_t addr, uint16_t& w);
bool sword(uint16_t addr, uint16_t w);
bool grow(unsigned page);
void check_warn();

// exec.cpp
int do_exec(const std::string& path, const std::vector<std::string>& args, const std::vector<std::string>& env);
int load_program(const std::vector<uint8_t>& file, uint64_t dev, uint64_t ino, bool setid_mode,
                 const std::vector<std::string>& args, const std::vector<std::string>& env, const std::string& name);
int write_core();
void make_u(uint8_t u[1024]);
bool u_write_allowed(unsigned off);
void u_poke(unsigned off, uint16_t v);

// sys.cpp
void syscall_entry(unsigned n);
void ptrace_stop();
void close_all();
void fd_init_std();

// tty.cpp
void tty_init();
void tty_restore();
void lifeline();                            // main.cpp: this process ends with the supervisor
int tty_ioctl(int hfd, uint16_t cmd, uint16_t addr);       // -> V7 errno
