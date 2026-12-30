"""Guest build of the EM1024 overlay programs (plan 68 M5): mutos-plus/userspace/em1024/NAME with ovbau.json.

  python3 -I tools/userspace/ovbau.py NAME...      -> work/bau/NAME.bin (E831) per program, build.log next to it

ovbau.json: "root" and "overlays" (module names, link order of `ld -Z`), "noopt" (modules compiled without -O),
"defs" (cpp options), "libs" (["termlib"]), "grosse_werkzeuge" (true: cpp and c0 with larger tables are built first), "xstr" (functions whose
literal first argument goes into the message file NAME.strings, xstr.py), "jobs" (plan 69: files of
userspace/libjobs linked into the root; its headers become <jsignal.h> and <jobctl.h>).
One session on the GIDE hard disk (hdrun): the tools, then every module pass by pass, then
`ld -i -X -s ... -Z ... -Y ovl.o -lc` with the ld of mutos-plus.

Objects of earlier runs are used again (cache $MUTOS_OVCACHE, default mutos-plus/arbeit/em1024/objcache): the name of an
entry is the checksum of the module's source, of every header it includes from the program folder and h/inc, of its
pass script (switches, -O or not) and of the tools (cpp and c0 sources as built here, the MUTOS disks c1, c2, as and the
system headers come from).  Only the other modules are compiled; without any, cpp and c0 are not built either.

Why own cpp and c0: the tables of the MUTOS compiler are too small for these sources ("Symbol table overflow" of c0 with
420 entries, "too many defines" of cpp with 500).  They are built from the reconstructed sources in mutos8000/ with only
the constants below changed; nothing of this is installed in the system.
"""
import hashlib
import json
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import pfade  # noqa: E402

GROSS = {"c0/c0.h": [("#define\tHSHSIZ\t420", "#define\tHSHSIZ\t1000")],
         "cpp/cpp.c": [("# define SBSIZE 12000", "# define SBSIZE 26000"),
                       ("# define symsiz 500\t/*", "# define symsiz 1600\t/*"),
                       ("# define symsiz 500\n", "# define symsiz 1600\n")]}
V7INC = ("errno.h", "setjmp.h", "varargs.h")


def ordner(*teile):
    return str(pfade.pfad("userspace", *teile, system="plus"))


def lesen(p):
    with open(p, "rb") as f:
        return f.read()


def quellen(name, k):
    """-> ({file: bytes} of the .c/.h files as the guest gets them, message file or None).  With "xstr" (function
    names) in ovbau.json the messages are moved out of the program (xstr.py)."""
    src = ordner("em1024", name)
    q = {f: lesen(os.path.join(src, f)).decode("latin-1") for f in os.listdir(src) if f.endswith((".c", ".h"))}
    blob = None
    if k.get("xstr"):
        import xstr
        neu, blob, n = xstr.transform({f: t for f, t in q.items() if f.endswith(".c") and f != "xs.c"}, k["xstr"])
        q.update(neu)
        q["xs.c"] = "#define XSLEN %d\n" % n + q["xs.c"]
    return {f: t.encode("latin-1") for f, t in q.items()}, blob


def cacheordner():
    return os.environ.get("MUTOS_OVCACHE") or os.path.join(ROOT, "mutos-plus", "arbeit", "em1024", "objcache")


def plattenstand():
    """-> checksum of the MUTOS disks the guest takes c1, c2, as and /usr/include from; "" without the emulator."""
    import emu
    h = hashlib.sha256()
    try:
        for n in ("root", "cmd", "usr"):
            h.update(lesen(str(emu.mutos_disk("a5120_mutos8000_%s_mfm.hfe" % n))))
    except (OSError, SystemExit, RuntimeError):
        return ""
    return h.hexdigest()


def huelle(datei, d, ordner_):
    """-> {guest path: bytes} of the headers `datei` (guest path in `d`) includes, directly or not.  "x" is searched in
    the folder of the program and in h/inc, <x> in h/inc; what is in neither comes from the MUTOS disks."""
    erg, offen = {}, [d[datei]]
    while offen:
        for zeichen, name in re.findall(rb'^[ \t]*#[ \t]*include[ \t]*(["<])([^">]+)[">]', offen.pop(), re.M):
            name = name.decode("latin-1")
            for k in ([ordner_ + "/" + name] if zeichen == b'"' else []) + ["h/inc/" + name]:
                if k in d:
                    if k not in erg:
                        erg[k] = d[k]
                        offen.append(d[k])
                    break
    return erg


