"""Guest build of the EM1024 overlay programs (plan 68 M5): mutos-plus/userspace/em1024/NAME with ovbau.json.

  python3 -I tools/userspace/ovbau.py NAME...      -> work/bau/NAME.bin (E831) per program, build.log next to it

ovbau.json: "root" and "overlays" (module names, link order of `ld -Z`), "noopt" (modules compiled without -O),
"defs" (cpp options), "libs" (["termlib"]), "grosse_werkzeuge" (true: cpp and c0 with larger tables are built first), "xstr" (functions whose
literal first argument goes into the message file NAME.strings, xstr.py).
One session on the GIDE hard disk (hdrun): the tools, then every module pass by pass, then
`ld -i -X -s ... -Z ... -Y ovl.o -lc` with the ld of mutos-plus.

Why own cpp and c0: the tables of the MUTOS compiler are too small for these sources ("Symbol table overflow" of c0 with
420 entries, "too many defines" of cpp with 500).  They are built from the reconstructed sources in mutos8000/ with only
the constants below changed; nothing of this is installed in the system.
"""
import json
import os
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


def dateien(namen):
    """-> (guest files of the session, commands, result names)"""
    d, b = {"tmp/o/.d": b""}, []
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
    b += ["cd /h/cpp && cc -O -s -o /tmp/cpp cpp.c cpy.c >/tmp/tools.log 2>&1",
          "cd /h/c0 && cc -O -s -o /tmp/c0 c00.c c01.c c02.c c03.c c04.c c05.c >>/tmp/tools.log 2>&1",
          "cd /tmp; cc -O -s -o /tmp/ldn /h/t/ld.c >>/tmp/tools.log 2>&1",
          "as -u -o /tmp/ovl.o /h/t/ovl.s >>/tmp/tools.log 2>&1",
          "cd /tmp/o"]
    # nothing may go to the console: the tty driver stops after 24 lines until a key is typed (paging), and the run hangs
    # one script per pass chain: sh /h/m MODULE FOLDER (cpp options are written into the script)
    libs = []
    rueck = ["tools.log"]
    for name in namen:
        src = ordner("em1024", name)
        k = json.loads(lesen(os.path.join(src, "ovbau.json")))
        for f, t in quellen(name, k)[0].items():
            d["h/%s/%s" % (name, f)] = t
        kopf = "/tmp/cpp -I/h/inc %s $2/$1.c t.i && /tmp/c0 t.i t.1 t.2 && /usr/lib/c1 t.1 t.2 t.5" % " ".join(k["defs"])
        d["h/m_" + name] = (kopf + " && /usr/lib/c2 t.5 t.3 && /usr/bin/as -u -o $1.o t.3\nrm -f t.i t.1 t.2 t.3 t.5\n").encode("ascii")
        d["h/n_" + name] = (kopf + " && /usr/bin/as -u -o $1.o t.5\nrm -f t.i t.1 t.2 t.5\n").encode("ascii")
        b.append("rm -f *.o")
        if "termlib" in k["libs"]:
            libs = ["termcap", "tgoto", "tputs"]
            b += ["echo == %s >>%s.log; sh /h/m_%s %s /h/tl >>%s.log 2>&1" % (m, name, name, m, name) for m in libs]
        mods = k["root"] + [m for o in k["overlays"] for m in o]
        b += ["echo == %s >>%s.log; sh /h/%s_%s %s /h/%s >>%s.log 2>&1" % (m, name, "n" if m in k["noopt"] else "m", name, m, name, name)
              for m in mods]
        obj = lambda ms: " ".join(m + ".o" for m in ms)
        b.append("/tmp/ldn -i -X -s -o /tmp/%s /usr/lib/crt0.o %s %s %s -Y /tmp/ovl.o -lc >>%s.log 2>&1"
                 % (name, obj(k["root"]), obj(libs if "termlib" in k["libs"] else []),
                    " ".join("-Z " + obj(o) for o in k["overlays"]), name))
        b.append("cp %s.log /tmp/%s.log" % (name, name))
        rueck += [name, name + ".log"]
    return d, b, rueck


def bauen(namen, arbeit):
    import hdrun
    d, b, rueck = dateien(namen)
    aus = {}
    erg = hdrun.lauf(arbeit, d, b, rueck, programme=False, frist=600_000_000_000, wanduhr=28800, ausgabe=aus)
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
