#!/usr/bin/env python3
"""Plan 71 A2: compile EVERY C source of MUTOS-plus with two c1 binaries on the host (tools/userspace/hostcc.py) and list the
functions whose assembler text differs.  Used to show what a c1 change touches (which programs must be rebuilt, and that the
kernel is not affected).

  c1vergleich.py --alt FILE --neu FILE [--arbeit DIR] [--nur SUBSTRING]

A source set is a program directory, the kernel (flags of kernel/asm/mk1, mk2; also with -DEM1024) or libc/libm.  Sources
that do not compile on the host are listed, never silently skipped.  Exit 0 = ran, 77 = no emulator project."""
import argparse
import concurrent.futures
import json
import os
import re
import shutil
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HIER)
WURZEL = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "userspace"))
os.environ.setdefault("MUTOS_SYSTEM", "plus")
import pfade      # noqa: E402
import hostcc as H     # noqa: E402

V7INC = os.path.join(WURZEL, "original", "unix-v7", "usr", "include")


def o(*t):
    return str(pfade.ort(*t))


def cdateien(d):
    """the *.c of directory `d`, overlaid: plus file wins (pfade handles whole components only)."""
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".c")) if os.path.isdir(d) else []


def mengen():
    """[(set name, [(source file, defines)], [header directories])]."""
    aus = []
    # kernel: the flags of the guest build files
    defs = {}
    for mk in ("mk1", "mk2"):
        with open(o("kernel", "plus", mk), encoding="latin-1") as f:
            for z in f:
                m = re.match(r"\tx?cc .* -c \$\(SRC\)/(\w+)\.c", z)
                if m:
                    defs[m.group(1)] = re.findall(r"-D(\S+)", z)
    kq = {}
    for d in (o("kernel", "c"), o("kernel", "conf")):
        for f in cdateien(d):
            kq[os.path.basename(f)[:-2]] = f
    fehlend = sorted(set(defs) - set(kq))
    if fehlend:
        raise SystemExit("kernel modules of mk1/mk2 without source: %s" % fehlend)
    for ziel, zusatz in (("kernel", []), ("kernel-em1024", ["EM1024"])):
        aus.append((ziel, [(kq[m], defs[m] + zusatz) for m in sorted(defs)], [o("kernel", "h")]))
    # userspace programs
    for n in pfade.eintraege("userspace"):
        if n in ("ergaenzung", "em1024", "libc", "libc_alt", "libm", "include", "kregress"):
            continue
        d = o("userspace", n)
        fl = [f for f in cdateien(d) if not (n == "cpp" and f.endswith("yylex.c"))]     # yylex.c is included by cpy.c
        if not fl:
            continue
        inc = []
        if n == "adb":
            inc = [o("kernel", "h")]
        if n in ("ps", "pstat"):
            inc = [o("userspace", "ps")]
        aus.append((n, [(f, []) for f in fl], inc))
    for n in ("libc", "libm"):
        fl = cdateien(o("userspace", n))
        aus.append((n, [(f, []) for f in fl], []))
    aus.append(("libc_alt", [(f, []) for f in cdateien(o("userspace", "libc_alt", "c"))], []))
    aus.append(("kregress", [(f, []) for f in cdateien(o("userspace", "kregress", "src"))], [o("kernel", "h")]))
    return aus


def erg_mengen(arbeit):
    """The additional programs exactly as tools/userspace/erg.py builds them (modules, headers, extra files, flags)."""
    import erg
    aus = []
    for n in pfade.eintraege("userspace", "ergaenzung"):
        if not os.path.isfile(erg.pfad(n, "erg.json")):
            continue
        text, koepfe = erg.quellen(n)
        d = os.path.join(arbeit, n)
        os.makedirs(d, exist_ok=True)
        if isinstance(text, str):
            text = {n + ".c": text}
        for f, t in text.items():
            with open(os.path.join(d, f), "w", encoding="latin-1") as fh:
                fh.write(t)
        for f, t in koepfe.items():
            with open(os.path.join(d, f), "wb") as fh:
                fh.write(t)
        dd = re.findall(r"-D(\S+)", erg.konfig(n)["flags"])
        aus.append((n, [(os.path.join(d, f), dd) for f in text], []))
    return aus


def em1024_mengen(w, arbeit):
    """The large programs of em1024 are built with their own cpp and c0 (larger tables, tools/userspace/ovbau.py) and with the
    headers of compat/; -> [(set name, [(source, defines)], [header dirs], {"cpp":, "c0":})]."""
    import ovbau
    werk = {}
    for teil, dateien in (("cpp", ("cpp.c", "cpy.c")), ("c0", ("c00.c", "c01.c", "c02.c", "c03.c", "c04.c", "c05.c"))):
        d = os.path.join(arbeit, "gross_" + teil)
        os.makedirs(d, exist_ok=True)
        for f in os.listdir(os.path.join(WURZEL, "mutos8000", "userspace", teil)):
            if f.endswith((".c", ".h")):
                with open(os.path.join(WURZEL, "mutos8000", "userspace", teil, f), encoding="latin-1") as fh:
                    t = fh.read()
                for alt, neu in ovbau.GROSS.get(teil + "/" + f, []):
                    t = t.replace(alt, neu)
                with open(os.path.join(d, f), "w", encoding="latin-1") as fh:
                    fh.write(t)
        werk[teil] = H.programm_bauen(w, teil + ".big", os.path.join(d, "bau"), [os.path.join(d, f) for f in dateien])
    inc = os.path.join(arbeit, "inc_em")
    shutil.rmtree(inc, ignore_errors=True)
    shutil.copytree(o("userspace", "em1024", "compat"), inc)
    for f in ovbau.V7INC:
        shutil.copyfile(os.path.join(V7INC, f), os.path.join(inc, f))
    aus = []
    for n in ("csh", "ex", "hack", "termlib"):
        d = os.path.join(arbeit, "q_" + n)
        os.makedirs(d, exist_ok=True)
        k = {"defs": []}
        if n == "termlib":
            for f in cdateien(o("userspace", "em1024", n)):
                shutil.copy(f, d)
        else:
            with open(o("userspace", "em1024", n, "ovbau.json")) as fh:
                k = json.load(fh)
            for f, t in ovbau.quellen(n, k)[0].items():
                with open(os.path.join(d, f), "wb") as fh:
                    fh.write(t)
        aus.append(("em1024/" + n, [(f, [x[2:] for x in k["defs"]]) for f in cdateien(d)], [inc], werk))
    return aus


