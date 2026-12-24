"""Gast-`as` aus dem Host heraus fahren (AP K4, Entwurf 41).

Baut aus Quelltexten eine Quelldiskette (mutos8k_26x128_mfm), startet MUTOS im Emulator (k1520dbg, Stapelskript),
laesst im Gast `as <teil>.s` laufen und holt je Teil den Bildschirmtext des `as` (<teil>.err) und das Objekt
(<teil>.o, vom `as` als `asm.out` geschrieben) zurueck.

Aufruf als Modul (`python3 -I`), siehe rundlauf_gast.py.  Alles Erzeugte liegt im Arbeitsordner; die Plattenabbilder
sind KOPIEN (der Lauf schreibt: --rw).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import shutil
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
import emu  # noqa: E402  (tools/emu.py)

WURZEL = emu.repo()
DISKS = pfade.ort("disks", "gebaut")      # fallback: emu.mutos_disk()


def disk(name):
    """Finished guest disk (disks/gebaut, else the emulator's disks/a5120_16_MUTOS)."""
    # W9a hook: MUTOS_USR_DISK / MUTOS_CMD_DISK / MUTOS_ROOT_DISK replace the usr / cmd / root disk by a copy with the guest-built tool chain
    # (tools/userspace/w9.py); unset = unchanged behaviour.  The copies are read only here (callers copy before mounting).
    for var, orig in (("MUTOS_USR_DISK", "a5120_mutos8000_usr_mfm.hfe"), ("MUTOS_CMD_DISK", "a5120_mutos8000_cmd_mfm.hfe"),
                      ("MUTOS_ROOT_DISK", "a5120_mutos8000_root_mfm.hfe"),     # W9b: root disk
                      ("MUTOS_BOOT_DISK", "a5120_mutos8000_boot_udos_k5601.hfe")):     # W9d: our own boot disk (guest-built kernel)
        if name == orig and os.environ.get(var):
            return os.path.abspath(os.environ[var])
    return emu.mutos_disk(name)


def disktool():
    return emu.binary("k1520disktool")

PLATTEN = {
    "boot.hfe": "a5120_mutos8000_boot_udos_k5601.hfe",
    "usr.hfe": "a5120_mutos8000_usr_mfm.hfe",
    "root.hfe": "a5120_mutos8000_root_mfm.hfe",
}


class Fehlt(Exception):
    """Ein Hilfsmittel ist nicht da (Aufrufer meldet Exit 77)."""


def pruefe_hilfsmittel():
    if emu.fehlt():
        raise Fehlt("emulator project (K1520EMU)")
    for p in [disk(n) for n in PLATTEN.values()]:
        if not os.path.exists(p):
            raise Fehlt(p)


def _lauf(args, **kw):
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    return r.returncode, r.stdout.decode("latin-1")


def dbg_skript(arbeit, teile, kommando=">asm.out;as %s.s >/tmp/%s.err 2>&1;cat asm.out >/tmp/%s.o", frist=3_000_000_000, schirm=False,
               mnt="/mnt"):
    """Skript fuer k1520dbg.  Je Teil ein Befehl, danach `cat fertigN` (eigene Marke ENDE<N>, eindeutig)."""
    z = []
    z.append("# erzeugt von gast_as.py -- nicht von Hand aendern")
    z.append("g 80000000")
    z.append("keys BOOT\\sMUTOS\\r")
    z.append("g 100000000")
    z.append("eject A")
    z.append("mount A %s/tmp.hfe udos_ss77" % arbeit)
    z.append("mount B %s/usr.hfe udos_ss77" % arbeit)
    z.append("mount C %s/root.hfe udos_ss77" % arbeit)
    z.append("mount D %s/quelle.hfe udos_ss77" % arbeit)
    z.append("keys r")
    z.append("g 100000000")
    z.append("keys root\\r")
    z.append("g 100000000")
    z.append("keys /etc/mount\\s/dev/rk1\\s/usr\\r")
    z.append("g 30000000")
    z.append("keys /etc/mount\\s/dev/rk3\\s%s\\r" % mnt)
    z.append("g 30000000")
    z.append("keys /etc/mount\\s/dev/rk0\\s/tmp\\r")
    z.append("g 30000000")
    z.append("keys cd\\s%s\\r" % mnt)
    z.append("g 26000000")
    z.append("keys PATH=/bin:/usr/bin:.\\r")
    z.append("g 26000000")
    for i, name in enumerate(teile, 1):
        k = kommando.replace("%s", name)
        z.append("keys %s;cat\\sfertig%d\\r" % (k.replace(" ", "\\s"), i))
        z.append('gscreen "ENDE%d" %d' % (i, frist))
        z.append("g 4000000")          # erst nach dem Prompt weitertippen (gscreen schlaegt schon bei der Marke an)
    z.append("keys sync;cat\\sfertigs\\r")
    z.append('gscreen "ENDES" 300000000')
    z.append("g 60000000")
    if schirm:
        z.append("screen")
    z.append("q")
    return "\n".join(z) + "\n"


def emulator_starten(arbeit, skript, lf):
    """The emulator run of gast_befehle: UDOS boot disk <arbeit>/boot.hfe on the EM256.  A caller that needs another boot
    way replaces it together with dbg_skript (plan 61: tools/plus/kregress_last.py boots the EM1024 kernel over CP/A)."""
    subprocess.run(emu.tool_cmd("k1520dbg") + ["--rw", "--em", "em256", "--laufwerke", "K5601,K5601,K5601,K5601",
                    os.path.join(arbeit, "boot.hfe"), "-x", skript], stdout=lf, stderr=subprocess.STDOUT, cwd=WURZEL)


def gast_assemblieren(arbeit, teile, ausgabe=None, kommando=">asm.out;as %s.s >/tmp/%s.err 2>&1;cat asm.out >/tmp/%s.o",
                    frist=3_000_000_000):
    """teile: {name: quelltext}.  Gibt {name: (fehlertext, objektbytes oder None)} zurueck, dazu die Laufzeit."""
    pruefe_hilfsmittel()
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    for ziel, quelle in PLATTEN.items():
        shutil.copyfile(disk(quelle), os.path.join(arbeit, ziel))
    q = os.path.join(arbeit, "q")
    shutil.rmtree(q, ignore_errors=True)
    os.makedirs(q)
    namen = list(teile)
    for n, t in teile.items():
        with open(os.path.join(q, n + ".s"), "w", newline="\n") as f:
            f.write(t)
    for i in range(1, len(namen) + 1):
        with open(os.path.join(q, "fertig%d" % i), "w") as f:
            f.write("ENDE%d\n" % i)
    with open(os.path.join(q, "fertigs"), "w") as f:
        f.write("ENDES\n")
    gesamt = sum(len(t) for t in teile.values())
    if gesamt > 260_000:
        raise ValueError("Quellen zu gross fuer eine Diskette (%d B > 260000); in Stapeln aufteilen" % gesamt)
    for img in ("tmp.hfe", "quelle.hfe"):
        p = os.path.join(arbeit, img)
        if os.path.exists(p):
            os.remove(p)
    rc, o = _lauf([disktool(), "create", os.path.join(arbeit, "tmp.hfe"), "--fs", "mutos8k_26x128_mfm", "--inodes", str(2 * len(namen) + 24)])
    if rc:
        raise RuntimeError("create tmp: " + o)
    rc, o = _lauf([disktool(), "create", os.path.join(arbeit, "quelle.hfe"), "--fs", "mutos8k_26x128_mfm", "--inodes",
                   str(4 * len(namen) + 24)])
    if rc:
        raise RuntimeError("create quelle: " + o)
    dateien = [os.path.join(q, f) for f in sorted(os.listdir(q)) if not f.endswith(".fileinfo")]    # Angabendateien holt `put` selbst
    for i in range(0, len(dateien), 20):
        rc, o = _lauf([disktool(), "put", os.path.join(arbeit, "quelle.hfe")] + dateien[i:i + 20])
        if rc:
            raise RuntimeError("put: " + o)
    skript = os.path.join(arbeit, "lauf.dbg")
    with open(skript, "w") as f:
        f.write(dbg_skript(arbeit, namen, kommando, frist))
    log = os.path.join(arbeit, "lauf.log")
    t0 = time.time()
    with open(log, "w") as lf:
        r = subprocess.run(emu.tool_cmd("k1520dbg") + ["--rw", "--em", "em256", "--laufwerke", "K5601,K5601,K5601,K5601",
                            os.path.join(arbeit, "boot.hfe"), "-x", skript], stdout=lf, stderr=subprocess.STDOUT,
                           cwd=WURZEL)
    dauer = time.time() - t0
    if ausgabe is not None:
        ausgabe["dauer"] = dauer
        ausgabe["log"] = log
    holen = os.path.join(arbeit, "zurueck")
    shutil.rmtree(holen, ignore_errors=True)
    os.makedirs(holen)
    erg = {}
    for n in namen:
        for ext in (".err", ".o"):
            _lauf([disktool(), "get", os.path.join(arbeit, "tmp.hfe"), n + ext, "--to", holen])
    for n in namen:
        fe = os.path.join(holen, n + ".err")
        ob = os.path.join(holen, n + ".o")
        err = open(fe, "rb").read().decode("latin-1") if os.path.exists(fe) else None
        obj = open(ob, "rb").read() if os.path.exists(ob) else None
        erg[n] = (err, obj)
    return erg


def gast_befehle(arbeit, quellen, befehle, rueck, frist=3_000_000_000, extra_dateien=None, ausgabe=None, boot_hfe=None, schirm=False, ausfuehrbar=(), mnt="/mnt", quelle_hfe=None, tmp_inodes=200):
    """Allgemeiner Gastlauf (AP K5): `quellen` {name: bytes|str} kommen auf die Quelldiskette D (im Gast /mnt = Arbeitsordner),
    `befehle` laufen nacheinander in der Shell (Rueckmeldung je Befehl ueber eine Marke), danach werden die Dateien
    `rueck` aus /tmp (eigene leere Diskette A) geholt.  Rueckgabe {name: bytes oder None}.
    Befehle schreiben ihre Meldungen selbst nach /tmp/<name> (`>/tmp/x.err 2>&1`).
    `mnt`: mount point of drive D (default /mnt; plan 45 E6 uses /v7).  Every command must end in `mnt` (the runner
    appends `cat fertigN`).  Keys of `quellen` may contain "/" (bin/NAME, lib/NAME): subdirectories of the disk.
    A mount point other than /mnt is created on the (copied) root disk first.
    `quelle_hfe`: an existing disk image for drive D (copied; `quellen` and the end markers are put onto the copy)
    instead of a freshly created one (plan 45 E6 acceptance of v7erg1/v7erg2)."""
    pruefe_hilfsmittel()
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    for ziel, quelle in PLATTEN.items():
        shutil.copyfile(disk(quelle), os.path.join(arbeit, ziel))
    if mnt != "/mnt":   # the mount point must exist on the root disk copy
        _lauf([disktool(), "mkdir", os.path.join(arbeit, "root.hfe"), mnt.lstrip("/")])
    if boot_hfe:        # K8: eigene Ladediskette (mit dem selbst gebauten Kernel) statt der Auslieferung
        shutil.copyfile(boot_hfe, os.path.join(arbeit, "boot.hfe"))
    q = os.path.join(arbeit, "q")
    shutil.rmtree(q, ignore_errors=True)
    os.makedirs(q)
    for n, t in quellen.items():
        os.makedirs(os.path.dirname(os.path.join(q, n)), exist_ok=True)
        with open(os.path.join(q, n), "wb") as f:
            f.write(t if isinstance(t, bytes) else t.encode("latin-1"))
    for i in range(1, len(befehle) + 1):
        with open(os.path.join(q, "fertig%d" % i), "w") as f:
            f.write("ENDE%d\n" % i)
    with open(os.path.join(q, "fertigs"), "w") as f:
        f.write("ENDES\n")
    for img in ("tmp.hfe", "quelle.hfe"):
        p = os.path.join(arbeit, img)
        if os.path.exists(p):
            os.remove(p)
    rc, o = _lauf([disktool(), "create", os.path.join(arbeit, "tmp.hfe"), "--fs", "mutos8k_26x128_mfm", "--inodes", str(tmp_inodes)])
    if rc:
        raise RuntimeError("create tmp: " + o)
    if quelle_hfe:
        shutil.copyfile(quelle_hfe, os.path.join(arbeit, "quelle.hfe"))
    else:
        rc, o = _lauf([disktool(), "create", os.path.join(arbeit, "quelle.hfe"), "--fs", "mutos8k_26x128_mfm", "--inodes",
                       str(len(quellen) + len(befehle) + 40)])
        if rc:
            raise RuntimeError("create quelle: " + o)
    dateien = [os.path.join(q, f) for f in sorted(os.listdir(q)) if not f.endswith(".fileinfo")]    # Angabendateien holt `put` selbst
    if any(os.path.isdir(f) for f in dateien):      # subdirectories (bin/, lib/): `put` takes the whole folder alone, its content lands in /
        dateien = [q]
    for i in range(0, len(dateien), 20):
        rc, o = _lauf([disktool(), "put", os.path.join(arbeit, "quelle.hfe")] + dateien[i:i + 20])
        if rc:
            raise RuntimeError("put: " + o)
    for n in ausfuehrbar:       # host files come without the execute bit; mtime 1987 as in the guest
        _lauf([disktool(), "attr", os.path.join(arbeit, "quelle.hfe"), n, "--mode", "0755", "--mtime", "536457600"])
    skript = os.path.join(arbeit, "lauf.dbg")
    with open(skript, "w") as f:
        f.write(dbg_skript(arbeit, befehle, "%s", frist, schirm, mnt))
    log = os.path.join(arbeit, "lauf.log")
    t0 = time.time()
    with open(log, "w") as lf:
        emulator_starten(arbeit, skript, lf)
    if ausgabe is not None:
        ausgabe["dauer"] = time.time() - t0
        ausgabe["log"] = log
    holen = os.path.join(arbeit, "zurueck")
    shutil.rmtree(holen, ignore_errors=True)
    os.makedirs(holen)
    erg = {}
    for n in rueck:
        _lauf([disktool(), "get", os.path.join(arbeit, "tmp.hfe"), n, "--to", holen])
        pf = os.path.join(holen, n)
        erg[n] = open(pf, "rb").read() if os.path.exists(pf) else None
    return erg
