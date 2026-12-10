"""w9c: the disk set for rebuilding programs INSIDE the guest (plan 52 W9c1, doc/userspace/wk_w9c1.md).

  python3 -I tools/userspace/w9c.py plan   [--programme a,b,..] [--kap KB]        # host only: packing plan + sizes
  python3 -I tools/userspace/w9c.py bau    [--programme a,b,..] [--work DIR]      # quell1..n.hfe, bauwz.hfe, ausgang.hfe
  python3 -I tools/userspace/w9c.py lauf   QUELLDISK PROG [PROG..] [--work DIR]   # boot + `sh /mnt/bau PROG..` in the guest
  python3 -I tools/userspace/w9c.py vergleich AUSGANG.hfe PROG..                  # cmp the guest results with the original disks
  python3 -I tools/userspace/w9c.py --check                                       # self test, exit 77 without emulator

Drive constraint (measured, doc): the guest has four drives A..D = /dev/rk0..3.  A = /tmp (empty scratch AND output, `ausgang`),
B = /usr, C = root, D = ONE disk of the set (/mnt).  So only one disk of the set is mounted at a time and every disk of the set
must carry what its builds need.  `quellN` = tool core + the sources, headers, libc_alt archive and c2x variants of its programs;
`bauwz` = the tool core alone (xcc, c2x placeholder, driver scripts, base variants), the part all quellN have in common.

Disk layout (root directory of every disk of the set, mounted as /mnt):
  xcc            cc with -X (userspace/cc/work/bau/xcc_c2_s.bin), path of the c2x pass patched to /mnt/c2x (see patch_xcc)
  c2x            0755 placeholder: the build script copies the program's variant into it (`cat` keeps the mode; the guest has no cp/chmod)
  v/c2xVAR       the c2x variants of this disk's programs (userspace/c2/work/bau/VAR_c2.bin), mode 0644
  bau            driver: `sh /mnt/bau NAME..`  runs /mnt/NAME/mk for every name
  alle           `sh /mnt/alle`  = bau with all programs of this disk, in order
  NAME/          sources (link order is in mk), headers, libc_alt0.a, mk = generated build script
Results are written to /tmp/o/NAME (+ NAME.err) on `ausgang`.  The scripts contain exactly the cc/xcc command lines of
uspace.gast_bauen (flags and variants from pipeline.xcc_einstellung / xcc_je_modul), with /mnt/NAME instead of /mnt.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(TOOLS, "kernel"))
import emu  # noqa: E402

REPO = emu.repo()
SKIP = 77
MTIME = "536457600"          # 1987-01-01, as CLAUDE.md demands for sources on guest disks
DEFAULT_KAP = 205            # KB of data per disk (measured: 236 KB free at 152 inodes, 227 KB at 300); the rest is scratch margin


class Fehlt(Exception):
    pass


def dt():
    if emu.fehlt():
        raise Fehlt("emulator (K1520EMU)")
    return emu.binary("k1520disktool")


def run(*a):
    r = subprocess.run(list(a), capture_output=True)
    if r.returncode:
        raise RuntimeError("%s: %s" % (" ".join(map(str, a[:3])), (r.stdout + r.stderr).decode("latin-1")))
    return r.stdout.decode("latin-1")


# ---------------------------------------------------------------- plan: everything from pipeline.py data
def _pipe():
    import argparse as ap
    import pipeline as P
    import uspace as U
    import c2gegen
    return P, U, c2gegen, ap


def programme_alle():
    P = _pipe()[0]
    return list(P.XCC_GLEICH)


def plan_von(name):
    """Everything one program build needs, taken from the same functions `pipeline.py bau NAME --xcc --libc alt` uses."""
    P, U, c2gegen, ap = _pipe()
    var = P.XCC_VARIANTE.get(name)
    a = ap.Namespace(quelle=None, variante=var or "neu", libc="alt", kopf=None, arbeit=None)
    v, koepfe = P.quellen_lesen(name, a)
    einst = P.xcc_je_modul(name, v, P.arbeit_von(name, a), P.xcc_einstellung(name, v))
    texte = v[a.variante]
    libs = sorted(k for k in koepfe if k.startswith("libc_alt"))
    heads = {k: b for k, b in koepfe.items() if not k.startswith("libc_alt")}
    libdat = {k: koepfe[k] for k in libs}
    if isinstance(texte, dict):
        quellen = {f: t.encode("latin-1") for f, t in texte.items()}
        ohne = set(getattr(texte, "noopt", ()))
        text_len = None
    else:
        quellen = {name + ".c": texte.encode("latin-1")}
        ohne = set()
        text_len = len(texte)
    return dict(name=name, multi=isinstance(texte, dict), quellen=quellen, noopt=ohne, heads=heads, libs=libdat, flags=einst["flags"],
                variante=c2gegen.c2x_variante(name), c2x=einst["c2x"], text_len=text_len, stufen_ab=U.STUFEN_AB,
                stufen_env=os.environ.get("USERSPACE_STUFEN") == "1")


def xf(fl, f=None):
    """The ` -X<letters>` option of one module, as uspace.gast_bauen.xf (None = plain cc)."""
    v = fl.get(f, "") if isinstance(fl, dict) else fl
    return "" if v is None else " -X" + v


def cc_von(fl, f=None):
    return "cc" if isinstance(fl, dict) and fl.get(f, "") is None else "/mnt/xcc"     # xcc is not on the guest PATH


def mk_script(p):
    """Build script of one program (V7 sh, runs in the guest with `sh /mnt/NAME/mk`)."""
    n = p["name"]
    d = "/mnt/" + n
    fl = p["flags"]
    lib = "".join(" %s/%s" % (d, k.replace("libc_alt0.a", "libc_alt0.a")) for k in sorted(p["libs"]))
    z = [": 'generated by tools/userspace/w9c.py from pipeline.py data, do not edit'",     # the V7 sh has no # comments
         ": 'program %s, c2x variant %s, flags %s'" % (n, p["variante"], str(fl).replace("'", "")),
         "cat /mnt/v/%s >/mnt/c2x" % p["variante"],
         "cd /tmp", ">o/%s.err" % n]
    err = "o/%s.err" % n
    if not p["multi"]:
        f = n + ".c"
        stufen = p["text_len"] > p["stufen_ab"] or p["stufen_env"]
        if stufen:
            # uspace.stufen_befehl by hand (cpp, c0, c1, c2x, as, ld): each pass truncates what it consumed (guest has no rm on PATH)
            c2 = "/mnt/c2x -x" + xf(fl, f)[3:]
            z += ["/usr/lib/cpp -I%s %s/%s ci >>%s 2>&1" % (d, d, f, err),
                  "/usr/lib/c0 ci c1 c2 >>%s 2>&1" % err, ">ci",
                  "/usr/lib/c1 c1 c2 c5 >>%s 2>&1" % err, ">c1", ">c2",
                  "%s c5 c3 >>%s 2>&1" % (c2, err), ">c5",
                  "/usr/bin/as -u -o %s.o c3 >>%s 2>&1" % (n, err), ">c3",
                  "cc -s -o o/%s %s.o%s >>%s 2>&1" % (n, n, lib, err), ">%s.o" % n]
        else:
            z.append("%s -O -s%s -I%s -o o/%s %s/%s%s >>%s 2>&1" % (cc_von(fl, f), xf(fl, f), d, n, d, f, lib, err))
    else:
        objs = []
        for f in p["quellen"]:
            if f.endswith(".c"):
                opt = "" if f in p["noopt"] else "-O"
                x = xf(fl, f) if opt else ""
                z.append("%s %s%s -c -I%s %s/%s >>%s 2>&1" % (cc_von(fl, f), opt, x, d, d, f, err))
            else:
                z.append("%s -c -I%s %s/%s >>%s 2>&1" % (cc_von(fl, f), d, d, f, err))
            objs.append(f[:-2] + ".o")
        z.append("cc -s -o o/%s %s%s >>%s 2>&1" % (n, " ".join(objs), lib, err))
        # the pipeline ran `rm -f *.o` here, but rm is on the cmd disk; truncating frees the blocks all the same
        z += [">%s" % o for o in objs]
    return "\n".join(z) + "\n"


def blocks(n):
    """512-byte blocks of a file of n bytes incl. the indirect block (single indirect from block 11, double from 139)."""
    b = (n + 511) // 512
    return b + (1 if b > 10 else 0) + (1 + (b - 138 + 127) // 128 if b > 138 else 0)


def plan_groesse(p, variants):
    """Bytes (rounded to blocks) one program adds to a disk, variants counted separately."""
    t = 0
    for d in (p["quellen"], p["heads"], p["libs"]):
        t += sum(blocks(len(b)) * 512 for b in d.values())
    t += blocks(len(mk_script(p))) * 512
    return t


def variante_gross(var):
    import c2gegen
    return blocks(os.path.getsize(c2gegen.c2x_bin(var))) * 512


def packen(plaene, kap):
    """Greedy in the given order: new disk when the program (+ its variant if new) does not fit into `kap` KB (core counted)."""
    kern = core_groesse()
    plaene = sorted(plaene, key=lambda p: (p["variante"] != "c2x", p["variante"]))     # stable: same variant together, base variant first
    disks, akt, belegt, vars_ = [], [], kern, set()
    for p in plaene:
        g = plan_groesse(p, None) + (0 if p["variante"] in vars_ else variante_gross(p["variante"]))
        if akt and belegt + g > kap * 1024:
            disks.append(akt)
            akt, belegt, vars_ = [], kern, set()
            g = plan_groesse(p, None) + variante_gross(p["variante"])
        akt.append(p)
        belegt += g
        vars_.add(p["variante"])
    if akt:
        disks.append(akt)
    return disks


def core_groesse():
    return (blocks(os.path.getsize(xcc_quelle())) + blocks(os.path.getsize(xcc_quelle())) * 0 + 40) * 512 + 4096   # xcc, c2x slot, scripts, dirs


# ---------------------------------------------------------------- tool core
def xcc_quelle():
    return os.path.join(REPO, "userspace", "cc", "work", "bau", "xcc_c2_s.bin")


def patch_xcc(b):
    """xcc has the c2x pass path hard-coded (`char pass2x[20] = "/usr/lib/c2x"`, userspace/cc/cc.c) and /usr has 4 KB free, so the
    string is replaced by /mnt/c2x (shorter, rest of the 20-byte array zero).  Exactly one occurrence is required.  W9c2: build xcc from
    cc.c with a C2XPATH macro in the guest instead of patching the binary."""
    old = b"/usr/lib/c2x\0"
    if b.count(old) != 1:
        raise RuntimeError("xcc: path string of c2x not found exactly once")
    new = b"/mnt/c2x\0".ljust(len(old), b"\0")
    return b.replace(old, new)


def kern_dateien(variants):
    """{path on disk: (bytes, mode)} of the tool core + the given c2x variants."""
    import c2gegen
    d = {"xcc": (patch_xcc(open(xcc_quelle(), "rb").read()), "0755")}
    first = sorted(variants)[0] if variants else "c2x"
    d["c2x"] = (open(c2gegen.c2x_bin(first), "rb").read(), "0755")
    for v in sorted(variants):
        d["v/" + v] = (open(c2gegen.c2x_bin(v), "rb").read(), "0644")
    d["bau"] = ((": 'usage: sh /mnt/bau NAME.., generated by w9c.py'\nfor i in $*\ndo\n\tsh /mnt/$i/mk\ndone\n").encode(), "0644")
    return d


def disk_dateien(progs, with_variants=True):
    """All files of one disk of the set: {path: (bytes, mode)}."""
    vs = sorted({p["variante"] for p in progs})
    d = kern_dateien(vs if with_variants else ["c2x", "c2xc1"])
    d["alle"] = (("sh /mnt/bau %s\n" % " ".join(p["name"] for p in progs)).encode(), "0644")
    for p in progs:
        n = p["name"]
        for f, b in p["quellen"].items():
            d["%s/%s" % (n, f)] = (b, "0644")
        for f, b in list(p["heads"].items()) + list(p["libs"].items()):
            d["%s/%s" % (n, f)] = (b, "0644")
        d["%s/mk" % n] = (mk_script(p).encode(), "0644")
    return d


# ---------------------------------------------------------------- disks
def hfe_bauen(img, dateien, inodes, mtime=MTIME):
    """New MUTOS 26x128 MFM disk with `dateien` {path: (bytes, mode)}; mtime of everything = 1987 (set on the host files before `put`)."""
    tool = dt()
    if os.path.exists(img):
        os.remove(img)
    run(tool, "create", img, "--fs", "mutos8k_26x128_mfm", "--inodes", str(inodes))
    st = tempfile.mkdtemp(prefix="w9c_")
    try:
        for pf, (b, _m) in dateien.items():
            q = os.path.join(st, pf)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            open(q, "wb").write(b)
        t = int(mtime)
        for r, ds, fs in os.walk(st):
            for x in ds + fs:
                os.utime(os.path.join(r, x), (t, t))
        run(tool, "put", img, st)       # a folder is taken alone, its content lands in /
    finally:
        shutil.rmtree(st, ignore_errors=True)
    for pf, (_b, m) in dateien.items():
        run(tool, "attr", img, pf, "--mode", m, "--uid", "0", "--gid", "0", "--mtime", mtime)
    for dd in sorted({os.path.dirname(pf) for pf in dateien if os.path.dirname(pf)}):
        run(tool, "attr", img, dd, "--mode", "0755", "--uid", "0", "--gid", "0", "--mtime", mtime)
    return run(tool, "check", img).strip().splitlines()[-1]


def freie_kb(img):
    for z in run(dt(), "info", img).splitlines():
        if "frei" in z:
            return int(z.split("belegt,")[1].split("KB")[0])
    return None


def inodes_fuer(dateien):
    dirs = {os.path.dirname(p) for p in dateien if os.path.dirname(p)}
    return len(dateien) + len(dirs) + 24


def ausgang_bauen(img, n_prog):
    """Empty /tmp disk with the directory o/ for the results (the guest has no mkdir on root/usr)."""
    return hfe_bauen(img, {"o/LIESMICH": (b"results of w9c builds: o/NAME, o/NAME.err\n", "0644")}, 40 + 3 * n_prog)


def bauen(namen, work, kap):
    os.makedirs(work, exist_ok=True)
    plaene = [plan_von(n) for n in namen]
    disks = packen(plaene, kap)
    res = []
    for i, progs in enumerate(disks, 1):
        d = disk_dateien(progs)
        img = os.path.join(work, "quell%d.hfe" % i)
        chk = hfe_bauen(img, d, inodes_fuer(d))
        res.append((img, [p["name"] for p in progs], sum(len(b) for b, _ in d.values()), freie_kb(img), chk))
    d = kern_dateien(["c2x", "c2xc1"])
    hfe_bauen(os.path.join(work, "bauwz.hfe"), d, inodes_fuer(d))
    ausgang_bauen(os.path.join(work, "ausgang.hfe"), len(namen))
    return res


# ---------------------------------------------------------------- guest run, comparison
def lauf(quell, progs, work, frist_s=3600):
    """Boot the ORIGINAL root/usr with `quell` as drive D and an empty `ausgang` as A; type `sh /mnt/bau PROG..` (one command)."""
    import gast_as
    out = os.path.join(work, "ausgang.hfe")
    cmd = "sh /mnt/bau %s" % " ".join(progs)
    arbeit = os.path.join(work, "lauf_" + "_".join(progs)[:40])
    # gast_befehle creates its own tmp disk; ours (with o/) replaces it right afterwards via the hook below
    orig_run = subprocess.run
    shutil.rmtree(arbeit, ignore_errors=True)
    os.makedirs(arbeit)

    def run2(args, *a, **k):
        if args and "k1520dbg" in " ".join(map(str, args)):
            shutil.copyfile(out, os.path.join(arbeit, "tmp.hfe"))
        return orig_run(args, *a, **k)
    gast_as.subprocess.run = run2
    try:
        aus = {}
        rueck = []
        gast_as.gast_befehle(arbeit, {}, ["cd /mnt;" + cmd + ";cd /mnt"], rueck, frist=20_000_000_000, quelle_hfe=quell, ausgabe=aus)
    finally:
        gast_as.subprocess.run = orig_run
    return os.path.join(arbeit, "tmp.hfe"), aus.get("dauer"), aus.get("log")


def vergleich(ausgang, namen):
    P, U, _c, _a = _pipe()
    tmp = tempfile.mkdtemp(prefix="w9cv_")
    ok = True
    try:
        for n in namen:
            plat, pf = P.PROGRAMME[n][0], P.PROGRAMME[n][1]
            o = U.platte_holen(plat, pf, os.path.join(tmp, "orig"))
            d = os.path.join(tmp, "g")
            os.makedirs(d, exist_ok=True)
            subprocess.run([dt(), "get", ausgang, "o/" + n, "--to", d], capture_output=True)
            g = os.path.join(d, "o", n)
            if not os.path.isfile(g):
                print("%-8s NO result (see o/%s.err)" % (n, n))
                ok = False
                continue
            b = open(g, "rb").read()
            gl = b == o
            ok &= gl
            print("%-8s %6d B built, %6d B original: %s" % (n, len(b), len(o), "BYTE-IDENTICAL" if gl else "DIFFERENT (%d bytes differ)" % (
                sum(x != y for x, y in zip(b, o)) + abs(len(b) - len(o)))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


def tabelle(plaene, disks, kap):
    print("kap %d KB, core %d B" % (kap, core_groesse()))
    for i, progs in enumerate(disks, 1):
        vs = sorted({p["variante"] for p in progs})
        g = sum(plan_groesse(p, None) for p in progs) + sum(variante_gross(v) for v in vs) + core_groesse()
        print("quell%d: %3d KB  variants %s" % (i, g // 1024, ",".join(vs)))
        print("   " + " ".join("%s(%d)" % (p["name"], plan_groesse(p, None) // 1024) for p in progs))


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["plan", "bau", "lauf", "vergleich"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--programme")
    ap.add_argument("--work", default=os.path.join(REPO, "userspace", "w9c", "work"))
    ap.add_argument("--kap", type=int, default=DEFAULT_KAP)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.check:
            return check()
        namen = a.programme.split(",") if a.programme else programme_alle()
        if a.cmd == "plan":
            plaene = [plan_von(n) for n in namen]
            tabelle(plaene, packen(plaene, a.kap), a.kap)
        elif a.cmd == "bau":
            for r in bauen(namen, os.path.abspath(a.work), a.kap):
                print("%s: %s  data %d B, %s KB free, %s" % (os.path.basename(r[0]), ",".join(r[1]), r[2], r[3], r[4]))
        elif a.cmd == "lauf":
            tmp, dauer, log = lauf(os.path.abspath(a.rest[0]), a.rest[1:], os.path.abspath(a.work))
            print("result disk %s, %.0f s, log %s" % (tmp, dauer or 0, log))
        elif a.cmd == "vergleich":
            return vergleich(a.rest[0], a.rest[1:])
        else:
            print(__doc__)
            return 2
    except Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return SKIP
    return 0


def check():
    """Host side: script generation for echo (single file) and a multi-file program; disk build + `disktool check` when the emulator is there."""
    p = plan_von("echo")
    s = mk_script(p)
    assert "/mnt/xcc -O -s -X" in s and "-o o/echo /mnt/echo/echo.c /mnt/echo/libc_alt0.a" in s, s
    q = plan_von("sh")
    assert "-c -I/mnt/sh /mnt/sh/main.c" in mk_script(q) and "cc -s -o o/sh args.o" in mk_script(q)
    assert patch_xcc(open(xcc_quelle(), "rb").read()).count(b"/mnt/c2x\0") == 1
    w = tempfile.mkdtemp(prefix="w9cc_")
    try:
        d = disk_dateien([p])
        r = hfe_bauen(os.path.join(w, "t.hfe"), d, inodes_fuer(d))
        print("w9c check:", r)
        return 0 if "ohne Befund" in r else 1
    finally:
        shutil.rmtree(w, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        sys.exit(SKIP)
