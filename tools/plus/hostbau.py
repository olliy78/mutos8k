#!/usr/bin/env python3
"""Plan 72 H1: build the MUTOS-plus kernel on the host: the guest's own makefile (vmake, xcc, as, ld, dd) runs under m8krun.

  python3 -I tools/plus/hostbau.py WORK [--ziel em256|em1024] [--parallel N] [--vergleiche KERNEL]

The sources are the files of gastbau.platten_dateien() (the same as on the hard disk of the guest build); the guest root is
made from the shipped root, cmd and usr disks.  The tools run with the memory model of the EM256 (--em256), as they do on the
checked build kernel of the guest build.  Exit 77 without the emulator project."""
import argparse
import hashlib
import os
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


def lauf(root, befehl, cwd, zeit=None, optionen=()):
    """one guest command under m8krun -> output; a status != 0 raises Fehler"""
    cmd = [m8krun.programm(), "-r", root, "--em256"] + list(optionen)
    if zeit is not None:
        cmd += ["--time", str(zeit)]
    r = subprocess.run(cmd + befehl, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
    aus = r.stdout.decode("latin-1")
    if r.returncode:
        raise Fehler("%s: status %d\n%s" % (" ".join(befehl), r.returncode, aus[-3000:]))
    return aus


def bauen(arbeit, ziel="em256", parallel=1, root=None):
    """Build the kernel `ziel` in the folder `arbeit` (objects in arbeit/obj).  parallel 1: one `vmake`; > 1: one vmake per
    object, that many at a time, then the vmake that links.  root: a tree of wurzel() to reuse (it is copied).
    -> dict(mutos_1216=bytes, lk=bytes, log=str, dauer=seconds of the build, ohne the preparation)."""
    import re
    arbeit = os.path.abspath(arbeit)
    obj, r = os.path.join(arbeit, "obj"), os.path.join(arbeit, "root")
    shutil.rmtree(obj, ignore_errors=True)
    shutil.rmtree(r, ignore_errors=True)
    os.makedirs(obj)
    if root:
        shutil.copytree(root, r)
    else:
        wurzel(r)
    dateien, ausfuehrbar = quellen(arbeit, ziel)
    for p, t in dateien.items():
        schreiben(os.path.join(r, p), t if isinstance(t, bytes) else t.encode("latin-1"),
                  0o755 if p in ausfuehrbar else 0o644, 536457600)
    make = ["/mnt/vmake", "-f", "/mnt/Makefile"]
    exe = m8krun.programm()     # build it before the clock starts
    del exe
    t0 = time.time()
    log = []
    if parallel > 1:
        mk = dateien["mnt/Makefile"]
        mk = mk.decode("latin-1") if isinstance(mk, bytes) else mk
        objs = re.search(r"(?m)^OBJS = (.*)$", mk).group(1).split()
        with ThreadPoolExecutor(parallel) as ex:
            log += list(ex.map(lambda o: lauf(r, make + [o], obj), objs))
    log.append(lauf(r, make, obj))
    erg = {"dauer": time.time() - t0, "log": "".join(log)}
    for n in ("mutos_1216", "lk"):
        with open(os.path.join(obj, n), "rb") as f:
            erg[n] = f.read()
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
