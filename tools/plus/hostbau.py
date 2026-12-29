#!/usr/bin/env python3
"""Plan 72 H1: build the MUTOS-plus kernel on the host: the guest's own makefile (vmake, xcc, as, ld, dd) runs under m8krun.

  python3 -I tools/plus/hostbau.py WORK [--ziel em256|em1024] [--parallel N] [--vergleiche KERNEL]

Variants, parameters, the checks of the result and the kernel store: `gastbau.py bauen --host`, which calls bauen().

The sources are the files of gastbau.platten_dateien() (the same as on the hard disk of the guest build); the guest root is
made from the shipped root, cmd and usr disks.  The tools run with the memory model of the EM256 (--em256), as they do on the
checked build kernel of the guest build.  Exit 77 without the emulator project."""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
WURZEL = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(TOOLS, "disks"))
sys.path.insert(0, os.path.join(TOOLS, "kernel"))
sys.path.insert(0, os.path.join(TOOLS, "userspace"))
sys.path.insert(0, os.path.join(TOOLS, "m8krun"))
import emu      # noqa: E402
import m8krun   # noqa: E402
import kernelablage   # noqa: E402

PLATTEN = ("root", "cmd", "usr")        # as bau_wurzel_platte.QUELLEN (without nroff); cmd does not replace files of root


class Fehler(Exception):
    pass


def schreiben(pfad, inhalt, mode, mtime=None):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    if os.path.exists(pfad):
        os.unlink(pfad)
    with open(pfad, "wb") as f:
        f.write(inhalt)
    os.chmod(pfad, mode | 0o600)
    if mtime is not None:
        os.utime(pfad, (mtime, mtime))