def schluessel(d, quelle, ordner_, skript, werkzeuge):
    h = hashlib.sha256()
    for name, inhalt in [("script", skript), ("tools", werkzeuge), (quelle, d[quelle])] + sorted(huelle(quelle, d, ordner_).items()):
        h.update(("%s %d\n" % (name, len(inhalt))).encode("latin-1") + inhalt)
    return h.hexdigest()


def speichern(erg, neu):
    """erg: results of the session, neu: {result name: cache file} of the compiled objects."""
    for n, ziel in neu.items():
        if erg.get(n):
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            with open(ziel + ".%d" % os.getpid(), "wb") as f:
                f.write(erg[n])
            os.replace(ziel + ".%d" % os.getpid(), ziel)


def dateien(namen, cache=None):
    """-> (guest files of the session, commands, result names, {result name: cache file} of the objects to compile)"""
    d, b = {"tmp/o/.d": b""}, []
    objekte = {}
    cache = cache or cacheordner()
    comp = ordner("em1024", "compat")
    for w, _, fs in os.walk(comp):
        for f in fs:
            d["h/inc/" + os.path.relpath(os.path.join(w, f), comp)] = lesen(os.path.join(w, f))
    for f in V7INC:
        d["h/inc/" + f] = lesen(os.path.join(ROOT, "original", "unix-v7", "usr", "include", f))
    for comp_, files in (("cpp", ("cpp.c", "cpy.c", "yylex.c")), ("c0", ("c00.c", "c01.c", "c02.c", "c03.c", "c04.c", "c05.c", "c0.h"))):
        for f in files:
            t = lesen(os.path.join(ROOT, "mutos8000", "userspace", comp_, f)).decode("latin-1")
            alt = t
            for a, neu in GROSS.get(comp_ + "/" + f, []):
                t = t.replace(a, neu)
            if comp_ + "/" + f in GROSS and t == alt:
                raise SystemExit("%s/%s: table size not found" % (comp_, f))
            d["h/%s/%s" % (comp_, f)] = t.encode("latin-1")
    d["h/t/ld.c"] = lesen(ordner("ld", "ld.c"))
    d["h/t/ovl.s"] = lesen(ordner("ovl", "ovl.s"))
    for f in ("termcap.c", "tgoto.c", "tputs.c"):
        d["h/tl/" + f] = lesen(os.path.join(ordner("em1024", "termlib"), f))
    werkzeuge = b"".join(d[k] for k in sorted(d) if k.startswith(("h/cpp/", "h/c0/"))) + plattenstand().encode("ascii")
    eigene = ["cd /h/cpp && cc -O -s -o /tmp/cpp cpp.c cpy.c >>/tmp/tools.log 2>&1",
              "cd /h/c0 && cc -O -s -o /tmp/c0 c00.c c01.c c02.c c03.c c04.c c05.c >>/tmp/tools.log 2>&1"]
    b += ["cd /tmp; cc -O -s -o /tmp/ldn /h/t/ld.c >/tmp/tools.log 2>&1",
          "as -u -o /tmp/ovl.o /h/t/ovl.s >>/tmp/tools.log 2>&1"]
    anfang = len(b)
    # nothing may go to the console: the tty driver stops after 24 lines until a key is typed (paging), and the run hangs
    # one script per pass chain: sh /h/m MODULE FOLDER (cpp options are written into the script)
    rueck = ["tools.log"]
    for name in namen:
        src = ordner("em1024", name)
        k = json.loads(lesen(os.path.join(src, "ovbau.json")))
        for f, t in quellen(name, k)[0].items():
            d["h/%s/%s" % (name, f)] = t
        jobs = k.get("jobs", [])
        if jobs:        # plan 69: job control of the EM1024 kernel, not yet in libc.a
            jdir = ordner("libjobs")
            d["h/inc/jsignal.h"] = lesen(os.path.join(jdir, "include", "signal.h"))
            d["h/inc/jobctl.h"] = lesen(os.path.join(jdir, "include", "jobctl.h"))
            for f in jobs:
                t = lesen(os.path.join(jdir, f))
                if f.endswith(".c"):
                    t = t.replace(b"#include <signal.h>", b"#include <jsignal.h>")
                d["h/%s/%s" % (name, f)] = t
        kopf = "/tmp/cpp -I/h/inc %s $2/$1.c t.i && /tmp/c0 t.i t.1 t.2 && /usr/lib/c1 t.1 t.2 t.5" % " ".join(k["defs"])
        d["h/m_" + name] = (kopf + " && /usr/lib/c2 t.5 t.3 && /usr/bin/as -u -o $1.o t.3\nrm -f t.i t.1 t.2 t.3 t.5\n").encode("ascii")
        d["h/n_" + name] = (kopf + " && /usr/bin/as -u -o $1.o t.5\nrm -f t.i t.1 t.2 t.5\n").encode("ascii")
        d["tmp/o/%s/.d" % name] = b""
        b += ["cd /tmp/o/" + name, ": >%s.log" % name]
        libs = ["termcap", "tgoto", "tputs"] if "termlib" in k["libs"] else []
        jmods = [f[:-2] for f in jobs if f.endswith(".c")]
        mods = k["root"] + jmods + [m for o in k["overlays"] for m in o]
        for m, ordner_, art in [(m, "h/tl", "m") for m in libs] + [(m, "h/" + name, "n" if m in k["noopt"] else "m") for m in mods]:
            key = schluessel(d, "%s/%s.c" % (ordner_, m), ordner_, d["h/%s_%s" % (art, name)], werkzeuge)
            alt = os.path.join(cache, key + ".o")
            if os.path.isfile(alt):
                d["tmp/o/%s/%s.o" % (name, m)] = lesen(alt)
            else:
                objekte["o/%s/%s.o" % (name, m)] = alt
                b.append("echo == %s >>%s.log; sh /h/%s_%s %s /%s >>%s.log 2>&1" % (m, name, art, name, m, ordner_, name))
        for f in jobs:
            if f.endswith(".s"):
                b.append("as -u -o %s.o /h/%s/%s >>%s.log 2>&1" % (f[:-2], name, f, name))
        obj = lambda ms: " ".join(m + ".o" for m in ms)
        b.append("/tmp/ldn -i -X -s -o /tmp/%s /usr/lib/crt0.o %s %s %s -Y /tmp/ovl.o -lc >>%s.log 2>&1 || :"
                 % (name, obj(k["root"] + [f[:-2] for f in jobs]), obj(libs),
                    " ".join("-Z " + obj(o) for o in k["overlays"]), name))
        b.append("cp %s.log /tmp/%s.log" % (name, name))
        rueck += [name, name + ".log"]
    if objekte:
        b[anfang:anfang] = eigene
    return d, b, rueck + sorted(objekte), objekte


