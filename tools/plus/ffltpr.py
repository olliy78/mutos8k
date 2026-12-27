#!/usr/bin/env python3
"""Plan 63: `fltused` / `ffltpr` in libc.a (member order).

doprnt (printf) refers to pfloat/pscien/pgen; the shipped libc.a satisfies them with the real `fltpr` (320 B + ecvt 602 + gcvt 418 + modf 34 = 1374 B text for
EVERY printf user).  V7 order, measured with the MUTOS ld (doc/plus/fltused.md): the ld reads an archive without __.SYMDEF in ONE sequential pass and takes a member
only if it defines a symbol that is undefined at that moment (a symbol defined twice by two taken members is an error, "Multiply defined").  Therefore

    ... setbuf.o  fltpr.o  doprnt.o  ffltpr.o  gcvt.o  ecvt.o  strout.o ...

fltpr.o (now defining `fltused`) is taken only if a module refers to fltused (c1 does that for floating-point code); otherwise doprnt's pfloat/pscien/pgen are
undefined when ffltpr.o comes and the 10-B stub satisfies them.  gcvt/ecvt/modf stay behind fltpr.o (its dependencies).

  ffltpr.py archiv [--arbeit DIR] [--basis FILE]   assemble userspace/libc/ffltpr.s in the guest (`as -u`), bring fltpr.o before doprnt.o and put ffltpr.o behind it
                                                   (BASIS default: the shipped libc.a) -> DIR/libc_ffltpr.a
  ffltpr.py c1     [--arbeit DIR]                  build c1 (userspace/c1) in the guest: stages 1-3, each compiled by the previous one (fixpoint stage2 == stage3), ~11-18 min each
  ffltpr.py lauf   [--arbeit DIR] [--basis FILE] [--c1 FILE]   same, then the guest experiment of tests/test_plus_ffltpr.py (sizes, output); prints a summary

Exit 77 without emulator/disks.  Host part (stub_einfuegen) needs neither."""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import os
import struct
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import objformat as O   # noqa: E402

SKIP = 77
STUB = "ffltpr.o"
DATEN = os.path.join(WURZEL, "tests", "data", "ffltpr")


def stub_einfuegen(archiv, obj, fltpr_obj=None, name=STUB.encode()):
    """Archive bytes with the V7 order: fltpr.o moved to directly BEFORE doprnt.o, the member `name` (object bytes `obj`) inserted directly BEHIND doprnt.o
    (header fields date/uid/gid/mode taken from doprnt.o).  Everything else keeps its place and bytes.
    fltpr_obj: bytes of the new fltpr.o (the one that defines `fltused`); None keeps the member as it is.
    Requires doprnt.o and fltpr.o exactly once, `name` absent, fltpr.o not before doprnt.o already (then the order is not the shipped one)."""
    ar = O.Archiv.lesen(archiv)
    namen = [m.name for m in ar.mitglieder]
    if namen.count(b"doprnt.o") != 1 or namen.count(b"fltpr.o") != 1:
        raise ValueError("doprnt.o and fltpr.o must occur exactly once")
    if name in namen:
        raise ValueError("%r already in the archive" % name)
    d = ar.mitglieder[namen.index(b"doprnt.o")]
    fl = ar.mitglieder[namen.index(b"fltpr.o")]
    if fltpr_obj is not None:
        fl = O.Mitglied(fl.name, fl.datum, fl.uid, fl.gid, fl.mode, fltpr_obj, b"\0" if len(fltpr_obj) & 1 else b"")
    if namen.index(b"fltpr.o") < namen.index(b"doprnt.o"):
        raise ValueError("fltpr.o is before doprnt.o already")
    neu = O.Mitglied(name, d.datum, d.uid, d.gid, d.mode, obj, b"\0" if len(obj) & 1 else b"")
    ms = []
    for m in ar.mitglieder:
        if m.name == b"fltpr.o":
            continue
        if m is d:
            ms += [fl, d, neu]
        else:
            ms.append(m)
    return O.Archiv(ms).schreiben()