def wurzel(ziel):
    """Make `ziel` a guest root: the files of the shipped root, cmd and usr disks (usr below usr/).  -> ziel.  The tree is
    built once; an existing one is kept."""
    fertig = os.path.join(ziel, ".fertig")
    if os.path.isfile(fertig):
        return ziel
    if emu.fehlt():
        raise m8krun.Fehlt("emulator project (set K1520EMU)")
    import bau_wurzel_wega as WW
    neu = ziel + ".neu.%d" % os.getpid()
    shutil.rmtree(neu, ignore_errors=True)
    for d in ("bin", "dev", "etc", "tmp", "usr/tmp", "usr/bin", "usr/lib", "mnt"):
        os.makedirs(os.path.join(neu, d), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name in PLATTEN:
            kopie = os.path.join(tmp, name + ".hfe")
            shutil.copyfile(emu.mutos_disk("a5120_mutos8000_%s_mfm.hfe" % name), kopie)
            praefix = "usr/" if name == "usr" else ""
            for pfad, (f, inhalt) in sorted(WW.baum(kopie, os.path.join(tmp, name)).items()):
                if pfad == ".":
                    continue
                z = os.path.join(neu, praefix + pfad)
                if f["art"] == "d":
                    os.makedirs(z, exist_ok=True)
                elif f["art"] == "-" and not (name == "cmd" and os.path.exists(z)):
                    schreiben(z, inhalt, int(f["mode"], 8) & 0o777, int(f["mtime"]))
    open(os.path.join(neu, ".fertig"), "w").close()
    shutil.rmtree(ziel, ignore_errors=True)
    os.rename(neu, ziel)
    return ziel


def quellen(arbeit, ziel):
    """-> ({guest path: bytes}, executables) of the sources of one kernel (gastbau, unchanged)"""
    import gastbau
    alt = gastbau.ZIEL
    gastbau.ZIEL = ziel
    try:
        disks, _ = gastbau.quellen(arbeit)
        dateien, aus = gastbau.platten_dateien(disks)
    finally:
        gastbau.ZIEL = alt
    return dateien, aus


def _datei_summe(pfad):
    with open(pfad, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def plattenabbilder():
    """the disk images the guest root is made of"""
    return [emu.mutos_disk("a5120_mutos8000_%s_mfm.hfe" % n) for n in PLATTEN]


def wurzel_vorlage():
    """the guest root of the present disk images, extracted once into the store (keyed by the images and the extraction code)"""
    h = hashlib.sha256()
    for p in plattenabbilder() + [os.path.abspath(__file__), os.path.join(TOOLS, "disks", "bau_wurzel_wega.py")]:
        h.update(_datei_summe(p).encode("ascii"))
    d = os.path.join(kernelablage.ordner(), "wurzel-" + h.hexdigest()[:16])
    pruef = d + ".summe"
    os.makedirs(kernelablage.ordner(), exist_ok=True)
    with kernelablage.sperre(h.hexdigest()):
        if os.path.isdir(d):      # a damaged tree is extracted again
            try:
                with open(pruef) as f:
                    gut = f.read() == _baum_summe(d)
            except OSError:
                gut = False
            if not gut:
                shutil.rmtree(d, ignore_errors=True)
        if not os.path.isdir(d):
            wurzel(d)
            with open(pruef, "w") as f:
                f.write(_baum_summe(d))
    return d


def _baum(root):
    """-> (relative name, mode, content) of every file below `root`, in a fixed order"""
    for ordner, unter, namen in os.walk(root):
        unter.sort()
        for n in sorted(namen):
            p = os.path.join(ordner, n)
            with open(p, "rb") as f:
                yield os.path.relpath(p, root), os.stat(p).st_mode & 0o777, f.read()


def _baum_summe(root):
    h = hashlib.sha256()
    for name, mode, inhalt in _baum(root):
        h.update(("%s %o %d\n" % (name, mode, len(inhalt))).encode("utf-8", "surrogateescape"))
        h.update(inhalt)
    return h.hexdigest()


def werkzeuge():
    """the host files that determine the result: the m8krun sources with the Z8000 core, the program built from them, this file"""
    return m8krun.quellen() + [m8krun.programm(), os.path.abspath(__file__)]


def schluessel(ziel, dateien, ausfuehrbar, root):
    """checksum over everything that determines the kernel: target, every file of the guest sources (they hold variant, parameters,
    abs.s, bss.s, makefile, xcc, c2x, vmake), every file of the guest root (cc, as, ld, dd, headers, ...) and werkzeuge()"""
    h = hashlib.sha256()

    def dazu(art, name, inhalt):
        kopf = "%s %s %d\n" % (art, name, len(inhalt))
        h.update(kopf.encode("utf-8", "surrogateescape"))
        h.update(inhalt)

    dazu("ziel", ziel, b"")
    for p in sorted(dateien):
        t = dateien[p]
        dazu("x" if p in ausfuehrbar else "f", p, t if isinstance(t, bytes) else t.encode("latin-1"))
    for name, mode, inhalt in _baum(root):
        dazu("root %o" % mode, name, inhalt)
    emulator = emu.emulator()
    for p in werkzeuge():       # names independent of the place of the trees
        basis = emulator if p.startswith(os.path.join(emulator, "")) else WURZEL
        with open(p, "rb") as f:
            dazu("werkzeug", os.path.relpath(p, basis), f.read())
    return h.hexdigest()


def lauf(root, befehl, cwd, zeit=None, optionen=()):
    """one guest command under m8krun -> output; a status != 0 raises Fehler"""
    cmd = [m8krun.programm(), "-r", root, "--em256"] + list(optionen)
    if zeit is not None:
        cmd += ["--time", str(zeit)]
    try:
        r = subprocess.run(cmd + befehl, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
    except subprocess.TimeoutExpired:
        raise Fehler("%s: no end after 1800 s" % " ".join(befehl))
    aus = r.stdout.decode("latin-1")
    if r.returncode:
        raise Fehler("%s: status %d\n%s" % (" ".join(befehl), r.returncode, aus[-3000:]))
    return aus


def liefern(root):
    """put the delivered library chain (libc.a, libm.a, c1, math.h, the relinked programs) into the guest root `root`, as the
    hard disk image of hdrun.lauf() has it (bau_wurzel_platte.liefern): test programs are linked with that libc.a"""
    import bau_wurzel_platte

    class Ordner:
        def datei(self, pfad, inhalt, mode, uid=0, gid=1, mtime=536457600):
            schreiben(os.path.join(root, pfad), inhalt, mode, mtime)

    bau_wurzel_platte.liefern(Ordner())


def programme(arbeit, dateien, befehle, rueck):
    """Run shell commands of the guest under m8krun, in place of hdrun.lauf() for builds of test programs.  dateien: {guest
    path without leading "/": bytes|str}; befehle: run one after the other in one shell, starting in /tmp; rueck: names to fetch from /tmp ->
    {name: bytes|None}.  The first command that fails raises Fehler, with the *.log files fetched."""
    arbeit = os.path.abspath(arbeit)
    r = os.path.join(arbeit, "root")
    shutil.rmtree(r, ignore_errors=True)
    os.makedirs(arbeit, exist_ok=True)
    m8krun.programm()
    shutil.copytree(wurzel_vorlage(), r)
    for p, t in dateien.items():
        schreiben(os.path.join(r, p), t if isinstance(t, bytes) else t.encode("latin-1"), 0o644, 536457600)
    liefern(r)
    tmp = os.path.join(r, "tmp")

    def holen(n):
        try:
            with open(os.path.join(tmp, n), "rb") as f:
                return f.read()
        except OSError:
            return None

    # one shell for all commands, the script of hdrun.lauf(): a `cd` of one command holds for the next
    import hdrun
    schreiben(os.path.join(r, "h", "run"), hdrun.skript(befehle).encode("latin-1"), 0o644)
    try:
        lauf(r, ["/bin/sh", "/h/run"], tmp, optionen=("--host-tmp",))
    except Fehler as x:
        grund = str(x)
    else:
        grund = None
    if grund or not os.path.isfile(os.path.join(r, "h", "ok")):
        try:
            with open(os.path.join(r, "h", "fail"), "rb") as f:
                i = int(f.read().split()[0])
            wo = "guest command %d failed under m8krun: %s" % (i, befehle[i - 1])
        except (OSError, ValueError, IndexError):
            wo = "guest script did not finish under m8krun"
        namen = sorted(n for n in os.listdir(tmp) if n.endswith(".log"))
        logs = "".join("\n--- /tmp/%s:\n%s" % (n, t.decode("latin-1")[-1500:]) for n, t in ((n, holen(n)) for n in namen) if t)
        raise Fehler("%s%s\n%s" % (wo, logs, grund or ""))
    erg = {n: holen(n) for n in rueck}
    shutil.rmtree(r, ignore_errors=True)
    return erg


def bauen(arbeit, ziel="em256", parallel=1, root=None, sources=None, ablage=False):
    """Build the kernel `ziel` in the folder `arbeit` (objects in arbeit/obj).  parallel 1: one `vmake`; > 1: one vmake per
    object, that many at a time, then the vmake that links.  root: a tree of wurzel() to reuse (it is copied).
    sources: (files, executables) as quellen(), else those of the target without variant.  ablage: take the result from the
    kernel store when it holds it, and store it there (kernelablage.py).
    -> dict(mutos_1216=bytes, lk=bytes, log=str, dauer=seconds of the build, ohne the preparation, abgelegt=True on a hit,
    schluessel=key or None)."""
    arbeit = os.path.abspath(arbeit)
    obj, r = os.path.join(arbeit, "obj"), os.path.join(arbeit, "root")
    shutil.rmtree(obj, ignore_errors=True)
    shutil.rmtree(r, ignore_errors=True)
    os.makedirs(arbeit, exist_ok=True)
    m8krun.programm()     # build it before the clock starts
    dateien, ausfuehrbar = sources or quellen(arbeit, ziel)
    root = root or wurzel_vorlage()
    if not (ablage and kernelablage.aktiv()):
        return _bauen(obj, r, root, dateien, ausfuehrbar, parallel)
    key = schluessel(ziel, dateien, ausfuehrbar, root)
    with kernelablage.sperre(key):
        t = kernelablage.holen(key)
        if t:
            return {"mutos_1216": t["mutos_1216"], "lk": t["lk"], "log": t["make.log"].decode("latin-1"),
                    "dauer": 0.0, "abgelegt": True, "schluessel": key}
        erg = _bauen(obj, r, root, dateien, ausfuehrbar, parallel)
        # the files may have changed during the build (an edit of an m8krun source): then the key would not fit the result
        if schluessel(ziel, dateien, ausfuehrbar, root) == key:
            kernelablage.ablegen(key, {"mutos_1216": erg["mutos_1216"], "lk": erg["lk"], "make.log": erg["log"].encode("latin-1")})
    erg["schluessel"] = key
    return erg


def _bauen(obj, r, root, dateien, ausfuehrbar, parallel):
    os.makedirs(obj)
    shutil.copytree(root, r)
    for p, t in dateien.items():
        schreiben(os.path.join(r, p), t if isinstance(t, bytes) else t.encode("latin-1"),
                  0o755 if p in ausfuehrbar else 0o644, 536457600)
    make = ["/mnt/vmake", "-f", "/mnt/Makefile"]
    t0 = time.time()
    log = []
    if parallel > 1:
        mk = dateien["mnt/Makefile"]
        mk = mk.decode("latin-1") if isinstance(mk, bytes) else mk
        objs = re.search(r"(?m)^OBJS = (.*)$", mk).group(1).split()
        with ThreadPoolExecutor(parallel) as ex:
            log += list(ex.map(lambda o: lauf(r, make + [o], obj), objs))
    log.append(lauf(r, make, obj))
    erg = {"dauer": time.time() - t0, "log": "".join(log), "abgelegt": False, "schluessel": None}
    for n in ("mutos_1216", "lk"):
        try:
            with open(os.path.join(obj, n), "rb") as f:
                erg[n] = f.read()
        except OSError:
            raise Fehler("%s not produced\n%s" % (n, erg["log"][-3000:]))
    return erg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("arbeit")
    ap.add_argument("--ziel", choices=["em256", "em1024"], default="em256")
    ap.add_argument("--parallel", type=int, default=1, help="modules compiled at the same time (separate vmake calls)")
    ap.add_argument("--vergleiche", help="kernel file the result has to equal byte by byte")
    a = ap.parse_args(argv)
    try:
        erg = bauen(a.arbeit, a.ziel, a.parallel)
    except m8krun.Fehlt as x:
        print("skipped: %s missing" % x)
        return 77
    except Fehler as x:
        print(x)
        return 1
    k = erg["mutos_1216"]
    print("%s: %d bytes, sha256 %s, built in %.1f s" % (a.ziel, len(k), hashlib.sha256(k).hexdigest(), erg["dauer"]))
    if a.vergleiche:
        with open(a.vergleiche, "rb") as f:
            gleich = f.read() == k
        print("equal to %s: %s" % (a.vergleiche, "yes" if gleich else "NO"))
        return 0 if gleich else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
