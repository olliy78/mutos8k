// The loader (sys1.c exece/getxfile/setregs, text.c) for E807, E707, E810, E811 and E831, and the core image (sig.c core).
#include "m8krun.h"

#include <cerrno>
#include <cstring>
#include <ctime>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

static inline unsigned btoc(unsigned x) { return (x + 255) >> 8; }
static inline unsigned pgup(unsigned c) { return (c + 15) & ~15u; }

// Load `file` and set up the arguments.  On an error nothing of the running program is changed.
int load_program(const std::vector<uint8_t>& file, uint64_t dev, uint64_t ino, bool,
                 const std::vector<std::string>& args, const std::vector<std::string>& env, const std::string& name) {
    size_t nc = 0;
    for (auto& s : args) nc += s.size() + 1;
    for (auto& s : env) nc += s.size() + 1;
    if (nc >= NCARGS) return V_E2BIG;
    unsigned na = unsigned(args.size() + env.size()), ne = unsigned(env.size());
    nc = (nc + 1) & ~size_t(1);
    unsigned ns = (na + 3) * 2;

    uint16_t ex[20] = {};
    auto word = [&](size_t off) -> uint16_t {
        return off + 1 < file.size() ? uint16_t(file[off] << 8 | file[off + 1]) : 0;
    };
    if (file.size() < 2) return V_ENOEXEC;
    ex[0] = word(0);
    unsigned hlen = (ex[0] & 0x100) ? 40 : 16;
    if (file.size() < hlen) return V_ENOEXEC;
    for (unsigned i = 0; i < hlen / 2; i++) ex[i] = word(2 * i);

    Image im;
    im.magic = ex[0];
    bool shared = false;
    unsigned tsize = 0, ov[16] = {};
    unsigned data_len = 0, bss = 0, entry = ex[5];
    size_t text_off = hlen, data_off = hlen;
    unsigned text_len = 0;

    if (ex[0] == 0xE810 || ex[0] == 0xE811 || ex[0] == 0xE831) {
        if (opt.em256) {
            if (ex[0] != 0xE810) return V_ENOMEM;
        } else {
            shared = true;
        }
    }
    if (shared) {
        unsigned ts = ex[1];
        long len = ts, tot = 0;
        if (ts == 0 || (ex[0] == 0xE810 && (ts & 0x0FFF))) return V_ENOEXEC;
        if (ex[0] == 0xE831) {
            if (file.size() < 48) return V_ENOEXEC;
            unsigned big = 0;
            bool bad = (ts & 0x0FFF) != 0;
            for (int k = 0; k < 16; k++) ov[k] = word(16 + 2 * k);
            for (int k = 1; k < 16; k++) {
                if (ov[k] & 0x0FFF) bad = true;
                if (ov[k] > big) big = ov[k];
                len += ov[k];
                tot += ov[k] >> 12;
            }
            if (bad || big == 0 || big != ov[0] || long(ts) + big > 65536L) return V_ENOEXEC;
            long all = (ts >> 12) + tot;
            tsize = unsigned(all << 4);
            if ((all << 4) + ((unsigned(ex[2]) + unsigned(ex[3])) >> 8) + 4 * 16 > 3648) return V_ENOMEM;
            len += 32;
        } else {
            tsize = pgup(btoc(ts));
        }
        if (long(file.size()) < len + long(ex[2]) + 16) return V_ENOEXEC;
        text_len = ts;
        data_len = ex[2];
        bss = ex[3];
        data_off = ex[0] == 0xE831 ? (size_t(tsize) << 8) + 48 : size_t(ts) + 16;
        text_off = ex[0] == 0xE831 ? 48 : 16;
        im.sep = ex[0] != 0xE810;
    } else if (ex[0] == 0xE807 || ex[0] == 0xE810) {
        unsigned long l = (unsigned long)ex[2] + ex[1];
        if (l > 0xFFFF) return V_ENOMEM;
        data_len = unsigned(l);
        bss = ex[3];
    } else if (ex[0] == 0xE707) {
        unsigned long l = (unsigned long)ex[15] + ex[14];
        if (l > 0xFFFF) return V_ENOMEM;
        data_len = unsigned(l);
        bss = ex[16];
        entry = ex[8];
    } else if (ex[0] == 0xE811 || ex[0] == 0xE831) {
        return V_ENOMEM;
    } else {
        return V_ENOEXEC;
    }

    unsigned long lsize = (unsigned long)data_len + bss;
    if (lsize > 0xFFFF) return V_ENOMEM;
    unsigned ds = btoc(unsigned(lsize));
    unsigned ts_clicks = 0;
    if (shared) {
        if (lsize > 0xFF00) return V_ENOMEM;
        ts_clicks = ex[0] == 0xE831 ? tsize : pgup(btoc(ex[1]));
    }
    unsigned ss = btoc(unsigned(nc) + ns) + 5;
    if ((im.sep ? 0 : ts_clicks) + ds + ss > 256) return V_ENOMEM;

    // committed
    im.data.assign(65536, 0);
    im.db = shared && !im.sep ? ts_clicks : 0;
    im.tsize = ts_clicks;
    im.udsize = ds;
    if (shared) {
        if (im.sep) {
            im.text.assign(size_t(ex[0] == 0xE831 ? tsize : ts_clicks) << 8, 0);
            size_t want = ex[0] == 0xE831 ? size_t(tsize) << 8 : text_len;
            if (text_off < file.size())
                memcpy(im.text.data(), file.data() + text_off, std::min(want, file.size() - text_off));
            im.rootpages = text_len >> 12;
            if (ex[0] == 0xE831) {
                im.overlays = true;
                for (int k = 1; k < 16; k++) im.ovpages[k] = ov[k] >> 12;
            } else {
                im.rootpages = ts_clicks >> 4;
            }
        } else {
            memcpy(im.data.data(), file.data() + text_off, text_len);
        }
    }
    if (data_off < file.size())
        memcpy(im.data.data() + (size_t(im.db) << 8), file.data() + data_off,
               std::min<size_t>(std::min<size_t>(data_len, file.size() - data_off), 65536 - (size_t(im.db) << 8)));

    unsigned i = pgup(btoc(unsigned(nc) + ns + 2)) + 16;
    if (im.db + pgup(ds) + i + 16 > 256) {
        im.dsize = 256 - im.db;
        im.ssize = 0;
    } else {
        im.dsize = pgup(ds);
        im.ssize = i;
    }
    P->img = std::move(im);
    image_map(P->img, opt.em256);
    memcpy(P->ex, ex, sizeof ex);
    P->exname = name.substr(0, DIRSIZ);
    {
        Lock l;
        P->me().text_dev = shared ? dev : 0;
        P->me().text_ino = shared ? ino : 0;
    }

    // the argument frame at the upper end of the data space
    uint16_t ucp = uint16_t(0 - nc - 2);
    uint16_t ap = uint16_t(ucp - ns);
    uint16_t sp = ap;
    sword(ap, uint16_t(na - ne));
    uint16_t strp = ucp;
    unsigned left = na;
    size_t idx = 0;
    for (;;) {
        ap = uint16_t(ap + 2);
        if (left == ne) {
            sword(ap, 0);
            ap = uint16_t(ap + 2);
        }
        if (left-- == 0) break;
        sword(ap, strp);
        const std::string& s = idx < args.size() ? args[idx] : env[idx - args.size()];
        idx++;
        gwrite(strp, s.c_str(), unsigned(s.size()) + 1);
        strp = uint16_t(strp + s.size() + 1);
    }
    sword(ap, 0);
    sword(strp, 0);
    P->warnpage = -1;
    P->segfault = 0;

    // setregs()
    Z8000& c = P->cpu;
    c.fcw = 0x1000;
    c.pcSeg = 0;
    Z8kRunState rs = c.runState();
    rs.inRepeat = false;
    rs.haveW0 = false;
    c.setRunState(rs);
    for (int r = 0; r < 15; r++) c.setR(r, 0);
    c.setR(15, sp);
    c.pc = uint16_t(entry & ~1);
    for (int s = 0; s < NSIG7; s++)
        if (!(P->sig[s] & 1)) P->sig[s] = 0;
    P->fps = fp::State();
    P->prof.scale = 0;
    for (int f = 0; f < NOFILE; f++)
        if (P->fd[f].h >= 0 && P->fd[f].cloexec) {
            close(P->fd[f].h);
            P->fd[f] = Fd();
        }
    return 0;
}

