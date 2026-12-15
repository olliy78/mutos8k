#!/usr/bin/env python3
"""Plan 53 B2: differential smoke probes ("Laufproben") of the user-space programs, run in the guest.

  laufprobe.py soll    [NAME ...] [--arbeit DIR]             record tests/laufprobe/NAME/soll.txt with the ORIGINAL binaries
                                                             (two runs, written only when both are identical)
  laufprobe.py pruefen [NAME ...] [--bin DIR] [--arbeit DIR] run the probes with the candidates DIR/NAME (or DIR/NAME.bin) and compare
                                                             with soll.txt; without --bin the originals are the candidates
  laufprobe.py liste                                         the catalogue (host)

Exit 0 = all equal, 1 = a difference / hang / missing candidate, 77 = emulator or disks missing.
See doc/plus/laufprobe.md.

Guest layout (drive D at /v7): bin/NAME = binary under test, h/ = helpers (always the originals), t/NAME.sh = probe,
in/ = fixed inputs (mtime 1987).  t/run.sh runs one probe in the empty folder /tmp/w_NAME with $P = the binary; its
stdout and stderr go to /tmp/NAME.aus, the last line is END.  A missing END line means hang or crash of the shell
(all later probes of the same session are then red too).  Each session also has a wall-clock limit.
"""
import argparse
import concurrent.futures
import difflib
import os
import re
import shutil
import signal
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import uspace as U   # noqa: E402

PROBEN = os.path.join(WURZEL, "tests", "laufprobe")
MNT = "/v7"
END = "PROBE-ENDE"
FRIST = 2_000_000_000      # emulator cycles per probe (cc in the adb probe, nroff)
JE_SITZUNG = 10            # probes per boot
PLATZ = 440                # blocks for /v7 files: the probe disk has 478 free (measured), less directories and a margin
SITZUNG_ANFANG = ("adb",)  # always first in a fresh session: adb $r appends "symbol+offset" to r0/r4/r5 once the process number exceeds the address of _environ
SITZUNG_S = 900            # wall-clock limit of one session in seconds (a normal one needs a few minutes)

