#!/usr/bin/env python3
"""Plan 67 H1: a guest run on the GIDE hard disk (counterpart of tools/plus/gastlauf.lauf, which works with floppies).

lauf() puts host files into a freshly built disk image (tools/disks/bau_wurzel_platte.py: the MUTOS root on unit 4, /usr2 on
unit 5), boots `kernel` over CP/A with M8KBOOT, runs the shell commands and reads the results back from /tmp of the image.
The commands run in one shell script on the hard disk: the first command with an exit status != 0 ends it.  A failed command,
a guest that does not reach the end of the script (hang, panic, syntax error) or a run over the time limit raises HdRunError;
there is no silent failure.  The image of the emulator project is only read.

  python3 -I tools/plus/hdrun.py DIR [--kernel F]        the acceptance probe (as gastlauf.probe)

Exit 77 without the emulator or the CP/M tool chain.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
os.environ["MUTOS_SYSTEM"] = "plus"
import pfade  # noqa: E402
import argparse
import hashlib
import re
import shlex
import shutil
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "disks"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import bau_wurzel_platte as BAU  # noqa: E402
import cpa  # noqa: E402
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402
import gast_as  # noqa: E402
import hdfs  # noqa: E402

WURZEL = os.path.dirname(os.path.dirname(HIER))
BAUKERNEL = os.path.join(WURZEL, "mutos-plus", "disks", "gebaut", "mutos_1216.plus-p11")   # last merged EM256 kernel (plan 67 sec. 4)
HZ = 2457600                        # emulator cycles per second (c-cyc of k1520dbg)
END = "HDRUN-END"
CAP = 40_000_000_000                # cycles the script may take
PATH = "PATH=/bin:/usr/bin:."
Fehlt = gast_as.Fehlt


class HdRunError(RuntimeError):
    pass


def programm_cache(arbeit):
    """-> folder with the programs the disk image needs (date, ncheck, mkfs; built in the guest, minutes).  Default: a cache that
    all runs share, below mutos-plus/arbeit, named after their sources (a changed source gets a new folder)."""
    h = hashlib.sha256()
    for name in sorted(BAU.NEU):
        ordner = pfade.pfad("userspace", name)
        for n in sorted(os.listdir(ordner)):
            datei = os.path.join(ordner, n)
            if os.path.isfile(datei):
                with open(datei, "rb") as f:
                    inhalt = f.read()
                h.update(("%s/%s %d\n" % (name, n, len(inhalt))).encode() + inhalt)
    cache = os.path.join(WURZEL, "mutos-plus", "arbeit", "hdrun", "programme-" + h.hexdigest()[:12])
    fertig = [os.path.join(cache, n + ".bin") for n in BAU.NEU]
    if not all(os.path.isfile(x) for x in fertig):
        eigen = os.path.join(arbeit, "programme")          # build apart, move in whole: parallel runs share the cache
        os.makedirs(eigen, exist_ok=True)
        aus = BAU.programme(eigen)          # checked-in programs (pipeline.FERTIG: ps, pstat) leave no file in `eigen`
        os.makedirs(cache, exist_ok=True)
        for name, x in zip(BAU.NEU, fertig):
            datei = os.path.join(eigen, os.path.basename(x))
            if os.path.isfile(datei):
                shutil.copyfile(datei, x + ".%d" % os.getpid())
            else:
                with open(x + ".%d" % os.getpid(), "wb") as f:
                    f.write(aus[name])
            os.replace(x + ".%d" % os.getpid(), x)
    return cache


def befehlszeile(em, platte, boot, dbg):
    """k1520dbg command of emulate(); env MUTOS_EMOPT = more emulator options (as in cpa_lauf), e.g. "--em-mhz 8"."""
    return ([emu.binary("k1520dbg"), "--em", em or "em256"] + shlex.split(os.environ.get("MUTOS_EMOPT", "")) +
            ["--rw", "--laderom", "ul4", "--gide=0xD0", "--gide-image", platte,
             "--laufwerke", cpa_disk.LAUFWERKE] + ([boot] if boot else []) + ["-x", dbg])


def emulate(arbeit, zeilen, platte, boot=None, wanduhr=None, name="lauf", em=None):
    """Run the debugger lines (+ `q`) with the image `platte` (WRITTEN by the guest) and the boot floppy `boot` (None: cold start
    from the hard disk).  The run ends at the first `gscreen` whose cap runs out.  -> (log, None or the watchdog record)."""
    dbg = os.path.join(arbeit, name + ".dbg")
    with open(dbg, "w") as f:
        f.write("\n".join(list(zeilen) + ["q"]) + "\n")
    log = os.path.join(arbeit, name + ".log")
    cmd = befehlszeile(em, platte, boot, dbg)
    with open(log, "w") as lf:
        h = cpa_lauf.lauf_ueberwacht(cmd, lf, log, wanduhr)
    with open(log, errors="replace") as f:
        return f.read(), h


def boot_disk(arbeit, kernel):
    """Boot floppy (CP/A, M8KBOOT, MUTOS.SYS = the file `kernel`); root unit 4 on F:, /usr2 on G:, no operator mask."""
    with open(os.path.join(cpa_disk.CPA, "m8kboot.com"), "rb") as f:
        com = f.read()
    return cpa_disk.bootdiskette(arbeit, kernel=kernel, com=BAU.start_com(com, "F", "G"))


def skript(befehle):
    """The guest script /h/run for the shell commands: stop at the first failure, /h/fail = its number, /h/ok = all done."""
    z = [PATH, "export PATH", "cd /tmp"]
    for i, b in enumerate(befehle, 1):
        if "\n" in b:
            raise ValueError("one command per entry: %r" % b)
        z.append("%s || { echo %d >/h/fail; exit 1; }" % (b, i))
    z.append("echo ok >/h/ok")
    return "\n".join(z) + "\n"


def _lies(fs, baum, pfad):
    nr = baum.get(pfad)
    return fs.data(nr) if nr else None


def auswerten(fs, befehle, rueck, schirm, haenger=None):
    """Results of the finished run from the file system of unit 4.  -> {name: bytes|None}; raises HdRunError."""
    baum = fs.walk()
    erg = {n: _lies(fs, baum, "/tmp/" + n) for n in rueck}
    fehl = _lies(fs, baum, "/h/fail")
    ende = "".join("\n--- /tmp/%s:\n%s" % (n, t.decode("latin-1")[-1500:]) for n, t in erg.items() if t and n.endswith(".log"))
    if fehl:
        n = int(fehl.split()[0])
        raise HdRunError("guest command %d failed: %s%s\n--- screen:\n%s" % (n, befehle[n - 1], ende, schirm))
    if haenger or _lies(fs, baum, "/h/ok") is None:
        warum = "" if not haenger else " (%s, waiting for %r)" % (haenger["grund"], haenger["muster"])
        raise HdRunError("guest did not finish the commands%s%s\n--- screen:\n%s" % (warum, ende, schirm))
    return erg


def lauf(arbeit, dateien, befehle, rueck, kernel=BAUKERNEL, ausfuehrbar=(), programme=None, frist=CAP, wanduhr=14400,
         ausgabe=None, em=None):
    """dateien: {guest path without leading "/": bytes|str} (mode 0644, in `ausfuehrbar` 0755; mtime 1987; directories are made).
    befehle: shell commands, run in /tmp with PATH=/bin:/usr/bin:.  rueck: names to fetch from /tmp -> {name: bytes|None}.
    programme: cache folder of the changed programs of the image (date, ncheck, mkfs; default $G5_PROGRAMME, else
    programm_cache()); False: keep the originals, nothing is built first.
    em: emulator board (default em256; plan 61: an EM1024 kernel needs em1024+mapper).
    ausgabe: dict that gets dauer (s wall clock of the emulator), takte (machine cycles), log, bild, prep (s: image and boot disk)."""
    gast_as.pruefe_hilfsmittel()
    if emu.fehlt() or cpa.fehlt(werkzeug=True):
        raise Fehlt("emulator or CP/M tool chain missing")
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    if not os.path.isfile(kernel):
        raise Fehlt("build kernel %s missing" % kernel)
    t0 = time.time()
    zusatz = {p: (d if isinstance(d, bytes) else d.encode("latin-1"), 0o755 if p in ausfuehrbar else 0o644)
              for p, d in dateien.items()}
    zusatz["h/run"] = (skript(befehle).encode("latin-1"), 0o644)
    zusatz["h/end"] = ((END + "\n").encode("ascii"), 0o644)
    bild = os.path.join(arbeit, "platte.img.gz")
    ordner = None if programme is False else programme or os.environ.get("G5_PROGRAMME") or programm_cache(arbeit)
    BAU.bauen(bild, ordner, zusatz=zusatz, ausgabe=lambda *a: None)
    boot = boot_disk(arbeit, kernel)
    zeilen = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "login:" 1800000000', "g 10000000", "keys root\\r",
              "g 200000000", "keys sh\\s/h/run;sync;sync;cat\\s/h/end\\r", 'gscreen "%s" %d' % (END, frist), "g 100000000",
              "screen"]
    t1 = time.time()
    log, haenger = emulate(arbeit, zeilen, bild, boot, wanduhr, em=em)
    if ausgabe is not None:
        takte = re.findall(r"c-cyc=(\d+)", log)
        ausgabe.update(prep=t1 - t0, dauer=time.time() - t1, takte=int(takte[-1]) if takte else 0,
                       log=os.path.join(arbeit, "lauf.log"), bild=bild)
    return auswerten(hdfs.FS(bild, 1), befehle, rueck, cpa.schirm(log), haenger)


def probe(arbeit, kernel=BAUKERNEL):
    """Acceptance run of plan 67 H1: files in, commands, results out."""
    ausg = {}
    erg = lauf(arbeit, {"mnt/a.txt": "AAA\n", "mnt/sub/b.txt": "BBB\n"},
               ["cat /mnt/a.txt >a", "cat /mnt/sub/b.txt >b", "ls /mnt >l"], ["a", "b", "l"], kernel=kernel, ausgabe=ausg)
    print("run time %.0f s (+ %.0f s preparation), log %s" % (ausg["dauer"], ausg["prep"], ausg["log"]))
    for n, v in erg.items():
        print("---", n, repr(v))
    namen = (erg["l"] or b"").decode("latin-1").split()
    ok = erg["a"] == b"AAA\n" and erg["b"] == b"BBB\n" and "a.txt" in namen and "sub" in namen
    print("ABNAHME", "ja" if ok else "NEIN")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("arbeit")
    ap.add_argument("--kernel", default=BAUKERNEL)
    a = ap.parse_args(argv)
    try:
        return probe(a.arbeit, a.kernel)
    except Fehlt as e:
        print("skip: missing", e)
        return 77
    except (HdRunError, BAU.Fehler) as e:
        print("FAILED:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