def stub_symbole(obj):
    """(defined external names, undefined external names) of an object."""
    o = O.Objekt.lesen(obj)
    d = {s.name.decode() for s in o.syms if s.ext and s.basistyp != O.N_UNDF}
    u = {s.name.decode() for s in o.syms if s.ext and s.basistyp == O.N_UNDF}
    return d, u


def kopf(daten):
    """(text, data, bss) of an a.out image."""
    m, t, d, b = struct.unpack(">4H", daten[:8])
    return t, d, b


def binaer_symbole(daten):
    """Names of the symbol table of an a.out image that ld left in (no `-s`): the table is the last `syms` bytes of the file, 12 B per symbol."""
    sy = struct.unpack(">8H", daten[:16])[4]
    st = daten[len(daten) - sy:] if sy else b""
    return {st[i:i + 8].rstrip(b"\0").decode("latin-1") for i in range(0, sy, 12)}


# ---------------------------------------------------------------- guest part
def gast_stub_objekt(arbeit):
    """Assemble userspace/libc/ffltpr.s and fltpr.s with the guest `as -u` (the command line of basisbau.py libc) -> (ffltpr.o, fltpr.o, err text)."""
    import gast_as
    q = {n + ".s": open(pfade.ort("userspace", "libc", n + ".s"), "rb").read() for n in ("ffltpr", "fltpr")}
    bef = ["cd /tmp;>asm.out;as -u /mnt/%s.s >%s.err 2>&1;cat asm.out >%s.o;cd /mnt" % (n, n, n) for n in ("ffltpr", "fltpr")]
    r = gast_as.gast_befehle(os.path.join(arbeit, "gast_as"), q, bef, ["ffltpr.o", "ffltpr.err", "fltpr.o", "fltpr.err"], frist=6_000_000_000)
    err = ((r.get("ffltpr.err") or b"") + (r.get("fltpr.err") or b"")).decode("latin-1").strip()
    return r.get("ffltpr.o"), r.get("fltpr.o"), err


def basis_archiv(arbeit, basis=None):
    import uspace as U
    return open(basis, "rb").read() if basis else U.libc_archiv(arbeit)


def cmd_archiv(a):
    import uspace as U
    U.pruefe()
    U.emu.build()
    ar = os.path.abspath(a.arbeit)
    os.makedirs(ar, exist_ok=True)
    obj, fobj, err = gast_stub_objekt(ar)
    if not obj or not fobj:
        print("ffltpr: no object from the guest as: %s" % err[:300])
        return 1
    b = basis_archiv(ar, a.basis)
    neu = stub_einfuegen(b, obj, fobj)
    open(os.path.join(ar, "ffltpr.o"), "wb").write(obj)
    open(os.path.join(ar, "fltpr.o"), "wb").write(fobj)
    open(os.path.join(ar, "libc_ffltpr.a"), "wb").write(neu)
    print("ffltpr: ffltpr.o %d B; libc_ffltpr.a %d B (base %d B)%s" % (len(obj), len(neu), len(b), "; as: " + err[:100] if err else ""))
    return 0


# the guest experiment: the same objects linked once against the base archive and once against the one with the stub
PROGRAMME = ("p_int", "p_stub", "p_flt")
C1_PFAD = "lib/c1"


def usr_mit(ziel_hfe, dateien):
    """COPY of the usr disk in ziel_hfe with the files {guest path below /usr: host file} replaced (mode 0755, mtime 1987), the same way as basisbau.usr_mit_c2."""
    import shutil
    import subprocess
    import gast_as
    import uspace as U
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["usr.hfe"]), ziel_hfe)
    dt = U.emu.binary("k1520disktool")
    d = os.path.join(os.path.dirname(ziel_hfe), "inst")
    shutil.rmtree(d, ignore_errors=True)
    for pf, q in dateien.items():
        os.makedirs(os.path.dirname(os.path.join(d, pf)), exist_ok=True)
        shutil.copyfile(q, os.path.join(d, pf))
        subprocess.run([dt, "rm", ziel_hfe, pf], check=True, capture_output=True)
    if "lib/libc.a" in dateien:     # plan 71 A3: room for the new libc.a and c1 (profiling is not used here)
        for weg in ("lib/mcrt0.o", "include/sgtty.h"):      # c1 does not include sgtty.h; stage 1 is 1.5 KB larger than 2
            subprocess.run([dt, "rm", ziel_hfe, weg], capture_output=True)
    subprocess.run([dt, "put", ziel_hfe, d], check=True, capture_output=True)
    for pf in dateien:
        subprocess.run([dt, "attr", ziel_hfe, pf, "--mode", "0755", "--mtime", "536457600"], check=True, capture_output=True)
    shutil.rmtree(d, ignore_errors=True)