# program -> (disk, path of the original, normalisations of its output)
KATALOG = {
    "chmod": ("cmd", "bin/chmod", ("lszeit",)),
    "kill": ("cmd", "bin/kill", ("pid",)),
    "ln": ("cmd", "bin/ln", ("lszeit",)),
    "wc": ("cmd", "bin/wc", ()),
    "size": ("cmd", "bin/size", ()),
    "pwd": ("cmd", "bin/pwd", ()),
    "mknod": ("cmd", "etc/mknod", ("lszeit",)),
    "who": ("cmd", "bin/who", ("zeit",)),
    "mv": ("cmd", "bin/mv", ("lszeit",)),
    "nm": ("cmd", "bin/nm", ()),
    "strip": ("cmd", "bin/strip", ("lszeit",)),
    "chown": ("cmd", "bin/chown", ("lszeit",)),
    "pr": ("cmd", "bin/pr", ()),
    "ar": ("cmd", "bin/ar", ()),
    "od": ("cmd", "bin/od", ()),
    "cp": ("cmd", "bin/cp", ("lszeit",)),
    "sync": ("root", "bin/sync", ()),
    "cat": ("cmd", "bin/cat", ("lszeit",)),
    "echo": ("cmd", "bin/echo", ()),
    "ls": ("cmd", "bin/ls", ("lszeit", "inode")),
    "cmp": ("cmd", "bin/cmp", ()),
    "dd": ("cmd", "bin/dd", ()),
    "hex": ("cmd", "bin/hex", ()),
    "mkdir": ("cmd", "bin/mkdir", ("lszeit",)),
    "rm": ("cmd", "bin/rm", ()),
    "rmdir": ("cmd", "bin/rmdir", ()),
    "ed": ("cmd", "bin/ed", ("lszeit",)),
    "sh": ("root", "bin/sh", ("pid",)),
    "tar": ("bin", "tar", ("lszeit",)),
    "mt": ("bin", "mt", ("lszeit",)),
    "mkfs": ("cmd", "etc/mkfs", ("lszeit",)),
    "icheck": ("cmd", "etc/icheck", ()),
    "dcheck": ("cmd", "etc/dcheck", ()),
    "ncheck": ("cmd", "etc/ncheck", ()),
    "clri": ("cmd", "etc/clri", ()),
    "df": ("cmd", "bin/df", ()),
    "convert": ("cmd", "bin/convert", ()),
    "mount": ("root", "etc/mount", ()),
    "umount": ("root", "etc/umount", ()),
    "nroff": ("nroff", "bin/nroff", ()),
    "adb": ("bin", "adb", ("pid", "pidreg")),
    "passwd": ("cmd", "bin/passwd", ("hash", "uhr")),
    "stty": ("root", "bin/stty", ()),       # changes the console and restores it
    "date": ("root", "bin/date", ("uhr",)),      # last: sets the guest clock
}
# helpers in /v7/h (originals; cat, ls are also on the root disk but must not depend on PATH)
HELFER = {"cat": ("cmd", "bin/cat"), "ls": ("cmd", "bin/ls"), "echo": ("cmd", "bin/echo"), "od": ("cmd", "bin/od"),
          "cmp": ("cmd", "bin/cmp"), "cp": ("cmd", "bin/cp"), "rm": ("cmd", "bin/rm"), "mkdir": ("cmd", "bin/mkdir"),
          "rmdir": ("cmd", "bin/rmdir"), "ar": ("cmd", "bin/ar"), "nm": ("cmd", "bin/nm"), "kill": ("cmd", "bin/kill"),
          "ln": ("cmd", "bin/ln"), "dd": ("cmd", "bin/dd"), "chmod": ("cmd", "bin/chmod"), "stty": ("root", "bin/stty"),
          "mkfs": ("cmd", "etc/mkfs"), "icheck": ("cmd", "etc/icheck"), "dcheck": ("cmd", "etc/dcheck"),
          "ncheck": ("cmd", "etc/ncheck"), "clri": ("cmd", "etc/clri"), "mount": ("root", "etc/mount"),
          "umount": ("root", "etc/umount"), "pwd": ("cmd", "bin/pwd")}
# program files used as input (besides tests/laufprobe/eingabe/)
EINGABE_PLATTE = {"echo": ("cmd", "bin/echo"), "wcbin": ("cmd", "bin/wc"),
                  # nroff: terminal tables and the -ms macros, not on the usr disk of a running system
                  "tab1152": ("nroff", "lib/term/tab1152"), "tmac.s": ("nroff", "lib/tmac/tmac.s"),
                  "tmac.scover": ("nroff", "lib/tmac/tmac.scover"), "tmac.sdisp": ("nroff", "lib/tmac/tmac.sdisp"),
                  "tmac.silrefs": ("nroff", "lib/tmac/tmac.silrefs"), "tmac.skeep": ("nroff", "lib/tmac/tmac.skeep")}

RUN_SH = """PATH=/v7/h:/bin:/usr/bin
export PATH
mkdir /tmp/w_$1
cd /tmp/w_$1
P=/v7/bin/$1
export P
sh /v7/t/$1.sh >/tmp/$1.aus 2>&1
echo %s >>/tmp/$1.aus
rm -f /tmp/w_$1/*
""" % END