int do_exec(const std::string& path, const std::vector<std::string>& args, const std::vector<std::string>& env) {
    fs::Node n = fs::resolve(path, P->cwd, P->root, fs::LOOKUP);
    if (n.error) return n.error;
    fs::Stat st;
    if (!fs::stat_path(n.path, st)) return V_ENOENT;
    if ((st.mode & 0170000) != 0100000 || !(st.mode & 0111) || n.elem().kind != fs::HOST) return V_EACCES;
    int fd = open(n.elem().host.c_str(), O_RDONLY | O_NOFOLLOW);
    if (fd < 0) return v7errno(errno);
    struct stat h;
    std::vector<uint8_t> file;
    fstat(fd, &h);
    if (h.st_size > (4 << 20)) {
        close(fd);
        return V_ENOMEM;
    }
    file.resize(size_t(h.st_size));
    size_t got = 0;
    while (got < file.size()) {
        ssize_t r = read(fd, file.data() + got, file.size() - got);
        if (r <= 0) break;
        got += size_t(r);
    }
    close(fd);
    file.resize(got);
    std::string name = n.path.back().name;
    int err = load_program(file, uint64_t(h.st_dev), uint64_t(h.st_ino), false, args, env, name);
    if (err) return err;
    if ((st.mode & 04000) && P->euid != 0) P->euid = st.uid;
    if (st.mode & 02000) P->egid = st.gid;
    if (P->me().traced) psignal(S_TRC);
    return 0;
}