def bauen(namen, arbeit):
    import hdrun              # noqa: F401  (MUTOS_SYSTEM=plus)
    import uspace as U
    d, b, rueck, neu = dateien(namen)
    print("%d modules to compile" % len(neu), flush=True)
    aus = {}
    erg = U.platte_lauf(arbeit, d, b, rueck, frist=600_000_000_000, wanduhr=28800, ausgabe=aus)
    speichern(erg, neu)
    if aus.get("bild") and os.path.isfile(aus["bild"]):
        os.remove(aus["bild"])
    print("session %d s wall clock, %d machine cycles" % (aus.get("dauer", 0), aus.get("takte", 0)))
    return erg


def main(namen):
    arbeit = os.path.join(ROOT, "mutos-plus", "arbeit", "em1024", "-".join(namen))
    erg = bauen(namen, arbeit)
    for n in namen:
        blob = quellen(n, json.loads(lesen(os.path.join(ordner("em1024", n), "ovbau.json"))))[1]
        if blob is not None:     # belongs to the data files of the program (hack: hackdir/strings)
            with open(os.path.join(arbeit, n + ".strings"), "wb") as f:
                f.write(blob)
    rc = 0
    for n in namen:
        print((erg.get("tools.log") or b"").decode("latin-1").strip())
        print((erg.get(n + ".log") or b"").decode("latin-1").strip()[-3000:])
        if not erg.get(n):
            rc = 1
            print("%s: NO binary" % n)
            continue
        with open(os.path.join(arbeit, n + ".bin"), "wb") as f:
            f.write(erg[n])
        print("%s: %d B -> %s" % (n, len(erg[n]), os.path.join(arbeit, n + ".bin")))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
