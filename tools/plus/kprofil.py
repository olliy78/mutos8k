#!/usr/bin/env python3
"""Plan 62 O3: build the plus kernel in the guest with a compiler PROFILE (doc/plus/kopt.md section 4).

  python3 -I tools/plus/kprofil.py bauen --profil PROFIL --arbeit DIR [gastbau options]
  python3 -I tools/plus/kprofil.py liste
  python3 -I tools/plus/kprofil.py fertig     store the guest builds of xcc and c2xkopt as userspace/{cc,c2}/fertig/*.bin (+ .quelle = source hash)

A profile = the c2 variant and the -X letters with which every C module of the kernel is compiled: the cc line of mk1/Makefile becomes
`xcc -X<letters> -O ...` (xcc = the cc with the -X option of plan 52 W10r, it runs /usr/lib/c2x instead of the shipped c2).  The usr disk of the guest
is replaced by a COPY with xcc and the variant installed (uspace.xcc_usr; MUTOS_USR_DISK hook of gast_as), the files in disks/ stay untouched.
This module only wraps tools/plus/gastbau.py (it patches `variante_anwenden` in memory); gastbau.py itself is not changed, so the profile switch
does not collide with other work on that file.

  o      : the shipped cc -O (every module `cc -O`: the build of every kernel before plan 62 O3)
  kopt0  : variant c2xkopt without letters = the standard c2 with the fixes F1/F2/F6 (acceptance O3: functionally equal to `o`)
  kopt   : (the default of kernel/plus/Makefile and mk1 since plan 62 O8) variant c2xkopt with the letters of the size rules that exist so far (Q = A2/A3, R = A5/A6, C = A4, L = B1, N = B2, U = A8); the hot modules (HEISS) without C

Exit codes as gastbau.py (77 = emulator missing).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import re
import shutil
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))

WURZEL = os.path.dirname(os.path.dirname(HIER))
XCC_BIN = pfade.ort("userspace", "cc", "fertig", "xcc.bin")
C2K_BIN = pfade.ort("userspace", "c2", "fertig", "c2xkopt.bin")
XCC_ARBEIT = pfade.ort("userspace", "cc", "work", "bau", "xcc_c2_s.bin")                 # result of the guest build (not committed)
C2K_ARBEIT = pfade.ort("userspace", "c2", "work", "bau", "c2xkopt_c2.bin")
QUELLEN = {"xcc": [os.path.join("userspace", "cc", "cc.c")],
           "c2xkopt": [os.path.join("userspace", "c2", x) for x in ("c20.c", "c21.c", "c2.h", os.path.join("c2x_kopt", "c28.c"))]}
HEISS = ("clock", "trap", "bio", "slp", "tty", "tty2")      # hot modules of the O1 profile: no shared `jp cret` there (owner 2026-12-17: +6 cycles per return)
# profile -> (variant, letters of every module, {module: letters} that differ)
PROFILE = {"o": ("cc", None, {}), "kopt0": ("c2xkopt", "", {}), "kopt": ("c2xkopt", "QRCLNU", {m: "QRLNU" for m in HEISS})}


def quellhash(name):
    """sha256 of the sources a checked-in tool binary is built from (+ the define line of its variant)"""
    import hashlib
    h = hashlib.sha256()
    for f in QUELLEN[name]:
        h.update(open(pfade.ort(f), "rb").read())
    h.update(b"C2X C2X_KOPT" if name == "c2xkopt" else b"XCC")
    return h.hexdigest()


def fertig_pruefen():
    """The binaries on the build disk are the checked-in ones (userspace/{cc,c2}/fertig, NAME.quelle = hash of the sources): raises SystemExit
    when a binary is missing or older than its sources.  Rebuild: `kprofil.py fertig` after the guest builds (doc/plus/kopt.md 4.8)."""
    for name, b in (("xcc", XCC_BIN), ("c2xkopt", C2K_BIN)):
        q = b[:-4] + ".quelle"
        if not os.path.isfile(b) or not os.path.isfile(q):
            raise SystemExit("missing %s (checked-in build of %s; `kprofil.py fertig` stores the guest build)" % (b, name))
        if open(q).read().split()[0] != quellhash(name):
            raise SystemExit("%s is older than its sources (hash differs): rebuild in the guest (doc/plus/kopt.md 4.8) and run `kprofil.py fertig`" % b)


def fertig_ablegen():
    """copy the guest builds (work/bau, not committed) to userspace/{cc,c2}/fertig with the source hash"""
    import shutil
    for name, src, dst in (("xcc", XCC_ARBEIT, XCC_BIN), ("c2xkopt", C2K_ARBEIT, C2K_BIN)):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        open(dst[:-4] + ".quelle", "w").write("%s %s\n" % (quellhash(name), os.path.basename(src)))
        print(dst, os.path.getsize(dst), "B")


def cc_zeilen(text, buchstaben, je_modul=None):
    """cc lines of a mk1/Makefile text -> xcc lines with the letters (only lines that have -O: the optimiser is what the profile changes);
    je_modul = {module: letters} for modules that get other letters than the rest"""
    def ersatz(m):
        mod = re.search(r"\$\(SRC\)/(\w+)\.c$", m.group(1))
        if buchstaben is None:
            return "\tcc %s" % m.group(1)
        return "\txcc -X%s %s" % ((je_modul or {}).get(mod.group(1) if mod else None, buchstaben), m.group(1))
    return re.sub(r"^\t(?:x?cc(?: -X\w*)?) (-O\b.*)$", ersatz, text, flags=re.M)


def usr_platte(variante, ziel):
    """COPY of the usr disk with /usr/bin/xcc and /usr/lib/c2x (= the variant) -> path"""
    import uspace
    import c2gegen
    import gast_as
    fertig_pruefen()
    c2x = C2K_BIN
    usr = os.path.join(ziel, "usr_kprofil.hfe")
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["usr.hfe"]), usr)
    uspace.xcc_usr(usr, {"xcc": XCC_BIN, "c2x": c2x})
    return usr


def anwenden(profil, arbeit):
    """patch gastbau in memory for PROFIL; returns nothing"""
    if profil not in PROFILE:
        raise SystemExit("unknown profile %s (known: %s)" % (profil, ", ".join(PROFILE)))
    import gastbau
    variante, buchstaben, je_modul = PROFILE[profil]
    os.makedirs(arbeit, exist_ok=True)
    if buchstaben is not None:
        os.environ["MUTOS_USR_DISK"] = usr_platte(variante, arbeit)
    else:
        os.environ.pop("MUTOS_USR_DISK", None)
    orig = gastbau.variante_anwenden
    gastbau.variante_anwenden = lambda text, var: cc_zeilen(orig(text, var), buchstaben, je_modul)


def default_usr(arbeit, texte):
    """gastbau hook: when the cc lines of the checked-in mk1/Makefile (texte) use xcc, put the usr disk COPY with xcc and c2xkopt on the guest
    (MUTOS_USR_DISK, unless the caller has set one).  Returns the path or None."""
    if not any(re.search(r"^\txcc ", x, re.M) for x in texte) or (os.environ.get("MUTOS_USR_DISK") and not os.environ.get("MUTOS_USR_C2")):
        return None
    os.makedirs(arbeit, exist_ok=True)
    os.environ["MUTOS_USR_DISK"] = usr_platte("c2xkopt", arbeit)
    return os.environ["MUTOS_USR_DISK"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("bauen", "liste", "fertig"))
    ap.add_argument("--profil", default="o")
    ap.add_argument("--arbeit")
    a, rest = ap.parse_known_args(argv)
    if a.cmd == "liste":
        for p, v in PROFILE.items():
            print(p, v if v[1] is not None else "(shipped cc -O)")
        return 0
    if a.cmd == "fertig":
        fertig_ablegen()
        return 0
    if not a.arbeit:
        ap.error("--arbeit required")
    anwenden(a.profil, os.path.abspath(a.arbeit))
    import gastbau
    return gastbau.main(["bauen", "--diskette", "--arbeit", a.arbeit] + rest)     # the profile is a usr disk: floppy build


if __name__ == "__main__":
    sys.exit(main())
