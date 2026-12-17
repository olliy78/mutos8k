#!/usr/bin/env python3
"""Plan 62 O3: build the plus kernel in the guest with a compiler PROFILE (doc/plus/kopt.md section 4).

  python3 -I tools/plus/kprofil.py bauen --profil PROFIL --arbeit DIR [gastbau options]
  python3 -I tools/plus/kprofil.py liste

A profile = the c2 variant and the -X letters with which every C module of the kernel is compiled: the cc line of mk1/Makefile becomes
`xcc -X<letters> -O ...` (xcc = the cc with the -X option of plan 52 W10r, it runs /usr/lib/c2x instead of the shipped c2).  The usr disk of the guest
is replaced by a COPY with xcc and the variant installed (uspace.xcc_usr; MUTOS_USR_DISK hook of gast_as), the files in disks/ stay untouched.
This module only wraps tools/plus/gastbau.py (it patches `variante_anwenden` in memory); gastbau.py itself is not changed, so the profile switch
does not collide with other work on that file.

  o      : no change, the shipped cc -O (the build of every kernel before plan 62 O3)
  kopt0  : variant c2xkopt without letters = the standard c2 with the fixes F1/F2/F6 (acceptance O3: functionally equal to `o`)
  kopt   : variant c2xkopt with the letters of the size rules that exist so far (Q = A2/A3, R = A5/A6, C = A4, L = B1, N = B2, U = A8); the hot modules (HEISS) without C

Exit codes as gastbau.py (77 = emulator missing).
"""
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
import gastbau  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
XCC_BIN = os.path.join(WURZEL, "userspace", "cc", "work", "bau", "xcc_c2_s.bin")
HEISS = ("clock", "trap", "bio", "slp", "tty", "tty2")      # hot modules of the O1 profile: no shared `jp cret` there (owner 2026-12-17: +6 cycles per return)
# profile -> (variant, letters of every module, {module: letters} that differ)
PROFILE = {"o": None, "kopt0": ("c2xkopt", "", {}), "kopt": ("c2xkopt", "QRCLNU", {m: "QRLNU" for m in HEISS})}


def cc_zeilen(text, buchstaben, je_modul=None):
    """cc lines of a mk1/Makefile text -> xcc lines with the letters (only lines that have -O: the optimiser is what the profile changes);
    je_modul = {module: letters} for modules that get other letters than the rest"""
    def ersatz(m):
        mod = re.search(r"\$\(SRC\)/(\w+)\.c$", m.group(1))
        return "\txcc -X%s %s" % ((je_modul or {}).get(mod.group(1) if mod else None, buchstaben), m.group(1))
    return re.sub(r"^\tcc (-O\b.*)$", ersatz, text, flags=re.M)


def usr_platte(variante, ziel):
    """COPY of the usr disk with /usr/bin/xcc and /usr/lib/c2x (= the variant) -> path"""
    import uspace
    import c2gegen
    import gast_as
    c2x = c2gegen.c2x_bin(variante)
    for datei in (XCC_BIN, c2x):
        if not os.path.isfile(datei):
            raise SystemExit("missing %s (xcc: userspace/cc/work/bau; variant: c2gegen.py var + pipeline.py bau c2, doc/plus/kopt.md section 4)" % datei)
    usr = os.path.join(ziel, "usr_kprofil.hfe")
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["usr.hfe"]), usr)
    uspace.xcc_usr(usr, {"xcc": XCC_BIN, "c2x": c2x})
    return usr


def anwenden(profil, arbeit):
    """patch gastbau in memory for PROFIL; returns nothing"""
    if profil not in PROFILE:
        raise SystemExit("unknown profile %s (known: %s)" % (profil, ", ".join(PROFILE)))
    if PROFILE[profil] is None:
        return
    variante, buchstaben, je_modul = PROFILE[profil]
    os.makedirs(arbeit, exist_ok=True)
    os.environ["MUTOS_USR_DISK"] = usr_platte(variante, arbeit)
    orig = gastbau.variante_anwenden
    gastbau.variante_anwenden = lambda text, var: cc_zeilen(orig(text, var), buchstaben, je_modul)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("bauen", "liste"))
    ap.add_argument("--profil", default="o")
    ap.add_argument("--arbeit")
    a, rest = ap.parse_known_args(argv)
    if a.cmd == "liste":
        for p, v in PROFILE.items():
            print(p, v or "(shipped cc -O)")
        return 0
    if not a.arbeit:
        ap.error("--arbeit required")
    anwenden(a.profil, os.path.abspath(a.arbeit))
    return gastbau.main(["bauen", "--arbeit", a.arbeit] + rest)


if __name__ == "__main__":
    sys.exit(main())
