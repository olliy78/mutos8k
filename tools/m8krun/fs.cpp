// The name space of the guest: host directories mounted into a tree, a built-in /dev, V7 directories of 16 byte entries.
// Nothing leads out of the mounted directories: ".." is walked in the guest tree, symbolic links are followed only when
// their target lies in one of the mounted directories, and every open uses O_NOFOLLOW.
#include "m8krun.h"

#include <algorithm>
#include <cerrno>
#include <climits>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <map>
#include <set>
#include <sys/stat.h>
#include <unistd.h>

namespace fs {
namespace {

struct Mount {
    std::vector<std::string> at;            // guest components
    std::string host;                       // real path of the host directory
    int dev;
};
std::vector<Mount> mounts;                  // later entries win
std::vector<std::string> cwd_at;

const char* const DEVICES[] = {"console", "null", "tty"};

std::vector<std::string> split(const std::string& s) {
    std::vector<std::string> v;
    size_t i = 0;
    while (i < s.size()) {
        size_t j = s.find('/', i);
        if (j == std::string::npos) j = s.size();
        std::string c = s.substr(i, j - i);
        if (c == "..") { if (!v.empty()) v.pop_back(); }
        else if (!c.empty() && c != ".") v.push_back(c);
        i = j + 1;
    }
    return v;
}

std::string real_dir(const std::string& d, bool must) {
    char buf[PATH_MAX];
    struct stat st;
    if (!realpath(d.c_str(), buf) || stat(buf, &st) || !S_ISDIR(st.st_mode)) {
        if (must) die("%s: not a directory", d.c_str());
        return "";
    }
    return buf;
}

void add_mount(const std::string& guest, const std::string& host) {
    Mount m;
    m.at = split(guest);
    for (auto& c : m.at) if (c.size() > DIRSIZ) die("mount point %s: component longer than 14 characters", guest.c_str());
    m.host = real_dir(host, true);
    m.dev = 0x100 | int(mounts.size() + 1);
    mounts.push_back(m);
}

std::vector<std::string> names_of(const Path& p) {
    std::vector<std::string> v;
    for (size_t i = 1; i < p.size(); i++) v.push_back(p[i].name);
    return v;
}

const Mount* mount_at(const std::vector<std::string>& at) {
    for (auto m = mounts.rbegin(); m != mounts.rend(); ++m)
        if (m->at == at) return &*m;
    return nullptr;
}

bool is_mount_prefix(const std::vector<std::string>& at) {
    for (auto& m : mounts)
        if (m.at.size() > at.size() && std::equal(at.begin(), at.end(), m.at.begin())) return true;
    return false;
}

std::vector<std::string> host_names(const std::string& dir) {
    std::vector<std::string> v;
    DIR* d = opendir(dir.c_str());
    if (!d) return v;
    while (struct dirent* e = readdir(d))
        if (strcmp(e->d_name, ".") && strcmp(e->d_name, "..")) v.push_back(e->d_name);
    closedir(d);
    std::sort(v.begin(), v.end());
    return v;
}

// guest names of the host names: up to 14 characters unchanged; a longer name is cut to 14 when that is unique in the
// directory, else it becomes 9 characters, "~" and 4 hex digits of a hash of the full name
std::vector<std::pair<std::string, std::string>> mapped(const std::string& dir) {
    std::vector<std::string> names = host_names(dir);
    std::map<std::string, int> cut;
    for (auto& n : names) cut[n.substr(0, DIRSIZ)]++;
    std::vector<std::pair<std::string, std::string>> out;
    for (auto& n : names) {
        std::string g = n;
        if (n.size() > DIRSIZ) {
            g = n.substr(0, DIRSIZ);
            if (cut[g] > 1) {
                uint32_t h = 2166136261u;
                for (unsigned char c : n) h = (h ^ c) * 16777619u;
                char suf[8];
                snprintf(suf, sizeof suf, "~%04x", unsigned(h & 0xFFFF));
                g = n.substr(0, DIRSIZ - 5) + suf;
            }
        }
        out.emplace_back(g, n);
    }
    return out;
}

// host name of guest name `name` (`full` = the component before it was cut to 14) in `dir`; "" if there is none
std::string host_entry(const std::string& dir, const std::string& name, const std::string& full) {
    struct stat st;
    if (full != name && lstat((dir + "/" + full).c_str(), &st) == 0) return full;
    if (lstat((dir + "/" + name).c_str(), &st) == 0) return name;
    if (name.size() < DIRSIZ) return "";
    for (auto& m : mapped(dir))
        if (m.first == name) return m.second;
    return "";
}

Elem mount_elem(const std::string& name, const Mount& m) {
    Elem e;
    e.name = name;
    e.host = m.host;
    e.kind = HOST;
    e.dev = m.dev;
    return e;
}

// the path of a host object that lies in a mounted directory
bool host_to_guest(const std::string& real, Path& out) {
    const Mount* best = nullptr;
    for (auto& m : mounts) {
        bool in = real == m.host || (real.compare(0, m.host.size(), m.host) == 0 && (m.host == "/" || real[m.host.size()] == '/'));
        if (in && (!best || m.host.size() > best->host.size())) best = &m;
    }
    if (!best) return false;
    std::vector<std::string> at = best->at;
    for (auto& c : split(real.substr(best->host.size()))) at.push_back(c);
    std::string g = "/";
    for (auto& c : at) g += c + "/";
    Path root = global_root();
    Node n = resolve(g, root, root, LOOKUP, false);
    if (!n.exists || n.error) return false;
    out = n.path;
    return true;
}

bool may(const Path& p, unsigned bit) {     // access() of the kernel for a user that is not root
    if (P == nullptr || P->euid == 0) return true;
    Stat st;
    if (!stat_path(p, st)) return true;
    unsigned m = bit;
    if (P->euid != st.uid) {
        m >>= 3;
        if (P->egid != st.gid) m >>= 3;
    }
    return (st.mode & m) != 0;
}

}  // namespace

std::string Node::host_new() const { return path.back().host + "/" + name; }

InoEnt* ino_ent(uint64_t dev, uint64_t ino) {
    uint64_t h = (ino * 0x9E3779B97F4A7C15ull) ^ (dev * 0xC2B2AE3D27D4EB4Full);
    uint32_t i = uint32_t(h >> 40);
    Lock l;
    for (uint32_t k = 0; k < INO_SLOTS; k++, i++) {
        InoEnt& e = shm->ino[i & (INO_SLOTS - 1)];
        if ((i & (INO_SLOTS - 1)) < 8) continue;        // 0 free entry, 2 root, 3..7 devices
        if (!e.used) {
            e.used = 1;
            e.gid = 1;                  // root's group (/etc/passwd of MUTOS)
            e.dev = dev;
            e.ino = ino;
        }
        if (e.dev == dev && e.ino == ino) return &e;
    }
    return &shm->ino[8];
}

uint16_t ino_of(uint64_t dev, uint64_t ino) { return uint16_t(ino_ent(dev, ino) - shm->ino); }

Path global_root() {
    Elem e;
    const Mount* m = mount_at({});
    if (m) e = mount_elem("", *m);
    return Path{e};
}

void init(const std::string& tmpdir) {
    if (!opt.root.empty()) add_mount("/", opt.root);
    if (!tmpdir.empty()) {                  // private /tmp and /usr/tmp of this run
        std::string a = tmpdir + "/tmp", b = tmpdir + "/usrtmp";
        mkdir(a.c_str(), 0777);
        mkdir(b.c_str(), 0777);
        add_mount("/tmp", a);
        add_mount("/usr/tmp", b);
    }
    for (auto& m : opt.mounts) add_mount(m.first, m.second);

    char buf[PATH_MAX];
    std::string cwd = getcwd(buf, sizeof buf) ? real_dir(buf, false) : "";
    if (cwd.empty()) die("no working directory");
    const Mount* best = nullptr;
    for (auto& m : mounts) {
        bool in = cwd == m.host || (cwd.compare(0, m.host.size(), m.host) == 0 && (m.host == "/" || cwd[m.host.size()] == '/'));
        if (!in || (best && best->host.size() >= m.host.size())) continue;
        std::vector<std::string> at = m.at;
        std::vector<std::string> rest = split(cwd.substr(m.host.size()));
        at.insert(at.end(), rest.begin(), rest.end());
        bool hidden = false;                // another mount covers this place
        for (auto& o : mounts)
            if (&o != &m && o.at.size() > m.at.size() && o.at.size() <= at.size() && std::equal(o.at.begin(), o.at.end(), at.begin()))
                hidden = true;
        if (!hidden) { best = &m; cwd_at = at; }     // long components: start_cwd() passes them in full
    }
    if (!best) {
        add_mount("/work", cwd);
        cwd_at = {"work"};
    }
}

Path start_cwd() {
    std::string g = "/";
    for (auto& c : cwd_at) g += c + "/";
    Path root = global_root();
    Node n = resolve(g, root, root, LOOKUP, false);
    return n.exists ? n.path : root;
}

bool is_dir(const Path& p) {
    const Elem& e = p.back();
    if (e.kind == VDIR) return true;
    if (e.kind != HOST) return false;
    struct stat st;
    return stat(e.host.c_str(), &st) == 0 && S_ISDIR(st.st_mode);
}

bool is_mount_point(const Path& p) { return p.size() == 1 || mount_at(names_of(p)) != nullptr; }

Node resolve(const std::string& path, const Path& cwd, const Path& root, Lookup how, bool need_access) {
    Node n;
    n.path = (!path.empty() && path[0] == '/') ? root : cwd;
    std::vector<std::string> comps;
    for (size_t i = 0; i < path.size();) {
        size_t j = path.find('/', i);
        if (j == std::string::npos) j = path.size();
        if (j > i) comps.push_back(path.substr(i, j - i));
        i = j + 1;
    }
    if (comps.empty()) {
        if (path.empty() || path[0] == '/') {
            if (how != LOOKUP) n.error = V_ENOENT;
        }
        n.exists = n.error == 0;
        n.last = ".";
        return n;
    }
    for (size_t k = 0; k < comps.size(); k++) {
        bool last = k + 1 == comps.size();
        std::string full = comps[k], c = full.substr(0, DIRSIZ);
        if (!is_dir(n.path)) { n.error = V_ENOTDIR; return n; }
        if (need_access && !may(n.path, 0100)) { n.error = V_EACCES; return n; }
        n.last = c;
        if (c == ".") continue;
        if (c == "..") {
            // As V7: ".." is not stopped at a chroot() directory, only at the root of m8krun itself.
            if (n.path.size() > 1) n.path.pop_back();
            continue;
        }
        const Elem dir = n.path.back();
        std::vector<std::string> at = names_of(n.path);
        at.push_back(c);
        Elem e;
        e.name = c;
        e.dev = dir.dev;
        bool found = false;
        if (const Mount* m = mount_at(at)) {
            e = mount_elem(c, *m);
            found = true;
        } else if (at.size() == 2 && at[0] == "dev" &&
                   (c == DEVICES[0] || c == DEVICES[1] || c == DEVICES[2])) {
            e.kind = DEV;
            found = true;
        } else {
            std::string h = dir.kind == HOST ? host_entry(dir.host, c, full) : "";
            if (!h.empty()) {
                std::string hp = dir.host + "/" + h;
                struct stat st;
                if (lstat(hp.c_str(), &st)) { n.error = v7errno(errno); return n; }
                if (S_ISLNK(st.st_mode)) {
                    char buf[PATH_MAX];
                    Path target;
                    if (!realpath(hp.c_str(), buf)) { n.error = V_ENOENT; return n; }
                    if (!host_to_guest(buf, target)) { n.error = V_EACCES; return n; }
                    if (last) n.last = target.back().name;
                    n.path = target;
                    continue;
                }
                e.host = hp;
                e.kind = HOST;
                found = true;
            } else if (is_mount_prefix(at) || (at.size() == 1 && c == "dev")) {
                e.kind = VDIR;
                found = true;
            }
        }
        if (!found) {
            if (how == CREATE && last) {
                if (need_access && !may(n.path, 0200)) n.error = V_EACCES;
                else if (dir.kind != HOST) n.error = V_EROFS;
                n.name = c;
                return n;
            }
            n.error = V_ENOENT;
            return n;
        }
        if (how == REMOVE && last && need_access && !may(n.path, 0200)) { n.error = V_EACCES; return n; }
        n.path.push_back(e);
    }
    n.exists = true;
    return n;
}

void host_stat_to_guest(const struct stat& h, Stat& st, int gdev) {
    st.dev = uint16_t(gdev);
    InoEnt* e = ino_ent(uint64_t(h.st_dev), uint64_t(h.st_ino));
    st.ino = uint16_t(e - shm->ino);
    unsigned type = S_ISDIR(h.st_mode) ? 0040000 : S_ISCHR(h.st_mode) ? 0020000 : S_ISBLK(h.st_mode) ? 0060000 : 0100000;
    st.mode = uint16_t(type | (h.st_mode & 0777));
    if (e->has_mode) st.mode = uint16_t(type | e->mode);
    st.uid = e->uid;
    st.gid = e->gid;
    st.nlink = uint16_t(h.st_nlink);
    st.size = uint32_t(h.st_size);
    st.atime = uint32_t(h.st_atime);
    st.mtime = uint32_t(h.st_mtime);
    st.ctime = uint32_t(h.st_ctime);
}

static uint16_t dir_ino(const Path& p) {
    if (p.size() == 1) return 2;
    const Elem& e = p.back();
    if (e.kind == HOST) {
        struct stat st;
        if (stat(e.host.c_str(), &st) == 0) return ino_of(uint64_t(st.st_dev), uint64_t(st.st_ino));
    }
    if (e.kind == DEV) return e.name == "console" ? 3 : e.name == "tty" ? 4 : 5;
    uint64_t h = 1469598103934665603ull;
    for (size_t i = 1; i < p.size(); i++)
        for (char c : p[i].name + "/") h = (h ^ uint8_t(c)) * 1099511628211ull;
    return ino_of(0, h);
}

bool stat_path(const Path& p, Stat& st) {
    const Elem& e = p.back();
    st = Stat();
    if (e.kind == DEV) {
        st.ino = dir_ino(p);
        st.mode = uint16_t(020000 | (e.name == "console" ? 0622 : 0664));      // as on the root disk
        st.gid = 1;
        st.rdev = e.name == "console" ? 0 : e.name == "tty" ? 0x100 : 0x202;
        return true;
    }
    if (e.kind == VDIR) {
        st.ino = dir_ino(p);
        st.mode = 040000 | 0755;
        st.gid = 1;
        st.nlink = 2;
        st.dev = uint16_t(e.dev);
        st.size = uint32_t(dir_bytes(p).size());
        return true;
    }
    struct stat h;
    if (stat(e.host.c_str(), &h)) return false;
    host_stat_to_guest(h, st, e.dev);
    if (p.size() == 1) st.ino = 2;
    if (S_ISDIR(h.st_mode)) st.size = uint32_t(dir_bytes(p).size());
    return true;
}

std::string dir_bytes(const Path& p) {
    std::string out;
    auto add = [&](uint16_t ino, const std::string& name) {
        out += char(ino >> 8);
        out += char(ino & 0xFF);
        std::string n = name.substr(0, DIRSIZ);
        n.resize(DIRSIZ, '\0');
        out += n;
    };
    Path parent = p;
    if (parent.size() > 1) parent.pop_back();
    add(dir_ino(p), ".");
    add(dir_ino(parent), "..");
    const Elem& e = p.back();
    std::vector<std::string> at = names_of(p);
    std::map<std::string, uint16_t> entries;
    if (e.kind == HOST) {
        struct stat dst;
        if (stat(e.host.c_str(), &dst)) return out;
        for (auto& m : mapped(e.host)) {
            std::string hp = e.host + "/" + m.second;
            struct stat st;
            if (lstat(hp.c_str(), &st)) continue;
            if (S_ISLNK(st.st_mode)) {
                char buf[PATH_MAX];
                Path target;
                if (!realpath(hp.c_str(), buf) || !host_to_guest(buf, target) || stat(buf, &st)) continue;
            }
            entries[m.first] = ino_of(uint64_t(st.st_dev), uint64_t(st.st_ino));
        }
    }
    auto child = [&](const std::string& name) {
        Path root = global_root();
        std::string g = "/";
        for (auto& c : at) g += c + "/";
        Node n = resolve(g + name, root, root, LOOKUP, false);
        if (n.exists) entries[name] = dir_ino(n.path);
    };
    std::set<std::string> extra;
    for (auto& m : mounts)
        if (m.at.size() > at.size() && std::equal(at.begin(), at.end(), m.at.begin())) extra.insert(m.at[at.size()]);
    if (at.empty()) extra.insert("dev");
    if (at.size() == 1 && at[0] == "dev")
        for (auto d : DEVICES) extra.insert(d);
    for (auto& x : extra) child(x);
    for (auto& kv : entries) add(kv.second, kv.first);
    return out;
}

}  // namespace fs
