"""w9d: the system disks root, usr, cmd, bin, cc1, cc2 FROM SCRATCH, played through in the guest (plan 52 W9d, doc/from_scratch/09_systemdisketten.md).

  python3 -I tools/userspace/w9d.py messen                      # host: write the table userspace/systemsatz/satz.txt from the ORIGINAL disks (measuring only)
  python3 -I tools/userspace/w9d.py libc   --w9c DIR --work W   # guest: libc.a (ar, original member order), crt0.o, mcrt0.o from the sources
  python3 -I tools/userspace/w9d.py bau    --w9c DIR --work W   # guest: libc job, mkfs on blank disks, tree, devices, cp of the programs, attributes
  python3 -I tools/userspace/w9d.py bau --nur usr,cmd           # only these disks (in dependency order)
  python3 -I tools/userspace/w9d.py vergleich --work W          # host: file-by-file comparison of the new disks with the originals
  python3 -I tools/userspace/w9d.py zaehlen --work W            # disks, disk changes and machine time of the guest boots
  python3 -I tools/userspace/w9d.py plan                        # host: the typed command lines of every disk (starts nothing)
  python3 -I tools/userspace/w9d.py --check                     # self test, exit 77 without emulator

Design (measured/decided, doc/from_scratch/09_systemdisketten.md):
  * Three drives as in w9c: A = a source disk (swapped: templates/headers/protos "S0", the result disks of the w9c run, the libc disk,
    the new usr/cmd for cc1/cc2), B = the NEW disk (blank, formatted medium; `mkfs` in the guest), C = the bootstrap root.
  * Bootstrap root = a copy of the original root with the guest-built tools mkfs mkdir mknod cp ln chmod chgrp echo in /bin (host `put`;
    date and getty removed for space).  It only RUNS the session; no byte of it ends up on the new set.  Boot disk: our own boot disk
    of the w9c run (kernel_boot/lade.hfe, guest-built kernel + MKERN) when present, else the original UDOS boot disk.
  * The table userspace/systemsatz/satz.txt says what every new disk must contain (path, type, mode, gid, source).  uid is always 0.
  * gid: the session runs as root (passwd gid 1), so everything is created with gid 1; `chgrp 0` fixes the files that have gid 0 on the originals.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(TOOLS, "kernel"))
import emu  # noqa: E402

REPO = emu.repo()
SKIP = 77
SATZ = os.path.join(REPO, "userspace", "systemsatz", "satz.txt")
VORL = os.path.join(REPO, "userspace", "systemsatz", "vorlagen")
INCL = os.path.join(REPO, "userspace", "include")
LIBC = os.path.join(REPO, "userspace", "libc")
V7LIBC = os.path.join(REPO, "original", "unix-v7", "usr", "src", "libc")
V7INC = os.path.join(REPO, "original", "unix-v7", "usr", "include")
MTIME = "536457600"             # 1987-01-01 for host-made source disks (as in w9c)
TAKT_HZ = 2457600
DISKS = ["root", "usr", "cmd", "bin", "cc1", "cc2"]
ORIG = {d: "a5120_mutos8000_%s_mfm.hfe" % d for d in DISKS}
LINE = 170                      # max characters of a typed line (the guest tty loses characters above ~200, measured in w9c)
EXTRA_INC = ["errno.h", "setjmp.h", "utmp.h", "sys/dir.h", "sys/timeb.h"]     # V7 headers the usr disk lacks (libc members need them)


class Fehlt(Exception):
    pass


def dt():
    if emu.fehlt():
        raise Fehlt("emulator (K1520EMU)")
    return emu.binary("k1520disktool")


def run(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True)
    if r.returncode:
        raise RuntimeError("%s: %s" % (" ".join(str(x) for x in a[:3]), (r.stdout + r.stderr).decode("latin-1")))
    return r.stdout.decode("latin-1")


def orig_img(d):
    p = emu.mutos_disk(ORIG[d])
    if not os.path.isfile(p):
        raise Fehlt(p)
    return p


# ------------------------------------------------------------------------------------------------ the table
class Satz:
    """userspace/systemsatz/satz.txt: per disk the file system parameters, the root directory and every entry."""

    def __init__(self, text=None):
        self.fs = {}        # disk -> (fsize, inodes)
        self.root = {}      # disk -> (mode, gid)
        self.e = {d: [] for d in DISKS}     # entries: dict(path, type, mode, gid, arg)
        for l in (text if text is not None else open(SATZ).read()).splitlines():
            if not l.strip() or l.startswith("#"):
                continue
            f = l.split("\t")
            if f[0] == "FS":
                self.fs[f[1]] = (int(f[2]), int(f[3]))
            elif f[0] == "ROOT":
                self.root[f[1]] = (int(f[2], 8), int(f[3]))
            else:
                self.e[f[0]].append(dict(path=f[4], type=f[1], mode=int(f[2], 8), gid=int(f[3]), arg=f[5] if len(f) > 5 else ""))

    def dirs(self, d):
        return sorted((x for x in self.e[d] if x["type"] == "d"), key=lambda x: (x["path"].count("/"), x["path"]))

    def dateien(self, d):
        return [x for x in self.e[d] if x["type"] != "d"]


def quelle_von(d, path, typ):
    """Source spec of an entry of the original disk `d` (rules of the table generator; everything else is a program of the same name)."""
    b = os.path.basename(path)
    if typ in "cb":
        return ""
    if d == "root" and path == ".profile":
        return "vorl:profile"
    if d == "root" and path in ("etc/passwd", "etc/group", "etc/motd", "etc/ttys"):
        return "vorl:" + b
    if d == "root" and path in ("etc/mtab", "etc/utmp"):
        return "leer"
    if path.startswith("include/"):
        return "inc:" + path[len("include/"):]
    if path in ("lib/crt0.o", "lib/mcrt0.o", "lib/libc.a"):
        return "lib:" + b
    return "prog:" + b


def messen():
    """Write satz.txt from the ORIGINAL disks.  This is MEASURING (the table is then a repo file); creation never reads an original."""
    import w9dfs as F
    z = ["# userspace/systemsatz/satz.txt -- measured from the original MUTOS 8000 disks by `w9d.py messen` (2026-12-12), uid is always 0",
         "# FS disk fsize inodes(proto)   ROOT disk mode gid   disk type mode gid path arg   (arg: source spec | major,minor)"]
    for d in DISKS:
        img = orig_img(d)
        raw = F.rohbild(img)
        sb = F.superblock(raw)
        ri = F.inode(raw, 2)
        z.append("FS\t%s\t%d\t%d" % (d, sb["fsize"], (sb["isize"] - 3) * 8))
        z.append("ROOT\t%s\t%04o\t%d" % (d, ri["mode"] & 0o7777, ri["gid"]))
        for p, e in sorted(F.eintraege(img).items()):
            assert e["uid"] == 0, (d, p)
            arg = "%d,%d" % e["rdev"] if e["rdev"] else quelle_von(d, p, e["type"])
            z.append("\t".join([d, e["type"], "%04o" % e["mode"], str(e["gid"]), p, arg if e["type"] != "d" else ""]))
    open(SATZ, "w").write("\n".join(z) + "\n")
    print("%s: %d lines" % (SATZ, len(z)))
    return 0


# ------------------------------------------------------------------------------------------------ the w9c results
def ergebnis_platten(w9c_dir):
    """{program: (disk image of the w9c job, path o/NAME)} from alles_state.json of a finished w9c run (read only)."""
    import w9c
    st = json.load(open(os.path.join(w9c_dir, "alles_state.json")))
    m = {}
    for tag, ps in w9c.GRUPPEN:
        for n in ps.split():
            m[n] = st["gruppe_" + tag]["disk"]
    for n in w9c.STUFENPROG:
        m[n] = st["instage_" + n]["disk"]
    m["chgrp"] = None
    return {n: v for n, v in m.items()}


def quellplatten(satz, d, w9c_res, chgrp_img, libc_img, work):
    """For the target disk d: ordered list of source slots [(slot name, source image, {target dir: [(path on the source disk, target name)]})]."""
    slots = {"S0": (os.path.join(work, "S0.hfe"), {})}      # S0 (protos, templates, headers) is always first: mkfs reads its proto from it
    order = ["S0"]

    def add(slot, img, zdir, pfad, name):
        if slot not in slots:
            slots[slot] = (img, {})
            order.append(slot)
        slots[slot][1].setdefault(zdir, []).append((pfad, name))

    for x in satz.dateien(d):
        if x["type"] in "cb" or x["arg"] == "leer":
            continue
        zdir, name = os.path.dirname(x["path"]), os.path.basename(x["path"])
        kind, _, arg = x["arg"].partition(":")
        if kind in ("vorl", "inc"):
            if d in ("cc1", "cc2") and kind == "inc":     # from the NEW usr (headers are installed there first)
                add("new_usr", os.path.join(work, "neu_usr.hfe"), zdir, x["path"], name)
            else:
                add("S0", os.path.join(work, "S0.hfe"), zdir, ("vorl/" if kind == "vorl" else "include/") + arg, name)
        elif kind == "lib":
            if d in ("cc1", "cc2"):
                add("new_usr", os.path.join(work, "neu_usr.hfe"), zdir, "lib/" + arg, name)
            else:
                add("libc", libc_img, zdir, "o/" + arg, name)
        elif kind == "prog":
            if d in ("cc1", "cc2"):
                # tool chain from the new usr, ed and nm from the new cmd
                src = [y for dd in ("usr", "cmd") for y in satz.dateien(dd) if y["arg"] == x["arg"] and os.path.basename(y["path"]) == name and dd != d]
                dd = [dd for dd in ("usr", "cmd") for y in satz.dateien(dd) if y["arg"] == x["arg"]][0]
                p = [y["path"] for y in satz.dateien(dd) if y["arg"] == x["arg"]][0]
                add("new_" + dd, os.path.join(work, "neu_%s.hfe" % dd), zdir, p, name)
            elif arg == "chgrp":
                add("chgrp", chgrp_img, zdir, "o/chgrp", name)
            else:
                add("res_" + os.path.basename(os.path.dirname(w9c_res[arg])), w9c_res[arg], zdir, "o/" + arg, name)
        else:
            raise ValueError(x)
    return [(s,) + slots[s] for s in order]


def zeilen_kuerzen(prefix, namen, suffix=""):
    """`prefix a b c suffix` split into lines of at most LINE characters."""
    out, cur = [], prefix
    for n in namen:
        if len(cur) + len(n) + 1 + len(suffix) > LINE and cur != prefix:
            out.append(cur + suffix)
            cur = prefix
        cur += " " + n
    if cur != prefix:
        out.append(cur + suffix)
    return out


def befehle_fuer(satz, d, slots):
    """Typed guest command lines for the target disk d: list of command strings and ("swap", image name) items.
    B (/dev/rk1) is the new disk; it is mounted on /tmp (the only free mount point besides /mnt, which A uses)."""
    M = "/tmp/"
    b = []
    pfad = lambda p: M + p        # noqa: E731
    first = True
    for slot, img, groups in slots:
        if first and slot != "S0":
            raise ValueError("S0 must come first")
        if first:
            b += [("swap", slot + ".hfe"), "/etc/mount /dev/rk0 /mnt", "/etc/mkfs /dev/rk1 /mnt/proto_%s" % d, "/etc/mount /dev/rk1 /tmp"]
            b += zeilen_kuerzen("/bin/mkdir", [pfad(x["path"]) for x in satz.dirs(d)])
            for x in satz.dateien(d):
                if x["type"] in "cb":
                    ma, mi = x["arg"].split(",")
                    b.append("/etc/mknod %s %s %s %s" % (pfad(x["path"]), x["type"], ma, mi))
                elif x["arg"] == "leer":
                    b.append(">" + pfad(x["path"]))
            first = False
        else:
            b += ["/etc/umount /dev/rk0", ("swap", slot + ".hfe"), "/etc/mount /dev/rk0 /mnt"]
        for zdir, lst in sorted(groups.items()):
            # one cp per target directory when the file names equal the source names, else one cp per file
            eq = [p for p, n in lst if n == os.path.basename(p)]
            ne = [(p, n) for p, n in lst if n != os.path.basename(p)]
            if eq:
                b += zeilen_kuerzen("/bin/cp", ["/mnt/" + p for p in eq], " %s" % (M + zdir if zdir else M[:-1]))
            for p, n in ne:
                b.append("/bin/cp /mnt/%s %s" % (p, pfad((zdir + "/" if zdir else "") + n)))
    b += ["/etc/umount /dev/rk0"]
    # attributes: modes, then group 0 (the session runs with gid 1 = the passwd gid of root, so every other entry already has gid 1)
    alle = satz.e[d]
    bym = {}
    for x in alle:
        bym.setdefault(x["mode"], []).append(pfad(x["path"]))
    for mo, ps in sorted(bym.items()):
        b += zeilen_kuerzen("/bin/chmod %o" % mo, ps)
    b += zeilen_kuerzen("/bin/chgrp 0", [pfad(x["path"]) for x in alle if x["gid"] == 0])
    gnicht = [x for x in alle if x["gid"] not in (0, 1)]
    assert not gnicht, gnicht
    b += ["/etc/umount /dev/rk1", "sync"]
    return b


# ------------------------------------------------------------------------------------------------ host-made disks
def blank(img):
    """A blank formatted medium (empty tar disk of the MUTOS layout, no MUTOS file system): the guest `mkfs` writes the file system."""
    if os.path.exists(img):
        os.remove(img)
    run(dt(), "create", img, "--fs", "tar_ss77_26x128_leer")


def proto_text(satz, d):
    fsize, inodes = satz.fs[d]
    mode, gid = satz.root[d]
    return "/dev/null\n%d %d\nd--%03o 0 %d\n$\n" % (fsize, inodes, mode & 0o777, gid)


def put_dateien(img, dateien, inodes):
    """New MUTOS disk (host-made helper disk, mtime 1987) with {path: bytes}."""
    if os.path.exists(img):
        os.remove(img)
    run(dt(), "create", img, "--fs", "mutos8k_26x128_mfm", "--inodes", str(inodes))
    st = tempfile.mkdtemp(prefix="w9d_")
    try:
        for pf, b in dateien.items():
            q = os.path.join(st, pf)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            open(q, "wb").write(b)
        t = int(MTIME)
        for r, ds, fs in os.walk(st):
            for x in ds + fs:
                os.utime(os.path.join(r, x), (t, t))
        run(dt(), "put", img, st)
    finally:
        shutil.rmtree(st, ignore_errors=True)
    for pf in dateien:
        run(dt(), "attr", img, pf, "--mode", "0644", "--uid", "0", "--gid", "0", "--mtime", MTIME)


def header_quellen(ersatz):
    """{name: bytes} of the 14 headers; those without a source in userspace/include/ must come from --include-ersatz DIR."""
    fehlt = []
    d = {}
    for x in sorted(h["path"][len("include/"):] for h in Satz().e["usr"] if h["path"].startswith("include/") and h["type"] == "-"):
        p = os.path.join(INCL, x)
        if not os.path.isfile(p) and ersatz:
            p = os.path.join(ersatz, x)
        if os.path.isfile(p):
            d[x] = open(p, "rb").read()
        else:
            fehlt.append(x)
    return d, fehlt


def s0_bauen(satz, work, ersatz):
    heads, fehlt = header_quellen(ersatz)
    if fehlt:
        raise SystemExit("headers without a source in userspace/include/ (owner decision open, README there): %s\n"
                         "  for a trial run give --include-ersatz DIR with these files (not committed)" % " ".join(fehlt))
    d = {"include/" + k: v for k, v in heads.items()}
    for n in os.listdir(VORL):
        d["vorl/" + n] = open(os.path.join(VORL, n), "rb").read()
    for x in DISKS:
        d["proto_" + x] = proto_text(satz, x).encode()
    img = os.path.join(work, "S0.hfe")
    put_dateien(img, d, len(d) + 16)
    return img




def bootstrap_root(work, w9c_res, chgrp_img):
    """Copy of the original root + the guest-built tools (host `put`; date and getty removed for space).  It only RUNS the sessions."""
    img = os.path.join(work, "bootstrap_root.hfe")
    shutil.copyfile(orig_img("root"), img)
    for p in ("bin/date", "etc/getty"):
        run(dt(), "rm", img, p)
    tmp = tempfile.mkdtemp(prefix="w9dbs_")
    try:
        for n, ziel in (("mkfs", "etc"), ("mknod", "etc"), ("mkdir", "bin"), ("cp", "bin"), ("ln", "bin"), ("chmod", "bin"),
                        ("echo", "bin"), ("chgrp", "bin")):
            src = chgrp_img if n == "chgrp" else w9c_res[n]
            run(dt(), "get", src, "o/" + n, "--to", os.path.join(tmp, "g"))
            os.makedirs(os.path.join(tmp, "st", ziel), exist_ok=True)
            shutil.copyfile(os.path.join(tmp, "g", "o", n), os.path.join(tmp, "st", ziel, n))
            os.chmod(os.path.join(tmp, "st", ziel, n), 0o755)
        for r, ds, fs in os.walk(os.path.join(tmp, "st")):
            for x in ds + fs:
                os.utime(os.path.join(r, x), (int(MTIME), int(MTIME)))
        run(dt(), "put", img, os.path.join(tmp, "st"))
        for ziel, n in (("etc", "mkfs"), ("etc", "mknod"), ("bin", "mkdir"), ("bin", "cp"), ("bin", "ln"), ("bin", "chmod"), ("bin", "echo"),
                        ("bin", "chgrp")):
            run(dt(), "attr", img, "%s/%s" % (ziel, n), "--mode", "0755", "--uid", "0", "--gid", "0")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return img


# ------------------------------------------------------------------------------------------------ guest session
def dbg_skript(arbeit, befehle, frist, a0):
    """k1520dbg script: A = first source disk, B = the new disk, C = the bootstrap root.  Every command is typed as `(CMD) >>/L 2>&1;echo ENDE""N`
    (the empty quotes keep the typed text different from the marker the debugger waits for); /L on the bootstrap root collects the messages."""
    z = ["g 80000000", "keys BOOT\\sMUTOS\\r", "g 100000000", "eject A",
         "mount A %s/%s udos_ss77" % (arbeit, a0), "mount B %s/B.hfe udos_ss77" % arbeit, "mount C %s/C.hfe udos_ss77" % arbeit,
         "keys r", "g 100000000", "keys root\\r", "g 100000000", "keys PATH=/bin:/etc\\r", "g 26000000"]
    i = 0
    first = True
    for k in befehle:
        if isinstance(k, tuple):
            if first and k[1] == a0:
                first = False
                continue
            z += ["eject A", "mount A %s/%s udos_ss77" % (arbeit, k[1]), "g 20000000"]
            continue
        first = False
        i += 1
        z.append("keys (%s)\\s>>/L\\s2>&1;echo\\sENDE\"\"%d\\r" % (k.replace(" ", "\\s"), i))
        z.append('gscreen "ENDE%d" %d' % (i, frist))
        z.append("g 4000000")
    z += ["keys sync;echo\\sENDE\"\"S\\r", 'gscreen "ENDES" 300000000', "g 60000000", "q"]
    return "\n".join(z) + "\n"


def sitzung(arbeit, boot, b_img, c_img, quellen, befehle, frist=6_000_000_000):
    """Run one guest boot.  quellen: {image name in `arbeit`: path}; the first swap item names the disk that is in A first.
    Returns (B image after the run, C image after the run, log, wall seconds)."""
    shutil.rmtree(arbeit, ignore_errors=True)
    os.makedirs(arbeit)
    shutil.copyfile(boot, os.path.join(arbeit, "boot.hfe"))
    shutil.copyfile(b_img, os.path.join(arbeit, "B.hfe"))
    shutil.copyfile(c_img, os.path.join(arbeit, "C.hfe"))
    for n, p in quellen.items():
        shutil.copyfile(p, os.path.join(arbeit, n))
    a0 = next(k[1] for k in befehle if isinstance(k, tuple))
    skript = os.path.join(arbeit, "lauf.dbg")
    open(skript, "w").write(dbg_skript(arbeit, befehle, frist, a0))
    log = os.path.join(arbeit, "lauf.log")
    t0 = time.time()
    with open(log, "w") as lf:
        subprocess.run(emu.tool_cmd("k1520dbg") + ["--rw", "--em", "em256", "--laufwerke", "K5601,K5601,K5601",
                       os.path.join(arbeit, "boot.hfe"), "-x", skript], stdout=lf, stderr=subprocess.STDOUT, cwd=REPO)
    return os.path.join(arbeit, "B.hfe"), os.path.join(arbeit, "C.hfe"), log, time.time() - t0


def boot_platte(w9c_dir):
    """Boot disk: the w9c run's own (guest-built kernel via MKERN) when it exists, else the original UDOS boot disk."""
    p = os.path.join(w9c_dir, "kernel_boot", "lade.hfe")
    if os.path.isfile(p):
        return p, "own (guest-built kernel, MKERN)"
    import gast_as
    return gast_as.disk(gast_as.PLATTEN["boot.hfe"]), "original UDOS boot disk"


