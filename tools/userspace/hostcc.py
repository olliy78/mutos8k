"""Plan 71 A2 / 72: the MUTOS compiler passes (cpp c0 c1 c2 as ld) run on the host with m8krun (tools/m8krun, Z8000 core of the
emulator project).  Milliseconds instead of a guest run; the guest stays the reference (tests/test_plus_c1call.py).

  hostcc.py cc [-O] [-I DIR] [-D X] [--c1 FILE] FILE...                     compile to assembler on stdout
  hostcc.py c1 --arbeit DIR                                                  build c1 of the chosen system (MUTOS_SYSTEM) on the host,
                                                                             stages 1-3 (fixpoint stage2 == stage3)

The binaries, headers and libraries come from the shipped usr disk; they are unpacked into work/z8khost once.  Exit 77 without the
emulator project."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
WURZEL = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "m8krun"))
import m8krun   # noqa: E402
import emu      # noqa: E402
import pfade    # noqa: E402

BASIS = os.path.join(WURZEL, "work", "z8khost")
PROGRAMME = ("lib/cpp", "lib/c0", "lib/c1", "lib/c2", "bin/as", "bin/ld")


def ausfuehrbar(datei):
    """the kernel (and so m8krun) only executes files with an x bit; k1520disktool does not set it"""
    os.chmod(datei, os.stat(datei).st_mode | 0o111)


class Fehlt(Exception):
    pass


class Werkzeug:
    """Unpacked guest tools + the runner; `lauf` runs one guest program."""

    def __init__(self, basis=BASIS):
        if emu.fehlt():
            raise Fehlt("emulator project (set K1520EMU)")
        self.basis = basis
        self.usr = os.path.join(basis, "usr")
        try:
            self.lauf_prog = m8krun.programm()
        except m8krun.Fehlt as x:
            raise Fehlt(str(x))
        self._holen()

    def _holen(self):
        if all(os.path.isfile(os.path.join(self.usr, p)) for p in PROGRAMME):
            for p in PROGRAMME:
                ausfuehrbar(os.path.join(self.usr, p))
            return
        platte = emu.mutos_disk("a5120_mutos8000_usr_mfm.hfe")
        os.makedirs(self.basis, exist_ok=True)
        tmp = tempfile.mkdtemp(dir=self.basis)
        r = subprocess.run([emu.binary("k1520disktool"), "get", platte, "bin/*", "include/*", "lib/*", "--to", tmp], capture_output=True)
        if r.returncode:
            raise Fehlt("usr disk: " + r.stderr.decode("latin-1"))
        shutil.rmtree(self.usr, ignore_errors=True)
        for p in PROGRAMME:
            ausfuehrbar(os.path.join(tmp, p))
        os.rename(tmp, self.usr)

    def pfad(self, name):
        return os.path.join(self.usr, name)

    def lauf(self, prog, args, cwd):
        """Run guest program `prog` (host path) -> (status, output).  The shipped tools are built for the EM256: flat memory
        (--em256); the guest sees the host's file tree (-r /), so host paths work as they are; /usr/include is the one of the
        usr disk."""
        if os.path.dirname(os.path.abspath(prog)) != os.path.join(self.usr, "lib"):
            ausfuehrbar(prog)
        cmd = [self.lauf_prog, "--em256", "-r", "/", "--host-tmp", "-m", "/usr/include=" + os.path.join(self.usr, "include"), prog] + args
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=600)
        return r.returncode, (r.stdout + r.stderr).decode("latin-1")


class Fehler(Exception):
    pass


def uebersetzen(w, quelle, arbeit, c1=None, opt=False, defs=(), inc=(), cpp=None, c0=None):
    """FILE.c -> assembler text (bytes) in directory `arbeit` (like `cc -S [-O]`); guest tools only see short relative names."""
    os.makedirs(arbeit, exist_ok=True)
    name = os.path.splitext(os.path.basename(quelle))[0]
    a = lambda n: os.path.join(arbeit, n)
    shutil.copyfile(quelle, a("q.c"))
    # the guest cpp has short path buffers: copy the headers of the include directories next to the source (as in the guest build);
    # of the source directory also the other files (sources that #include a .c file or a file without suffix)
    qd = os.path.dirname(os.path.abspath(quelle))
    for d in [qd] + list(inc):
        for wurzel, unter, dateien in os.walk(d):
            unter[:] = [x for x in unter if x == "sys"]        # not work/, test/ ... (build trees with disk images)
            for f in dateien:
                if f.endswith(".h") or (wurzel == qd and f != "q.c"):
                    ziel = os.path.join(arbeit, os.path.relpath(wurzel, d))
                    os.makedirs(ziel, exist_ok=True)
                    shutil.copyfile(os.path.join(wurzel, f), os.path.join(ziel, f))
    args = ["q.c", "q.i"] + ["-D%s" % d for d in defs] + ["-I."]
    schritte = [(cpp or "lib/cpp", args), (c0 or "lib/c0", ["q.i", "t1", "t2"]), (c1 or w.pfad("lib/c1"), ["t1", "t2", "q.s"])]
    if opt:
        schritte.append(("lib/c2", ["q.s", "o.s"]))
    for prog, args in schritte:
        for f in ("t1", "t2") if prog == (c0 or "lib/c0") else ():
            if os.path.exists(a(f)):
                os.unlink(a(f))
        rc, aus = w.lauf(prog if os.path.isabs(prog) else w.pfad(prog), args, arbeit)
        if rc:
            raise Fehler("%s: %s rc=%d: %s" % (quelle, os.path.basename(prog), rc, aus[:500]))
    with open(a("o.s" if opt else "q.s"), "rb") as f:
        s = f.read()
    with open(a(name + ".s"), "wb") as f:
        f.write(s)
    return s


def assemblieren(w, stext, objekt, arbeit):
    """assembler text -> object file `objekt` (basename) in `arbeit` (`as -u -o`)."""
    with open(os.path.join(arbeit, "a.s"), "wb") as f:
        f.write(stext)
    rc, aus = w.lauf(w.pfad("bin/as"), ["-u", "-o", objekt, "a.s"], arbeit)
    if rc > 1:
        raise Fehler("as %s rc=%d: %s" % (objekt, rc, aus[:500]))


def binden(w, objekte, ziel, arbeit, libc=None, strip=False):
    """`ld -X [-s] crt0.o OBJ... libc.a` -> ziel (all in `arbeit`)."""
    args = ["-X"] + (["-s"] if strip else []) + ["-o", ziel, os.path.relpath(w.pfad("lib/crt0.o"), arbeit)] + objekte
    args.append(os.path.relpath(libc or w.pfad("lib/libc.a"), arbeit))
    rc, aus = w.lauf(w.pfad("bin/ld"), args, arbeit)
    if rc or "ndefined" in aus:
        raise Fehler("ld %s rc=%d: %s" % (ziel, rc, aus[:500]))


def libc_stub(w, arbeit):
    """The libc.a of the plus system (plan 63: fltpr before doprnt, stub ffltpr behind it), built from the shipped libc.a with the host as."""
    sys.path.insert(0, os.path.join(TOOLS, "plus"))
    import ffltpr
    os.makedirs(arbeit, exist_ok=True)
    obj = []
    for n in ("ffltpr", "fltpr"):
        with open(pfade.ort("userspace", "libc", n + ".s"), "rb") as f:
            assemblieren(w, f.read(), n + ".o", arbeit)
        with open(os.path.join(arbeit, n + ".o"), "rb") as f:
            obj.append(f.read())
    with open(w.pfad("lib/libc.a"), "rb") as f:
        ar = ffltpr.stub_einfuegen(f.read(), obj[0], obj[1])
    ziel = os.path.join(arbeit, "libc_ffltpr.a")
    with open(ziel, "wb") as f:
        f.write(ar)
    return ziel


def programm_bauen(w, ziel, arbeit, dateien, c1=None, libc=None):
    """`cc -O -s` of the .c files `dateien` into the guest binary arbeit/ziel."""
    objekte = []
    for q in dateien:
        stamm = os.path.splitext(os.path.basename(q))[0]
        s = uebersetzen(w, q, os.path.join(arbeit, stamm), c1=c1, opt=True, inc=[os.path.dirname(q)])
        assemblieren(w, s, stamm + ".o", arbeit)
        objekte.append(stamm + ".o")
    binden(w, objekte, ziel, arbeit, libc=libc, strip=True)
    return os.path.join(arbeit, ziel)


def c1_bauen(w, arbeit, c1=None, libc=None, quellen=None):
    """Build c1 from the sources of the system (MUTOS_SYSTEM) with `c1` (default: the shipped one) -> path of the binary.
    The recipe is that of the guest build (tools/plus/ffltpr.py c1): `cc -O` per module (shipped c2), `cc -s` link against
    `libc` (default: libc_stub).  Byte-identical with the guest build."""
    os.makedirs(arbeit, exist_ok=True)
    qd = quellen or str(pfade.pfad("userspace", "c1"))
    libc = libc or libc_stub(w, arbeit)
    with open(os.path.join(qd, "link.txt")) as f:
        module = f.read().split()
    objekte = []
    for m in module:
        stamm = os.path.splitext(m)[0]
        if m.endswith(".c"):
            s = uebersetzen(w, os.path.join(qd, m), os.path.join(arbeit, stamm), c1=c1, opt=True, inc=[qd])
        else:
            with open(os.path.join(qd, m), "rb") as f:
                s = f.read()
        assemblieren(w, s, stamm + ".o", arbeit)
        objekte.append(stamm + ".o")
    binden(w, objekte, "c1", arbeit, libc=libc, strip=True)
    return os.path.join(arbeit, "c1")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["cc", "c1"])
    ap.add_argument("dateien", nargs="*")
    ap.add_argument("-O", action="store_true", dest="opt")
    ap.add_argument("-I", action="append", default=[], dest="inc")
    ap.add_argument("-D", action="append", default=[], dest="defs")
    ap.add_argument("--c1")
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "z8khost", "w"))
    a = ap.parse_args(argv)
    try:
        w = Werkzeug()
        arb = os.path.abspath(a.arbeit)
        if a.cmd == "cc":
            for f in a.dateien:
                sys.stdout.write(uebersetzen(w, f, arb, c1=a.c1 and os.path.abspath(a.c1), opt=a.opt, defs=a.defs,
                                             inc=[os.path.abspath(i) for i in a.inc]).decode("latin-1"))
            return 0
        stufen, vor = [], a.c1 and os.path.abspath(a.c1)
        for n in (1, 2, 3):
            vor = c1_bauen(w, os.path.join(arb, "stufe%d" % n), c1=vor)
            with open(vor, "rb") as f:
                stufen.append(f.read())
            print("c1 stage %d: %d B (%s)" % (n, len(stufen[-1]), vor))
        print("fixpoint stage2 == stage3: %s" % ("yes" if stufen[1] == stufen[2] else "NO"))
        return 0 if stufen[1] == stufen[2] else 1
    except Fehlt as e:
        print("skipped: %s missing" % e)
        return 77
    except Fehler as e:
        print(e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