def umleiten(usr_hfe):
    """From now on the guest runs of this process see usr_hfe instead of the shipped usr disk (the hook of basisbau.umleiten)."""
    import gast_as
    orig = gast_as.disk
    gast_as.disk = lambda n: usr_hfe if n == gast_as.PLATTEN["usr.hfe"] else orig(n)


def gast_lauf(arbeit, basis=None, c1=None):
    """Guest: compile p_int.c / p_stub.c / p_flt.c (tests/data/ffltpr) with the c1 of the usr disk (`c1` = host file of a replacement c1, else the shipped one),
    `cc -S` the assembler text, link each against the base libc.a (suffix _s) and against the archive with the V7 order (suffix _n), run, nm.
    Returns {name: bytes|None} (binaries NAME_s/NAME_n, outputs NAME_s.out/NAME_n.out, symbol lists NAME_s.nm/NAME_n.nm, assembler NAME.s, *.err)."""
    import gast_as
    ar = os.path.abspath(arbeit)
    os.makedirs(ar, exist_ok=True)
    obj, fobj, err = gast_stub_objekt(ar)
    if not obj or not fobj:
        raise RuntimeError("ffltpr.o/fltpr.o: " + err)
    if c1:
        usr = os.path.join(ar, "usr_c1.hfe")
        usr_mit(usr, {C1_PFAD: os.path.abspath(c1)})
        umleiten(usr)
    b = basis_archiv(ar, basis)
    quellen = {"libc_n.a": stub_einfuegen(b, obj, fobj), "libc_s.a": b}
    bef, rueck = [], []
    for p in PROGRAMME:
        quellen[p + ".c"] = open(os.path.join(DATEN, p + ".c"), "rb").read()
        bef.append("cc -S %s.c >/tmp/%s.cs.err 2>&1" % (p, p))
        bef.append("cc -c %s.c >/tmp/%s.cc.err 2>&1" % (p, p))
        rueck += [p + ".cs.err", p + ".cc.err"]
        for s in ("s", "n"):
            n = "%s_%s" % (p, s)
            bef.append("ld -o /tmp/%s /usr/lib/crt0.o %s.o /mnt/libc_%s.a >/tmp/%s.ld.err 2>&1;/tmp/%s >/tmp/%s.out 2>&1;nm /tmp/%s >/tmp/%s.nm 2>&1" % (n, p, s, n, n, n, n, n))
            rueck += [n, n + ".ld.err", n + ".out", n + ".nm"]
    erg = gast_as.gast_befehle(os.path.join(ar, "gast"), quellen, bef, rueck, frist=6_000_000_000)
    # the assembler text stays on the source disk (cwd of cc); the /tmp disk of the runner is for the results of the other commands
    import subprocess
    import uspace as U
    hol = os.path.join(ar, "gast", "s")
    os.makedirs(hol, exist_ok=True)
    for p in PROGRAMME:
        subprocess.run([U.emu.binary("k1520disktool"), "get", os.path.join(ar, "gast", "quelle.hfe"), p + ".s", "--to", hol], capture_output=True)
        pf = os.path.join(hol, p + ".s")
        erg[p + ".s"] = open(pf, "rb").read() if os.path.isfile(pf) else None
    erg["ffltpr.o"] = obj
    erg["libc_n.a"] = quellen["libc_n.a"]
    return erg