_MON = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
NORM = {
    # date column of ls -l: "Jan  1 00:00" or "Jan  1  1987"
    # password hash: the salt comes from the clock and the process number
    "hash": [(r"(?m)^(\w+):[./0-9A-Za-z]{13}:", r"\1:<HASH>:")],
    # ls -i: inode numbers depend on the files of the session
    "inode": [(r"(?m)^ *\d+(?= /v7/in/)", "<INO>")],
    # adb $r after abort(): r0, r4, r5 hold the process number of the crashed program
    "pidreg": [(r"(?m)^(r[045]\t+)#[0-9a-f]+", r"\1<PID>")],
    "lszeit": [(_MON + r" [ \d]\d (?:\d\d:\d\d| \d{4})", "<ZEIT>")],
    # who: login time of the real /etc/utmp (user root on console); the fixed input utmp has other names and stays as it is
    "zeit": [(r"(?m)(?<=^root     console )" + _MON + r" [ \d]\d \d\d:\d\d", "<ZEIT>")],
    # date: the running host clock of the emulator (year 20xx) as a whole; after the probe has set the clock (19xx) only the seconds run on
    "uhr": [(r"(?:Sun|Mon|Tue|Wed|Thu|Fri|Sat) " + _MON + r" [ \d]\d \d\d:\d\d:\d\d(?: [A-Z]{3})? 20\d\d", "<DATUM>"),
            (r"(\d\d:\d\d):\d\d", r"\1:SS")],
    # kill: process numbers in the messages of the shell about the killed child
    "pid": [(r"\d+(?= (?:Terminated|Killed|IOT trap))", "<PID>")],
}


def normalisieren(name, text):
    """Normalise only times and process numbers, per program (KATALOG)."""
    text = text.replace("\r", "")
    for art in KATALOG[name][2]:
        for muster, ersatz in NORM[art]:
            text = re.sub(muster, ersatz, text)
    return text


def pfad(name, *teile):
    return os.path.join(PROBEN, name, *teile)


def soll_lesen(name):
    with open(pfad(name, "soll.txt"), encoding="latin-1", newline="") as f:
        return f.read()


class Zeit(Exception):
    pass


def _alarm(signum, frame):
    raise Zeit()


def originale(namen, ziel):
    return {n: U.platte_holen(KATALOG[n][0], KATALOG[n][1], os.path.join(ziel, KATALOG[n][0])) for n in namen}


def kandidaten(verzeichnis, namen):
    """{name: bytes} of DIR/NAME or DIR/NAME.bin; names without a file are left out."""
    r = {}
    for n in namen:
        for f in (os.path.join(verzeichnis, n), os.path.join(verzeichnis, n + ".bin")):
            if os.path.isfile(f):
                with open(f, "rb") as h:
                    r[n] = h.read()
                break
    return r


_HOLEN = {}


def _holen(platte, p, wz):
    """Original file from a finished disk, once per process (einteilen asks for the same helpers many times)."""
    if (platte, p) not in _HOLEN:
        _HOLEN[platte, p] = U.platte_holen(platte, p, os.path.join(wz, platte))
    return _HOLEN[platte, p]


def dateien(namen, binaer, wz):
    """Files of one session for drive D: ({path: bytes}, executable paths)."""
    q = {"t/run.sh": RUN_SH.encode()}
    ausf = []
    text = ""
    for n in namen:
        q["bin/" + n] = binaer[n]
        with open(pfad(n, "befehle.sh"), "rb") as f:
            q["t/%s.sh" % n] = f.read()
        text += q["t/%s.sh" % n].decode("ascii")
        ausf.append("bin/" + n)
    # the source diskette is small: only the helpers and inputs the scripts of this session name (run.sh needs mkdir, rm)
    for h, (platte, p) in HELFER.items():
        if h in ("mkdir", "rm") or re.search(r"(?<![\w.-])%s(?![\w.-])" % h, text):
            q["h/" + h] = _holen(platte, p, wz)
            ausf.append("h/" + h)
    ein = os.path.join(PROBEN, "eingabe")
    for f in sorted(os.listdir(ein)):
        if not f.endswith(".fileinfo") and (f == "a.txt" or "/v7/in/" + f in text):     # a.txt: /v7/in must exist
            with open(os.path.join(ein, f), "rb") as h:
                q["in/" + f] = h.read()
            ausf.append("in/" + f)
    for f, (platte, p) in EINGABE_PLATTE.items():
        if "/v7/in/" + f in text or (f.startswith("tmac.") and "/v7/in/tmac." in text):
            q["in/" + f] = _holen(platte, p, wz)
            ausf.append("in/" + f)
    return q, ausf


