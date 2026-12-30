#!/usr/bin/env python3
"""Plan 53 B2 "Basisbau o": build all user-space programs with compiler profile `o` in the guest.

  basisbau.py c2     [--arbeit DIR] [--stufen 1|2]    build OUR c2 (userspace/c2: c20.c c21.c with the fixes F1/F2/F6) in the guest
                                                      stage 1 = with the shipped c2, stage 2 = with stage 1 (fixpoint check)
  basisbau.py bauen  [--nur A,B] [--aus DIR] [--arbeit DIR] [--c2 FILE] [--parallel N]
                                                      build the programs of pipeline.PROGRAMME with `cc -O -s` whose c2 is our c2;
                                                      DIR/NAME = binary; one summary line per program
  basisbau.py libc   [--arbeit DIR]                   assemble the changed userspace/libc/*.s in the guest (`as -u`), replace these members of the shipped
                                                      libc.a and add the job control members (LIBC_JOBS) -> ARBEIT/libc/libc_sbrk.a (then `bauen --libc sbrk` links against it)
  basisbau.py bauen ... --libc ffltpr [--c1 FILE]     plan 63 B2: libc.a with fltpr before doprnt and the ffltpr stub (ffltpr.py archiv, doc/plus/fltused.md) and, with
                                                      --c1, the c1 that emits `X fltused` -- both on the usr copy (libc.a first)
  basisbau.py liste                                   the program list and the original sizes (host + disks)

Profile `o` (doc/plus/compilerprofile.md section 1) = the guest `cc -O -s` with /usr/lib/c2 replaced by the c2 built here (no xcc, no c2x letters,
no byte-identity rewriting).  The c2 is put onto a COPY of the usr disk (`gast_as.disk` is redirected, the files in disks/ stay untouched).
Exit 0 = all built, 1 = at least one program failed, 77 = emulator or disks missing.  Doc: doc/plus/basisbau_o.md.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
sys.path.insert(0, HIER)        # libcbau (python -I does not add it)
import uspace as U       # noqa: E402
import pipeline as P     # noqa: E402

SKIP = 77
MTIME_1987 = "536457600"
C2_PFAD = "lib/c2"            # on the usr disk
LIBC_PFAD = "lib/libc.a"
VARIANTE = "neu"              # pipeline variant name of the program builds (work/bau/neu.bin)


# ---------------------------------------------------------------- host part
def programme(nur=None):
    """Program names in build order: big sources first (they decide the wall clock), then the rest alphabetically."""
    namen = list(P.PROGRAMME)
    if nur:
        fehl = [n for n in nur if n not in P.PROGRAMME]
        if fehl:
            raise SystemExit("unknown program(s): %s" % ", ".join(fehl))
        namen = [n for n in namen if n in nur]
    return sorted(namen, key=lambda n: (-quellgroesse(n), n))


def quellgroesse(name):
    """Bytes of the source (file or all *.c of the directory)."""
    q = P.PROGRAMME[name][2]
    p = q if os.path.isabs(q) else pfade.ort(q)
    if os.path.isdir(p):
        return sum(os.path.getsize(os.path.join(p, f)) for f in os.listdir(p) if f.endswith((".c", ".s")))
    return os.path.getsize(p) if os.path.isfile(p) else 0


def kopf_text(k):
    """a.out header tuple (magic text data bss ...) -> 'text/data/bss' text."""
    return "%d/%d/%d" % (k[1], k[2], k[3])


def zeile(name, k_neu, k_orig, sek, grund=None):
    """One summary line.  k_* = header tuples (or None); grund = failure reason."""
    if k_neu is None:
        return "%-8s FAIL  %s" % (name, grund or "no binary")
    d = "" if k_orig is None else "  orig %s  %s" % (kopf_text(k_orig), "same size" if tuple(k_orig[1:4]) == tuple(k_neu[1:4]) else "DIFFERS")
    return "%-8s ok    text/data/bss %s%s  (%d s)" % (name, kopf_text(k_neu), d, sek)


def kopf_von(daten):
    """Header tuple of a binary, None if it is not an a.out image."""
    try:
        k = U.kopf_lesen(daten)
    except Exception:
        return None
    return k if k[0] in (0x0107, 0x0108, 0x0109, 0xe807, 0xE807) or len(daten) >= 16 + k[1] else None


def libc_ersetzen(archiv, name, obj):
    """Archive bytes with ONLY the member `name` (e.g. b"sbrk.o") replaced by obj; order, headers (date, uid, gid, mode) and
    the other members are kept; the pad byte follows the new size."""
    import objformat as O
    ar = O.Archiv.lesen(archiv)
    n = 0
    neu = []
    for m in ar.mitglieder:
        if m.name == name:
            n += 1
            m = O.Mitglied(m.name, m.datum, m.uid, m.gid, m.mode, obj, b"\0" if len(obj) & 1 else b"")
        neu.append(m)
    if n != 1:
        raise ValueError("member %r found %d times" % (name, n))
    return O.Archiv(neu).schreiben()


def libc_unterschied(a, b):
    """Names of the members whose data differ between two archives (same member list required)."""
    import objformat as O
    ma, mb = O.Archiv.lesen(a).mitglieder, O.Archiv.lesen(b).mitglieder
    if [m.name for m in ma] != [m.name for m in mb]:
        raise ValueError("member lists differ")
    return [x.name.decode() for x, y in zip(ma, mb) if (x.daten, x.datum, x.uid, x.gid, x.mode) != (y.daten, y.datum, y.uid, y.gid, y.mode)]


# ---------------------------------------------------------------- guest part
def _gast_as():
    import gast_as
    return gast_as


# plan 71 E3b: with the job control members libc.a no longer fits onto the usr disk (239 KB, 4 KB free) beside c1; these
# files are given up on the COPY, one by one and only while the `put` fails (a program that needed one would not compile)
ENTBEHRLICH = ("lib/mcrt0.o", "include/symbol.h", "include/execargs.h", "include/ar.h", "include/a.out.h")


def einspielen(dt, hfe, ordner):
    """`k1520disktool put hfe ordner`, making room on the COPY of the disk when needed"""
    for weg in (None,) + ENTBEHRLICH:
        if weg:
            subprocess.run([dt, "rm", hfe, weg], capture_output=True)
        r = subprocess.run([dt, "put", hfe, ordner], capture_output=True)
        if r.returncode != 3:       # 3 = does not fit
            break
    r.check_returncode()


def usr_mit_c2(ziel_hfe, c2bin, libc=None, extra=None, host=False):
    """COPY of the usr disk in ziel_hfe with lib/c2 replaced by the file c2bin (mode 0755, mtime 1987; None = shipped c2);
    libc = file that replaces lib/libc.a (mode 0644, mtime 1987), None = shipped.
    extra = {guest path below /usr: host file} of further replaced files (mode 0755; plan 63 B2: lib/c1).
    host: the copy is only used by builds under m8krun (U.host_weg()): the files go into the list ziel_hfe + ".extra" that
    hostbau applies to the unpacked tree -- no floppy, no lack of room, every header stays (plan 71 E3b)."""
    ga = _gast_as()
    shutil.copyfile(ga.disk(ga.PLATTEN["usr.hfe"]), ziel_hfe)
    if os.path.exists(ziel_hfe + ".extra"):
        os.remove(ziel_hfe + ".extra")
    dateien = ([(C2_PFAD, c2bin, "0755")] if c2bin else []) + ([(LIBC_PFAD, libc, "0644")] if libc else []) + [(pf, q, "0755") for pf, q in (extra or {}).items()]
    if host:
        with open(ziel_hfe + ".extra", "w") as f:
            json.dump([(pf, os.path.abspath(q), int(m, 8)) for pf, q, m in dateien], f)
        return
    dt = U.emu.binary("k1520disktool")
    d = os.path.join(os.path.dirname(ziel_hfe), "c2_inst")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "lib"))
    for pf, q, _m in dateien:
        shutil.copyfile(q, os.path.join(d, pf))
        subprocess.run([dt, "rm", ziel_hfe, pf], check=True, capture_output=True)     # frees the blocks first (usr has ca. 4 KB free)
    if libc:        # plan 71 A3: room for the new libc.a and c1 (profiling is not used by these builds)
        # no program built with --libc includes math.h; ar.h (vmake, ranlib of erg.py) goes only when our c2 takes the room
        for weg in ("lib/mcrt0.o", "include/math.h") + (("include/ar.h",) if c2bin else ()):
            subprocess.run([dt, "rm", ziel_hfe, weg], capture_output=True)
    einspielen(dt, ziel_hfe, d)
    for pf, _q, m in dateien:
        subprocess.run([dt, "attr", ziel_hfe, pf, "--mode", m, "--mtime", MTIME_1987], check=True, capture_output=True)
    shutil.rmtree(d, ignore_errors=True)


# plan 68 M2: the reproducible c2 build that guest compiles on an EM1024 kernel use (`basisbau.py c2 --stufen 1`)
C2_EM1024 = os.path.join(WURZEL, "work", "basisbau", "c2", "stage1.bin")


def usr_em1024(ordner):
    """usr disk for `cc -O` on an EM1024 kernel -> path, and MUTOS_USR_DISK points to it.  The shipped c2 reads through a null
    pointer and dies in the gap below the stack (plan 68 M2), so /usr/lib/c2 of a COPY in `ordner` is replaced by the c2 of
    mutos-plus (K1520_PLUS_C2, else C2_EM1024).  A MUTOS_USR_DISK set by the caller wins.  MUTOS_USR_C2 marks our copy:
    kprofil.default_usr() still puts xcc on top of it."""
    alt = os.environ.get("MUTOS_USR_DISK")
    if alt:
        if not os.environ.get("MUTOS_USR_C2"):
            print("usr disk: %s (MUTOS_USR_DISK, its c2 is used as it is)" % alt, flush=True)
        return os.path.abspath(alt)
    c2 = os.path.abspath(os.environ.get("K1520_PLUS_C2") or C2_EM1024)
    if not os.path.isfile(c2):
        raise SystemExit("no c2 binary %s: build it with `python3 -I tools/plus/basisbau.py c2 --stufen 1` (or set K1520_PLUS_C2)" % c2)
    os.makedirs(ordner, exist_ok=True)
    usr = os.path.join(os.path.abspath(ordner), "usr_c2.hfe")
    usr_mit_c2(usr, c2)
    with open(c2, "rb") as f:
        print("usr disk: %s with c2 %s sha256 %s" % (usr, c2, hashlib.sha256(f.read()).hexdigest()), flush=True)
    os.environ["MUTOS_USR_DISK"] = usr
    os.environ["MUTOS_USR_C2"] = "1"
    return usr


def umleiten(usr_hfe):
    """From now on the guest builds of this process see usr_hfe instead of the shipped usr disk (the same hook as uspace.xcc_usr)."""
    ga = _gast_as()
    orig = ga.disk
    ga.disk = lambda n: usr_hfe if n == ga.PLATTEN["usr.hfe"] else orig(n)


def pipeline_bau(name, ar, variante=VARIANTE, extra=()):
    """pipeline.py bau NAME in the work folder ar -> (bytes or None, cc messages)."""
    argv = ["bau", name, "--arbeit", ar, "--parallel", "1", "--variante", variante] + list(extra)
    try:
        rc = P.main(argv)
    except SystemExit as e:
        return None, "SystemExit: %s" % e
    bd = os.path.join(ar, "bau")
    b = os.path.join(bd, variante + ".bin")
    err = os.path.join(bd, variante + ".err")
    meld = open(err, encoding="latin-1").read().strip() if os.path.isfile(err) else ""
    if rc == U.SKIP:
        raise U.Fehlt("emulator or disk")
    return (open(b, "rb").read() if os.path.isfile(b) else None), meld


def cmd_c2(a):
    """Build our c2.  Stage 1 with the shipped c2, stage 2 with stage 1; result arbeit/c2/stage1.bin, stage2.bin."""
    U.pruefe()
    U.emu.build()
    ar = os.path.abspath(a.arbeit)
    cd = os.path.join(ar, "c2")
    os.makedirs(cd, exist_ok=True)
    # plan 71 E3b: linked with the delivered libc.a (and compiled by its c1): the shipped libc.a drags the floating point
    # printf (1.4 KB) into every printf user, and c2 needs that room for `encode' of as (as_code.c, "out of space")
    import libcbau
    libc, extra = libcbau.fertig_pfad("libc"), {"lib/c1": libcbau.fertig_pfad("c1")}
    erg = {}
    for st in range(1, int(a.stufen) + 1):
        usr = os.path.join(cd, "usr_stage%d.hfe" % (st - 1))
        usr_mit_c2(usr, os.path.join(cd, "stage%d.bin" % (st - 1)) if st > 1 else None, libc, extra, host=U.host_weg())
        umleiten(usr)
        t0 = time.time()
        b, meld = pipeline_bau("c2", os.path.join(cd, "w%d" % st), variante="c2s%d" % st)
        if b is None:
            print("c2 stage %d: FAIL %s" % (st, meld[:300]))
            return 1
        with open(os.path.join(cd, "stage%d.bin" % st), "wb") as f:
            f.write(b)
        erg[st] = b
        print("c2 stage %d: %d B, text/data/bss %s (%d s)%s" % (st, len(b), kopf_text(U.kopf_lesen(b)), time.time() - t0,
                                                              "; cc messages: " + meld[:200] if meld else ""))
    if 1 in erg and 2 in erg:
        print("c2 fixpoint stage1 == stage2: %s" % ("yes" if erg[1] == erg[2] else "NO (%d vs %d B)" % (len(erg[1]), len(erg[2]))))
    return 0


# float members that the other steps of the libc.a build replace (ffltpr.py, ecvtfix.py, libm.py)
LIBC_GLEITK = ("atof", "ecvt", "ffltpr", "fltpr", "frexp", "ldexp")


# plan 71 E3b: members the shipped libc.a does not have (job control, plan 69), inserted in front of signal.o in this order
# (one pass of ld: sigvec.o refers to signal, sigblock, sigsetm and sigstay, all of them to cerror and csv further back)
LIBC_JOBS = ("sigvec", "setpgrp", "getpgrp", "killpg", "sigblock", "sigsetm", "sigpause", "sigstay", "wait3")


def libc_einfuegen(archiv, objekte, vor=b"signal.o"):
    """Archive bytes with the new members {name: object} (in this order) in front of the member `vor`; header fields (date,
    uid, gid, mode) are those of `vor`, everything else keeps its place."""
    import objformat as O
    ar = O.Archiv.lesen(archiv)
    namen = [m.name for m in ar.mitglieder]
    doppelt = [n for n in objekte if (n + ".o").encode() in namen]
    if doppelt or namen.count(vor) != 1:
        raise ValueError("members %r there already or %r not found once" % (doppelt, vor))
    i = namen.index(vor)
    d = ar.mitglieder[i]
    neu = [O.Mitglied((n + ".o").encode(), d.datum, d.uid, d.gid, d.mode, b, b"\0" if len(b) & 1 else b"") for n, b in objekte.items()]
    return O.Archiv(ar.mitglieder[:i] + neu + ar.mitglieder[i:]).schreiben()


def libc_quellen():
    """Member names (without .o) of the assembler sources mutos-plus has changed: every userspace/libc/*.s of mutos-plus that differs
    from the one of mutos8000, without the float members (LIBC_GLEITK)."""
    plus = os.path.join(WURZEL, "mutos-plus", "userspace", "libc")
    orig = os.path.join(WURZEL, "mutos8000", "userspace", "libc")
    namen = []
    for f in sorted(os.listdir(plus)):
        if not f.endswith(".s") or f[:-2] in LIBC_GLEITK + LIBC_JOBS:
            continue
        o = os.path.join(orig, f)
        if not os.path.isfile(o) or open(o, "rb").read() != open(os.path.join(plus, f), "rb").read():
            namen.append(f[:-2])
    return namen


def cmd_libc(a):
    """Assemble the changed userspace/libc/*.s (libc_quellen) with the guest `as -u` and replace these members of the shipped libc.a
    (plan 53 B2a: sbrk; plan 71 A1: csv, setjmp and the system call stubs).  The result keeps the name libc_sbrk.a (input of ffltpr.py)."""
    U.pruefe()
    U.emu.build()
    ar = os.path.abspath(a.arbeit)
    ld = os.path.join(ar, "libc")
    os.makedirs(ld, exist_ok=True)
    namen = libc_quellen()
    plus = os.path.join(WURZEL, "mutos-plus", "userspace", "libc")
    neue = [n for n in LIBC_JOBS if os.path.isfile(os.path.join(plus, n + ".s"))]
    cneu = [n for n in LIBC_JOBS if n not in neue]      # C sources (sigvec.c), with the <signal.h> of include/
    quellen = {n + ".s": open(os.path.join(plus, n + ".s"), "rb").read() for n in namen + neue}
    quellen.update({n + ".c": open(os.path.join(plus, n + ".c"), "rb").read() for n in cneu})
    quellen["signal.h"] = open(os.path.join(plus, "include", "signal.h"), "rb").read()
    # the same command line as wk_w8.py sbau (the shipped members were built that way)
    bef = ["cd /tmp;>asm.out;as -u /mnt/%s.s >%s.err 2>&1;cat asm.out >%s.o;cd /mnt" % (n, n, n) for n in namen + neue]
    bef += ["cd /tmp;cc -c -O -I/mnt /mnt/%s.c >%s.err 2>&1;cd /mnt" % (n, n) for n in cneu]
    t0 = time.time()
    r = U.befehle_lauf(os.path.join(ld, "gast"), quellen, bef, [n + e for n in namen + neue + cneu for e in (".o", ".err")], frist=40_000_000_000)
    ship = U.libc_archiv(ld)
    neu = ship
    objekte = {}
    for n in namen + neue + cneu:
        obj, err = r.get(n + ".o"), (r.get(n + ".err") or b"").decode("latin-1").strip()
        if not obj or err:
            print("libc: %s.s: no object from the guest as: %s" % (n, err[:300]))
            return 1
        open(os.path.join(ld, n + ".o"), "wb").write(obj)
        if n in LIBC_JOBS:
            objekte[n] = obj
        else:
            neu = libc_ersetzen(neu, (n + ".o").encode(), obj)
    neu = libc_einfuegen(neu, {n: objekte[n] for n in LIBC_JOBS})
    open(os.path.join(ld, "libc_ship.a"), "wb").write(ship)
    open(os.path.join(ld, "libc_sbrk.a"), "wb").write(neu)
    ohne = libc_einfuegen(ship, {n: objekte[n] for n in LIBC_JOBS})
    print("libc: %d members assembled, %d added (%d s); libc_sbrk.a %d B (shipped %d B); members differing from the shipped archive: %s" % (
        len(namen), len(LIBC_JOBS), time.time() - t0, len(neu), len(ship), ", ".join(libc_unterschied(ohne, neu)) or "none"))
    return 0


def original_kopf(name, tmp):
    """Header of the original binary on the finished disk, None if not readable."""
    platte, pf = P.PROGRAMME[name][0], P.PROGRAMME[name][1]
    try:
        return U.kopf_lesen(U.platte_holen(platte, pf, os.path.join(tmp, "orig", platte)))
    except Exception:
        return None


def cmd_bauen(a):
    U.pruefe()
    U.emu.build()
    ar = os.path.abspath(a.arbeit)
    os.makedirs(ar, exist_ok=True)
    aus = os.path.abspath(a.aus)
    os.makedirs(aus, exist_ok=True)
    # --c2 -  : keep the SHIPPED c2 (reference run: separates c2 effects from libc effects)
    c2 = a.c2 if a.c2 == "-" else os.path.abspath(a.c2) if a.c2 else os.path.join(ar, "c2", "stage%s.bin" % a.c2_stufe)
    if c2 != "-" and not os.path.isfile(c2):
        print("no c2 binary %s (basisbau.py c2 first, or --c2 FILE)" % c2)
        return 1
    libc = None
    if a.libc == "sbrk":
        libc = os.path.join(ar, "libc", "libc_sbrk.a")
        if not os.path.isfile(libc):
            print("no %s (basisbau.py libc first)" % libc)
            return 1
    if a.libc == "ffltpr":      # plan 63 B1: libc_sbrk.a + fltpr (fltused) before doprnt + ffltpr stub: `ffltpr.py archiv --basis ... --arbeit ARBEIT/ffltpr`
        libc = os.path.join(ar, "ffltpr", "libc_ffltpr.a")
        if not os.path.isfile(libc):
            print("no %s (ffltpr.py archiv --basis libc_sbrk.a --arbeit %s first)" % (libc, os.path.join(ar, "ffltpr")))
            return 1
    extra = {}
    if a.libc == "plus":        # plan 71 A3: the delivered chain, libc.a and the c1 that needs it
        import libcbau
        libc = libcbau.fertig_pfad("libc")
        extra["lib/c1"] = libcbau.fertig_pfad("c1")
    if a.c1:        # plan 63 B2: the c1 that emits the fltused reference; it needs the libc.a with fltused (--libc ffltpr), the same usr copy carries both
        if a.libc != "ffltpr":
            print("--c1 needs --libc ffltpr (a float module compiled by it does not link against a libc.a without fltused)")
            return 1
        extra["lib/c1"] = os.path.abspath(a.c1)
    if a.c2 != "-":
        usr = os.path.join(ar, "usr_o.hfe")
        usr_mit_c2(usr, c2, libc, extra, host=U.host_weg())
        umleiten(usr)
    elif libc:
        print("--libc sbrk needs our c2 run (--c2 not `-`)")
        return 1
    namen = programme(a.nur.split(",") if a.nur else None)
    print("c2: %s" % ("shipped (/usr/lib/c2 of the disk)" if c2 == "-" else "%s (%d B, sha1 %s)" % (c2, os.path.getsize(c2), _sha1(c2))))
    print("%d programs, %d parallel sessions" % (len(namen), a.parallel))
    zeilen = {}

    def eins(name):
        t0 = time.time()
        try:
            b, meld = pipeline_bau(name, os.path.join(ar, "w", name), extra=("--libc", "disk" if a.libc in ("sbrk", "ffltpr", "plus") else a.libc))
        except U.Fehlt:
            raise
        except Exception as e:      # one failed program must not stop the others
            b, meld = None, "%s: %s" % (type(e).__name__, e)
        k = kopf_von(b) if b else None
        if b and k is not None:
            with open(os.path.join(aus, name), "wb") as f:
                f.write(b)
            os.chmod(os.path.join(aus, name), 0o755)
        grund = None if k is not None else ((meld or "no binary").replace("\n", " | ")[:200])
        z = zeile(name, k, original_kopf(name, ar), time.time() - t0, grund)
        if k is not None and meld:
            z += "  [cc messages: %s]" % meld.replace("\n", " | ")[:120]
        print(z, flush=True)
        zeilen[name] = (z, k is not None)

    with concurrent.futures.ThreadPoolExecutor(max_workers=a.parallel) as ex:
        for f in [ex.submit(eins, n) for n in namen]:
            f.result()
    ok = sum(1 for z in zeilen.values() if z[1])
    with open(os.path.join(ar, "ergebnis.txt"), "w") as f:
        f.write("\n".join(zeilen[n][0] for n in sorted(zeilen)) + "\n")
    print("built %d of %d" % (ok, len(namen)))
    return 0 if ok == len(namen) else 1


def _sha1(p):
    import hashlib
    return hashlib.sha1(open(p, "rb").read()).hexdigest()[:12]


def cmd_liste(a):
    for n in programme():
        print("%-8s %-5s %-12s %6d B source" % (n, P.PROGRAMME[n][0], P.PROGRAMME[n][1], quellgroesse(n)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["c2", "bauen", "libc", "liste"])
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "basisbau"))
    ap.add_argument("--aus", default=None, help="bauen: result folder (DIR/NAME); default ARBEIT/o")
    ap.add_argument("--nur", help="bauen: comma separated program names")
    ap.add_argument("--c2", help="bauen: c2 binary to install, `-` = keep the shipped c2 (default ARBEIT/c2/stage<--c2-stufe>.bin)")
    ap.add_argument("--libc", default="disk", choices=["disk", "alt", "sbrk", "ffltpr", "plus"], help="bauen: shipped libc.a (disk, profile o), sbrk = libc_sbrk.a from `libc` put on the usr copy or libc_alt (size comparison with the originals); ffltpr = ARBEIT/ffltpr/libc_ffltpr.a (plan 63, tools/plus/ffltpr.py archiv); plus = the delivered libc.a and c1 (tools/plus/libcbau.py, plan 71 A3)")
    ap.add_argument("--c1", help="bauen: c1 binary that replaces /usr/lib/c1 on the usr copy (plan 63: emits the fltused reference; only with --libc ffltpr)")
    ap.add_argument("--c2-stufe", default="2", choices=["1", "2"])
    ap.add_argument("--stufen", default="2", choices=["1", "2"], help="c2: number of stages")
    ap.add_argument("--parallel", type=int, default=3)
    a = ap.parse_args(argv)
    if a.aus is None:
        a.aus = os.path.join(a.arbeit, "o")
    try:
        return {"c2": cmd_c2, "bauen": cmd_bauen, "libc": cmd_libc, "liste": cmd_liste}[a.cmd](a)
    except U.Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return SKIP


if __name__ == "__main__":
    sys.exit(main())