// ------------------------------------------------------------------------------------------------------- u area, core

static constexpr unsigned AR0 = 0x3E0;      // where the synthetic u area keeps the saved registers of the user

static void put(uint8_t* u, unsigned off, uint16_t v) {
    u[off] = uint8_t(v >> 8);
    u[off + 1] = uint8_t(v);
}

void make_u(uint8_t u[1024]) {
    memset(u, 0, 1024);
    put(u, 0x16, P->euid);
    put(u, 0x18, P->egid);
    put(u, 0x1A, P->uid);
    put(u, 0x1C, P->gid);
    put(u, 0xA8, uint16_t(P->img.tsize));
    put(u, 0xAA, uint16_t(P->img.udsize));
    put(u, 0xAC, uint16_t(P->img.ssize));
    for (int s = 0; s < NSIG7; s++) put(u, 0xD2 + 2 * s, P->sig[s]);
    put(u, 0xF6, uint16_t(P->utime));
    put(u, 0xF4, uint16_t(P->utime >> 16));
    put(u, 0x104, uint16_t(0xFC00 + AR0));
    put(u, 0x10A, P->prof.base);
    put(u, 0x10C, P->prof.size);
    put(u, 0x10E, P->prof.off);
    put(u, 0x110, P->prof.scale);
    u[0x113] = P->img.sep;
    for (int i = 0; i < 20; i++) put(u, 0x118 + 2 * i, P->ex[i]);
    memcpy(u + 0x140, P->exname.data(), P->exname.size());
    put(u, 0x14E, uint16_t(P->start_time >> 16));
    put(u, 0x150, uint16_t(P->start_time));
    put(u, 0x156, P->cmask);
    uint8_t* f = u + 0x15C;
    for (int r = 0; r < 8; r++)
        for (int w = 0; w < 4; w++) put(f, 8 * r + 2 * w, P->fps.f[r][w]);
    put(f, 0x40, P->fps.user_hi);
    put(f, 0x42, P->fps.user_lo);
    Z8000& c = P->cpu;
    for (int r = 8; r < 15; r++) put(u, AR0 - 20 + 2 * (r - 8), c.r(r));
    put(u, AR0 - 2, P->ident);
    for (int r = 0; r < 8; r++) put(u, AR0 + 2 * r, c.r(r));
    put(u, AR0 + 16, c.r(15));
    put(u, AR0 + 20, c.fcw);
    put(u, AR0 + 22, 0x0100);
    put(u, AR0 + 24, c.pc);
}

// ptrace 6: what may be written in the u area (the registers, the flags and the floating point area)
void u_poke(unsigned off, uint16_t v) {
    Z8000& c = P->cpu;
    off &= ~1u;
    if (off >= AR0 - 20 && off < AR0 - 6) c.setR(8 + (off - (AR0 - 20)) / 2, v);
    else if (off >= AR0 && off < AR0 + 16) c.setR((off - AR0) / 2, v);
    else if (off == AR0 + 16) c.setR(15, v);
    else if (off == AR0 + 24) c.pc = v;
    else if (off == AR0 + 20) c.fcw = uint16_t(0x1000 | (c.fcw & 0x0800) | (v & 0x00FC));
    else if (off >= 0x15C && off < 0x15C + 0x40) P->fps.f[(off - 0x15C) / 8][((off - 0x15C) / 2) & 3] = v;
    else if (off == 0x15C + 0x40) P->fps.user_hi = v;
    else if (off == 0x15C + 0x42) P->fps.user_lo = v;
}

bool u_write_allowed(unsigned off) {
    off &= ~1u;
    return (off >= 0x15C && off < 0x15C + 0x90) || (off >= AR0 - 20 && off < AR0 - 6) || (off >= AR0 && off <= AR0 + 16) ||
           off == AR0 + 24 || off == AR0 + 20;
}

int write_core() {
    if (P->euid != P->uid) return 0;
    fs::Node n = fs::resolve("core", P->cwd, P->root, fs::CREATE);
    if (n.error) return 0;
    std::string host;
    if (n.exists) {
        if (n.elem().kind != fs::HOST || fs::is_dir(n.path)) return 0;
        host = n.elem().host;
    } else {
        host = n.host_new();
    }
    int fd = open(host.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_NOFOLLOW, 0666 & ~P->cmask);
    if (fd < 0) return 0;
    uint8_t u[1024];
    make_u(u);
    bool ok = write(fd, u, sizeof u) == sizeof u;
    size_t len = size_t(P->img.udsize) << 8;
    size_t base = size_t(P->img.db) << 8;
    if (base + len > 65536) len = 65536 - base;
    ok = ok && write(fd, P->img.data.data() + base, len) == ssize_t(len);
    unsigned s = P->cpu.r(15) & 0xFF00;
    if (s) ok = ok && write(fd, P->img.data.data() + s, 65536 - s) == ssize_t(65536 - s);
    close(fd);
    return ok;
}