# ------------------------------------------------------------------------------------------------ libc job (guest)
def libc_member_quelle(n):
    """(path, kind) of the source of libc member n: userspace/libc/NAME.s|.c, else the V7 text (gen, stdio)."""
    for p, k in ((os.path.join(LIBC, n + ".s"), "s"), (os.path.join(LIBC, n + ".c"), "c"),
                 (os.path.join(V7LIBC, "gen", n + ".c"), "c"), (os.path.join(V7LIBC, "stdio", n + ".c"), "c")):
        if os.path.isfile(p):
            return p, k
    raise KeyError(n)


R130 = ("popen", "system")      # members the original c2 compiled with the rule R130 (c2x letter b of the variant c2xc0, wk_w8.md Befund 2)


def libc_namen(probe=None):
    return [l.strip()[:-2] for l in open(os.path.join(LIBC, "libc.order")) if l.strip()][:probe]


def libc_script(namen, mit_crt, cc="cc -O", asx=None):
    """(files, script lines) that compile/assemble `namen` (+ crt0, mcrt0) into /tmp/o/NAME.o and truncate each source after use."""
    d = {}
    mk = [": 'libc members, generated by w9d.py, do not edit'", "cd /tmp/o", ">/tmp/err"]
    for n in namen + (["crt0", "mcrt0"] if mit_crt else []):
        if n in ("crt0", "mcrt0"):
            p, k = os.path.join(LIBC, n + ".s"), "s"
        else:
            p, k = libc_member_quelle(n)
        d["s/%s.%s" % (n, k)] = (open(p, "rb").read(), "0644")
        if k == "c":
            # W8b: compiler passes by `cc -S` (= cpp, c0, c1, c2: the same text `cc -c` hands to the assembler), then the assembler variant asx
            # (-DASX, wk_w8b.md): the shipped libc.a was assembled by an older `as` that gives the ~f debug labels the TEXT location counter
            mk.append("%s -S -I/tmp/h /tmp/s/%s.c >>/tmp/err 2>&1" % (cc, n))
            mk.append("/tmp/asx -u -o %s.o %s.s >>/tmp/err 2>&1" % (n, n))
            mk.append(">%s.s" % n)
        else:
            mk.append("/tmp/asx -u -o %s.o /tmp/s/%s.s >>/tmp/err 2>&1" % (n, n))
        mk.append(">/tmp/s/%s.%s" % (n, k))
    mk.append("cd /")
    d["mk"] = ("\n".join(mk).encode() + b"\n", "0644")
    for h in EXTRA_INC:
        d["h/" + h] = (open(os.path.join(V7INC, h), "rb").read(), "0644")
    d["o/KEEP"] = (b"", "0644")
    d["err"] = (b"", "0644")
    if asx is not None:
        d["asx"] = (asx, "0755")
    for i in range(1, 10):
        d["fertig%d" % i] = (b"ENDE%d\n" % i, "0644")
    d["fertigs"] = (b"ENDES\n", "0644")
    return d


