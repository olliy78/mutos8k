"""Framework for the V7 additions (plan 45 section 7, doc/userspace/erg_e0.md).

  python3 -I tools/userspace/erg.py bau   NAME [--parallel N]   # cc -O -s -> work/bau/NAME.bin (plan 72 H3: MUTOS-plus on the host under m8krun, --host; MUTOS_GASTBAU=1: in the guest)
  python3 -I tools/userspace/erg.py bau   NAME... --hd        # MUTOS_SYSTEM=plus: one session on the hard disk (plan 67 H4)
  python3 -I tools/userspace/erg.py test  NAME                  # (build if needed), run test/befehle.sh in the guest, compare
  python3 -I tools/userspace/erg.py alles NAME...               # bau + test per program, result line B/T/N
  python3 -I tools/userspace/erg.py ablegen NAME...|--alle       # store work/bau/NAME.bin as the checked-in build fertig/
  python3 -I tools/userspace/erg.py stand                       # per program: checked-in build current / stale / missing

Checked-in builds (mutos-plus): userspace/ergaenzung/NAME/fertig/NAME.bin plus NAME.quelle with two lines: the sha256 of
the sources (quellhash()) and "werkzeug <sha256>" of the guest tool chain (werkzeug_hash(): every file of the usr disk
the guest build mounts -- cc, c0, c1, c2, cpp, as, ld, libc.a, include/ -- and bin/ar of the cmd disk).  bau/test/alles
use the checked-in binary instead of a guest build when both equal the current state; --neu forces the guest build.
lex/fertig/libl.a works the same way (libl_bauen).  Without the emulator the tool chain cannot be read: `stand` then
compares the sources only and says so.

Program directory: userspace/ergaenzung/NAME/ with NAME.c (or several *.c / *.h), erg.json
("gemeinsam": "NAME2" = take modules/headers also from that program folder; {"header": [...relative to original/unix-v7/usr/include], "dateien": [extra files of the folder without .c/.h suffix, optional], "werkzeuge": [helper programs for the test: ergaenzung program or bin/NAME of the cmd disk, optional], "flags": "-O -s", "quelle": "..."}) and test/
(befehle.sh, erwartet.txt, optional eingabe/*, herkunft.txt).  There is no original to compare with: the proof is
"builds" plus "output equals the expectation".  Exit: 0 ok, 1 difference / no build, 77 emulator or disk missing.

The guest has only the root and usr disks (no cmd disk): the test script may use sh, cat, ls, date, stty, sync
and the program under test (plan 45 E6: the test disk is mounted at /v7, program and helpers in /v7/bin, lib files
("lib": [...] in erg.json, see LIBDATEIEN) in /v7/lib, PATH=/v7/bin:/bin:/usr/bin).  erg.json "platte": true runs the test on the GIDE hard disk with the plus
kernel instead (test_platte(); floating point, more room).  Input files (test/eingabe/*) are copied to
/tmp (the cwd of the script) before the run.  Only the standard output of the script is compared; its standard
error is kept in work/test/NAME.stderr.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import difflib
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import uspace as U   # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))

V7INC = "original/unix-v7/usr/include/"
FRIST = 3_000_000_000     # emulator cycles per guest command
MNT = "/v7"               # plan 45 E6: the test disk (drive D) is mounted at /v7 with bin/ and lib/ (as the disks v7erg1/v7erg2)

# Files that live in /v7/lib on the disks (erg.json "lib": [names] says which ones a test needs).
# name -> path relative to userspace/ergaenzung/ | ("bin", program) = the built binary | "libl.a" is built by libl_bauen()
LIBDATEIEN = {
    "yaccpar": "yacc/yaccpar",          # V7 usr/lib/yaccpar, unchanged
    "ncform": "lex/ncform",             # V7 usr/lib/lex/ncform, unchanged
    "lib.b": "bc/lib.b",                # V7 usr/lib/lib.b (copy from original/hippe-v7/usr/lib/lib.b, not in original/unix-v7)
    "diffh": ("bin", "diffh"),
    "libl.a": None,
    "libc.a": ("fertig", "libc"),       # plan 71 A3 (v7erg5): the delivered library chain, tools/plus/libcbau.py
    "libm.a": ("fertig", "libm"),
    "c1": ("fertig", "c1"),
    "cpp": ("neubind", "cpp"),
    "math.h": ("plus", "userspace/libm/math.h"),
    "gkermit.gpl": "gkermit/COPYING",   # licence of bin/gkermit (GPL), goes with the binary (plan 65 L5)
    "calendar.sh": "calendar/calendar.sh",     # the command /usr/bin/calendar (plan 71 E1)
    "units": ("orig", "lib/units"),            # V7 data files, relative to original/unix-v7/usr/
    "eign": ("orig", "lib/eign"),
    "words": ("orig", "games/words"),
}
LIBL_QUELLEN = ("main.c", "yywrap.c", "yyless.c", "reject.c")      # V7 lex/lib (allprint.c only with LEXDEBUG)
LIBL_ORDNER = "original/unix-v7/usr/src/cmd/lex/lib/"


FERTIG = "fertig"         # checked-in builds: userspace/ergaenzung/NAME/fertig/


def pfad(name, *teile):
    return pfade.ort("userspace", "ergaenzung", name, *teile)


def konfig(name):
    if not os.path.isdir(pfad(name)):
        raise SystemExit("no program directory userspace/ergaenzung/%s" % name)
    p = pfad(name, "erg.json")
    k = json.load(open(p)) if os.path.isfile(p) else {}
    k.setdefault("header", [])
    k.setdefault("flags", "-O -s")
    return k


def quellen(name):
    """(text of NAME.c | {file.c: text} alphabetical = link order, headers {name: bytes})."""
    d = pfad(name)
    k = konfig(name)
    alle_c = sorted(f for f in os.listdir(d) if f.endswith(".c"))
    orte = ordner_von(name)
    # erg.json "module": the .c files that are compiled (link order as listed); other .c files of the folder are
    # #included by them (lpd: daemon.c, daemon0.c) and lie next to the sources like headers
    cs = k.get("module") or alle_c
    if not cs:
        raise SystemExit("%s: no .c file" % name)
    koepfe = {f: open(os.path.join(o, f), "rb").read() for o in reversed(orte) for f in os.listdir(o)
              if f.endswith(".h") or (o == d and f.endswith(".c") and f not in cs)}
    for f in konfig(name).get("dateien", []):     # extra files of the program dir that are no .c/.h (yacc: dextern, files; V7 make: defs)
        koepfe[f] = open(os.path.join(d, f), "rb").read()
    for h in konfig(name)["header"]:
        koepfe[os.path.basename(h)] = open(os.path.join(U.REPO, V7INC + h), "rb").read()
    if cs == [name + ".c"]:
        return open(os.path.join(d, cs[0]), encoding="latin-1").read(), koepfe
    return {f: open(_finden(orte, f), encoding="latin-1").read() for f in cs}, koepfe


def ordner_von(name):
    """Source folders of a program: its own, then the one named by erg.json "gemeinsam" (modules and headers shared by
    several programs, e.g. the uucp programs; module names of "module" are looked up in this order)."""
    g = konfig(name).get("gemeinsam")
    return [pfad(name)] + ([pfad(g)] if g else [])


def _finden(orte, f):
    for o in orte:
        if os.path.isfile(os.path.join(o, f)):
            return os.path.join(o, f)
    raise SystemExit("module %s not found in %s" % (f, orte))


def _hash(teile):
    """sha256 over [(label, bytes)] in the given order, as hex text."""
    import hashlib
    h = hashlib.sha256()
    for k, b in teile:
        h.update(k.encode() + b"\0" + str(len(b)).encode() + b"\0" + b)
    return h.hexdigest()


def quellhash(name):
    """Hash of every input of bau(NAME): .c/.h of the folder, erg.json "dateien", the V7 headers named in "header", the flags."""
    d = pfad(name)
    k = konfig(name)
    teile = [("flags", k["flags"].encode())]
    if k.get("module"):             # only when set: the hashes of programs without "module" stay as they were
        teile.append(("module", " ".join(k["module"]).encode()))
    for f in sorted(os.listdir(d)):
        if f.endswith((".c", ".h")) or f in k.get("dateien", []):
            teile.append((f, open(os.path.join(d, f), "rb").read()))
    if k.get("gemeinsam"):
        orte = ordner_von(name)
        for f in sorted(os.listdir(orte[1])):       # shared headers and the listed modules that come from there
            if f.endswith(".h") or (f in k.get("module", []) and not os.path.isfile(os.path.join(d, f))):
                teile.append((k["gemeinsam"] + "/" + f, open(os.path.join(orte[1], f), "rb").read()))
    for h in k["header"]:
        teile.append((V7INC + h, open(os.path.join(U.REPO, V7INC + h), "rb").read()))
    return _hash(teile)


_WERKZEUG = []


def werkzeug_hash():
    """Hash of the guest tool chain: all files of the usr disk of the guest build (k1520disktool get '*', .fileinfo
    left out: it holds times) and bin/ar of the cmd disk (libl.a).  Raises U.Fehlt without emulator/disk.  ~0.5 s, cached."""
    if _WERKZEUG:
        return _WERKZEUG[0]
    import shutil
    import subprocess
    import tempfile
    U.pruefe()
    sys.path.insert(0, os.path.join(U.REPO, "tools"))
    import emu
    tmp = tempfile.mkdtemp(prefix="erg_wz_")
    try:
        teile = []
        for platte, muster in (("usr", "*"), ("cmd", "bin/ar")):
            img = emu.mutos_disk(U.PLATTEN.get(platte, platte))
            ziel = os.path.join(tmp, platte)
            r = subprocess.run([emu.binary("k1520disktool"), "get", img, muster, "--to", ziel],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if r.returncode or not os.path.isdir(ziel):
                raise U.Fehlt("tool chain on %s (%s)" % (img, r.stdout.decode("latin-1").strip()))
            for wurzel, _, dateien in sorted(os.walk(ziel)):
                for f in sorted(dateien):
                    if not f.endswith(".fileinfo"):
                        p = os.path.join(wurzel, f)
                        teile.append((platte + ":" + os.path.relpath(p, ziel), open(p, "rb").read()))
        _WERKZEUG.append(_hash(teile))
        return _WERKZEUG[0]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _werkzeug_oder_none():
    try:
        return werkzeug_hash()
    except U.Fehlt:
        return None


def _quelle_text(soll, wz):
    return soll + "\n" + ("werkzeug %s\n" % wz if wz else "")


def libl_hash():
    """Hash of the inputs of libl.a: the V7 lex/lib sources and the ranlib that runs over the archive."""
    teile = [(f, open(os.path.join(U.REPO, LIBL_ORDNER + f), "rb").read()) for f in LIBL_QUELLEN]
    return _hash(teile + [("ranlib", quellhash("ranlib").encode())])


def _fertig_gueltig(datei, soll, wz=None):
    """True when the file and its .quelle exist, the recorded source hash equals `soll` and -- when `wz` is given --
    the recorded tool chain hash equals `wz` (a .quelle without tool chain line then counts as stale)."""
    q = datei + ".quelle" if datei.endswith(".a") else os.path.splitext(datei)[0] + ".quelle"
    if not (os.path.isfile(datei) and os.path.isfile(q)):
        return False
    z = open(q).read().split("\n")
    if z[0].strip() != soll:
        return False
    return wz is None or (len(z) > 1 and z[1].strip() == "werkzeug " + wz)


def fertig_stand(name, wz=None):
    """'aktuell' | 'veraltet' | 'fehlt' for the checked-in build of NAME (tool chain compared only when `wz` is given)."""
    fb = pfad(name, FERTIG, name + ".bin")
    if not os.path.isfile(fb):
        return "fehlt"
    return "aktuell" if _fertig_gueltig(fb, quellhash(name), wz) else "veraltet"


def bereitstellen(name, neu=False):
    """Path of a usable work/bau/NAME.bin: the checked-in build if current (copied there), else an existing
    work/bau build whose recorded hash is current, else a guest build.  neu=True always builds in the guest."""
    import shutil
    pb = pfad(name, "work", "bau", name + ".bin")
    soll = quellhash(name)
    if not neu:
        wz = werkzeug_hash()
        fb = pfad(name, FERTIG, name + ".bin")
        if _fertig_gueltig(fb, soll, wz):
            os.makedirs(os.path.dirname(pb), exist_ok=True)
            shutil.copyfile(fb, pb)
            shutil.copyfile(pfad(name, FERTIG, name + ".quelle"), pfad(name, "work", "bau", name + ".quelle"))
            return pb
        if _fertig_gueltig(pb, soll, wz):
            return pb
        if os.path.isfile(fb):
            print("%s: checked-in build is stale (sources or tool chain changed): guest build" % name)
    if not bau(name)[0]:
        raise SystemExit("%s: does not build" % name)
    return pb


def ablegen(name):
    """Copy work/bau/NAME.bin (built from the current sources) to fertig/ with its hash; lex also libl.a."""
    import shutil
    pb = pfad(name, "work", "bau", name + ".bin")
    soll = quellhash(name)
    wz = _werkzeug_oder_none()
    if not _fertig_gueltig(pb, soll, wz) or len(open(pfad(name, "work", "bau", name + ".quelle")).read().split()) < 3:
        raise SystemExit("%s: no build of the current sources and tool chain in work/bau (erg.py bau %s --neu)" % (name, name))
    os.makedirs(pfad(name, FERTIG), exist_ok=True)
    shutil.copyfile(pb, pfad(name, FERTIG, name + ".bin"))
    shutil.copyfile(pfad(name, "work", "bau", name + ".quelle"), pfad(name, FERTIG, name + ".quelle"))
    print("%s: stored fertig/%s.bin (%d B)" % (name, name, os.path.getsize(pb)))
    if name == "lex":
        lw = pfad("lex", "work", "libl", "libl.a")
        if not _fertig_gueltig(lw, libl_hash(), wz) or len(open(lw + ".quelle").read().split()) < 3:
            raise SystemExit("lex: no libl.a of the current sources and tool chain in work/libl (erg.py libl --neu)")
        shutil.copyfile(lw, pfad("lex", FERTIG, "libl.a"))
        shutil.copyfile(lw + ".quelle", pfad("lex", FERTIG, "libl.a.quelle"))
        print("lex: stored fertig/libl.a (%d B)" % os.path.getsize(lw))


def programme():
    """All program folders below userspace/ergaenzung (sorted)."""
    return [n for n in pfade.eintraege("userspace", "ergaenzung") if os.path.isfile(pfad(n, "erg.json"))]


def werkzeuge(name):
    """Helper programs the test needs (erg.json "werkzeuge": ["ar", ...]) -> {name: bytes}.
    A program of userspace/ergaenzung/ with a finished build wins (bc needs dc), else bin/NAME of the original
    cmd disk (ar, nm, ...; else etc/NAME: mkfs, clri) -- the guest of the test has only the root and usr disks."""
    r = {}
    for w in konfig(name).get("werkzeuge", []):
        if os.path.isdir(pfad(w)):
            r[w] = open(bereitstellen(w), "rb").read()
        else:               # bin/NAME of the cmd disk, else etc/NAME (mkfs, clri for the fsck test)
            try:
                r[w] = U.platte_holen("cmd", "bin/" + w, os.path.join(pfad(name), "work", "_werkzeug"))
            except U.Fehlt:
                r[w] = U.platte_holen("cmd", "etc/" + w, os.path.join(pfad(name), "work", "_werkzeug"))
    return r


def libl_bauen(neu=False):
    """Build /v7/lib/libl.a in the guest: cc -c of the V7 lex/lib sources, ar r, ranlib (both from the cmd disk /
    ergaenzung build).  Result userspace/ergaenzung/lex/work/libl/libl.a (cached)."""
    import shutil
    ziel = pfad("lex", "work", "libl", "libl.a")
    soll = libl_hash()
    wz = werkzeug_hash()
    if not neu:
        fb = pfad("lex", FERTIG, "libl.a")
        if _fertig_gueltig(fb, soll, wz):
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            shutil.copyfile(fb, ziel)
            shutil.copyfile(fb + ".quelle", ziel + ".quelle")
            return ziel
        if _fertig_gueltig(ziel, soll, wz):
            return ziel
    rl = bereitstellen("ranlib")
    q = {f: open(os.path.join(U.REPO, LIBL_ORDNER + f), "rb").read() for f in LIBL_QUELLEN}
    q["bin/ar"] = U.platte_holen("cmd", "bin/ar", pfad("lex", "work", "_werkzeug"))
    q["bin/ranlib"] = open(rl, "rb").read()
    befehle = ["cd /tmp;cc -c -O /v7/%s >/tmp/cc_%d.err 2>&1;cd /v7" % (f, i) for i, f in enumerate(LIBL_QUELLEN)]
    objs = " ".join(f[:-2] + ".o" for f in LIBL_QUELLEN)
    befehle.append("cd /tmp;PATH=/v7/bin:/bin:/usr/bin;export PATH;ar r libl.a %s >/tmp/ar.err 2>&1;ranlib libl.a >/tmp/rl.err 2>&1;cd /v7" % objs)
    rueck = ["libl.a", "ar.err", "rl.err"] + ["cc_%d.err" % i for i in range(len(LIBL_QUELLEN))]
    r = U.befehle_lauf(pfad("lex", "work", "libl"), q, befehle, rueck, frist=FRIST, ausgabe={},
                       ausfuehrbar=("bin/ar", "bin/ranlib"), mnt=MNT)
    for k in rueck[1:]:
        if (r.get(k) or b"").strip():
            print("libl.a %s: %s" % (k, r[k].decode("latin-1").strip()))
    if not r.get("libl.a"):
        raise SystemExit("libl.a not built")
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    with open(ziel, "wb") as f:
        f.write(r["libl.a"])
    with open(ziel + ".quelle", "w") as f:
        f.write(_quelle_text(soll, wz))
    return ziel


def libdatei(l):
    """Content of /v7/lib/<l>."""
    q = LIBDATEIEN[l]
    if isinstance(q, tuple) and q[0] == "orig":
        with open(os.path.join(U.REPO, "original/unix-v7/usr", q[1]), "rb") as f:
            return f.read()
    if isinstance(q, tuple) and q[0] != "bin":
        sys.path.insert(0, os.path.join(U.REPO, "tools", "plus"))
        if q[0] == "neubind":
            import neubind
            return neubind.lesen(q[1])
        if q[0] == "fertig":
            import libcbau
            return open(libcbau.fertig_pfad(q[1]), "rb").read()
        return open(pfade.ort(q[1], system="plus"), "rb").read()
    if l == "libl.a":
        return open(libl_bauen(), "rb").read()
    if isinstance(q, tuple):
        return open(bereitstellen(q[1]), "rb").read()
    return open(pfad(*q.split("/")), "rb").read()


def bau_vorbereiten(name):
    """-> (job for U.gast_bauen / U.hd_bauen, source hash, tool chain hash)."""
    if len(name) > 9:
        raise SystemExit("program name %r too long (at most 9 characters: NAME.err2 must fit 14)" % name)
    q, koepfe = quellen(name)
    return dict(name=name, text=q, kopf=koepfe, flags=konfig(name)["flags"]), quellhash(name), werkzeug_hash()


_PLUS_USR = []


def _plus_usr(ordner):
    """plan 71 A3: under mutos-plus the programs are built with the delivered libc.a and c1 (the hard disk image carries
    them already; on floppies they go onto a copy of the usr disk)."""
    if pfade.system() != "plus" or _PLUS_USR:
        return
    sys.path.insert(0, os.path.join(U.REPO, "tools", "plus"))
    import basisbau
    import libcbau
    os.makedirs(ordner, exist_ok=True)
    usr = os.path.join(ordner, "usr_plus.hfe")
    basisbau.usr_mit_c2(usr, None, libcbau.fertig_pfad("libc"), {"lib/c1": libcbau.fertig_pfad("c1")})
    basisbau.umleiten(usr)
    _PLUS_USR.append(usr)


def _libc_zeile():
    """third line of a .quelle under mutos-plus: the libc.a the program was linked with"""
    if pfade.system() != "plus":
        return ""
    sys.path.insert(0, os.path.join(U.REPO, "tools", "plus"))
    import neubind
    return "libc %s\n" % neubind.libc_summe()


def bau(name, parallel=4, hd=False):
    """Guest build; writes work/bau/NAME.bin and NAME.err.  Returns (ok, messages).  hd: on the hard disk (plan 67 H4)."""
    a, soll, wz = bau_vorbereiten(name)
    if not hd:
        _plus_usr(os.path.join(pfad(name, "work"), "usr"))
    erg = U.gast_bauen(os.path.join(pfad(name, "work"), "bau"), {name: a["text"]}, a["kopf"], flags=a["flags"], parallel=parallel, hd=hd)
    return bau_abschliessen(name, erg[name], soll, wz)


def bau_viele(namen):
    """All programs in one hard disk session (plan 67 H4). -> {name: (ok, messages)}"""
    U.hd_pruefen()
    U.pruefe()
    teile = [bau_vorbereiten(n) for n in namen]
    erg = U.hd_bauen(os.path.join(pfad(namen[0], "work"), "bau"), [t[0] for t in teile])
    return {n: bau_abschliessen(n, r, t[1], t[2]) for n, t, r in zip(namen, teile, erg)}


def bau_abschliessen(name, r, soll, wz):
    ar = pfad(name, "work")
    os.makedirs(os.path.join(ar, "bau"), exist_ok=True)
    pb = os.path.join(ar, "bau", name + ".bin")
    if os.path.exists(pb):
        os.remove(pb)
    pq = os.path.join(ar, "bau", name + ".quelle")
    if os.path.exists(pq):
        os.remove(pq)
    if r["bin"]:
        with open(pb, "wb") as f:
            f.write(r["bin"])
        with open(pq, "w") as f:      # hashes of the sources and tool chain this binary was built from (ablegen checks them)
            f.write(_quelle_text(soll, wz) + _libc_zeile())
    with open(os.path.join(ar, "bau", name + ".err"), "w") as f:
        f.write(r["err"])
    if r["err"].strip():
        print("%s: cc messages:\n%s" % (name, r["err"].strip()))
    return bool(r["bin"]), r["err"]


def test(name, neu=False):
    """Run test/befehle.sh in the guest.  0 equal, 1 difference, 2 no build."""
    import gast_as
    td = pfad(name, "test")
    for f in ("befehle.sh", "erwartet.txt"):
        if not os.path.isfile(os.path.join(td, f)):
            raise SystemExit("%s: test/%s missing" % (name, f))
    try:
        pb = bereitstellen(name, neu)
    except SystemExit as e:
        print(e)
        return 2
    wz = werkzeuge(name)
    if konfig(name).get("platte"):
        return test_platte(name, pb, wz)
    # guest layout (plan 45 E6): /v7/bin = program + helper tools, /v7/lib = lib files, /v7 = script and inputs
    q = {"bin/" + name: open(pb, "rb").read(), "befehle.sh": open(os.path.join(td, "befehle.sh"), "rb").read()}
    for w, b in wz.items():
        q["bin/" + w] = b
    libs = konfig(name).get("lib", [])
    for l in libs:
        q["lib/" + l] = libdatei(l)
    ein = os.path.join(td, "eingabe")
    eingaben = sorted(os.listdir(ein)) if os.path.isdir(ein) else []
    for f in eingaben:
        q["e_" + f[:12]] = open(os.path.join(ein, f), "rb").read()   # guest names are cut at 14 characters
    befehle = ["cat %s/e_%s >/tmp/%s;cd %s" % (MNT, f[:12], f, MNT) for f in eingaben]
    befehle.append("cd /tmp;PATH=%s/bin:/bin:/usr/bin sh %s/befehle.sh >/tmp/aus.txt 2>/tmp/aus.err;cd %s" % (MNT, MNT, MNT))
    ar = pfad(name, "work", "test")
    aus = {}
    r = gast_as.gast_befehle(ar, q, befehle, ["aus.txt", "aus.err"], frist=FRIST, ausgabe=aus, ausfuehrbar=tuple("bin/" + n for n in (name,) + tuple(wz)) + tuple("lib/" + l for l in libs if l == "diffh"), mnt=MNT)
    return _vergleichen(name, r, aus)


def test_platte(name, pb, wz):
    """plan 71 E1, erg.json "platte": true -- the test runs on the GIDE hard disk with the plus kernel (K1520_PLUS_KERNEL, else
    hdrun.BAUKERNEL): the kernel of the floppy set-up has no floating point emulation and its usr disk no room for test files.
    Same layout as on the floppies: /v7/bin, /v7/lib, script /v7/befehle.sh, inputs in /tmp; MUTOS-plus only."""
    U.hd_pruefen()
    U.pruefe()
    sys.path.insert(0, os.path.join(U.REPO, "tools", "plus"))
    import hdrun              # noqa: E402  (sets MUTOS_SYSTEM=plus on import: only after hd_pruefen)
    td = pfad(name, "test")
    q = {"v7/bin/" + name: open(pb, "rb").read(), "v7/befehle.sh": open(os.path.join(td, "befehle.sh"), "rb").read()}
    for w, b in wz.items():
        q["v7/bin/" + w] = b
    for l in konfig(name).get("lib", []):
        q["v7/lib/" + l] = libdatei(l)
    ein = os.path.join(td, "eingabe")
    befehle = []
    for i, f in enumerate(sorted(os.listdir(ein)) if os.path.isdir(ein) else []):
        q["tmp/e_%d" % i] = open(os.path.join(ein, f), "rb").read()
        befehle.append("cat /tmp/e_%d >/tmp/%s" % (i, f))
    # a status of the script does not end the session (hdrun stops at the first failing command): `;:`
    befehle.append("cd /tmp;PATH=/v7/bin:/bin:/usr/bin sh /v7/befehle.sh >aus.txt 2>aus.err;:")
    ar = pfad(name, "work", "test")
    aus = {}
    try:
        r = hdrun.lauf(os.path.join(ar, "platte"), q, befehle, ["aus.txt", "aus.err"],
                       kernel=os.environ.get("K1520_PLUS_KERNEL") or hdrun.BAUKERNEL,
                       ausfuehrbar=tuple(p for p in q if p.startswith("v7/bin/")), ausgabe=aus)
    except hdrun.Fehlt as e:
        raise U.Fehlt(str(e))
    os.remove(aus["bild"])
    return _vergleichen(name, r, aus)


def _vergleichen(name, r, aus):
    """compare aus.txt of a test run with test/erwartet.txt"""
    td, ar = pfad(name, "test"), pfad(name, "work", "test")
    os.makedirs(ar, exist_ok=True)
    ist = (r.get("aus.txt") or b"").decode("latin-1")
    with open(os.path.join(ar, name + ".ist"), "w") as f:
        f.write(ist)
    with open(os.path.join(ar, name + ".stderr"), "w") as f:
        f.write((r.get("aus.err") or b"").decode("latin-1"))
    soll = open(os.path.join(td, "erwartet.txt"), encoding="latin-1").read()
    ist = ist.replace("\r", "")     # a tty line discipline could add CR
    if ist == soll:
        print("%s: test equal (%d s wall clock)" % (name, aus.get("dauer", 0)))
        return 0
    print("".join(difflib.unified_diff(soll.splitlines(True), ist.splitlines(True), "erwartet.txt", "gast")))
    print("%s: test DIFFERS (see %s)" % (name, os.path.join(ar, name + ".ist")))
    return 1


def alles(namen, parallel=4, neu=False, hd=False):
    zeilen, rc = [], 0
    gebaut = {}
    if hd:          # build first, all in one session; the tests stay as they are (floppies)
        offen = [n for n in namen if neu or fertig_stand(n, werkzeug_hash()) != "aktuell"]
        gebaut = bau_viele(offen) if offen else {}
    for n in namen:
        if neu or fertig_stand(n, werkzeug_hash()) != "aktuell":
            ok, _err = gebaut[n] if hd else bau(n, parallel)
            if not ok:
                zeilen.append("%s: N (build failed)" % n)
                rc = 1
                continue
        t = test(n)
        zeilen.append("%s: %s" % (n, "B" if t == 0 else "T (test differs)"))
        rc = rc or t
    print("\n".join(zeilen))
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["bau", "test", "alles", "ablegen", "stand", "libl"])
    ap.add_argument("namen", nargs="*")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--neu", action="store_true", help="build in the guest even when the checked-in build is current")
    ap.add_argument("--alle", action="store_true", help="ablegen/stand: all program folders")
    ap.add_argument("--hd", action="store_true",
                    help="bau/alles (MUTOS_SYSTEM=plus only): build all named programs in one session on the GIDE hard disk (default: floppies)")
    ap.add_argument("--host", action="store_true",
                    help="build under m8krun on the host (the default for MUTOS-plus; MUTOS_GASTBAU=1 forces the guest); tests run in the guest")
    a = ap.parse_args(argv)
    U.HOST_ERZWUNGEN = a.host
    if a.hd and a.cmd not in ("bau", "alles"):
        ap.error("--hd goes with bau and alles only")
    namen = programme() if a.alle or (a.cmd == "stand" and not a.namen) else a.namen
    if not namen and a.cmd not in ("libl",):
        ap.error("no program named")
    if a.cmd == "stand":            # host only; the tool chain is compared when the emulator is there
        wz = _werkzeug_oder_none()
        if wz is None:
            print("(no emulator: tool chain not compared, sources only)")
        rc = 0
        for n in namen:
            st = fertig_stand(n, wz)
            print("%-10s %s" % (n, st))
            rc = rc or (st != "aktuell")
        return 1 if rc else 0
    if a.cmd == "ablegen":          # host only
        for n in namen:
            ablegen(n)
        return 0
    try:
        if a.hd:
            U.hd_pruefen()
        U.pruefe()
        if a.cmd == "libl":
            print(libl_bauen(a.neu))
            return 0
        if a.cmd == "bau" and a.hd:
            offen = [n for n in namen if a.neu or fertig_stand(n, werkzeug_hash()) != "aktuell"]
            for n in namen:
                if n not in offen:
                    print("%s: checked-in build is current: %s (--neu builds in the guest)" % (n, bereitstellen(n)))
            return 0 if not offen or all(ok for ok, _err in bau_viele(offen).values()) else 1
        if a.cmd == "bau":
            if not a.neu and fertig_stand(namen[0], werkzeug_hash()) == "aktuell":
                print("%s: checked-in build is current: %s (--neu builds in the guest)" % (namen[0], bereitstellen(namen[0])))
                return 0
            return 0 if bau(namen[0], a.parallel)[0] else 1
        if a.cmd == "test":
            return test(namen[0], a.neu)
        return alles(namen, a.parallel, a.neu, a.hd)
    except U.Fehlt as e:
        print("skipped: %s missing" % e, file=sys.stderr)
        return U.SKIP


if __name__ == "__main__":
    sys.exit(main())