def bloecke(q):
    """Blocks the files take on the probe disk: data blocks plus one indirect block per 256 beyond the 10 direct ones."""
    n = 0
    for b in q.values():
        d = (len(b) + 511) // 512
        n += d + (0 if d <= 10 else (d - 10 + 255) // 256)
    return n


def sitzung(namen, binaer, arbeit, grenze=SITZUNG_S):
    """One boot, the probes of `namen` one after the other.  Returns {name: normalised output or None (no output)}."""
    import gast_as
    q, ausf = dateien(namen, binaer, os.path.join(arbeit, "_platten"))
    befehle = ["sh /v7/t/run.sh %s" % n for n in namen]
    r = {}
    ausgabe = {}
    alt = signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(grenze)
    try:                    # subprocess.run kills the emulator when the alarm raises inside it
        r = gast_as.gast_befehle(arbeit, q, befehle, ["%s.aus" % n for n in namen], frist=FRIST, ausfuehrbar=tuple(ausf),
                                 mnt=MNT, ausgabe=ausgabe, tmp_inodes=400)
    except Zeit:
        print("session %s: wall-clock limit of %d s exceeded" % (" ".join(namen), grenze), flush=True)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, alt)
    if ausgabe:
        print("session %s: %d s" % (" ".join(namen), ausgabe["dauer"]), flush=True)
    erg = {}
    for n in namen:
        b = r.get("%s.aus" % n)
        erg[n] = None if b is None else normalisieren(n, b.decode("latin-1"))
    return erg


def laufen(namen, binaer, arbeit, je=JE_SITZUNG, parallel=2):
    """All probes, `je` per session, up to `parallel` processes (the alarm needs a main thread per process)."""
    teile = einteilen(namen, binaer, os.path.join(arbeit, "_platten"), je)
    erg = {}
    if parallel < 2 or len(teile) < 2:
        for i, t in enumerate(teile):
            erg.update(_sicher(t, binaer, os.path.join(arbeit, "s%d" % i)))
        return erg
    with concurrent.futures.ProcessPoolExecutor(parallel) as ex:
        auftraege = [(t, ex.submit(sitzung, t, binaer, os.path.join(arbeit, "s%d" % i))) for i, t in enumerate(teile)]
        for t, a in auftraege:
            try:
                erg.update(a.result())
            except Exception as e:      # one broken session (disk full, emulator error) must not hide the others
                print("session %s: %s" % (" ".join(t), e), flush=True)
                erg.update({n: None for n in t})
    return erg


def _sicher(t, binaer, arbeit):
    try:
        return sitzung(t, binaer, arbeit)
    except Exception as e:
        print("session %s: %s" % (" ".join(t), e), flush=True)
        return {n: None for n in t}


def einteilen(namen, binaer, wz, je=JE_SITZUNG, platz=PLATZ):
    """Split the probes (order kept) into sessions of at most `je` probes whose files fit on the probe disk."""
    teile, akt = [], []
    for n in namen:
        if akt and (n in SITZUNG_ANFANG or len(akt) >= je or bloecke(dateien(akt + [n], binaer, wz)[0]) > platz):
            teile.append(akt)
            akt = []
        akt.append(n)
    if akt:
        teile.append(akt)
    return teile