def cmd_lauf(a):
    import uspace as U
    U.pruefe()
    U.emu.build()
    erg = gast_lauf(a.arbeit, a.basis, a.c1)
    for p in PROGRAMME:
        for s in ("s", "n"):
            n = "%s_%s" % (p, s)
            bin_ = erg.get(n)
            print("%-8s text/data/bss %s  out %r" % (n, "/".join(map(str, kopf(bin_))) if bin_ else "-", (erg.get(n + ".out") or b"").decode("latin-1")))
        print("%-8s fltused in the assembler text: %s" % (p, b"fltused" in (erg.get(p + ".s") or b"")))
    return 0


def cmd_c1(a):
    """Build c1 from userspace/c1 in the guest: stage 1 with the shipped c1, stage 2 with stage 1 and stage 3 with stage 2 installed (fixpoint check stage2 == stage3) -> ARBEIT/c1/stage{1,2}.bin."""
    import time
    import uspace as U
    import pipeline as P
    U.pruefe()
    U.emu.build()
    cd = os.path.join(os.path.abspath(a.arbeit), "c1")
    os.makedirs(cd, exist_ok=True)
    erg = {}
    for st in (1, 2, 3):
        if st >= 2:
            # the new c1 refers to fltused for floating-point code (c1 itself has some): it needs the libc.a with fltused (cmd_archiv) on the usr disk
            if not os.path.isfile(os.path.join(cd, "libc_ffltpr.a")):
                ca = argparse.Namespace(arbeit=cd, basis=a.basis)
                if cmd_archiv(ca):
                    return 1
            usr = os.path.join(cd, "usr_stage%d.hfe" % (st - 1))
            usr_mit(usr, {C1_PFAD: os.path.join(cd, "stage%d.bin" % (st - 1)), "lib/libc.a": os.path.join(cd, "libc_ffltpr.a")})
            umleiten(usr)
        if os.path.isfile(os.path.join(cd, "stage%d.bin" % st)) and not a.neu:
            erg[st] = open(os.path.join(cd, "stage%d.bin" % st), "rb").read()
            print("c1 stage %d: reused %s" % (st, os.path.join(cd, "stage%d.bin" % st)))
            continue
        t0 = time.time()
        ar = os.path.join(cd, "w%d" % st)
        try:
            rc = P.main(["bau", "c1", "--arbeit", ar, "--parallel", "1", "--variante", "c1s%d" % st])
        except SystemExit as e:
            rc = "SystemExit %s" % e
        b = os.path.join(ar, "bau", "c1s%d.bin" % st)
        if not os.path.isfile(b):
            print("c1 stage %d: FAIL (%s)" % (st, rc))
            return 1
        erg[st] = open(b, "rb").read()
        open(os.path.join(cd, "stage%d.bin" % st), "wb").write(erg[st])
        print("c1 stage %d: %d B, text/data/bss %s (%d s)" % (st, len(erg[st]), "/".join(map(str, kopf(erg[st]))), time.time() - t0), flush=True)
    # stage 1 = new source compiled by the shipped c1 and linked with the shipped libc.a (real float output in it); stages 2 and 3 are linked with the
    # libc.a of this plan (stub): so the fixpoint is stage 2 == stage 3
    print("c1 fixpoint stage2 == stage3: %s" % ("yes" if erg[2] == erg[3] else "NO (%d vs %d B)" % (len(erg[2]), len(erg[3]))))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["archiv", "lauf", "c1"])
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "ffltpr"))
    ap.add_argument("--neu", action="store_true", help="c1: rebuild stages that exist already")
    ap.add_argument("--c1", help="lauf: replacement c1 (e.g. ARBEIT/c1/stage1.bin)")
    ap.add_argument("--basis", help="base libc.a (default: the shipped one from the usr disk)")
    a = ap.parse_args(argv)
    import uspace as U
    try:
        return {"archiv": cmd_archiv, "lauf": cmd_lauf, "c1": cmd_c1}[a.cmd](a)
    except U.Fehlt as e:
        print("skipped: %s missing" % e)
        return SKIP


if __name__ == "__main__":
    sys.exit(main())