def funktionen(s):
    """{function name: text} of a c1 output; code before the first function under the name ''."""
    aus, name = {}, ""
    for z in s.decode("latin-1").split("\n"):
        m = re.match(r"~~(\w+):", z)
        if m:
            name = m.group(1)
        aus.setdefault(name, []).append(z)
    return aus


def kopfordner(arbeit, inc, src):
    """One flat directory with the headers: own ones, then `inc`, then the V7 headers the guest does not have."""
    d = os.path.join(arbeit, "inc")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    gast = os.path.join(H.BASIS, "usr", "include")
    # as in the guest build: every header also flat next to the source (sys/ino.h is included as "ino.h"); V7 headers only
    # if the guest has none of that name; sources that include other .c files find them
    for q, v7 in [(V7INC, True)] + [(x, False) for x in reversed(inc)] + [(os.path.dirname(src), False)]:
        for w, unter, fl in os.walk(q):
            unter[:] = [x for x in unter if x == "sys"]        # not work/, test/ ... (build trees with disk images)
            for f in fl:
                if not (f.endswith(".h") or q == os.path.dirname(src) or (q in inc and not f.endswith(".json"))):
                    continue
                rel = os.path.relpath(os.path.join(w, f), q)
                for ziel in sorted({rel, f} if v7 else {rel}):
                    if v7 and os.path.isfile(os.path.join(gast, ziel)):
                        continue
                    os.makedirs(os.path.dirname(os.path.join(d, ziel)), exist_ok=True)
                    shutil.copyfile(os.path.join(w, f), os.path.join(d, ziel))
    return d


def modul(w, arbeit, src, defs, inc, alt, neu, werk=None):
    """-> (source, error text or None, [changed function names])."""
    os.makedirs(arbeit, exist_ok=True)
    try:
        hd = kopfordner(arbeit, inc, src)
        q = os.path.join(hd, os.path.basename(src))
        shutil.copyfile(src, q)
        a = H.uebersetzen(w, q, os.path.join(arbeit, "alt"), c1=alt, defs=defs, **(werk or {}))
        n = H.uebersetzen(w, q, os.path.join(arbeit, "neu"), c1=neu, defs=defs, **(werk or {}))
    except (H.Fehler, OSError) as e:
        return src, str(e).strip(), []
    fa, fn = funktionen(a), funktionen(n)
    return src, None, sorted(k for k in set(fa) | set(fn) if fa.get(k) != fn.get(k))


def vergleich(alt, neu, arbeit, nur=None):
    """-> [(set name, number of modules, [(source, changed functions)], [(source, error)])]."""
    w = H.Werkzeug()
    aus = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        saetze = [m + (None,) for m in mengen() + erg_mengen(os.path.join(arbeit, "erg"))] + em1024_mengen(w, os.path.join(arbeit, "em"))
        for name, quellen, inc, werk in saetze:
            if nur and nur not in name:
                continue
            jobs = [ex.submit(modul, w, os.path.join(arbeit, name.replace("/", "_"), "%d" % i), q, dd, inc, alt, neu, werk)
                    for i, (q, dd) in enumerate(quellen)]
            erg = [j.result() for j in jobs]
            aus.append((name, len(erg), [(q, f) for q, e, f in erg if f], [(q, e) for q, e, f in erg if e]))
    return aus


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--alt", required=True)
    ap.add_argument("--neu", required=True)
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "z8khost", "vgl"))
    ap.add_argument("--nur")
    a = ap.parse_args(argv)
    try:
        erg = vergleich(os.path.abspath(a.alt), os.path.abspath(a.neu), os.path.abspath(a.arbeit), a.nur)
    except H.Fehlt as e:
        print("skipped: %s missing" % e)
        return 77
    for name, n, diff, fehler in erg:
        print("%-16s %3d modules, %d changed, %d not compiled" % (name, n, len(diff), len(fehler)))
        for q, f in diff:
            print("    %s: %s" % (os.path.relpath(q, WURZEL), " ".join(x or "(module level)" for x in f)))
        for q, e in fehler:
            print("    NOT COMPILED %s: %s" % (os.path.relpath(q, WURZEL), e.replace("\n", " | ")[:300]))
    print("total: %d modules, %d changed, %d not compiled" % (sum(e[1] for e in erg), sum(len(e[2]) for e in erg), sum(len(e[3]) for e in erg)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
