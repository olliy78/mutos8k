#!/usr/bin/env python3
"""Plan 62 O0: build the kernel corpus, i.e. the c1 output (`cc -S`) of every C module of the mutos-plus kernel, in the guest.

The C modules and their -D switches are read from kernel/plus/mk1 and kernel/plus/Makefile, so the corpus matches the kernel build.
One guest run, three source disks: `cc -S` writes NAME.s into the current directory = the source disk itself (/tmp holds only the cc
temporaries), the outputs are fetched from the disk images afterwards.  The result is packed deterministically to
tests/data/hostc2/kernel_plus.tar.gz (members NAME.s0, FLAGS = the cc line of every module, ORIGIN = provenance).

  timeout -k 30 1800 python3 -I tools/plus/kopt_korpus.py --arbeit /tmp/mplus/o0/korpus        (exit 77 without the emulator)
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import gzip
import hashlib
import io
import os
import re
import subprocess
import sys
import tarfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import basis  # noqa: E402

G, gast_as, gastlauf = basis.G, basis.gast_as, basis.gastlauf
PLUS = pfade.ort("kernel", "plus")
KORPUS = os.path.join(G.WURZEL, "tests", "data", "hostc2", "kernel_plus.tar.gz")
DISKS = 4        # plan 71 C6: with 3 the sources left no room for the last .s file (trap.s0 came out empty, "no space")


def module_flags():
    """-> {module: cc options without -c} of every C file in mk1, mk2 and Makefile (this also says whether the module runs through c2)."""
    res = {}
    for datei in ("mk1", "mk2", "Makefile"):
        text = open(os.path.join(PLUS, datei)).read()
        for m in re.finditer(r"^\t(?:x?cc(?: -X\w*)?) (.*) -c \$\(SRC\)/(\w+)\.c$", text, re.M):
            res[m.group(2)] = m.group(1).replace("$(SRC)", "/mnt")
    return res


def quelltext(mod):
    pfad = os.path.join(PLUS, mod + ".c")
    return open(pfad if os.path.exists(pfad) else G.cpfad(mod), "rb").read()


def disketten(flags):
    """-> [({name: bytes}, [modules])] -- headers on every disk, C files spread by size"""
    kopf = {h: open(os.path.join(G.HQUELLEN, h), "rb").read() for h in sorted(os.listdir(G.HQUELLEN)) if h.endswith(".h")}
    teile = [[0, dict(kopf), []] for _ in range(DISKS)]
    for mod in sorted(flags, key=lambda m: (-len(quelltext(m)), m)):
        t = min(teile, key=lambda x: x[0])
        t[1][mod + ".c"] = quelltext(mod)
        t[2].append(mod)
        t[0] += len(t[1][mod + ".c"])
    return [(d, sorted(m)) for _, d, m in teile]


def bauen(arbeit, frist=6_000_000_000):
    """Run the guest -> {module: c1 output bytes}"""
    flags = module_flags()
    teile = disketten(flags)
    befehle = []
    for i, (_, mods) in enumerate(teile):
        if i:
            befehle.append(("wechsel", i))
        for m in mods:
            opt = " ".join(f for f in flags[m].split() if f != "-O")
            befehle.append("cc -S %s /mnt/%s.c >/tmp/%s.err 2>&1" % (opt, m, m))
    befehle.append("sync")
    aus = {}
    erg = gastlauf.lauf(os.path.join(arbeit, "gast"), [d for d, _ in teile], befehle, [m + ".err" for m in flags], frist=frist, ausgabe=aus)
    print("guest run time (wall clock): %.0f s, log %s" % (aus["dauer"], aus["log"]))
    holen = os.path.join(arbeit, "s0")
    os.makedirs(holen, exist_ok=True)
    res = {}
    for i, (_, mods) in enumerate(teile):
        for m in mods:
            pf = os.path.join(holen, m + ".s")
            if os.path.exists(pf):
                os.remove(pf)
            gast_as._lauf([gast_as.disktool(), "get", os.path.join(arbeit, "gast", "d%d.hfe" % i), m + ".s", "--to", holen])
            fehler = (erg.get(m + ".err") or b"").decode("latin-1").strip()
            if fehler:
                print("%s: %s" % (m, fehler))
            if os.path.exists(pf):
                res[m] = open(pf, "rb").read()
    fehlen = sorted(set(flags) - set(res))
    if fehlen:
        raise RuntimeError("no c1 output for: " + " ".join(fehlen))
    return res


def herkunft(flags, s0):
    """text of the member ORIGIN"""
    def git(*a):
        return subprocess.run(["git", "-C", G.WURZEL] + list(a), capture_output=True, text=True).stdout.strip()
    orte = [os.path.relpath(pfade.ort(p), pfade.REPO) for p in ("kernel/c", "kernel/conf", "kernel/h", "kernel/plus")]
    z = ["kernel corpus of plan 62 O0: c1 output of the C modules of the mutos-plus kernel",
         "source state: commit %s%s" % (git("rev-parse", "HEAD"), " (kernel sources modified)" if git("status", "--porcelain", *orte) else ""),
         "built with: timeout -k 30 1800 python3 -I tools/plus/kopt_korpus.py --arbeit DIR",
         "in the guest: cc -S <FLAGS without -O> /mnt/MOD.c (shipped cc/c0/c1 of the MUTOS disks)", "",
         "module  source-sha256  c1-bytes"]
    for m in sorted(flags):
        z.append("%s  %s  %d" % (m, hashlib.sha256(quelltext(m)).hexdigest()[:16], len(s0[m])))
    return "\n".join(z) + "\n"


def packen(s0, flags, ziel=KORPUS):
    glieder = {m + ".s0": t for m, t in s0.items()}
    glieder["FLAGS"] = "".join("%s %s\n" % (m, flags[m]) for m in sorted(flags)).encode("ascii")
    glieder["ORIGIN"] = herkunft(flags, s0).encode("ascii")
    roh = io.BytesIO()
    with tarfile.open(fileobj=roh, mode="w") as t:
        for n in sorted(glieder):
            ti = tarfile.TarInfo(n)
            ti.size, ti.mtime, ti.mode = len(glieder[n]), 0, 0o644
            t.addfile(ti, io.BytesIO(glieder[n]))
    with open(ziel, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as gz:
        gz.write(roh.getvalue())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arbeit", required=True)
    a = ap.parse_args()
    try:
        gast_as.pruefe_hilfsmittel()
    except gast_as.Fehlt as e:
        print("skip: missing", e)
        return 77
    os.makedirs(a.arbeit, exist_ok=True)
    s0 = bauen(a.arbeit)
    packen(s0, module_flags())
    print("%s: %d modules, %d bytes of c1 output" % (KORPUS, len(s0), sum(map(len, s0.values()))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