def libc_dates():
    """{member file name: seconds} = the date fields of the member headers of the shipped libc.a (measured, userspace/libc/libc.dates)."""
    return {l.split()[0]: int(l.split()[1]) for l in open(os.path.join(LIBC, "libc.dates")) if l.strip()}


def libc_merge_dateien(ar_bytes, laeufe):
    """Work disk of the merge boot: `ar` (0755, from the w9c result) and one script per run [(disk key, [members])]: `cat` the run's objects
    from drive A (on /mnt) and `ar q` them in the shipped order (objects are truncated after use)."""
    d = {"ar": (ar_bytes, "0755"), "o/KEEP": (b"", "0644"), "err": (b"", "0644"), "fertigs": (b"ENDES\n", "0644")}
    # W8b: `ar q` takes the member date from the file's modification time: settime (built first, while /usr is in drive A) sets the date of the shipped member
    d["s/settime.c"] = (open(os.path.join(LIBC, "settime.c"), "rb").read(), "0644")
    d["mset"] = (b"cd /tmp\ncc -O -s -o /tmp/settime /tmp/s/settime.c >/tmp/err0 2>&1\n>/tmp/s/settime.c\ncd /\n", "0644")
    dat = libc_dates()
    for i in range(1, 3 * len(laeufe) + 3):        # w9c.dbg_skript waits for `cat /tmp/fertigN` of every typed command
        d["fertig%d" % i] = (b"ENDE%d\n" % i, "0644")
    for i, (key, namen) in enumerate(laeufe, 1):
        mk = ["cd /tmp/o", ">/tmp/err%d" % i]
        for n in namen:
            mk += ["cat /mnt/o/%s.o >%s.o" % (n, n), "/tmp/settime %s.o %d >>/tmp/err%d 2>&1" % (n, dat[n + ".o"], i),
                   "/tmp/ar q libc.a %s.o >>/tmp/err%d 2>&1" % (n, i), ">%s.o" % n]
        if i == 1:
            mk += ["cat /mnt/o/crt0.o >crt0.o", "cat /mnt/o/mcrt0.o >mcrt0.o"]
        mk.append("cd /")
        d["m%d" % i] = ("\n".join(mk).encode() + b"\n", "0644")
    return d


