"""w9c: the disk set for rebuilding the whole system INSIDE the guest on THREE drives (plan 52 W9c, doc/from_scratch/).

  python3 -I tools/userspace/w9c.py alles [--work DIR] [--jobs N] [--neu] [--nur JOB,..] [--liste]   # everything, then host cmp
  python3 -I tools/userspace/w9c.py xcc                                     # stage 0: xcc from cc.c in the guest (-DXCC -DC2XPATH)
  python3 -I tools/userspace/w9c.py variante VAR                            # one c2x variant built in the guest
  python3 -I tools/userspace/w9c.py gruppe TAG XCC_DISK VAR_DISK PROG..     # one group boot (several small programs)
  python3 -I tools/userspace/w9c.py instage PROG [--xcc-disk D --var-disk D] # one staged program in ONE boot (sources swapped into A)
  python3 -I tools/userspace/w9c.py kernel XCC_DISK VAR_DISK [--boot]       # the kernel (tools/kernel/kbau.py, two boots)
  python3 -I tools/userspace/w9c.py vergleich DISK PROG..                   # cmp o/PROG on a result disk with the originals
  python3 -I tools/userspace/w9c.py plan|gruppen [--programme a,b,..]       # host only: sizes, group packing
  python3 -I tools/userspace/w9c.py --check                                 # self test, exit 77 without emulator
  (stufen, lib, bau, lauf: older W9c1/W9c2a helpers -- stufen carries objects between boots on the host, superseded by instage.)

Drives (measured, wk_w9c2a.md): A = /usr (rk0), B = the work disk mounted ON /tmp (rk1; cc's temporaries go to /tmp), C = root
(rk2, fixed by rootdev/swapdev 0402).  The boot disk (UDOS, original kernel) is only in A at power-on.  Hand-overs between disks
use only root's tools: umount /usr, put another disk into A, mount it on /mnt, `cat` files onto /tmp, put usr back
(wk_w9c2b.md).  Space is freed with `>file`; scripts are run with `sh FILE` (cat-created files are not executable).

Work disk: the sources, headers, libc_alt member sources and generated scripts (mk*, get*) of its programs; xcc and c2x are
fetched by `cat` from the guest-built tool disks (xcc at /tmp/xcc, c2x at /tmp/c2x = the C2XPATH of xcc).  Results go to
/tmp/o/NAME (+ NAME.err) on the work disk; the host reads them only for the final compare.  The scripts contain exactly
the cc/xcc command lines of uspace.gast_bauen (flags and variants from pipeline.xcc_einstellung / xcc_je_modul).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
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
MNT = "/tmp"                # the work disk is mounted on /tmp (cc has /tmp/ctm* hard-wired); 3 drives: A=/usr, B=/tmp (work), C=root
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
    if name == "asx":       # W8b: the assembler variant of the shipped libc.a (userspace/as/as_ini.c, -DASX): the program `as` with `#define ASX`
        p = plan_von("as")
        p["quellen"] = dict(p["quellen"])
        for f in p["quellen"]:      # W8c: the asxend flag crosses modules (as_dir/as_hash/as_main/as_ini), so every .c gets the define
            if f.endswith(".c"):
                p["quellen"][f] = b"#define ASX 1\n" + p["quellen"][f]
        return p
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
    return "cc" if isinstance(fl, dict) and fl.get(f, "") is None else MNT + "/xcc"     # xcc is not on the guest PATH


TMP_I, TMP_1, TMP_2, TMP_5, TMP_3 = "t.i", "t.1", "t.2", "t.5", "t.3"      # not ci/c1/c2/c5/c3: /tmp/c1 and /tmp/c2 are program directories


def pass_befehle(p, f, err, einzel=False):
    """cc -O -c of the C module f pass by pass (cpp, c0, c1, [c2|c2x], as), each pass truncating the temp file it consumed (the guest has no
    rm on PATH; `>file` frees the blocks).  Peak = the c1 output t.5 + the optimizer output t.3 (measured c10: 101 KB).  Result: f.o in /tmp
    (einzel: name.o).  Temp names t.i t.1 t.2 t.5 t.3 (W9c2b: the old ci/c1/c2 collided with the program directories c1 and c2)."""
    n = p["name"]
    d = MNT + "/" + n
    fl = p["flags"]
    obj = (n if einzel else f[:-2]) + ".o"
    opt = f not in p["noopt"]
    z = ["/usr/lib/cpp -I%s %s/%s %s >>%s 2>&1" % (d, d, f, TMP_I, err),
         "/usr/lib/c0 %s %s %s >>%s 2>&1" % (TMP_I, TMP_1, TMP_2, err), ">" + TMP_I]
    if not einzel:
        z.append(">%s/%s" % (d, f))     # the source is not needed after cpp: frees 40 KB for the peak of c1/c2 (c2: 44 KB module)
    if opt:
        z += ["/usr/lib/c1 %s %s %s >>%s 2>&1" % (TMP_1, TMP_2, TMP_5, err), ">" + TMP_1, ">" + TMP_2]
        x = xf(fl, f)
        if x == "":                 # plain cc: the original optimizer
            z.append("/usr/lib/c2 %s %s >>%s 2>&1" % (TMP_5, TMP_3, err))
        else:                       # xcc -X<letters>: c2x -x<letters>
            z.append("%s/c2x%s %s %s >>%s 2>&1" % (MNT, " -x" + x[3:] if x[3:] else "", TMP_5, TMP_3, err))
        z.append(">" + TMP_5)
    else:
        z += ["/usr/lib/c1 %s %s %s >>%s 2>&1" % (TMP_1, TMP_2, TMP_3, err), ">" + TMP_1, ">" + TMP_2]
    z += ["/usr/bin/as -u -o %s %s >>%s 2>&1" % (obj, TMP_3, err), ">" + TMP_3]
    return z


def mk_script(p, multi_var=False, mods=None, link=True, trunc=False, errsuf=""):
    """Build script of one program (V7 sh, runs in the guest with `sh /mnt/NAME/mk`)."""
    n = p["name"]
    d = MNT + "/" + n
    fl = p["flags"]
    lib = "".join(" %s/%s" % (d, k.replace("libc_alt0.a", "libc_alt0.a")) for k in sorted(p["libs"]))
    z = [": 'generated by tools/userspace/w9c.py from pipeline.py data, do not edit'",     # the V7 sh has no # comments
         ": 'program %s, c2x variant %s, flags %s'" % (n, p["variante"], str(fl).replace("'", ""))]
    if multi_var:       # several c2x variants on this disk: copy this program's into the slot (`cat` keeps the 0755 of /tmp/c2x)
        z.append("cat %s/v/%s >%s/c2x" % (MNT, p["variante"], MNT))
    z += ["cd /tmp", ">o/%s.err%s" % (n, errsuf)]
    err = "o/%s.err%s" % (n, errsuf)
    if not p["multi"]:
        f = n + ".c"
        stufen = p["text_len"] > p["stufen_ab"] or p["stufen_env"]
        if stufen:
            # uspace.stufen_befehl by hand (cpp, c0, c1, c2x, as, ld): each pass truncates what it consumed (guest has no rm on PATH)
            z += pass_befehle(p, f, err, True)
            z += ["cc -s -o o/%s %s.o%s >>%s 2>&1" % (n, n, lib, err), ">%s.o" % n]
        else:
            z.append("%s -O -s%s -I%s -o o/%s %s/%s%s >>%s 2>&1" % (cc_von(fl, f), xf(fl, f), d, n, d, f, lib, err))
    else:
        # mods: only these modules are compiled by this script (a stage of a build split over several work disks, see stufen_dateien);
        # link: link at the end; trunc: truncate each source after its compile (frees the blocks; the guest has no rm on PATH)
        objs = []
        for f in p["quellen"]:
            objs.append(f[:-2] + ".o")
            if mods is not None and f not in mods:
                continue
            if f.endswith(".c"):
                opt = "" if f in p["noopt"] else "-O"
                x = xf(fl, f) if opt else ""
                z.append("%s %s%s -c -I%s %s/%s >>%s 2>&1" % (cc_von(fl, f), opt, x, d, d, f, err))
            else:
                z.append("%s -c -I%s %s/%s >>%s 2>&1" % (cc_von(fl, f), d, d, f, err))
            if trunc:
                z.append(">%s/%s" % (d, f))
        if link:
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


# ---------------------------------------------------------------- work disks (W9c2a: three drives)
def c2x_bytes(var):
    import c2gegen
    return open(c2gegen.c2x_bin(var), "rb").read()


def xcc_gast(work):
    """The xcc built IN THE GUEST (job `xcc`, source userspace/cc/cc.c with -DXCC -DC2XPATH), extracted by `holen`; no host patch."""
    f = os.path.join(work, "xcc_gast")
    if not os.path.isfile(f):
        raise RuntimeError("%s missing: run `w9c.py xcc` first (guest build of xcc)" % f)
    return open(f, "rb").read()


BAU = (": 'usage: sh /tmp/bau NAME.., generated by w9c.py'\nfor i in $*\ndo\n\tsh /tmp/$i/mk\ndone\n")


def marken():
    """End markers `cat /tmp/fertigN` of the session driver (the V7 sh of the guest has no way to signal the debugger otherwise)."""
    d = {"fertig%d" % i: (b"ENDE%d\n" % i, "0644") for i in range(1, 9)}
    d["fertigs"] = (b"ENDES\n", "0644")
    d["o/LIESMICH"] = (b"results of w9c builds: o/NAME, o/NAME.err\n", "0644")
    return d


def disk_dateien(progs, xcc=None, extra=None, lib_gast=False):
    """All files of one work disk (mounted on /tmp in the guest): {path: (bytes, mode)}.
    One c2x variant on the disk: the variant IS /tmp/c2x (0755, a single copy); several variants: v/VAR + the slot c2x."""
    vs = sorted({p["variante"] for p in progs})
    d = marken()
    if xcc:
        d["xcc"] = (xcc, "0755")
    d["c2x"] = (c2x_bytes(vs[0]), "0755")
    if len(vs) > 1:
        for v in vs:
            d["v/" + v] = (c2x_bytes(v), "0644")
    d["bau"] = (BAU.encode(), "0644")
    for p in progs:
        n = p["name"]
        for f, b in list(p["quellen"].items()) + list(p["heads"].items()) + ([] if lib_gast else list(p["libs"].items())):
            d["%s/%s" % (n, f)] = (b, "0644")
        mk = mk_script(p, len(vs) > 1)
        if lib_gast:        # libc_alt0.a is built in the guest first (dir NAME/s holds the member sources)
            d.update(lib_dateien(n))
            mk = ": 'lib first'\nsh %s/%s/mklib\n" % (MNT, n) + mk
        d["%s/mk" % n] = (mk.encode(), "0644")
    d.update(extra or {})
    return d


# ---------------------------------------------------------------- libc_alt in the guest (W9c2a)
LIBDIR = pfade.ort("userspace", "libc_alt")


def lib_glieder(name):
    """[(member, src)] of userspace/libc_alt/NAME.members in archive order (src A = init archive, S = shipped libc.a, G = gap)."""
    z = []
    for l in open(os.path.join(LIBDIR, name + ".members"), encoding="latin-1"):
        w = l.split()
        if not w or l.startswith("#") or w[0] in ("common", "extern"):
            continue
        z.append((w[0], ([x[4:] for x in w if x.startswith("src=")] or ["G"])[0]))
    return z


def lib_dateien(name, nur_g=False):
    """Files for the guest build of NAME's libc_alt0.a: member sources NAME/s/M.s (the .s of userspace/libc_alt/NAME), `ar` (original cmd
    disk binary), NAME/mklib = as -u of every member in order, then `ar r`.  nur_g: only the members with src=G are assembled; the others come
    from the init archive (A) / libc.a (S) -- see wk_w9c2a.md for what the guest build showed."""
    import uspace as U
    gl = lib_glieder(name)
    import libc_alt         # plan 66: the member sources are generated, not committed
    libc_alt.quellen_sicherstellen(name)
    libc_alt.quellen_sicherstellen("init")
    d = {"%s/s/KEEP" % name: (b"objects of the libc_alt members are made here\n", "0644")}      # the directory must exist (no mkdir in the guest)
    tmp = tempfile.mkdtemp(prefix="w9ca_")
    try:
        plat, pf = _pipe()[0].PROGRAMME["ar"][:2]
        d["libar"] = (U.platte_holen(plat, pf, tmp), "0755")      # not "ar": the program ar has a directory of that name (W9c2c)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    z = [": 'generated by w9c.py: libc_alt0.a of %s in the guest (as -u of the member sources, ar x of /usr/lib/libc.a, ar r)'" % name,
         "cd %s/%s/s" % (MNT, name)]
    objs = []
    for m, src in gl:
        if src == "S":        # member of the shipped libc.a on /usr: extracted, not rebuilt (libc_alt.bauen takes the same objects)
            z.append("%s/libar x /usr/lib/libc.a %s.o >%s.err 2>&1" % (MNT, m, m))
        else:                 # G: the program's own gap member; A: the member as rebuilt from init (libc_alt/init/M.s), as libc_alt.bauen does
            q = os.path.join(LIBDIR, name if src == "G" else "init", m + ".s")
            sp = "%s/s/%s.s" % (name, m) if src == "G" else "ia/%s.s" % m      # ia/: the init sources, one copy per disk for all programs
            d[sp] = (open(q, "rb").read(), "0644")
            z += [">asm.out", "as -u %s/%s >%s.err 2>&1" % (MNT, sp, m), "cat asm.out >%s.o" % m]
        objs.append(m + ".o")
        z += ["%s/libar r ../libc_alt0.a %s.o >>ar.lib.err 2>&1" % (MNT, m), ">%s.o" % m]    # W9c2c: member by member, frees its blocks (tar: 64 members did not fit twice)
    d["%s/mklib" % name] = (("\n".join(z) + "\n").encode(), "0644")
    return d


def stufen_dateien(p, xcc, mods, link, carried, nr=0, lib_gast=True, c2x=True):
    """One work disk of a build split over several disks (stage): sources of `mods`, the objects `carried` {name: bytes} of earlier stages,
    NAME/mk compiles `mods` (truncating each source afterwards) and, when `link`, builds libc_alt0.a in the guest and links."""
    n = p["name"]
    d = marken()
    d["xcc"] = (xcc, "0755")
    if c2x:
        d["c2x"] = (c2x_bytes(p["variante"]), "0755")
    d["bau"] = (BAU.encode(), "0644")
    for f in mods:
        d["%s/%s" % (n, f)] = (p["quellen"][f], "0644")
    for f, b in p["heads"].items():
        d["%s/%s" % (n, f)] = (b, "0644")
    for f, b in carried.items():
        d[f] = (b, "0644")
    mk = mk_script(p, False, mods, link, True, "" if link else ".%d" % nr)
    if link:
        if lib_gast:
            d.update(lib_dateien(n))
            mk = ": 'lib first'\nsh %s/%s/mklib\n" % (MNT, n) + mk
        else:
            d["%s/libc_alt0.a" % n] = (list(p["libs"].values())[0], "0644")
    d["%s/mk" % n] = (mk.encode(), "0644")
    return d


PLATZ_XCC = b"placeholder, replaced in the guest by cat from the stage 0 disk\n"
PLATZ_C2X = b"placeholder, replaced in the guest by cat from the variant disk\n"
XCC_MK = (": 'xcc built in the guest: cc.c with -DXCC and the c2x path /tmp/c2x as a compile-time macro (W9c2a)'\n"
          "cd /tmp\n>o/xcc.err\n"
          "cc -O -s -DXCC '-DC2XPATH=\"/tmp/c2x\"' -o o/xcc /tmp/xccsrc/cc.c >>o/xcc.err 2>&1\n")


def xcc_dateien():
    """Work disk of the `xcc` job: only cc.c (plain `cc -O` of the original tool chain; headers come from /usr/include) + c2x slot."""
    d = marken()
    d["xccsrc/cc.c"] = (open(pfade.ort("userspace", "cc", "cc.c"), "rb").read(), "0644")
    d["xccsrc/mk"] = (XCC_MK.encode(), "0644")
    d["bau"] = (BAU.replace("sh /tmp/$i/mk", "sh /tmp/$i/mk").encode(), "0644")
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


def inodes_fuer(dateien, temps=24):
    """Inodes of the disk: files + directories + room for cc's temporaries and objects (`temps`)."""
    dirs = {os.path.dirname(p) for p in dateien if os.path.dirname(p)}
    return len(dateien) + len(dirs) + temps


