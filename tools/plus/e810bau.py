#!/usr/bin/env python3
"""Plan 68 M7a: the programs of the base system in the format E810 (`ld -n`, shared text), for tests and measurements.

  python3 -I tools/plus/e810bau.py [--nur sh,cc,...] [--aus DIR] [--arbeit DIR] [--parallel 3]

Guest build on the GIDE hard disk (plan 67): `cc -O -c` per module (/usr/lib/c2 = the c2 of mutos-plus, the shipped one
dies on an EM1024 kernel), then the ld of mutos-plus links the SAME objects twice: NAME.e807 (as today) and NAME.e810 (-n).
Sources: the component of mutos-plus where there is one, else mutos8000 (pfade).  Objects are kept in DIR/obj/NAME and used
again while sources, headers, flags and c2 are unchanged.  DIR (default mutos-plus/arbeit/e810) gets liste.txt.
Exit 0 = all built, 1 = a program failed (the others are built), 77 = emulator or disks missing.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade
os.environ["MUTOS_SYSTEM"] = "plus"
import pfade  # noqa: E402
import argparse
import concurrent.futures
import hashlib
import struct

HIER = os.path.dirname(os.path.abspath(__file__))
for _p in (HIER, os.path.join(os.path.dirname(HIER), "userspace"), os.path.join(os.path.dirname(HIER), "kernel")):
    sys.path.insert(0, _p)
import basisbau  # noqa: E402
import erg  # noqa: E402
import hdrun  # noqa: E402
import pipeline as P  # noqa: E402
import uspace as U  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
AUS = os.path.join(WURZEL, "mutos-plus", "arbeit", "e810")
E807, E810 = 0xE807, 0xE810
PAGE = 4096
# program -> target path on the hard disk root ("vmake" is the V7 make of the additions)
ZIEL = {"sh": "bin/sh", "ed": "bin/ed", "vmake": "v7/bin/vmake", "cc": "usr/bin/cc", "cpp": "usr/lib/cpp", "c0": "usr/lib/c0",
        "c1": "usr/lib/c1", "c2": "usr/lib/c2", "as": "usr/bin/as", "ld": "usr/bin/ld"}
# one guest session per group (independent, run in parallel); balanced by compile time
GRUPPEN = (("c1", "sh"), ("c0", "vmake", "ed", "cc"), ("as", "cpp", "c2", "ld"))
# delivered programs (checked in, tools/disks: hard disk image for the EM1024 and disk m1erg4); not ld: 5.7 KB left for its stack
FERTIG = pfade.ort("userspace", "em1024", "e810", "fertig")
GELIEFERT = ("sh", "ed", "vmake", "cc", "cpp", "c0", "c1", "c2", "as")
# delivered in the format E807 (plan 71 E3b): with the text filled up to 4 KB c2 lacks 3.4 KB and ends with "out of space" on
# the largest module (as/0, 16898 bytes of output); flat it compiles it, as the c2 of the MUTOS disks does
FLACH = ("c2",)


def format_(name):
    return "e807" if name in FLACH else "e810"


LINK = "-s -X /usr/lib/crt0.o"


def quellen(name):
    """-> ({file: text} in link order, headers {name: bytes}, names of the modules compiled without -O)"""
    if name == "vmake":
        text, koepfe = erg.quellen("vmake")
    else:
        _pl, _pf, q, h = P.PROGRAMME[name]
        text, koepfe = P.quelle_lesen(q)
        for hd in h:
            with open(pfade.ort(hd), "rb") as f:
                koepfe[os.path.basename(hd)] = f.read()
    if not isinstance(text, dict):          # single file program
        text = {name + ".c": text}
        return text, koepfe, frozenset()
    return dict(text), koepfe, frozenset(getattr(text, "noopt", ()))


def c2_datei():
    return os.path.abspath(os.environ.get("K1520_PLUS_C2") or basisbau.C2_EM1024)


def _b(x):
    return x if isinstance(x, bytes) else x.encode("latin-1")


def schluessel(name, c2):
    text, koepfe, noopt = quellen(name)
    h = hashlib.sha256(c2)
    if c2:          # the object cache: the image compiles with the delivered c1 (plan 71 A3); "" = source hash only
        import libcbau
        with open(libcbau.fertig_pfad("c1"), "rb") as f:
            h.update(f.read())
    for n, t in list(text.items()) + sorted(koepfe.items()):
        h.update(("%s %d %d\n" % (n, len(_b(t)), n in noopt)).encode() + _b(t))
    return h.hexdigest()


def libc_summe():
    import neubind
    return neubind.libc_summe()


def ablegen(aus):
    """store the finished E810 programs in the tree: NAME.bin and NAME.quelle (hash of the sources, checked by a host test)"""
    os.makedirs(FERTIG, exist_ok=True)
    with open(c2_datei(), "rb") as f:
        c2 = f.read()
    for n in GELIEFERT:
        with open(os.path.join(aus, "obj", n, "KEY")) as f:
            if f.read() != schluessel(n, c2):
                raise SystemExit("%s: the finished program is not from the current sources, build it first" % n)
        with open(os.path.join(aus, n + "." + format_(n)), "rb") as f:
            b = f.read()
        with open(os.path.join(FERTIG, n + ".bin"), "wb") as f:
            f.write(b)
        with open(os.path.join(FERTIG, n + ".quelle"), "w") as f:
            f.write("%s %s libc %s\n" % (schluessel(n, b""), hashlib.sha256(b).hexdigest(), libc_summe()))
        print("%s %d bytes" % (n, len(b)))


def objekte(name, aus, key):
    """cached objects {module.o: bytes} or None"""
    d = os.path.join(aus, "obj", name)
    text, _k, _n = quellen(name)
    k = os.path.join(d, "KEY")
    namen = [m[:-2] + ".o" for m in text]
    if not os.path.isfile(k) or open(k).read() != key or not all(os.path.isfile(os.path.join(d, o)) for o in namen):
        return None
    aus_ = {}
    for o in namen:
        with open(os.path.join(d, o), "rb") as f:
            aus_[o] = f.read()
    return aus_


def sitzung(gruppe, aus, arbeit, c2):
    """one guest run for the programs of `gruppe` -> {name: {"e807": bytes|None, "e810": ..., "log": str, "o": {..}}}"""
    ld = pfade.ort("userspace", "ld", "ld.c")
    with open(ld, "rb") as f:
        dateien = {"h/ld/ld.c": f.read(), "usr/lib/c2": c2, "tmp/ldd/.d": ""}
    befehle = ["cd /tmp/ldd; cc -O -s -o /tmp/ldn /h/ld/ld.c >/tmp/ld.log 2>&1"]
    rueck, plan = ["ld.log"], []
    for name in gruppe:
        text, koepfe, noopt = quellen(name)
        key = schluessel(name, c2)
        alt = objekte(name, aus, key)
        mnt, tmp, log = "h/" + name, "tmp/" + name, name + ".log"
        dateien[tmp + "/.d"] = ""
        befehle.append("echo build %s" % name)
        namen = [m[:-2] + ".o" for m in text]
        if alt:
            for o, b in alt.items():
                dateien["%s/%s" % (tmp, o)] = b
        else:
            for n, t in list(text.items()) + list(koepfe.items()):
                dateien["%s/%s" % (mnt, n)] = t
            for m in text:
                o_flag = "-O " if m.endswith(".c") and m not in noopt else ""
                befehle.append("cd /%s; cc %s-c -I/%s /%s/%s >>/tmp/%s 2>&1 || cat /dev/null" % (tmp, o_flag, mnt, mnt, m, log))
            rueck += ["%s/%s" % (name, o) for o in namen]
        for art, opt in (("e807", ""), ("e810", "-n ")):
            befehle.append("cd /%s; /tmp/ldn %s%s -o %s.%s %s -lc >>/tmp/%s 2>&1 || rm -f %s.%s" %
                           (tmp, opt, LINK, name, art, " ".join(namen), log, name, art))
            rueck.append("%s/%s.%s" % (name, name, art))
        rueck.append(log)
        plan.append((name, key, alt, namen))
    ausg = {}
    erg_ = U.platte_lauf(os.path.join(arbeit, "-".join(gruppe)), dateien, befehle, rueck, ausfuehrbar=("usr/lib/c2",), ausgabe=ausg)
    if ausg["bild"]:
        os.remove(ausg["bild"])
    print("session %s: %d s wall clock, %d s machine" % ("+".join(gruppe), ausg["dauer"], ausg["takte"] / hdrun.HZ), flush=True)
    r = {}
    for name, key, alt, namen in plan:
        o = alt or {x: erg_["%s/%s" % (name, x)] for x in namen}
        if not alt and all(v is not None for v in o.values()):
            d = os.path.join(aus, "obj", name)
            os.makedirs(d, exist_ok=True)
            for x, b in o.items():
                with open(os.path.join(d, x), "wb") as f:
                    f.write(b)
            with open(os.path.join(d, "KEY"), "w") as f:
                f.write(key)
        r[name] = {a: erg_["%s/%s.%s" % (name, name, a)] for a in ("e807", "e810")}
        r[name]["log"] = ((erg_["ld.log"] or b"") + (erg_[name + ".log"] or b"")).decode("latin-1")
    return r


def kopf(b):
    return dict(zip(("magic", "text", "data", "bss", "syms", "entry", "pad", "flag"), struct.unpack(">8H", b[:16])))


def bloecke(n):
    """disk blocks of a file of n bytes in a V7 file system (data and indirect blocks)"""
    d = (n + 511) // 512
    ind = 0
    if d > 10:
        ind = 1
    if d > 138:
        ind += 1 + (d - 138 + 127) // 128
    return d + ind


def pruefen(a, b):
    """a = E807 file, b = E810 file of the same objects -> None or the reason"""
    h, k = kopf(a), kopf(b)
    if h["magic"] != E807 or k["magic"] != E810:
        return "magic %04X/%04X" % (h["magic"], k["magic"])
    if k["text"] != (h["text"] + PAGE - 1) // PAGE * PAGE or (k["data"], k["bss"]) != (h["data"], h["bss"]):
        return "sizes do not match"
    if k["text"] + k["data"] + k["bss"] > 0xFFFF:
        return "text+data+bss = %d over 64 KB" % (k["text"] + k["data"] + k["bss"])
    return None


def liste(aus):
    z = ["%-6s %6s %6s %6s %6s %7s %7s %7s %6s %6s  %s" % ("name", "text", "text10", "data", "bss", "size807", "size810",
                                                       "left810", "blocks", "extra", "sha256 e807 / e810")]
    summe = 0
    for name in ZIEL:
        p = [os.path.join(aus, "%s.%s" % (name, a)) for a in ("e807", "e810")]
        if not all(os.path.isfile(x) for x in p):
            z.append("%-6s not built" % name)
            continue
        a, b = (open(x, "rb").read() for x in p)
        h, k = kopf(a), kopf(b)
        extra = bloecke(len(b)) - bloecke(len(a))
        summe += extra
        z.append("%-6s %6d %6d %6d %6d %7d %7d %7d %6d %+6d  %s / %s" % (
            name, h["text"], k["text"], h["data"], h["bss"], len(a), len(b), 0x10000 - k["text"] - k["data"] - k["bss"],
            bloecke(len(b)), extra, hashlib.sha256(a).hexdigest()[:16], hashlib.sha256(b).hexdigest()[:16]))
    z.append("extra blocks together: %+d" % summe)
    return "\n".join(z) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--nur", help="comma separated program names")
    ap.add_argument("--aus", default=AUS)
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "m7a", "bau"))
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--ablegen", action="store_true", help="build nothing: store the delivered E810 programs of --aus in the tree")
    a = ap.parse_args(argv)
    if a.ablegen:
        ablegen(os.path.abspath(a.aus))
        return 0
    namen = a.nur.split(",") if a.nur else list(ZIEL)
    fehl = [n for n in namen if n not in ZIEL]
    if fehl:
        raise SystemExit("unknown program(s): %s" % ", ".join(fehl))
    p = c2_datei()
    if not os.path.isfile(p):
        print("skip: no c2 %s (tools/plus/basisbau.py c2 --stufen 1)" % p)
        return 77
    with open(p, "rb") as f:
        c2 = f.read()
    aus, arbeit = os.path.abspath(a.aus), os.path.abspath(a.arbeit)
    os.makedirs(aus, exist_ok=True)
    gruppen = [g for g in (tuple(n for n in g if n in namen) for g in GRUPPEN) if g]
    ok = True
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.parallel) as ex:
            laeufe = {ex.submit(sitzung, g, aus, arbeit, c2): g for g in gruppen}
            for f in concurrent.futures.as_completed(laeufe):
                try:
                    r = f.result()
                except hdrun.Fehlt:
                    raise
                except Exception as e:
                    print("FAILED session %s: %s" % ("+".join(laeufe[f]), str(e)[-3000:]), flush=True)
                    ok = False
                    continue
                for name, x in r.items():
                    grund = "no binary" if x["e807"] is None or x["e810"] is None else pruefen(x["e807"], x["e810"])
                    if grund:
                        print("%s FAIL: %s\n%s" % (name, grund, x["log"][-1500:]), flush=True)
                        ok = False
                        for art in ("e807", "e810"):
                            z = os.path.join(aus, "%s.%s" % (name, art))
                            if os.path.isfile(z):
                                os.remove(z)
                        continue
                    for art in ("e807", "e810"):
                        with open(os.path.join(aus, "%s.%s" % (name, art)), "wb") as f2:
                            f2.write(x[art])
                    with open(os.path.join(aus, name + ".log"), "w") as f2:
                        f2.write(x["log"])
    except hdrun.Fehlt as e:
        print("skip: missing", e)
        return 77
    t = liste(aus)
    with open(os.path.join(aus, "liste.txt"), "w") as f:
        f.write(t)
    print(t)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