def libc_lauf(work, ar_bytes, asx, boot, w9c_dir, probe=None, teile=4, nur_merge=False):
    """libc: `teile` parallel compile boots (original usr/root as in w9c, B = work disk on /tmp), one boot for the R130 members (xcc + the
    c2x variant c2xc0 of the w9c run, switch -Xb) and one merge boot (`ar q` in the shipped member order).  Result disk: o/libc.a o/crt0.o o/mcrt0.o."""
    import json
    import threading
    import w9c
    namen = libc_namen(probe)
    n = len(namen)
    ber = [namen[k * n // teile:(k + 1) * n // teile] for k in range(teile)]           # partition of the whole order
    teil_von = {m: k for k, l in enumerate(ber) for m in l}
    res = {}

    def teil(k):
        d = libc_script([m for m in ber[k] if m not in R130], k == 0, asx=asx)
        img = os.path.join(work, "libc_t%d_arbeit.hfe" % (k + 1))
        w9c.hfe_bauen(img, d, w9c.inodes_fuer(d, 40 + 2 * len(ber[k])))
        out, sek, log = w9c.sitzung(os.path.join(work, "lauf_libc_t%d" % (k + 1)), img, ["sh /tmp/mk"], boot=boot,
                                    frist=3_000_000_000 if probe else 60_000_000_000)
        res[k] = (out, sek)
        print("libc part %d: %d members, guest %.0f s wall, %s KB free after, log %s" % (k + 1, len(ber[k]), sek, w9c.freie_kb(out), log), flush=True)

    def teil_r130():
        st = json.load(open(os.path.join(w9c_dir, "alles_state.json")))
        xcc, var = st["xcc"]["disk"], st["var_c2xc0"]["disk"]
        d = libc_script([m for m in namen if m in R130], False, "/tmp/xcc -O -Xb", asx=asx)
        d["xcc"] = (b"placeholder, replaced in the guest by cat from the stage 0 disk\n", "0755")
        d["c2x"] = (b"placeholder, replaced in the guest by cat from the variant disk\n", "0755")
        img = os.path.join(work, "libc_r130_arbeit.hfe")
        w9c.hfe_bauen(img, d, w9c.inodes_fuer(d, 40))
        bef = ["/etc/umount /dev/rk0", ("swap", "xcc.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0",
               ("swap", "var.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0", ("swap", "usr.hfe"),
               "/etc/mount /dev/rk0 /usr;sh /tmp/mk"]
        out, sek, log = w9c.sitzung(os.path.join(work, "lauf_libc_r130"), img, bef, boot=boot, extra={"xcc.hfe": xcc, "var.hfe": var},
                                    frist=3_000_000_000 if probe else 20_000_000_000)
        res["r"] = (out, sek)
        print("libc R130 part (popen, system): guest %.0f s wall, %s KB free after, log %s" % (sek, w9c.freie_kb(out), log), flush=True)

    ths = []
    if nur_merge:
        res = {k: (os.path.join(work, "lauf_libc_t%d" % (k + 1), "work.hfe"), 0) for k in range(teile)}
        if any(m in R130 for m in namen):
            ths.append(threading.Thread(target=teil_r130))
    else:
        ths = [threading.Thread(target=teil, args=(k,)) for k in range(teile)]
        if any(m in R130 for m in namen):
            ths.append(threading.Thread(target=teil_r130))
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    if len(res) != teile + (1 if any(m in R130 for m in namen) else 0):
        raise SystemExit("a compile part failed")
    # merge runs: consecutive members from the same disk are one script
    laeufe = []
    for m in namen:
        key = "r" if m in R130 else teil_von[m]
        if laeufe and laeufe[-1][0] == key:
            laeufe[-1][1].append(m)
        else:
            laeufe.append((key, [m]))
    d = libc_merge_dateien(ar_bytes, laeufe)
    img = os.path.join(work, "libc_merge_arbeit.hfe")
    w9c.hfe_bauen(img, d, w9c.inodes_fuer(d, 40 + 2 * n))
    extra = {}
    befehle = ["sh /tmp/mset"]
    for i, (key, ms) in enumerate(laeufe, 1):
        nm = "t%s.hfe" % (key + 1 if key != "r" else "r")
        extra[nm] = res[key][0]
        befehle += ["/etc/umount /dev/rk0", ("swap", nm), "/etc/mount /dev/rk0 /mnt", "sh /tmp/m%d" % i]
    out, sek, log = w9c.sitzung(os.path.join(work, "lauf_libc_merge"), img, befehle, boot=boot, extra=extra,
                                frist=3_000_000_000 if probe else 20_000_000_000, schirm=bool(probe))
    print("libc merge: guest %.0f s wall (%d runs), %s KB free after, log %s" % (sek, len(laeufe), w9c.freie_kb(out), log))
    return out


def hol(img, pfad):
    """Bytes of one file of a disk image."""
    import w9dfs as F
    t = tempfile.mkdtemp(prefix="w9dh_")
    try:
        return F.holen(img, pfad, t)
    finally:
        shutil.rmtree(t, ignore_errors=True)


def sitzungen_plan(a, satz, res, chgrp_img, libc_img, work):
    """{disk: (slots, commands)} for the disks of --nur (default all)."""
    out = {}
    for d in (a.nur.split(",") if a.nur else ["root", "cmd", "bin", "usr", "cc1", "cc2"]):
        slots = quellplatten(satz, d, res, chgrp_img, libc_img, work)
        out[d] = (slots, befehle_fuer(satz, d, slots))
    return out


def cmd_plan(a):
    work = os.path.abspath(a.work)
    satz = Satz()
    res = ergebnis_platten(os.path.abspath(a.w9c))
    for d, (slots, b) in sitzungen_plan(a, satz, res, os.path.join(work, "lauf_chgrp", "work.hfe"), os.path.join(work, "libc_neu.hfe"), work).items():
        print("== %s: %d slots, %d typed lines, %d swaps" % (d, len(slots), sum(1 for x in b if not isinstance(x, tuple)),
                                                           sum(1 for x in b if isinstance(x, tuple))))
        for x in b:
            print("   swap " + x[1] if isinstance(x, tuple) else "   " + x)
    return 0


def cmd_bau(a):
    """Guest boots, one per new disk: root cmd bin usr (independent), then cc1 cc2 (their sources are the NEW usr and cmd)."""
    import w9c
    work = os.path.abspath(a.work)
    w9c_dir = os.path.abspath(a.w9c)
    satz = Satz()
    res = ergebnis_platten(w9c_dir)
    chgrp_img = os.path.join(work, "lauf_chgrp", "work.hfe")
    libc_img = os.path.join(work, "libc_neu.hfe")
    if not os.path.isfile(chgrp_img):
        raise SystemExit("missing %s (run `w9c.py chgrp --work W` first)" % chgrp_img)
    if any(d in ("usr", "cc2") for d in (a.nur.split(",") if a.nur else DISKS)) and not os.path.isfile(libc_img):
        raise SystemExit("missing %s (run `w9d.py libc` first)" % libc_img)
    boot, wer = boot_platte(w9c_dir)
    print("boot disk: %s" % wer)
    if a.neu or not os.path.isfile(os.path.join(work, "S0.hfe")):
        s0_bauen(satz, work, a.include_ersatz)
    cimg = os.path.join(work, "bootstrap_root.hfe")
    if a.neu or not os.path.isfile(cimg):
        bootstrap_root(work, {n: p for n, p in res.items()}, chgrp_img)
    plan = sitzungen_plan(a, satz, res, chgrp_img, libc_img, work)
    for d, (slots, b) in plan.items():
        blank_img = os.path.join(work, "leer_%s.hfe" % d)
        blank(blank_img)
        quellen = {}
        for slot, img, _g in slots:
            quellen[slot + ".hfe"] = os.path.join(work, "S0.hfe") if slot == "S0" else img
        arb = os.path.join(work, "lauf_bau_" + d)
        nb = sum(1 for x in b if not isinstance(x, tuple))
        print("disk %s: %d typed lines, %d source disks" % (d, nb, len(slots)), flush=True)
        bimg, cout, log, sek = sitzung(arb, boot, blank_img, cimg, quellen, b)
        neu = os.path.join(work, "neu_%s.hfe" % d)
        shutil.copyfile(bimg, neu)
        print("disk %s done: guest %.0f s wall, %s; check: %s" % (d, sek, neu, run(dt(), "check", neu).strip().splitlines()[-1]), flush=True)
        try:
            print(hol(cout, "L").decode("latin-1")[:2000])
        except RuntimeError:
            pass
    return 0


# expected differences (explained in doc/userspace/wk_w9d.md and doc/from_scratch/09_systemdisketten.md)
ERWARTET = {
    ("root", "etc/mtab"): "mtab of the original is residue of a running system (256 B of old mount entries); new: empty file (owner decision 2)",
    ("root", "etc/utmp"): "utmp of the original is residue (one login record); new: empty file (owner decision 2)",
    ("usr", "lib/libc.a"): "own libc.a: 29 members differ in the symbol table only (E/A classes, wk_w8.md; popen/system are built with R130), archive member dates differ",
    ("cc2", "lib/libc.a"): "own libc.a: 29 members differ in the symbol table only (E/A classes, wk_w8.md; popen/system are built with R130), archive member dates differ",
    ("usr", "lib/crt0.o"): "own crt0.o: value of the section symbols BSS_B/crt0_s_d differs (wk_w8.md finding 7)",
    ("cc2", "lib/crt0.o"): "own crt0.o: value of the section symbols BSS_B/crt0_s_d differs (wk_w8.md finding 7)",
    ("usr", "lib/mcrt0.o"): "own mcrt0.o: value of the section symbol mcrt0_s_ differs (wk_w8.md finding 7)",
    ("cc2", "lib/mcrt0.o"): "own mcrt0.o: value of the section symbol mcrt0_s_ differs (wk_w8.md finding 7)",
}


def libc_gliedvergleich(neu, alt):
    """Member-wise comparison of two libc.a: (names equal and in order, #members, #bodies equal, #sections equal, #only symbol table differs)."""
    import objformat as O
    from w9_libc import sectionseq
    a, b = O.Archiv.lesen(neu), O.Archiv.lesen(alt)
    namen = [m.name for m in a.mitglieder] == [m.name for m in b.mitglieder]
    gleich = sect = 0
    kopf = 0
    for x, y in zip(a.mitglieder, b.mitglieder):
        if x.daten == y.daten:
            gleich += 1
            sect += 1
        elif sectionseq(O.Objekt.lesen(x.daten), O.Objekt.lesen(y.daten)):
            sect += 1
        if (x.uid, x.gid, x.mode) != (y.uid, y.gid, y.mode):
            kopf += 1
    return namen, len(a.mitglieder), gleich, sect, kopf, sum(1 for x, y in zip(a.mitglieder, b.mitglieder) if x.datum != y.datum)


def vergleich_platte(d, neu, tmp):
    """Compare the new disk `neu` with the original of `d`; returns (list of error lines, list of info lines)."""
    import w9dfs as F
    alt = orig_img(d)
    fehler, info = [], []
    ea, en = F.eintraege(alt), F.eintraege(neu)
    ra, rn = F.rohbild(alt), F.rohbild(neu)
    sa, sn = F.superblock(ra), F.superblock(rn)
    if (sa["isize"], sa["fsize"]) != (sn["isize"], sn["fsize"]):
        fehler.append("%s: superblock isize/fsize %s != %s" % (d, (sn["isize"], sn["fsize"]), (sa["isize"], sa["fsize"])))
    ia, in_ = F.inode(ra, 2), F.inode(rn, 2)
    for k in ("mode", "uid", "gid", "nlink", "size"):
        if ia[k] != in_[k]:
            (info if k == "size" else fehler).append("%s: root directory %s %s != %s" % (d, k, in_[k], ia[k]))
    for p in sorted(set(ea) | set(en)):
        if p not in en:
            fehler.append("%s: %s missing" % (d, p))
            continue
        if p not in ea:
            fehler.append("%s: %s extra" % (d, p))
            continue
        a, n = ea[p], en[p]
        for k in ("type", "mode", "uid", "gid", "nlink", "rdev"):
            if a[k] != n[k]:
                fehler.append("%s: %s %s: %s != original %s" % (d, p, k, n[k], a[k]))
        if a["type"] == "d" and a["size"] != n["size"]:
            info.append("%s: directory %s size %s != original %s" % (d, p, n["size"], a["size"]))
        if a["type"] == "-":
            ca = F.holen(alt, p, os.path.join(tmp, "a", d))
            cn = F.holen(neu, p, os.path.join(tmp, "n", d))
            if ca != cn:
                why = ERWARTET.get((d, p))
                if p.endswith("libc.a"):
                    r = libc_gliedvergleich(cn, ca)
                    why = (why or "") + " [members equal order %s, %d members, %d bytewise equal, %d sections equal, %d header(uid/gid/mode) differ, %d dates differ]" % r
                (info if why else fehler).append("%s: %s content differs (%d B vs original %d B)%s" % (
                    d, p, len(cn), len(ca), ": " + why if why else ""))
        if a["mtime"] != n["mtime"]:
            info.append(None)       # counted only
    nm = sum(1 for x in info if x is None)
    info = [x for x in info if x is not None]
    info.append("%s: mtime differs on %d of %d entries (not an error)" % (d, nm, len(ea)))
    return fehler, info


def cmd_vergleich(a):
    work = os.path.abspath(a.work)
    tmp = tempfile.mkdtemp(prefix="w9dv_")
    alle_f = []
    try:
        for d in (a.nur.split(",") if a.nur else DISKS):
            neu = os.path.join(work, "neu_%s.hfe" % d)
            if not os.path.isfile(neu):
                print("%s: no new disk %s" % (d, neu))
                alle_f.append(d)
                continue
            f, i = vergleich_platte(d, neu, tmp)
            print("== %s: %d errors, %d informational" % (d, len(f), len(i)))
            for x in f:
                print("  ERROR", x)
            for x in i:
                print("  info ", x)
            alle_f += f
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("vergleich: %s" % ("no errors" if not alle_f else "%d errors" % len(alle_f)))
    return 0 if not alle_f else 1


def cmd_zaehlen(a):
    """Disks, disk changes and machine time of the guest boots under --work (logic of w9c_zaehlen.py: `eject X` lines of lauf.dbg,
    last `c-cyc=` of lauf.log, A5120 clock 2457600 Hz).  Groups: chgrp helper, libc (4 compile boots + merge), the six disk boots, the proof boot."""
    import re
    from w9c_zaehlen import boot_werte
    work = os.path.abspath(a.work)
    gruppen = [("chgrp", ["lauf_chgrp"]), ("libc", ["lauf_libc_t1", "lauf_libc_t2", "lauf_libc_t3", "lauf_libc_t4", "lauf_libc_r130", "lauf_libc_merge"]),
               ("disks", ["lauf_bau_" + d for d in ["root", "cmd", "bin", "usr", "cc1", "cc2"]]), ("proof", ["lauf_funktion"])]
    tw = tc = 0
    bilder_alle = set()
    for g, ds in gruppen:
        gw = gc = 0
        for e in ds:
            d = os.path.join(work, e)
            if not os.path.isfile(os.path.join(d, "lauf.dbg")):
                continue
            w, eigen, bilder, c = boot_werte(d)
            dbg = open(os.path.join(d, "lauf.dbg")).read()
            ims = sorted({os.path.basename(m) for m in re.findall(r"^mount [A-D] (\S+)", dbg, re.M)})
            bilder_alle |= {(e, x) for x in ims if x not in ("boot.hfe", "B.hfe", "C.hfe", "root.hfe", "usr.hfe", "work.hfe")}
            print("%-8s %-16s changes %3d  machine %6s s  source disks %d" % (g, e, w, "%.0f" % (c / TAKT_HZ) if c else "?", len([x for x in ims if x.endswith(".hfe") and x not in ("boot.hfe", "B.hfe", "C.hfe", "root.hfe", "usr.hfe", "work.hfe")])))
            gw += w
            gc += c or 0
        print("%-8s total: changes %d, machine time %.0f s = %.2f h" % (g, gw, gc / TAKT_HZ, gc / TAKT_HZ / 3600))
        if g != "proof":
            tw += gw
            tc += gc
    print("TOTAL (without proof): disk changes %d, machine time %.0f s = %.2f h" % (tw, tc / TAKT_HZ, tc / TAKT_HZ / 3600))
    return 0


FUNKTION_C = "main()\n{\n\tint i, s;\n\ts = 0;\n\tfor (i = 1; i <= 100; i++)\n\t\ts += i;\n\tprintf(\"summe = %d\\n\", s);\n}\n"


def cmd_funktion(a):
    """Functional proof 1: boot with our own boot disk and the NEW root and usr (cmd in drive A would be the next step), list the tree,
    compile and run a small C program with the new cc/libc.a/crt0.o, read the answers back from the work disk."""
    import w9c
    work = os.path.abspath(a.work)
    boot, wer = boot_platte(os.path.abspath(a.w9c))
    print("boot disk:", wer)
    os.environ["MUTOS_ROOT_DISK"] = os.path.join(work, "neu_root.hfe")
    if os.path.isfile(os.path.join(work, "neu_usr.hfe")):
        os.environ["MUTOS_USR_DISK"] = os.path.join(work, "neu_usr.hfe")
    else:
        print("(no new usr yet: original usr in drive A)")
    d = {"t2.c": (FUNKTION_C.encode(), "0644"), "o/KEEP": (b"", "0644")}
    for i in range(1, 8):
        d["fertig%d" % i] = (b"ENDE%d\n" % i, "0644")
    d["fertigs"] = (b"ENDES\n", "0644")
    img = os.path.join(work, "funktion_arbeit.hfe")
    w9c.hfe_bauen(img, d, w9c.inodes_fuer(d, 60))
    befehle = ["ls -l / /bin /etc /usr /usr/bin /usr/lib /usr/include >/tmp/o/ls.out 2>&1",
               "ls /usr/include/sys >/tmp/o/sh.out 2>&1",
               "cc -O -s -o /tmp/o/t2 /tmp/t2.c >/tmp/o/cc.out 2>&1",
               "/tmp/o/t2 >/tmp/o/run.out 2>&1",
               "ls -l /tmp/o >/tmp/o/lst.out 2>&1"]
    out, sek, log = w9c.sitzung(os.path.join(work, "lauf_funktion"), img, befehle, boot=boot)
    r = w9c.holen(out, ["o/ls.out", "o/sh.out", "o/cc.out", "o/run.out", "o/lst.out"], os.path.join(work, "lauf_funktion", "ergebnis"))
    for k, v in r.items():
        print("--- %s\n%s" % (k, (v or b"(missing)").decode("latin-1").rstrip()))
    ok = r["o/run.out"] is not None and b"summe = 5050" in r["o/run.out"] and not (r["o/cc.out"] or b"").strip()
    print("funktion: %s (guest %.0f s)" % ("OK" if ok else "FAILED", sek))
    return 0 if ok else 1


def asx_bytes(w9c_dir, img=None):
    """The assembler variant asx (w9c job instage_asx, `as` with -DASX) built in the guest: o/as of its result disk (read only)."""
    st = json.load(open(os.path.join(w9c_dir, "alles_state.json")))
    img = img or st.get("instage_asx", {}).get("disk") or os.path.join(w9c_dir, "lauf_instage_asx", "work.hfe")
    if not os.path.isfile(img):
        raise SystemExit("missing %s (run `w9c.py instage asx ...` / the job instage_asx of `w9c.py alles` first)" % img)
    return hol(img, "o/as")


def cmd_libc(a):
    w9c_dir = os.path.abspath(a.w9c)
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    res = ergebnis_platten(w9c_dir)
    boot, _wer = boot_platte(w9c_dir)
    out = libc_lauf(work, hol(res["ar"], "o/ar"), asx_bytes(w9c_dir, a.asx), boot, w9c_dir, a.probe, nur_merge=a.nur_merge)
    if a.probe:
        return 0
    shutil.copyfile(out, os.path.join(work, "libc_neu.hfe"))
    print("result disk", os.path.join(work, "libc_neu.hfe"))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["messen", "libc", "bau", "vergleich", "zaehlen", "plan", "funktion"])
    ap.add_argument("--w9c", default=os.path.join(REPO, "userspace", "w9c", "work"), help="a finished w9c alles run (read only)")
    ap.add_argument("--work", default=os.path.join(REPO, "userspace", "w9d", "work"))
    ap.add_argument("--nur", help="bau: only these disks")
    ap.add_argument("--asx", help="libc: result disk of the guest build of the assembler variant (w9c.py instage asx), default: the w9c run's job instage_asx")
    ap.add_argument("--include-ersatz", help="folder with the headers that have no source in userspace/include/ (trial only)")
    ap.add_argument("--probe", type=int, help="libc: only the first N members, with a screen dump (debugging)")
    ap.add_argument("--nur-merge", action="store_true", help="libc: reuse the compile parts of the last run, only merge (debugging)")
    ap.add_argument("--neu", action="store_true", help="bau: rebuild S0 and the bootstrap root (else kept if present)")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.check:
            return check()
        if a.cmd == "messen":
            dt()
            return messen()
        if a.cmd == "libc":
            dt()
            return cmd_libc(a)
        if a.cmd == "plan":
            return cmd_plan(a)
        if a.cmd == "vergleich":
            dt()
            return cmd_vergleich(a)
        if a.cmd == "funktion":
            dt()
            return cmd_funktion(a)
        if a.cmd == "zaehlen":
            return cmd_zaehlen(a)
        if a.cmd == "bau":
            dt()
            return cmd_bau(a)
        print(__doc__)
        return 2
    except Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return SKIP


GUIDE = os.path.join(REPO, "doc", "from_scratch", "09_systemdisketten.md")


def check():
    """Self test: table parses, every source resolves, the guide quotes every template verbatim.  Exit 77 without emulator."""
    if emu.fehlt():
        print("w9d check: skipped (no emulator)")
        return SKIP
    satz = Satz()
    import w9c
    namen = {n for g, ps in w9c.GRUPPEN for n in ps.split()} | set(w9c.STUFENPROG) | {"chgrp"}
    fehler = []
    for d in DISKS:
        if d not in satz.fs or d not in satz.root:
            fehler.append("no FS/ROOT line for " + d)
        for x in satz.dateien(d):
            k, _, arg = x["arg"].partition(":")
            if x["type"] in "cb":
                continue
            if k == "prog" and arg not in namen:
                fehler.append("%s %s: no w9c job for program %s" % (d, x["path"], arg))
            if k == "vorl" and not os.path.isfile(os.path.join(VORL, arg)):
                fehler.append("%s: template %s missing" % (x["path"], arg))
        for x in satz.e[d]:
            if x["gid"] not in (0, 1):
                fehler.append("%s %s: gid %d needs a second chgrp value" % (d, x["path"], x["gid"]))
    order = [l.strip() for l in open(os.path.join(LIBC, "libc.order")) if l.strip()]
    for n in order:
        try:
            libc_member_quelle(n[:-2])
        except KeyError:
            fehler.append("libc member %s without source" % n)
    if list(libc_dates()) != order:       # W8b: the member dates of the shipped archive, in the order of libc.order
        fehler.append("libc.dates does not list the members of libc.order in the same order")
    if not os.path.isfile(os.path.join(LIBC, "settime.c")):
        fehler.append("userspace/libc/settime.c missing (build helper of the member dates)")
    if os.path.isfile(GUIDE):
        g = open(GUIDE).read()
        for n in sorted(os.listdir(VORL)):
            if open(os.path.join(VORL, n)).read() not in g:
                fehler.append("guide %s does not quote the template %s verbatim" % (os.path.basename(GUIDE), n))
    for f in fehler:
        print("w9d check: " + f)
    heads, fehlt = header_quellen(None)
    for x in fehlt:
        fehler.append("header source userspace/include/%s missing" % x)
    try:        # byte for byte against the original usr disk (when it is there): the headers are sources, the original is the reference
        import w9dfs as F
        t = tempfile.mkdtemp(prefix="w9dc_")
        gl = 0
        for x, b in heads.items():
            if F.holen(orig_img("usr"), "include/" + x, t) != b:
                fehler.append("header %s differs from the original usr disk" % x)
            else:
                gl += 1
        print("w9d check: %d of %d headers identical with the original usr disk" % (gl, len(heads)))
        shutil.rmtree(t, ignore_errors=True)
    except Fehlt:
        pass
    print("w9d check:", "FAILED" if fehler else "ok")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