def bauen(namen, work, lib_gast=False):
    """One work disk per program (the heaviest ones need a disk of their own anyway): work/arbeit_NAME.hfe."""
    os.makedirs(work, exist_ok=True)
    xb = xcc_gast(work)
    res = []
    for n in namen:
        p = plan_von(n)
        d = disk_dateien([p], xb, lib_gast=lib_gast)
        img = os.path.join(work, "arbeit%s_%s.hfe" % ("g" if lib_gast else "", n))
        chk = hfe_bauen(img, d, inodes_fuer(d, 60 + (3 * len(lib_glieder(n)) if lib_gast else 0)))
        res.append((img, [n], sum(len(b) for b, _ in d.values()), freie_kb(img), chk))
    return res


# ---------------------------------------------------------------- guest session (three drives)
def dbg_skript(arbeit, befehle, frist, schirm=False):
    """k1520dbg script: A = /usr, B = work disk on /tmp, C = root (fixed by the kernel: rootdev = swapdev = 0402).  `befehle` is a list of
    guest commands (typed one after the other, each followed by an end marker the debugger waits for) or of ("swap", IMAGE) items: the
    debugger ejects drive A and inserts IMAGE (a file name inside `arbeit`) -- the guest must have unmounted /dev/rk0 before and mounts
    the new disk itself with the next command.  A command line must stay below ca. 200 characters (the guest tty loses characters on
    longer lines, measured).  The last command is `sync`."""
    z = ["g 80000000", "keys BOOT\\sMUTOS\\r", "g 100000000", "eject A",
         "mount A %s/usr.hfe udos_ss77" % arbeit, "mount B %s/work.hfe udos_ss77" % arbeit, "mount C %s/root.hfe udos_ss77" % arbeit,
         "keys r", "g 100000000", "keys root\\r", "g 100000000",
         "keys /etc/mount\\s/dev/rk0\\s/usr\\r", "g 30000000",
         "keys /etc/mount\\s/dev/rk1\\s/tmp\\r", "g 30000000",
         "keys cd\\s/tmp\\r", "g 26000000", "keys PATH=/bin:/usr/bin:.\\r", "g 26000000"]
    i = 0
    for k in befehle:
        if isinstance(k, tuple):            # ("swap", image): the guest has unmounted /dev/rk0 (waited for by the previous command's marker)
            z += ["eject A", "mount A %s/%s udos_ss77" % (arbeit, k[1]), "g 20000000"]
            continue
        i += 1
        z.append("keys %s;cat\\s/tmp/fertig%d\\r" % (k.replace(" ", "\\s"), i))
        z.append('gscreen "ENDE%d" %d' % (i, frist))
        z.append("g 4000000")
    z += ["keys sync;cat\\s/tmp/fertigs\\r", 'gscreen "ENDES" 300000000', "g 60000000"]
    if schirm:
        z.append("screen")
    z.append("q")
    return "\n".join(z) + "\n"


