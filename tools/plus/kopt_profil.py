#!/usr/bin/env python3
"""Plan 62 O1: run-time profile of the mutos-plus kernel (instructions per kernel function).

The emulator debugger (k1520dbg) has `cover on` / `cover report FILE`: one line "SS:OOOO S|N COUNT" per executed instruction start
(S = system mode, N = normal mode, COUNT = number of executions).  So real instruction counts exist, not only hit sets.  This tool
(1) builds the function map of the kernel as built (function start addresses from the length model of kopt_zaehlen.py),
(2) runs a load in the guest with `cover on` injected into the debugger script (guest parts only; the load scripts of kregress /
    gastbau are not changed, their script builders are wrapped inside this process),
(3) sums the counts per function and ranks them.

  python3 -I tools/plus/kopt_profil.py karte  [--binaer F]                   function map (address, size, name)
  python3 -I tools/plus/kopt_profil.py lauf   --last s1 --kernel F --arbeit DIR     Plan 60 stage 1 as load (one guest boot)
  python3 -I tools/plus/kopt_profil.py lauf   --last bau --kernel F --arbeit DIR    kernel self-build in the guest as load
  python3 -I tools/plus/kopt_profil.py auswerten RAW [RAW ...] [--top 20] [--alle]  rank (host only); writes nothing
Raw files are the `cover report` output; several are summed.  Exit 77 without the emulator.
"""
import argparse
import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))

SKIP = 77
ASM_LOKAL = re.compile(r"^L[0-9A-F]{4}$")       # local labels of the reference disassembly (no symbols)


# ---- function map ---------------------------------------------------------------------------------------------------------------

def karte(kern):
    """-> sorted [(start address, name, module)] of the text of `kern` (a kopt_zaehlen.Kern).
    C modules: every function.  Assembler modules (low, shim): every label that is not a plain `Lxxxx` jump target
    (entry points such as _trapent, csv, cret, _resume)."""
    k = []
    for m in kern.module:
        basis = kern.basis[m.name]
        code = m.items["text"]
        if m in kern.c:
            for f, (a, e) in m.funktionen.items():
                if e > a:
                    k.append((basis + code[a].off, f, m.name))
        else:
            for n, i in m.marken.items():
                if n == "L0000":                 # start of the image: the trap vector table
                    k.append((basis + code[i].off, "_vectors", m.name))
                elif not ASM_LOKAL.match(n):
                    k.append((basis + code[i].off, n, m.name))
    k.sort()
    return k


def karte_plus(binaer=None):
    """map of the kernel as built (corpus tests/data/hostc2/kernel_plus.tar.gz through the host c2); -> (map, text size)."""
    import kopt_zaehlen as K
    kern = K.kern_aus_korpus(K.KORPUS)
    if binaer:
        ok, alle = kern.pruefen(open(binaer, "rb").read())
        if ok != alle:
            raise SystemExit("function map does not fit %s (%d of %d call csv)" % (binaer, ok, alle))
    return karte(kern), kern.text


def groessen(k, ende):
    """-> {name: size}: a function ends where the next symbol starts."""
    return {n: (k[i + 1][0] if i + 1 < len(k) else ende) - a for i, (a, n, _) in enumerate(k)}


# ---- evaluation -----------------------------------------------------------------------------------------------------------------

def lesen(pfade, ende):
    """sum the `cover report` files -> {offset: count}: system mode, segment 0, below `ende` (kernel text)."""
    z = {}
    for p in pfade:
        for zeile in open(p, encoding="latin-1"):
            f = zeile.split()
            if len(f) != 3 or f[1] != "S":
                continue
            try:
                seg, off = (int(x, 16) for x in f[0].split(":"))
                n = int(f[2])
            except ValueError:
                continue
            if seg == 0 and off < ende:
                z[off] = z.get(off, 0) + n
    return z


def je_funktion(z, k, ende):
    """-> {name: [instructions executed, distinct instruction addresses hit]}; counts below the first symbol go to '?'."""
    import bisect
    starts = [a for a, _, _ in k]
    erg = {}
    for off, n in z.items():
        i = bisect.bisect_right(starts, off) - 1
        name = k[i][1] if i >= 0 else "?"
        e = erg.setdefault(name, [0, 0])
        e[0] += n
        e[1] += 1
    return erg


def rangliste(erg, gross, k):
    """-> [(rank, name, module, size, instructions, share %, cumulative %)] by falling instruction count."""
    summe = sum(v[0] for v in erg.values())
    modul = {n: m for _, n, m in k}
    aus, kum = [], 0
    for i, (n, v) in enumerate(sorted(erg.items(), key=lambda x: (-x[1][0], x[0])), 1):
        kum += v[0]
        aus.append((i, n, modul.get(n, "?"), gross.get(n, 0), v[0], 100.0 * v[0] / summe, 100.0 * kum / summe))
    return aus, summe