def cmd_soll(a, namen, arbeit):
    orig = originale(namen, os.path.join(arbeit, "orig"))
    eins = laufen(namen, orig, os.path.join(arbeit, "lauf1"), a.je, a.parallel)
    zwei = laufen(namen, orig, os.path.join(arbeit, "lauf2"), a.je, a.parallel)
    fehler = 0
    for n in namen:
        x, y = eins[n], zwei[n]
        if x is None or y is None or not x.endswith(END + "\n") or not y.endswith(END + "\n"):
            print("RESULT %s FAIL no complete output (hang?)" % n)
        elif x != y:
            print("RESULT %s FAIL the two runs differ" % n)
            sys.stdout.writelines(difflib.unified_diff(x.splitlines(True), y.splitlines(True), "lauf1", "lauf2"))
        else:
            with open(pfad(n, "soll.txt"), "w", encoding="latin-1", newline="") as f:
                f.write(x)
            print("RESULT %s ok recorded (%d lines, two runs equal)" % (n, x.count("\n")))
            continue
        fehler += 1
    print("LAST soll: %d ok, %d FAIL" % (len(namen) - fehler, fehler))
    return 1 if fehler else 0


def cmd_pruefen(a, namen, arbeit):
    ohne = [n for n in namen if not os.path.isfile(pfad(n, "soll.txt"))]
    if ohne:
        print("no soll.txt: %s" % " ".join(ohne))
        return 1
    binaer = kandidaten(a.bin, namen) if a.bin else originale(namen, os.path.join(arbeit, "orig"))
    da = [n for n in namen if n in binaer]
    erg = laufen(da, binaer, os.path.join(arbeit, "pruefen"), a.je, a.parallel) if da else {}
    fehler = 0
    for n in namen:
        if n not in binaer:
            print("RESULT %s FAIL no candidate in %s" % (n, a.bin))
        elif erg[n] is None:
            print("RESULT %s FAIL no output (hang)" % n)
        elif erg[n] != soll_lesen(n):
            print("RESULT %s FAIL output differs" % n)
            sys.stdout.writelines(difflib.unified_diff(soll_lesen(n).splitlines(True), erg[n].splitlines(True), "soll", "candidate"))
        else:
            print("RESULT %s ok" % n)
            continue
        fehler += 1
    print("LAST pruefen: %d ok, %d FAIL" % (len(namen) - fehler, fehler))
    return 1 if fehler else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("soll", "pruefen", "liste"))
    ap.add_argument("namen", nargs="*")
    ap.add_argument("--bin", help="folder with the candidates NAME or NAME.bin")
    ap.add_argument("--arbeit", help="work folder (default: a temporary one, removed afterwards)")
    ap.add_argument("--je", type=int, default=JE_SITZUNG, help="probes per guest session")
    ap.add_argument("--parallel", type=int, default=2, help="sessions side by side")
    a = ap.parse_args(argv)
    unbekannt = [n for n in a.namen if n not in KATALOG]
    if unbekannt:
        ap.error("unknown probe: %s" % " ".join(unbekannt))
    namen = [n for n in KATALOG if not a.namen or n in a.namen]     # catalogue order: date last
    if a.cmd == "liste":
        for n in namen:
            print("%-6s %-4s %-10s %s" % ((n,) + KATALOG[n][:2] + (",".join(KATALOG[n][2]),)))
        return 0
    if a.bin and not os.path.isdir(a.bin):
        ap.error("--bin: no folder %s" % a.bin)
    import gast_as
    arbeit = os.path.abspath(a.arbeit) if a.arbeit else tempfile.mkdtemp(prefix="laufprobe_")
    try:
        U.pruefe()
        gast_as.pruefe_hilfsmittel()
        os.makedirs(arbeit, exist_ok=True)
        return (cmd_soll if a.cmd == "soll" else cmd_pruefen)(a, namen, arbeit)
    except (U.Fehlt, gast_as.Fehlt) as e:
        print("skipped: missing %s" % e, file=sys.stderr)
        return U.SKIP
    finally:
        if not a.arbeit:
            shutil.rmtree(arbeit, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