def sitzung(arbeit, work_hfe, befehle, frist=20_000_000_000, extra=None, boot=None, schirm=False):
    """Boot the ORIGINAL root/usr with 3 drives, work disk on /tmp, type `befehle` one after the other; returns (disk copy, seconds, log).
    extra: {name: image path} further disk images copied into `arbeit` (source disks for ("swap", name) items)."""
    import gast_as
    gast_as.pruefe_hilfsmittel()
    shutil.rmtree(arbeit, ignore_errors=True)
    os.makedirs(arbeit)
    for ziel, quelle in gast_as.PLATTEN.items():
        shutil.copyfile(boot if boot and ziel == "boot.hfe" else gast_as.disk(quelle), os.path.join(arbeit, ziel))   # boot: W9d, own boot disk
    shutil.copyfile(work_hfe, os.path.join(arbeit, "work.hfe"))
    for ziel, quelle in (extra or {}).items():
        shutil.copyfile(quelle, os.path.join(arbeit, ziel))
    skript = os.path.join(arbeit, "lauf.dbg")
    open(skript, "w").write(dbg_skript(arbeit, befehle, frist, schirm))
    log = os.path.join(arbeit, "lauf.log")
    t0 = time.time()
    with open(log, "w") as lf:
        subprocess.run(emu.tool_cmd("k1520dbg") + ["--rw", "--em", "em256", "--laufwerke", "K5601,K5601,K5601",
                       os.path.join(arbeit, "boot.hfe"), "-x", skript], stdout=lf, stderr=subprocess.STDOUT, cwd=REPO)
    return os.path.join(arbeit, "work.hfe"), time.time() - t0, log


def chgrp_lauf(work):
    """W9d: build the V7 `chgrp` (userspace/ergaenzung/chgrp/chgrp.c, original/unix-v7/usr/src/cmd/chgrp.c) in the guest with the plain
    original `cc -O -s` (shipped libc.a of the build session's usr disk).  The original MUTOS disks do not contain chgrp; it is only
    a build helper that sets the gid of the files of the new system disks (V7 chown keeps the gid).  No byte reference exists, so the
    result is only checked for being a MUTOS a.out that prints its usage line.  Result: lauf_chgrp/work.hfe, o/chgrp."""
    src = open(pfade.ort("userspace", "ergaenzung", "chgrp", "chgrp.c"), "rb").read()
    d = {"chgrp/chgrp.c": (src, "0644"), "o/KEEP": (b"", "0644"), "fertig1": (b"ENDE1\n", "0644"), "fertigs": (b"ENDES\n", "0644")}
    img = os.path.join(work, "arbeit_chgrp.hfe")
    os.makedirs(work, exist_ok=True)
    hfe_bauen(img, d, inodes_fuer(d, 40))
    out, sek, log = sitzung(os.path.join(work, "lauf_chgrp"), img, ["cc -O -s -o /tmp/o/chgrp /tmp/chgrp/chgrp.c >/tmp/o/chgrp.err 2>&1"])
    r = holen(out, ["o/chgrp", "o/chgrp.err"], os.path.join(work, "lauf_chgrp", "ergebnis"))
    print("chgrp: guest %.0f s, %s B, err %r" % (sek, len(r["o/chgrp"] or b""), (r["o/chgrp.err"] or b"")[:300]))
    return 0 if r["o/chgrp"] and not r["o/chgrp.err"] else 1