def bericht(pfade, k, ende, top=20, alle=False, out=print):
    z = lesen(pfade, ende)
    erg = je_funktion(z, k, ende)
    rl, summe = rangliste(erg, groessen(k, ende), k)
    out("instructions in kernel text: %d, distinct addresses: %d, functions hit: %d of %d" % (summe, len(z), len(erg), len(k)))
    out("%4s  %-10s %-8s %5s %14s %7s %7s" % ("rank", "function", "module", "size", "instructions", "share", "cum."))
    for r in rl[:len(rl) if alle else top]:
        out("%4d  %-10s %-8s %5d %14d %6.2f%% %6.2f%%" % r)
    return rl, summe, z


def aufrufe(z, k, name):
    """count of executions of the first instruction of function `name` (= number of calls, jumps in count as well)."""
    for a, n, _ in k:
        if n == name:
            return z.get(a, 0)
    return None


# ---- guest runs -----------------------------------------------------------------------------------------------------------------

def mit_cover(roh):
    """wrap gastlauf.skript: `cover on` first, `cover off` + `cover report ROH` before the final `q` (both in the U8001 context)."""
    import gastlauf
    orig = gastlauf.skript

    def skript(*a, **kw):
        t, nr = orig(*a, **kw)
        z = t.splitlines()
        if z[-1] != "q":
            raise RuntimeError("script does not end with q")
        # `cover` acts on the U8001 only in the U8001 context of the debugger (cpu u8000); the guest run itself stays in the U880 context
        # cpa_lauf keeps the part from the anchor line `keys root` on: insert behind it, so the counters start at the load, not the boot
        k = z.index("keys root\\r") + 1 if "keys root\\r" in z else 1
        z = z[:k] + ["cpu u8000", "cover on", "cpu zve1"] + z[k:-1] + ["cpu u8000", "cover off", "cover report " + roh, "q"]
        return "\n".join(z) + "\n", nr
    gastlauf.skript = skript
    return orig


def lauf_s1(kernel, arbeit, roh):
    """stage 1 of plan 60 (job s1, one boot) with cover.  Same as `kregress.py job --job s1`, but in this process."""
    import kregress
    import kregress_katalog as kat
    mit_cover(roh)
    namen = ",".join(t["name"] for t in kregress.auswaehlen(1, kernel="plus") if t["job"] == "s1")
    return kregress.main(["job", "--job", "s1", "--kernel", kernel, "--arbeit", arbeit, "--tests", namen])


def lauf_bau(kernel, arbeit, roh):
    """kernel self-build in the guest (gastbau.bauen) on the kernel `kernel`, with cover."""
    import gastbau
    import gast_as
    mit_cover(roh)
    G = gastbau.G
    lade = G.ladediskette(os.path.join(arbeit, "lade"), open(kernel, "rb").read())
    gast_as.pruefe_hilfsmittel()
    erg = gastbau.bauen(os.path.join(arbeit, "bau"), boot_hfe=lade, frist=20_000_000_000)
    f = gastbau.pruefen(erg)
    for x in f:
        print("FAILURE:", x)
    return 1 if f else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("karte")
    p.add_argument("--binaer")
    p = sp.add_parser("lauf")
    p.add_argument("--last", choices=("s1", "bau"), required=True)
    p.add_argument("--kernel", required=True)
    p.add_argument("--arbeit", required=True)
    p = sp.add_parser("auswerten")
    p.add_argument("roh", nargs="+")
    p.add_argument("--top", type=int, default=20)
    p.add_argument("--alle", action="store_true")
    p.add_argument("--binaer")
    a = ap.parse_args(argv)
    if a.cmd == "karte":
        k, ende = karte_plus(a.binaer)
        g = groessen(k, ende)
        for ad, n, m in k:
            print("%04X %5d %-8s %s" % (ad, g[n], m, n))
        return 0
    if a.cmd == "auswerten":
        k, ende = karte_plus(a.binaer)
        _, _, z = bericht(a.roh, k, ende, a.top, a.alle)
        for n in ("csv", "cret"):
            print("calls %s: %s" % (n, aufrufe(z, k, n)))
        return 0
    arbeit = os.path.abspath(a.arbeit)
    os.makedirs(arbeit, exist_ok=True)
    roh = os.path.join(arbeit, "cover_%s.txt" % a.last)
    try:
        import cpa
        if cpa.fehlt(werkzeug=True):
            print("skip: missing emulator or CP/M tool chain")
            return SKIP
        rc = (lauf_s1 if a.last == "s1" else lauf_bau)(os.path.abspath(a.kernel), arbeit, roh)
    except Exception as e:      # noqa: BLE001
        if type(e).__name__ == "Fehlt":
            print("skip: missing", e)
            return SKIP
        raise
    print("raw cover report: %s (%s)" % (roh, "present" if os.path.exists(roh) else "MISSING"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
