"""w9: usr/cmd disk copies whose tool chain files are the GUEST-BUILT binaries (plan 52 W9a, doc/userspace/wk_w9a.md).

  python3 -I tools/userspace/w9.py bau [--work DIR]   # disks A and B + cmp table (never touches disks/)
  python3 -I tools/userspace/w9.py --check            # self-test (exit 77 without emulator / disks / built binaries)

Result files in DIR (default userspace/w9/work):
  usr_A.hfe  usr disk with cc cpp c0 c1 c2 as ld replaced (original libc.a, crt0.o, mcrt0.o)
  usr_B.hfe  A plus libc.a / crt0.o / mcrt0.o from our member objects (userspace/libc/work/bau, needs `wk_w8.py cbau/sbau`)
  cmd_A.hfe  cmd disk with ar nm size strip replaced
  root_A.hfe root disk (W9b): every root program of pipeline.PROGRAMME (sh init login getty mount umount sync cat stty date ls)
             replaced by its guest build (sh: v7fix.bin, else neu_x.bin)
Use them with  MUTOS_USR_DISK=.../usr_B.hfe  (and MUTOS_CMD_DISK, MUTOS_ROOT_DISK) -- hook in tools/kernel/gast_as.py disk().
Mode, owner and mtime of the original entries are kept (disktool attr); a binary that differs from the original is NOT installed
(the original stays, the table says so), so every disk is a superset of the proof "built == original".
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import shutil
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
sys.path.insert(0, TOOLS)
import emu  # noqa: E402

REPO = emu.repo()
SKIP = 77
USR = "a5120_mutos8000_usr_mfm.hfe"
CMD = "a5120_mutos8000_cmd_mfm.hfe"
ROOT = "a5120_mutos8000_root_mfm.hfe"
# (disk, path on the disk, program whose guest build is installed there)
BINARIES = [("usr", "bin/cc", "cc"), ("usr", "lib/cpp", "cpp"), ("usr", "lib/c0", "c0"), ("usr", "lib/c1", "c1"),
            ("usr", "lib/c2", "c2"), ("usr", "bin/as", "as"), ("usr", "bin/ld", "ld"),
            ("cmd", "bin/ar", "ar"), ("cmd", "bin/nm", "nm"), ("cmd", "bin/size", "size"), ("cmd", "bin/strip", "strip")]
# W9b: root programs (same list as pipeline.PROGRAMME, disk "root"); the built file is neu_x.bin, for sh the variant v7fix.bin
BINARIES += [("root", "bin/sh", "sh"), ("root", "etc/init", "init"), ("root", "bin/login", "login"), ("root", "etc/getty", "getty"),
             ("root", "etc/mount", "mount"), ("root", "etc/umount", "umount"), ("root", "bin/sync", "sync"),
             ("root", "bin/cat", "cat"), ("root", "bin/stty", "stty"), ("root", "bin/date", "date"), ("root", "bin/ls", "ls")]
VARIANTE = {"sh": "v7fix"}
LIBC_WORK = pfade.ort("userspace", "libc", "work")


class Fehlt(Exception):
    pass


def dt():
    if emu.fehlt():
        raise Fehlt("emulator (K1520EMU)")
    return emu.binary("k1520disktool")


def orig_disk(n):
    p = emu.mutos_disk(n)
    if not os.path.isfile(p):
        raise Fehlt(p)
    return p


def run(*a):
    import subprocess
    r = subprocess.run(list(a), capture_output=True)
    if r.returncode:
        raise RuntimeError("%s: %s" % (" ".join(a[:3]), (r.stdout + r.stderr).decode("latin-1")))
    return r.stdout.decode("latin-1")


def attrs(img, path):
    """(mode '0755', uid, gid, mtime) of an entry, parsed from `disktool attr`."""
    t = run(dt(), "attr", img, path)
    m = [l for l in t.splitlines() if "Modus" in l][0].split()
    mt = [l for l in t.splitlines() if l.strip().startswith("mtime")][0].split()
    return "0" + oct(int(m[1], 8))[2:][-3:], m[3], m[5], mt[1]


def holen(img, path, d):
    if os.path.exists(os.path.join(d, path)):     # `get` refuses to overwrite
        os.remove(os.path.join(d, path))
    run(dt(), "get", img, path, "--to", d)
    return open(os.path.join(d, path), "rb").read()


def ersetzen(img, dateien):
    """dateien: {path on disk: bytes}.  rm + put + restore mode/uid/gid/mtime of the original entry."""
    tool = dt()
    alt = {p: attrs(img, p) for p in dateien}
    st = tempfile.mkdtemp(prefix="w9_")
    try:
        for p, b in dateien.items():
            os.makedirs(os.path.dirname(os.path.join(st, p)), exist_ok=True)
            open(os.path.join(st, p), "wb").write(b)
            run(tool, "rm", img, p)
        run(tool, "put", img, st)     # st holds bin/ lib/ like the disk root
        for p, (mo, uid, gid, mt) in alt.items():
            run(tool, "attr", img, p, "--mode", mo, "--uid", uid, "--gid", gid, "--mtime", mt)
    finally:
        shutil.rmtree(st, ignore_errors=True)


def gebaut(prog):
    p = pfade.ort("userspace", prog, "work", "bau", VARIANTE.get(prog, "neu_x") + ".bin")
    return open(p, "rb").read() if os.path.isfile(p) else None


def libc_b():
    """(libc.a bytes, crt0.o, mcrt0.o) from our member objects; shipped member where we have no object.  None if not built."""
    sys.path.insert(0, HIER)
    sys.path.insert(0, os.path.join(TOOLS, "kernel"))
    import objformat as O
    ship = os.path.join(LIBC_WORK, "libc.a")
    bau = os.path.join(LIBC_WORK, "bau")
    if not (os.path.isfile(ship) and os.path.isdir(bau)):
        return None
    ar = O.Archiv.lesen(open(ship, "rb").read())
    neu = []
    for m in ar.mitglieder:
        p = os.path.join(bau, m.name.decode()[:-2] + ".o")
        d = open(p, "rb").read() if os.path.isfile(p) else m.daten
        pad = m.pad if len(d) == len(m.daten) else (b"\0" if len(d) & 1 else b"")
        neu.append(O.Mitglied(m.name, m.datum, m.uid, m.gid, m.mode, d, pad))
    crt = [open(os.path.join(bau, n + ".o"), "rb").read() if os.path.isfile(os.path.join(bau, n + ".o")) else None
           for n in ("crt0", "mcrt0")]
    return O.Archiv(neu).schreiben(), crt[0], crt[1]


def bau(work):
    os.makedirs(work, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="w9h_")
    imgs = {"usr": orig_disk(USR), "cmd": orig_disk(CMD), "root": orig_disk(ROOT)}
    ersatz = {"usr": {}, "cmd": {}, "root": {}}
    zeilen = []
    for disk, pfad, prog in BINARIES:
        o = holen(imgs[disk], pfad, os.path.join(tmp, disk))
        g = gebaut(prog)
        if g is None:
            zeilen.append((disk, pfad, len(o), "-", "no guest build, original kept"))
        elif g == o:
            ersatz[disk][pfad] = g
            zeilen.append((disk, pfad, len(o), len(g), "identical, replaced"))
        else:
            zeilen.append((disk, pfad, len(o), len(g), "DIFFERENT, original kept"))
    for disk, name in (("usr", "usr_A"), ("cmd", "cmd_A"), ("root", "root_A")):
        shutil.copyfile(imgs[disk], os.path.join(work, name + ".hfe"))
        if ersatz[disk]:
            ersetzen(os.path.join(work, name + ".hfe"), ersatz[disk])
    # B: libc.a, crt0.o, mcrt0.o from our objects
    shutil.copyfile(os.path.join(work, "usr_A.hfe"), os.path.join(work, "usr_B.hfe"))
    lb = libc_b()
    if lb:
        libc, c0, mc = lb
        ob = {"lib/libc.a": libc}
        ob["lib/crt0.o"] = c0 or holen(imgs["usr"], "lib/crt0.o", os.path.join(tmp, "usr"))
        ob["lib/mcrt0.o"] = mc or holen(imgs["usr"], "lib/mcrt0.o", os.path.join(tmp, "usr"))
        for p, b in ob.items():
            o = holen(imgs["usr"], p, os.path.join(tmp, "usr"))
            zeilen.append(("usr", p + " (B)", len(o), len(b), "identical" if o == b else "differs (%d bytes differ)" % (
                sum(x != y for x, y in zip(o, b)) + abs(len(o) - len(b)))))
        ersetzen(os.path.join(work, "usr_B.hfe"), ob)
    else:
        zeilen.append(("usr", "lib/libc.a (B)", 0, 0, "no member objects (wk_w8.py cbau/sbau first)"))
    shutil.rmtree(tmp, ignore_errors=True)
    print("%-4s %-22s %7s %7s  %s" % ("disk", "file", "orig", "built", "result"))
    for z in zeilen:
        print("%-4s %-22s %7s %7s  %s" % z)
    for d in ("usr_A", "usr_B", "cmd_A", "root_A"):
        print(run(dt(), "check", os.path.join(work, d + ".hfe")).strip().splitlines()[-1], "<-", d)
    return 0


def main(argv):
    work = pfade.ort("userspace", "w9", "work")
    if "--work" in argv:
        work = os.path.abspath(argv[argv.index("--work") + 1])
    try:
        if "--check" in argv:     # self-test: replace one file by itself on a scratch copy, attributes must survive
            w = tempfile.mkdtemp(prefix="w9c_")
            try:
                img = os.path.join(w, "usr.hfe")
                shutil.copyfile(orig_disk(USR), img)
                a0 = attrs(img, "lib/c0")
                b = holen(img, "lib/c0", w)
                ersetzen(img, {"lib/c0": b})
                ok = attrs(img, "lib/c0") == a0 and holen(img, "lib/c0", os.path.join(w, "x")) == b
                print("w9 check:", "ok" if ok else "FAILED")
                return 0 if ok else 1
            finally:
                shutil.rmtree(w, ignore_errors=True)
        if argv and argv[0] == "bau":
            return bau(work)
        print(__doc__)
        return 2
    except Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return SKIP


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