def holen(img, pfade, ziel):
    """Extract files from a (result) disk with the DiskTool into `ziel`; returns {path: bytes|None}."""
    os.makedirs(ziel, exist_ok=True)
    erg = {}
    for pf in pfade:
        subprocess.run([dt(), "get", img, pf, "--to", ziel], capture_output=True)
        q = os.path.join(ziel, pf)
        erg[pf] = open(q, "rb").read() if os.path.isfile(q) else None
    return erg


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


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=["plan", "gruppen", "xcc", "stufen", "instage", "variante", "gruppe", "lib", "bau", "lauf", "vergleich", "alles", "kernel", "chgrp"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--programme")
    ap.add_argument("--work", default=pfade.ort("userspace", "w9c", "work"))
    ap.add_argument("--libgast", action="store_true", help="bau: build libc_alt0.a in the guest from the member sources")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--xcc-disk", help="instage: result disk of the guest xcc build (guest-only tools)")
    ap.add_argument("--var-disk", help="instage: result disk of the guest build of the c2x variant")
    ap.add_argument("--jobs", type=int, default=5, help="alles: guest boots running in parallel")
    ap.add_argument("--neu", action="store_true", help="alles: ignore the saved state and run every job again")
    ap.add_argument("--nur", help="alles: only these jobs (comma list of job names, see `alles --liste`)")
    ap.add_argument("--boot", action="store_true", help="kernel: boot the result via gesamtbau.boot_pruefen after an identical compare")
    ap.add_argument("--liste", action="store_true", help="alles: print the job table and exit")
    a = ap.parse_args(argv)
    work = os.path.abspath(a.work)
    try:
        if a.check:
            return check()
        namen = a.programme.split(",") if a.programme else programme_alle()
        if a.cmd == "plan":
            rows = [(n, bedarf(plan_von(n))) for n in namen]
            for n, (b, bs) in sorted(rows, key=lambda r: -r[1][0]):
                print("%-8s need %5.0f KB (base %4.0f KB)  %s" % (n, b, bs, "single disk" if b <= CAP_KB else "STAGES (%.0f KB over)" % (b - CAP_KB)))
        elif a.cmd == "gruppen":
            ds, gr = gruppen(namen)
            for i, g in enumerate(ds, 1):
                print("disk %2d: %s" % (i, " ".join(g)))
            print("%d group disks + staged programs %s" % (len(ds), " ".join(gr)))
        elif a.cmd == "xcc":
            d = xcc_dateien()
            img = os.path.join(work, "arbeit_xcc.hfe")
            os.makedirs(work, exist_ok=True)
            print(hfe_bauen(img, d, inodes_fuer(d)), freie_kb(img), "KB free")
            out, sek, log = sitzung(os.path.join(work, "lauf_xcc"), img, ["sh /tmp/bau xccsrc"])
            r = holen(out, ["o/xcc", "o/xcc.err"], os.path.join(work, "lauf_xcc", "ergebnis"))
            print("guest %.0f s, log %s, xcc %s B, err %r" % (sek, log, len(r["o/xcc"] or b""), (r["o/xcc.err"] or b"")[:300]))
            if r["o/xcc"]:
                open(os.path.join(work, "xcc_gast"), "wb").write(r["o/xcc"])
        elif a.cmd == "stufen":     # c1 as the heavy case: python3 -I w9c.py stufen c1
            return 0 if stufen_lauf(a.rest[0], STUFEN[a.rest[0]], work)[0] else 1
        elif a.cmd == "instage":    # python3 -I w9c.py instage sh|c1|c2 : one boot, stages over swapped source disks
            xd = os.path.abspath(a.xcc_disk) if a.xcc_disk else None
            vd = os.path.abspath(a.var_disk) if a.var_disk else None
            b, out = instage_lauf(a.rest[0], work, xcc_disk=xd, var_disk=vd)
            if a.rest[0] == "asx":      # W8b: no byte reference (the assembler variant), the result must exist
                return 0 if b else 1
            return vergleich(out, [a.rest[0][:2] if a.rest[0] == "c2z" else a.rest[0]])
        elif a.cmd == "chgrp":      # python3 -I w9c.py chgrp : the V7 build helper chgrp (W9d), plain cc, no byte reference
            return chgrp_lauf(work)
        elif a.cmd == "alles":
            return alles(work, a.jobs, a.neu, a.nur.split(",") if a.nur else None, a.liste)
        elif a.cmd == "kernel":     # python3 -I w9c.py kernel XCC_DISK VAR_DISK(c2xk) : the kernel built guest-only (W9c2e, tools/kernel/kbau.py)
            import kbau
            b, out = kbau.kern_lauf(work, os.path.abspath(a.rest[0]), os.path.abspath(a.rest[1]))
            rc = kbau.vergleich(b)
            if rc == 0 and a.boot:
                rc = 0 if kbau.boot_test(b, os.path.join(work, "kernel_boot")) else 1
            return rc
        elif a.cmd == "variante":   # python3 -I w9c.py variante c2xc1 : c2x variant built in the guest (W9c2c)
            return 0 if variante_lauf(a.rest[0], work)[1] else 1
        elif a.cmd == "gruppe":     # python3 -I w9c.py gruppe TAG XCC_DISK VAR_DISK PROG..
            out = gruppe_lauf(a.rest[0], a.rest[3:], work, os.path.abspath(a.rest[1]), os.path.abspath(a.rest[2]))
            return vergleich(out, a.rest[3:])
        elif a.cmd == "lib":
            return lib_lauf(a.rest, work)
        elif a.cmd == "bau":
            for r in bauen(namen, work, a.libgast):
                print("%s: %s  data %d B, %s KB free, %s" % (os.path.basename(r[0]), ",".join(r[1]), r[2], r[3], r[4]))
        elif a.cmd == "lauf":
            img = os.path.abspath(a.rest[0])
            out, sek, log = sitzung(os.path.join(work, "lauf_" + os.path.basename(img)[:-4]), img, ["sh /tmp/bau " + " ".join(a.rest[1:])])
            print("result disk %s, %.0f s, log %s, %s KB free" % (out, sek, log, freie_kb(out)))
        elif a.cmd == "vergleich":
            return vergleich(a.rest[0], a.rest[1:])
        else:
            print(__doc__)
            return 2
    except Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return SKIP
    return 0


STUFEN = {"sh": [("*", True), ([], False)], "c1": [(["c10.c", "c12.c"], True), (["c11.c", "c13.c"], False), (["atof.s", "table_z8k.s"], False)]}


def stufen_lauf(name, stufen, work, lib_gast=True):
    """Build `name` on several work disks one after the other (one boot each): stufen = [(mods, needs_c2x), ..]; the last stage links
    (and builds libc_alt0.a in the guest).  Objects are carried from stage to stage by the host (DiskTool get/put between the boots);
    the sources of a stage are truncated after their compile.  Returns the final result bytes (or None) and the list of
    (stage, KB free after the run, seconds)."""
    p = plan_von(name)
    xb = xcc_gast(work)
    stufen = [(list(p["quellen"]) if m == "*" else m, c) for m, c in stufen]     # "*" = every module
    carried = {}
    kb = []
    for i, (mods, c2x) in enumerate(stufen, 1):
        last = i == len(stufen)
        d = stufen_dateien(p, xb, mods, last, carried, i, lib_gast, c2x)
        img = os.path.join(work, "stufe_%s_%d.hfe" % (name, i))
        hfe_bauen(img, d, inodes_fuer(d, 80 + (3 * len(lib_glieder(name)) if last and lib_gast else 0)))
        frei0 = freie_kb(img)
        out, sek, log = sitzung(os.path.join(work, "lauf_stufe_%s_%d" % (name, i)), img, ["sh /tmp/bau " + name])
        kb.append((i, frei0, freie_kb(out), sek))
        print("stage %d (%s): %d KB free before, %d KB after, %.0f s" % (i, " ".join(mods) or "link", frei0, freie_kb(out), sek))
        ziel = os.path.join(work, "lauf_stufe_%s_%d" % (name, i), "ergebnis")
        if not last:
            for f in mods:
                o = f[:-2] + ".o"
                b = holen(out, [o], ziel)[o]
                if b is None:
                    print("  object %s MISSING (see %s/o/%s.err.%d)" % (o, ziel, name, i))
                else:
                    carried[o] = b
                    print("  %s %d B" % (o, len(b)))
            e = holen(out, ["o/%s.err.%d" % (name, i)], ziel)["o/%s.err.%d" % (name, i)]
            if e:
                print("  messages:", e[:300])
    r = holen(out, ["o/" + name, "o/%s.err" % name], ziel)
    if r["o/%s.err" % name]:
        print("  messages:", r["o/%s.err" % name][:400])
    if r["o/" + name]:
        open(os.path.join(work, "stufen_" + name), "wb").write(r["o/" + name])
    return r["o/" + name], kb


# ---------------------------------------------------------------- W9c2b: stages inside ONE boot, source disks swapped into drive A
# Work disk W stays on /tmp (drive B).  Stage 1 sources are on W itself; the sources of every later stage sit on a source disk of their
# own.  Between two stages the guest unmounts /usr (nothing of /usr is open: sh, cat, mount, umount run from the root disk), the debugger
# ejects drive A and inserts the source disk, the guest mounts it on /mnt (an empty directory of the root disk), `cat`s the sources onto
# /tmp (`sh /mnt/get`), unmounts, the debugger puts the usr disk back and the guest mounts /usr again.  Objects never leave the guest.
STAGEN = {      # program: [modules of stage 1, stage 2, ..]; the last stage links (and builds libc_alt0.a); "*" = all modules
    "sh": [["args.c", "blok.c", "builtin.c", "cmd.c", "ctype.c", "error.c", "expand.c", "fault.c", "io.c", "macro.c"],
           ["main.c", "msg.c", "name.c", "print.c", "service.c", "setbrk.c", "stak.c", "string.c", "word.c", "xec.c"]],
    "c1": [["c10.c", "c12.c"], ["c11.c", "c13.c"], ["atof.s", "table_z8k.s"]],
    "c2": [["c20.c"], ["c21.c"], []],
    "as": [["as_y.c", "as_lex.c", "as_hash.c"], ["as_code.c", "as_main.c", "as_tab.c"], ["as_misc.c", "as_dir.c", "as_ini.c"]],
    "c0": [["c00.c", "c01.c", "c02.c"], ["c03.c", "c04.c", "c05.c"]],
    "cpp": [["cpp.c"], ["cpy.c"]],
    "adb": [["access.c", "command.c", "expr.c", "findfn.c", "format.c", "input.c"], ["main.c", "message.c", "opset.c", "opset2.c", "output.c"],
            ["pcs.c", "print.c", "runpcs.c", "setup.c", "sym.c"]],
    "c2z": [["c20.c"], ["c21.c"]],      # variant of c2: 2 stages (the lib sources travel with c21.c)
    "asx": [["as_y.c", "as_lex.c", "as_hash.c"], ["as_code.c", "as_main.c", "as_tab.c"], ["as_misc.c", "as_dir.c", "as_ini.c"]],     # W8b: as with -DASX
}
HEAVY_AB = int(os.environ.get("W9C_HEAVY_AB", "20000"))        # modules of this size or more (C source bytes) are compiled pass by pass with truncation (pass_befehle)


def uses_xcc(p):
    fl = p["flags"]
    return any(v is not None for v in fl.values()) if isinstance(fl, dict) else fl is not None


def mk_stufe(p, mods, nr, last, kill_x):
    """Script NAME/mkNR: the modules `mods` (each source truncated after its compile), `last`: libc_alt0.a + link.  kill_x: truncate xcc and
    c2x afterwards (no later stage needs them: frees 40 KB for the objects and the link)."""
    n = p["name"]
    d = MNT + "/" + n
    err = "o/%s.err.%d" % (n, nr)
    z = [": 'stage %d of %s, generated by tools/userspace/w9c.py (W9c2b)'" % (nr, n), "cd /tmp", ">" + err]
    for f in mods:
        if f.endswith(".c") and len(p["quellen"][f]) >= HEAVY_AB:
            z += pass_befehle(p, f, err)
        elif f.endswith(".c"):
            opt = "" if f in p["noopt"] else "-O"
            z.append("%s %s%s -c -I%s %s/%s >>%s 2>&1" % (cc_von(p["flags"], f), opt, xf(p["flags"], f) if opt else "", d, d, f, err))
        else:
            z.append("cc -c -I%s %s/%s >>%s 2>&1" % (d, d, f, err))
        z.append(">%s/%s" % (d, f))
    if kill_x:
        z += [">" + MNT + "/xcc", ">" + MNT + "/c2x"]
    if last:
        z.append("sh %s/%s/mklib" % (MNT, n))
        # W9c2c: the archive holds the member objects now; the member .o/.s/.err files and asm.out only take blocks the link needs
        # (as: the link ran out of space, 'no space on dev 4/1', result cut at 25088/26112 B).  `>file` frees them (no rm in the guest).
        for m, src in lib_glieder(n):
            z += [">%s/s/%s.o" % (d, m), ">%s/s/%s.err" % (d, m)]
            if src != "S":
                z.append(">%s/%s.s" % (MNT, ("%s/s/%s" % (n, m)) if src == "G" else "ia/" + m))
        z.append(">%s/s/asm.out" % d)
        objs = " ".join(f[:-2] + ".o" for f in p["quellen"])
        lib = "".join(" %s/%s" % (d, k) for k in sorted(p["libs"]))
        z.append("cc -s -o o/%s %s%s >>o/%s.err 2>&1" % (n, objs, lib, n))
        z += [">%s.o" % f[:-2] for f in p["quellen"]]
    z.append(": 'end of stage %d'" % nr)
    return "\n".join(z) + "\n"


def instage_dateien(p, xcc, stufen, lib_gast=True, gast=False):
    """({work disk files}, [source disk files per stage 2..]) of the in-boot stage flow of p."""
    n = p["name"]
    allm = [f for st in stufen for f in st]
    assert sorted(allm) == sorted(p["quellen"]), "stages must cover every module exactly once"
    # xcc/c2x are needed up to the last stage that compiles a module with xcc (plain `cc -O` modules use /usr/lib/c2); then they are truncated
    lastc = max([i for i, st in enumerate(stufen) if any(f.endswith(".c") and xf(p["flags"], f) for f in st)] or [-1])
    w = marken()
    if uses_xcc(p):
        if gast:        # W9c2d: xcc and c2x arrive by `cat` from the tool disks (placeholders keep the 0755)
            w["xcc"] = (PLATZ_XCC, "0755")
            w["c2x"] = (PLATZ_C2X, "0755")
        else:
            w["xcc"] = (xcc, "0755")
            w["c2x"] = (c2x_bytes(p["variante"]), "0755")
    w["bau"] = (BAU.encode(), "0644")
    for f, b in p["heads"].items():
        w["%s/%s" % (n, f)] = (b, "0644")
    for f in stufen[0]:
        w["%s/%s" % (n, f)] = (p["quellen"][f], "0644")
    w["%s/KEEP" % n] = (b"directory placeholder\n", "0644")
    lib = lib_dateien(n)
    lib_src = {k: v for k, v in lib.items() if k.endswith(".s") and (k.startswith(n + "/s/") or k.startswith("ia/"))}
    w["ia/KEEP"] = (b"directory placeholder\n", "0644")
    for k, v in lib.items():
        if k not in lib_src:
            w[k] = v
    for i, st in enumerate(stufen, 1):
        w["%s/mk%d" % (n, i)] = (mk_stufe(p, st, i, i == len(stufen), uses_xcc(p) and i - 1 == lastc).encode(), "0644")
    srcs = []
    for i, st in enumerate(stufen[1:], 2):
        s = {}
        files = [("%s/%s" % (n, f), p["quellen"][f]) for f in st]
        if i == len(stufen):
            files += [(k, v[0]) for k, v in lib_src.items()]
        for pf, b in files:
            s[pf] = (b, "0644")
        # `get`: runs on the root disk's sh and cat, source disk on /mnt, work disk on /tmp
        s["get"] = (("".join("cat /mnt/%s >/tmp/%s\n" % (pf, pf) for pf, _ in files)).encode(), "0644")
        srcs.append(s)
    return w, srcs


def instage_befehle(name, nstufen, gast=False):
    """Guest commands and swap items of the whole flow (see dbg_skript).  gast: first fetch xcc and c2x from the tool disks (W9c2d)."""
    if gast:
        b = ["/etc/umount /dev/rk0", ("swap", "xcc.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0",
             ("swap", "var.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0", ("swap", "usr.hfe"),
             "/etc/mount /dev/rk0 /usr;sh /tmp/%s/mk1" % name]
    else:
        b = ["sh /tmp/%s/mk1" % name]
    for i in range(2, nstufen + 1):
        b += ["/etc/umount /dev/rk0", ("swap", "src%d.hfe" % i),
              "/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0", ("swap", "usr.hfe"),
              "/etc/mount /dev/rk0 /usr;sh /tmp/%s/mk%d" % (name, i)]
    return b


def instage_lauf(key, work, stufen=None, p=None, tag=None, xcc_disk=None, var_disk=None):
    """Build `name` in ONE guest boot over a work disk + source disks (swapped into drive A); returns (result bytes or None, info).
    p/tag (W9c2c): an explicit plan (c2x variant builds) and the file name tag of the disks/directories (default: the program name)."""
    name = {"c2z": "c2", "asx": "as"}.get(key, key)
    p = p or plan_von(key if key == "asx" else name)
    tag = tag or ("asx" if key == "asx" else name)
    stufen = stufen or STAGEN[key]
    gast = xcc_disk is not None and uses_xcc(p)        # W9c2d: guest-only tools (xcc_disk/var_disk = result disks of the guest builds)
    xb = None if gast else xcc_gast(work)
    w, srcs = instage_dateien(p, xb, stufen, gast=gast)
    bef = instage_befehle(name, len(stufen), gast)
    nb = len(bef) - sum(1 for x in bef if isinstance(x, tuple))
    for i in range(1, nb + 2):          # one marker file per command (+ sync)
        w.setdefault("fertig%d" % i, (b"ENDE%d\n" % i, "0644"))
    img = os.path.join(work, "instage_%s_w.hfe" % tag)
    hfe_bauen(img, w, inodes_fuer(w, 80 + 3 * len(lib_glieder(name)) + 2 * len(p["quellen"])))
    extra = {"xcc.hfe": xcc_disk, "var.hfe": var_disk} if gast else {}
    kb0 = freie_kb(img)
    for i, s in enumerate(srcs, 2):
        q = os.path.join(work, "instage_%s_src%d.hfe" % (tag, i))
        hfe_bauen(q, s, inodes_fuer(s, 20))
        extra["src%d.hfe" % i] = q
        print("source disk %d: %d files, %s KB free" % (i, len(s), freie_kb(q)))
    print("work disk: %d files, %s KB free before" % (len(w), kb0))
    out, sek, log = sitzung(os.path.join(work, "lauf_instage_" + tag), img, bef, extra=extra)
    ziel = os.path.join(work, "lauf_instage_" + tag, "ergebnis")
    names = ["o/" + name, "o/%s.err" % name] + ["o/%s.err.%d" % (name, i) for i in range(1, len(stufen) + 1)]
    r = holen(out, names, ziel)
    print("guest %.0f s, %s KB free after" % (sek, freie_kb(out)))
    for k in names[1:]:
        if r[k]:
            print("  %s: %r" % (k, r[k][:300]))
    if r["o/" + name]:
        open(os.path.join(work, "instage_" + tag), "wb").write(r["o/" + name])
    return r["o/" + name], out



# ---------------------------------------------------------------- W9c2c: stage 0 (xcc), c2x variants and group builds, all inside the guest
# Tool flow: no xcc / c2x comes from the host.  Stage 0 builds xcc from cc.c (`w9c.py xcc`, result o/xcc on its own work disk X0); a c2x variant
# is built from the c2 source with the ORIGINAL cc (`w9c.py variante c2xVAR`, result o/c2 on its own work disk Vvar).  A group work disk G
# (programs + sources, placeholders xcc and c2x of mode 0755) gets both by `cat` from X0 and Vvar, which the operator puts into drive A one
# after the other (the same swap as in W9c2b).  The results o/NAME stay on G; the host only reads them for the final compare.
def plan_variante(var):
    """Plan of the guest build of c2x variant VAR: the plan of c2 with the sources of userspace/c2/work/var/VAR (c2gegen.py var VAR)."""
    import c2gegen
    d = pfade.ort("userspace", "c2", "work", "var", var)
    subprocess.run([sys.executable, "-I", os.path.join(HIER, "c2gegen.py"), "var", var], check=True, capture_output=True)   # defines of VAR in front of the sources
    p = plan_von("c2")
    p["quellen"] = {m: open(os.path.join(d, m), "rb").read() for m in sorted(os.listdir(d)) if m.endswith(".c")}
    p["heads"] = {m: open(os.path.join(d, m), "rb").read() for m in sorted(os.listdir(d)) if m.endswith(".h")}
    p["flags"] = {m: None for m in p["quellen"]}        # plain cc -O with the original c2 (no xcc)
    p["noopt"] = set()
    p["variante"] = var
    return p


def variante_stufen(p):
    """One stage for c20, one for c21, one for the extra modules c22..c27 (links there); c2x: two stages.  c2xc1 in two stages ran out of
    space ('no space on dev 4/1': c21 44 KB + c26 22 KB sources + c20.o + the pass temporaries)."""
    m = list(p["quellen"])
    return [[x] for x in m[:2]] + ([m[2:]] if m[2:] else [])


def variante_lauf(var, work):
    """Guest build of c2x variant VAR in one boot (2 stages, 1 source disk); compares o/c2 with userspace/c2/work/bau/VAR_c2.bin."""
    import c2gegen
    p = plan_variante(var)
    b, out = instage_lauf("c2z", work, variante_stufen(p), p=p, tag="var_" + var)   # key c2z only picks the name c2
    soll = open(c2gegen.c2x_bin(var), "rb").read()
    print("%-8s %6s B built, %6d B host variant: %s" % (var, len(b) if b else "NO", len(soll),
          "BYTE-IDENTICAL" if b == soll else "DIFFERENT"))
    return out, b == soll


def gruppe_dateien(progs, xcc_platz=True):
    """Work disk G of a group: sources, headers, libc_alt member sources, `bau` and per program a build script that frees its
    scratch files afterwards; xcc and c2x are 0755 placeholders (they arrive by `cat` from the tool disks)."""
    d = disk_dateien(progs, b"placeholder, replaced in the guest by cat from the stage 0 disk\n", lib_gast=True)
    d["c2x"] = (b"placeholder, replaced in the guest by cat from the variant disk\n", "0755")
    for p in progs:
        n = p["name"]
        mk = d["%s/mk" % n][0].decode()
        # member objects/messages/sources are dead as soon as the archive exists: free them BEFORE the compile (peak of tar: 'no space on dev 4/1'
        # with the 64 member objects + archive + 3.6 x 17 KB of compile temporaries); the archive and the module sources go after the link
        z = []
        for m, src in lib_glieder(n):
            z.append(">%s/%s/s/%s.o" % (MNT, n, m))       # the .err files stay: empty = no block, non-empty = the diagnostics
            if src == "G":
                z.append(">%s/%s/s/%s.s" % (MNT, n, m))       # ia/*.s are shared by the programs of the disk: kept
        z.append(">%s/%s/s/asm.out" % (MNT, n))
        k = "sh %s/%s/mklib\n" % (MNT, n)
        assert k in mk
        mk = mk.replace(k, k + "\n".join(z) + "\n")
        z = [">%s/%s/libc_alt0.a" % (MNT, n)] + [">%s/%s/%s" % (MNT, n, f) for f in p["quellen"]]
        d["%s/mk" % n] = ((mk + "\n".join(z) + "\n").encode(), "0644")
    return d


def gruppe_befehle(names, xdisk=True):
    """Guest commands of a group boot: fetch xcc and c2x from the tool disks (swapped into A), then build the programs."""
    return ["/etc/umount /dev/rk0", ("swap", "xcc.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0",
            ("swap", "var.hfe"), "/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0", ("swap", "usr.hfe"),
            "/etc/mount /dev/rk0 /usr;sh /tmp/bau " + " ".join(names)]


def gruppe_lauf(tag, names, work, xcc_disk, var_disk):
    """One group boot; returns (result disk, names whose o/NAME is byte-identical with the original)."""
    progs = [plan_von(n) for n in names]
    w = gruppe_dateien(progs)
    nb = sum(1 for x in gruppe_befehle(names) if not isinstance(x, tuple))
    for i in range(1, nb + 2):
        w.setdefault("fertig%d" % i, (b"ENDE%d\n" % i, "0644"))
    img = os.path.join(work, "gruppe_%s.hfe" % tag)
    hfe_bauen(img, w, inodes_fuer(w, 40 + sum(2 * len(lib_glieder(n)) + 4 for n in names)))
    kb0 = freie_kb(img)
    out, sek, log = sitzung(os.path.join(work, "lauf_gruppe_" + tag), img, gruppe_befehle(names),
                            frist=60_000_000_000, extra={"xcc.hfe": xcc_disk, "var.hfe": var_disk})
    print("group %s: %s; %d files, %s KB free before, %s KB after, guest %.0f s" % (tag, " ".join(names), len(w), kb0, freie_kb(out), sek))
    return out

# ---------------------------------------------------------------- W9c2d: the whole sequence, guest-only (`w9c.py alles`)
VARIANTEN = ["c2x", "c2xc1", "c2xcc", "c2xcv", "c2xld", "c2xc0", "c2xed", "c2xcpp", "c2xas"]     # c2xhz: c2 is built with the plain cc (no xcc); c2xk/c2xall: W9c2e
GRUPPEN = [         # tag, programs (the c2x variant of each program is taken from plan_von; one variant per group)
    ("r1", "cat date init"), ("r2", "mount stty sync umount"), ("r4", "login"), ("r3", "ls"),
    ("c1a", "getty cmp dcheck icheck"), ("c1b", "dd mkfs"), ("ca2", "cp df echo hex kill ln"), ("ca3", "mkdir mknod mt mv ncheck"),
    ("cb1", "od pr"), ("cb2", "pstat pwd rm rmdir"), ("cb3", "size strip wc who"), ("cc1", "ar"), ("cc2", "chmod chown clri"),
    ("cc3", "nm"), ("cc4", "passwd"), ("ps", "ps"), ("gcc", "cc"), ("gcv", "convert"), ("gld", "ld"), ("ged", "ed"), ("tar2", "tar")]
STUFENPROG = ["sh", "c1", "c2", "as", "c0", "cpp", "adb"]      # in-boot stage flow, work disk + source disks


def alle_jobs():
    """[(name, kind, args, variant needed or None, programs it builds, time limit s)] in dependency order."""
    j = [("xcc", "xcc", [], None, [], 400)]
    for v in VARIANTEN:
        j.append(("var_" + v, "variante", [v], None, [], 1800))
    for tag, ps in GRUPPEN:
        ps = ps.split()
        vs = {plan_von(n)["variante"] for n in ps}
        assert len(vs) == 1, (tag, vs)
        j.append(("gruppe_" + tag, "gruppe", [tag] + ps, vs.pop(), ps, 3600))
    for n in STUFENPROG:
        p = plan_von(n)
        j.append(("instage_" + n, "instage", [n], p["variante"] if uses_xcc(p) else None, [n], 3600))
    j.insert(1, ("var_c2xk", "variante", ["c2xk"], None, [], 1800))        # W9c2e: kernel variant of c2x (rules K1-K6)
    j.append(("kernel", "kernel", [], "c2xk", [], 10800))
    p = plan_von("asx")        # W8b: the assembler variant (as -DASX) that builds libc.a/crt0.o/mcrt0.o (w9d.py libc), no byte reference
    j.append(("instage_asx", "instage", ["asx"], p["variante"] if uses_xcc(p) else None, [], 3600))
    j.append(("chgrp", "chgrp", [], None, [], 900))        # W9d: V7 chgrp, build helper for the system disks (not part of the original set)
    return j


def alles(work, njobs, neu, nur, liste):
    """Whole sequence of the guest-only build: stage 0 xcc, the c2x variants, the 21 group boots, the 7 stage-flow programs; then the
    host compares all 55 results.  Jobs run in parallel boots (jobs=N), a job starts when the tool disks it needs exist; state in
    work/alles_state.json (finished jobs are skipped on a restart unless --neu)."""
    import json
    import signal
    import threading
    jobs = alle_jobs()
    if liste:
        for n, k, a, v, ps, t in jobs:
            print("%-16s %-9s var=%-6s limit %4d s  %s" % (n, k, v, t, " ".join(ps)))
        return 0
    if nur is not None:
        need = {"var_" + x[3] for x in jobs if x[0] in nur and x[3]}
        jobs = [x for x in jobs if x[0] in nur or x[0] == "xcc" or x[0] in need]
    os.makedirs(work, exist_ok=True)
    sf = os.path.join(work, "alles_state.json")
    st = {} if neu or not os.path.isfile(sf) else json.load(open(sf))
    lock = threading.Lock()
    sem = threading.Semaphore(njobs)
    fertig = {n: threading.Event() for n, *_ in jobs}
    ok = {}
    t0 = time.time()

    def disk(n):
        k = n.split("_", 1)
        sub = {"xcc": "lauf_xcc", "var": "lauf_instage_var_" + n[4:], "gruppe": "lauf_gruppe_" + n[7:], "instage": "lauf_instage_" + n[8:],
               "kernel": "lauf_kernel2", "chgrp": "lauf_chgrp"}[k[0]]   # kbau: the linked kernel is on the work disk of boot 2
        return os.path.join(work, sub, "work.hfe")

    def lauf(job):
        n, kind, args, var, progs, limit = job
        if var is not None:
            fertig["var_" + var].wait()
            if not ok.get("var_" + var):
                ok[n] = False
                fertig[n].set()
                return
        if n != "xcc":
            fertig["xcc"].wait()
            if not ok.get("xcc"):
                ok[n] = False
                fertig[n].set()
                return
        if not neu and st.get(n, {}).get("rc") == 0 and os.path.isfile(disk(n)):
            ok[n] = True
            fertig[n].set()
            return
        if kind == "xcc":
            cmd = [kind]
        elif kind == "variante":
            cmd = [kind] + args
        elif kind == "gruppe":
            cmd = [kind, args[0], disk("xcc"), disk("var_" + var)] + args[1:]
        elif kind == "kernel":
            cmd = [kind, disk("xcc"), disk("var_" + var)]
        elif kind == "chgrp":
            cmd = [kind]
        else:
            cmd = [kind, args[0]] + (["--xcc-disk", disk("xcc"), "--var-disk", disk("var_" + var)] if var else [])
        with sem:
            log = os.path.join(work, "alles_%s.log" % n)
            ts = time.time()
            with open(log, "w") as lf:
                pr = subprocess.Popen([sys.executable, "-I", os.path.abspath(__file__)] + cmd + ["--work", work], stdout=lf, stderr=subprocess.STDOUT,
                                      start_new_session=True)
                try:
                    rc = pr.wait(timeout=limit)
                except subprocess.TimeoutExpired:       # hung, not slow: kill our own process group (python + emulator), the cause is in the log
                    os.killpg(pr.pid, signal.SIGKILL)
                    pr.wait()
                    rc = "timeout"
            sek = time.time() - ts
        with lock:
            # variants/xcc: rc 0 = the build ran and the result is byte-identical (variante_lauf returns 0/1 from the compare)
            st[n] = {"rc": rc, "sek": round(sek), "disk": disk(n)}
            json.dump(st, open(sf, "w"), indent=1)
        print("%-16s rc=%s %5.0f s  %s" % (n, rc, sek, time.strftime("%H:%M:%S")), flush=True)
        ok[n] = rc == 0 and os.path.isfile(disk(n))
        fertig[n].set()

    ths = [threading.Thread(target=lauf, args=(j,)) for j in jobs]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    wall = time.time() - t0
    # final host compare of every program's result
    ergebnis = {}
    for n, kind, args, var, progs, limit in jobs:
        for pn in progs:
            if st.get(n, {}).get("rc") is None or not os.path.isfile(disk(n)):
                ergebnis[pn] = False
                continue
            rr = io_capture(vergleich, disk(n), [pn])
            ergebnis[pn] = rr[0] == 0
            print(rr[1].strip())
    if st.get("kernel", {}).get("rc") is not None and os.path.isfile(disk("kernel")):       # W9c2e: host compare of the guest-built kernel
        import kbau
        kb = holen(disk("kernel"), ["o/kern"], os.path.join(work, "lauf_kernel2", "ergebnis"))["o/kern"]
        print("kernel (guest-only):")
        if kbau.vergleich(kb) == 0:
            print("kernel boot test:", "ok" if kbau.boot_test(kb, os.path.join(work, "kernel_boot")) else "FAILED")
    gut = [n for n, g in ergebnis.items() if g]
    print("alles: %d of %d programs byte-identical, wall %.0f s (sum of guest times %.0f s), jobs=%d" % (
        len(gut), len(ergebnis), wall, sum(v["sek"] for v in st.values()), njobs))
    print("not identical/missing:", " ".join(sorted(set(ergebnis) - set(gut))) or "-")
    return 0 if len(gut) == 55 else 1


def io_capture(fn, *a):
    import contextlib
    import io
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        rc = fn(*a)
    return rc, b.getvalue()


CAP_KB = 228           # free KB of a fresh work disk with ~60 inodes (measured: xcc disk 228 KB free)
TEMP_FAKTOR = 3.6      # peak temporary files of one `-O` module compile / its C source size (measured c10: 100 KB / 32.4 KB = 3.1; c11 assumed 3.6)
OBJ_FAKTOR = 1.5       # object file / C source size (measured: c1 modules 0.74 .. 1.09, all 20 modules of sh 1.45)


def bedarf(p, xcc_b=8248):
    """(KB needed on one single work disk with truncating each source after its compile, base KB) -- an ESTIMATE from the measured
    factors above: base data of the disk + the worst point of the compile sequence (remaining sources + objects so far + temporaries of
    the module in progress); the link needs the objects + result (original binary size)."""
    d = disk_dateien([p], b"x" * xcc_b, lib_gast=True)
    base = sum(blocks(len(b)) * 512 for b, _ in d.values())
    srcs = [(f, len(b)) for f, b in p["quellen"].items()]
    obj = 0
    worst = 0
    for f, n in srcs:
        temp = n * (TEMP_FAKTOR if f.endswith(".c") else 1.0)
        worst = max(worst, base + obj + temp)
        base -= blocks(n) * 512
        obj += n * OBJ_FAKTOR if f.endswith(".c") else n * 0.5
    return max(worst, base + obj) / 1024.0, base / 1024.0


def gruppen(namen, kap=CAP_KB):
    """ESTIMATE of the work disks needed: programs with the same c2x variant share one disk while  shared files (xcc, c2x, ar) + the
    own data of all programs + the largest transient need (objects + temporaries of one program) + the results fit into `kap` KB.
    Programs that do not fit alone (bedarf > kap) are counted as `stages` extra disks each (c1: 3 disks measured)."""
    plaene = [plan_von(n) for n in namen]
    gross = [p for p in plaene if bedarf(p)[0] > kap]
    klein = sorted([p for p in plaene if p not in gross], key=lambda p: (p["variante"], p["name"]))
    shared = (blocks(8248) + blocks(os.path.getsize(__import__("c2gegen").c2x_bin("c2x"))) + 16) * 512 / 1024.0 + 26    # xcc + c2x + ar + ia/ (init .s)
    disks, akt, own, trans, res, var = [], [], 0.0, 0.0, 0.0, None
    for p in klein:
        d = disk_dateien([p], b"", lib_gast=True)
        eig = sum(blocks(len(v[0])) * 512 for k, v in d.items() if k.startswith(p["name"] + "/")) / 1024.0
        tr = max(bedarf(p)[0] - shared - eig, 0)         # what its build needs on top of shared + own files (objects, temporaries)
        ergebnis = 15.0                                  # result binary + messages (generous: avg original binary ~8 KB)
        if akt and (p["variante"] != var or shared + own + eig + max(trans, tr) + res + ergebnis > kap):
            disks.append(akt)
            akt, own, trans, res = [], 0.0, 0.0, 0.0
        akt.append(p["name"])
        var = p["variante"]
        own += eig
        trans = max(trans, tr)
        res += ergebnis
    if akt:
        disks.append(akt)
    return disks, [p["name"] for p in gross]


def lib_lauf(namen, work):
    """Guest build of libc_alt0.a for each name (one work disk each), compared member by member with userspace/libc_alt/NAME/libc_alt.a."""
    import objformat as O
    ok = 0
    for n in namen:
        d = marken()
        d.update(lib_dateien(n))
        img = os.path.join(work, "lib_%s.hfe" % n)
        os.makedirs(work, exist_ok=True)
        hfe_bauen(img, d, inodes_fuer(d, 2 * len(lib_glieder(n)) + 20))
        out, sek, log = sitzung(os.path.join(work, "lauf_lib_" + n), img, ["sh /tmp/%s/mklib" % n], frist=20_000_000_000)
        ziel = os.path.join(work, "lauf_lib_" + n, "ergebnis")
        r = holen(out, ["%s/libc_alt0.a" % n, "%s/s/ar.lib.err" % n] + ["%s/s/%s.err" % (n, m) for m, _ in lib_glieder(n)], ziel)
        soll = O.Archiv.lesen(open(os.path.join(LIBDIR, n, "libc_alt.a"), "rb").read()).mitglieder
        b = r["%s/libc_alt0.a" % n]
        print("%s: guest %.0f s, %s free; archive %s B (host %d B)" % (n, sek, freie_kb(out), len(b) if b else None, sum(len(m.daten) for m in soll)))
        if not b:
            ok = 1
            continue
        ist = O.Archiv.lesen(b).mitglieder
        print("  members guest %d / host %d, order %s" % (len(ist), len(soll), "equal" if [m.name for m in ist] == [m.name for m in soll] else "DIFFERENT"))
        gm = {m.name: m.daten for m in ist}
        for m in soll:
            g = gm.get(m.name)
            if g != m.daten:
                ok = 1
                print("  member %-10s %s (guest %s B, host %d B)" % (m.name.decode(), "MISSING" if g is None else "DIFFERS", None if g is None else len(g), len(m.daten)))
        for m, _ in lib_glieder(n):
            e = r["%s/s/%s.err" % (n, m)]
            if e:
                print("  as message %s: %r" % (m, e[:200]))
    return ok


def check():
    """Host side: script generation for echo (single file) and a multi-file program; disk build + `disktool check` when the emulator is there."""
    import kbau
    kbau.check()
    p = plan_von("echo")
    s = mk_script(p)
    assert "/tmp/xcc -O -s -X" in s and "-o o/echo /tmp/echo/echo.c /tmp/echo/libc_alt0.a" in s, s
    q = plan_von("sh")
    assert "-c -I/tmp/sh /tmp/sh/main.c" in mk_script(q) and "cc -s -o o/sh args.o" in mk_script(q)
    w = tempfile.mkdtemp(prefix="w9cc_")
    try:
        d = disk_dateien([p], b"xcc")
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
