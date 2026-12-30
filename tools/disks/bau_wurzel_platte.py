#!/usr/bin/env python3
"""Root and /usr2 file systems on the GIDE hard disk (plan 51 P5, mutos-plus only).

Takes the contents of the existing MUTOS disks (root, cmd, usr, nroff), the V7 additions (v7erg1..4, under /v7 as their
compiled-in paths want it) and the new programs of mutos-plus (date, ncheck, mkfs, fsck) and writes, into a COPY of a GIDE
image of the emulator project:
  unit 4 (CP/A drive F:)  the root file system, 13952 blocks, the blocks 13952..15999 behind it are the swap area
  unit 5 (CP/A drive G:)  an empty file system for /usr2, 16000 blocks
All other drives (E: with CP/A among them) stay as they are.  Result: a gzip-compressed image of 256 MB (not committed).
The DiskTool has no profile of 13952 blocks, so the file systems are written here (V7 layout, filsys.h/ino.h/fblk.h:
big endian, 512 byte blocks, daddr_t of 4 bytes, 3 byte addresses in the inode, hard links kept).  The guest programs
date, ncheck and mkfs are built in the guest (tools/userspace/pipeline.py); `--programme DIR` keeps and reuses them.

  python3 -I tools/disks/bau_wurzel_platte.py [--ziel FILE.img.gz] [--programme DIR]
      [--basis GIDE.img.gz] [--root F] [--usr2 G] [--startfaehig --kernel MUTOS.SYS [--kernel-em1024 MUTOS1M.SYS]]
      [--ergaenzungen [--programme-em1024 DIR]] [--ueberschreiben]

--ergaenzungen (plan 68 M7b): the EM1024 supplements (contents of the m1erg disks, tools/disks/bau_m1erg.py): ex/vi, csh and
hack below /m1 (/m1/bin in the PATH of /.profile), the hack directory in /usr/games/lib/hackdir, /etc/termcap.  With
--ergaenzungen or --kernel-em1024 the programs of EM1024_ERSATZ replace those of the MUTOS disks (the original c2 and sh die on
the EM1024 kernel).  Without both options the image is the same as before.

--startfaehig (plan 51 P6): the machine starts from the hard disk alone (lade ROM UL4, no floppy).  In addition to the file
systems, E: gets @OS.COM (CP/A with four floppy drives), M8KBOOT.COM (units 4 = root drive, 5 = /usr2 drive, root unit 4,
no operator mask), M8KCFG.COM and MUTOS.SYS, and SYSWRCPA (in the guest) writes CP/A into the system tracks of E:.  At the
cold start CP/A runs `M8KBOOT WAIT`: 5 seconds countdown, then the boot to the login; a key leaves CP/A at E> (DIR, M8KCFG,
M8KBOOT by hand).  Start: tools/plus/start_platte.py.
--kernel-em1024 (plan 61) adds the kernel for the EM1024 with mapper as MUTOS1M.SYS on E:.  MUTOS.SYS stays the default;
on the EM1024 the user selects MUTOS1M.SYS with M8KCFG ("Kernel file name").
The image is reproducible (same inputs -> same bytes).

Exit 77 without the emulator project or a source disk.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
os.environ["MUTOS_SYSTEM"] = "plus"                     # before pfade: this tool builds mutos-plus
import pfade  # noqa: E402
import argparse
import gzip
import shutil
import struct
import subprocess
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "plus"))
import emu  # noqa: E402  (tools/emu.py)
import bau_wurzel_wega as WW  # noqa: E402  (baum(): tree of a MUTOS disk through k1520disktool get)

WURZEL = os.path.dirname(os.path.dirname(HIER))
BSIZE = 512
UNIT = 16000            # blocks of a hard disk unit (mutoscpa type 4)
FSIZE = 13952           # root file system = swplo of the kernel for a hard disk root (kernel/c/rk.c, swapcfg)
ISIZE = 642             # first data block: boot, super block, 640 blocks = 5120 inodes (as mkfs takes for 16000 blocks)
NICFREE = 50
MTIME = 536457600       # 1987-01-01
QUELLEN = ("root", "cmd", "usr", "nroff")       # a5120_mutos8000_<name>_mfm.hfe
NEU = {"ncheck": "etc/ncheck", "mkfs": "etc/mkfs",           # changed programs of mutos-plus, built in the guest
       "ps": "bin/ps", "pstat": "bin/pstat"}                                     # plan 61; checked in (pipeline.FERTIG)
# plan 71 A3: the delivered library chain (checked in, tools/plus/libcbau.py): path on the image -> (component, mode)
KETTE = {"usr/lib/libc.a": ("libc", 0o644), "usr/lib/libm.a": ("libm", 0o644), "usr/lib/c1": ("c1", 0o755)}
IFDIR, IFREG, IFCHR, IFBLK = 0o040000, 0o100000, 0o020000, 0o060000
SKIP = 77
# the disk root mounts no floppy; /etc/mtab starts empty at every boot, /usr2 (unit 5) is mounted when it is there
RC = b"cp /dev/null /etc/mtab\n/etc/mount /dev/rk5 /usr2\n"
CHECKLIST = b"/dev/rk4\n/dev/rrk5\n"
PROFILE = (b"PATH=:/mnt/bin:/usr/bin:/bin:/etc:/v7/bin:/mnt/etc:/tmp/bin:/mnt:/usr:/tmp\n"
           b"export PATH\nstty length 23 width 80\ndate\n")


class Fehler(Exception):
    pass


def _e810(name):
    """-> function(programm_ordner) that reads the checked-in E810 build (tools/plus/e810bau.py --ablegen)"""
    def lesen(programm_ordner):
        with open(pfade.ort("userspace", "em1024", "e810", "fertig", name + ".bin"), "rb") as f:
            return f.read()
    return lesen


# programs of an image for the EM1024 that replace those of the MUTOS disks: path on the image -> function(programm_ordner)
# -> bytes.  All of them are E810 (plan 68 M7a: shared text) and run on the EM256 as well.  Attributes of the replaced file stay.
# The original c2 and sh do not run on the EM1024 kernel.
EM1024_ERSATZ = {"bin/sh": _e810("sh"), "bin/ed": _e810("ed"), "v7/bin/vmake": _e810("vmake"), "usr/bin/cc": _e810("cc"),
                 "usr/lib/cpp": _e810("cpp"), "usr/lib/c0": _e810("c0"), "usr/lib/c1": _e810("c1"), "usr/lib/c2": _e810("c2"),
                 "usr/bin/as": _e810("as")}


# every image with the programs of mutos-plus carries the current c2 (flat, runs on both kernels), also one for the EM256 alone:
# the c2 of the MUTOS disks cannot compile the assembler (plan 71)
C2_AKTUELL = {"usr/lib/c2": EM1024_ERSATZ["usr/lib/c2"]}


def ersetzen(fs, programm_ordner, tabelle=None):
    for pfad, quelle in sorted((EM1024_ERSATZ if tabelle is None else tabelle).items()):
        if pfad not in fs.pfade:
            raise Fehler("replacement: %s is not on the image" % pfad)
        i = fs.inodes[fs.pfade[pfad]]
        fs.datei(pfad, quelle(programm_ordner), i["mode"] & 0o7777, i["uid"], i["gid"], i["mtime"])


def ergaenzen(fs, programme_em1024=None):
    """The EM1024 supplements into `fs`: programs, hard links and licence texts below /m1, the hack directory at the place
    compiled into hack, /etc/termcap.  E811/E831 files go below /m1 only."""
    import bau_m1erg as E
    hackdir = "usr/games/lib/hackdir"
    for d in ("m1", "m1/bin", "m1/etc", "m1/lib", "usr/games", "usr/games/lib", hackdir):
        fs.mkdir(d, mode=0o777 if d == hackdir else 0o755)
    try:
        for n in ("1", "2"):
            a = E.bauangaben(n)
            for pfad, daten, mode in E.inhalt(n, programme_em1024):
                if pfad == "etc/termcap":
                    fs.datei(pfad, daten, mode)
                elif pfad != "LIESMICH" and not (n == "2" and pfad.startswith("etc/")):     # the floppy set-up of hack
                    fs.datei("m1/" + pfad, daten, mode)
            for neu, alt in E.paare(a.get("links", "")):
                fs.link("m1/" + alt, "m1/" + neu)
        for d in E.bauangaben("3").get("ordner", "").split():
            fs.mkdir(hackdir + "/" + d, mode=0o777)
        for pfad, daten, mode in E.inhalt("3", programme_em1024):
            if pfad != "LIESMICH":
                fs.datei(hackdir + "/" + pfad, daten, mode)
    except E.Fehler as e:
        raise Fehler(str(e))
    # /m1/bin before /bin; hack and vi need TERM (on the EM256 the programs of /m1/bin are refused with `too big`)
    fs.datei(".profile", PROFILE.replace(b"PATH=:", b"PATH=:/m1/bin:") + b"TERM=console\nexport TERM\n", 0o644, 0, 1)


def grossprog_dateien(em1024=False):
    """plan 71 E2: {path: (bytes, mode)} of the programs which are only on the hard disk (erg.json "platte": true).  em1024:
    those which need the EM1024 (erg.json "em1024", E811): they belong to the supplement (/m1, plan 68 section 5.1); else
    the others, in /v7/bin.  A program installed somewhere else by an "install" entry is not put into bin as well."""
    sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
    import erg
    namen = [n for n in pfade.eintraege("userspace", "ergaenzung")
             if os.path.isfile(erg.pfad(n, "erg.json")) and erg.konfig(n).get("platte")
             and bool(erg.konfig(n).get("em1024")) == em1024]
    woanders = {q[4:] for n in namen for q in erg.konfig(n).get("install", {}).values() if q.startswith("bin:")}
    ordner = "m1/bin/" if em1024 else "v7/bin/"
    dateien = {}
    for n in namen:
        if erg.fertig_stand(n) != "aktuell":
            raise Fehler("%s: fertig/ is missing or old (erg.py bau, ablegen)" % erg.pfad(n))
        if n not in woanders:
            with open(erg.pfad(n, erg.FERTIG, n + ".bin"), "rb") as f:
                dateien[ordner + n] = (f.read(), 0o755)
        dateien.update(erg.installiert(n))
    if em1024:
        dateien["usr/dict/spellhist"] = (b"", 0o666)
    return dateien


def grossprog(fs, em1024=False):
    """the files of grossprog_dateien() into `fs`"""
    fs.mkdir("usr/tmp", mode=0o777)                              # lint, spell
    for pfad, (daten, mode) in sorted(grossprog_dateien(em1024).items()):
        _anlegen(fs, pfad, daten, mode)


def handbuch(fs):
    """plan 55: man(1) and /usr/man for the programs which are on the image"""
    sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
    import manbau
    for pfad, (daten, mode) in sorted(manbau.dateien(programmpfade(fs), lambda p: fs.inodes[fs.pfade[p]]["data"]).items()):
        _anlegen(fs, pfad, daten, mode)


def _anlegen(fs, pfad, daten, mode):
    teile = pfad.split("/")
    for i in range(1, len(teile)):
        fs.mkdir("/".join(teile[:i]))
    fs.datei(pfad, daten, mode, 0, 1)


def programmpfade(fs):
    """{path: True for an executable regular file}"""
    return {p: fs.inodes[n]["mode"] & 0o170111 > 0o100000 for p, n in fs.pfade.items()}


class Dateisystem:
    """A V7 file system in memory.  Paths are relative ("usr/bin/cc"); parents must exist (mkdir first)."""

    def __init__(self, fsize, isize=ISIZE):
        self.fsize, self.isize = fsize, isize
        self.d = bytearray(fsize * BSIZE)
        self.naechster = isize                      # first unused data block (files are laid out in ascending order)
        # number -> dict(mode, nlink, uid, gid, mtime, data | rdev).  Inode 1 is allocated as mkfs does it (bflist): a regular
        # file without permissions, links and blocks (the bad block file).  A free inode 1 (mode 0) would be found again and
        # again by the kernel's ialloc (it skips numbers below 2), which then hangs when no other inode is free.
        self.inodes = {1: dict(mode=IFREG, uid=0, gid=0, mtime=MTIME, data=b"", rdev=None, nlink=0)}
        self.verz = {}                              # number of a directory -> [(number, name)]
        self.pfade = {}
        self.ino = 1                                # highest inode number in use
        wurzel = self._neu(IFDIR | 0o755, 0, 0, MTIME)
        self.pfade["."] = wurzel
        self.verz[wurzel] = [(wurzel, "."), (wurzel, "..")]

    def _neu(self, mode, uid, gid, mtime, data=b"", rdev=None):
        self.ino += 1
        if self.ino > (self.isize - 2) * 8:
            raise Fehler("out of inodes")
        self.inodes[self.ino] = dict(mode=mode, uid=uid, gid=gid, mtime=mtime, data=data, rdev=rdev, nlink=0)
        return self.ino

    def _eintragen(self, pfad, nr):
        eltern, _, name = pfad.rpartition("/")
        e = self.pfade[eltern or "."]
        if len(name.encode("ascii")) > 14 or pfad in self.pfade:
            raise Fehler("bad or double path %s" % pfad)
        self.verz[e].append((nr, name))
        self.pfade[pfad] = nr

    def mkdir(self, pfad, mode=0o755, uid=0, gid=0, mtime=MTIME):
        if pfad in self.pfade:
            return
        nr = self._neu(IFDIR | mode, uid, gid, mtime)
        eltern = self.pfade[pfad.rpartition("/")[0] or "."]
        self.verz[nr] = [(nr, "."), (eltern, "..")]
        self._eintragen(pfad, nr)

    def datei(self, pfad, daten, mode=0o644, uid=0, gid=0, mtime=MTIME):
        """A regular file; an existing one gets the new contents and attributes."""
        if pfad in self.pfade:
            self.inodes[self.pfade[pfad]].update(mode=IFREG | mode, uid=uid, gid=gid, mtime=mtime, data=daten)
            return
        self._eintragen(pfad, self._neu(IFREG | mode, uid, gid, mtime, daten))

    def knoten(self, pfad, art, major, minor, mode=0o664, uid=0, gid=1, mtime=MTIME):
        """Device node, art 'b' or 'c'; an existing one is changed."""
        typ = IFBLK if art == "b" else IFCHR
        if pfad in self.pfade:
            self.inodes[self.pfade[pfad]].update(mode=typ | mode, uid=uid, gid=gid, mtime=mtime, rdev=(major, minor))
            return
        self._eintragen(pfad, self._neu(typ | mode, uid, gid, mtime, rdev=(major, minor)))

    def link(self, alt, neu):
        nr = self.pfade[alt]
        if self.inodes[nr]["mode"] & IFDIR == IFDIR:
            raise Fehler("link to a directory: %s" % alt)
        self._eintragen(neu, nr)

    def _block(self):
        if self.naechster >= self.fsize:
            raise Fehler("file system full (%d blocks)" % self.fsize)
        self.naechster += 1
        return self.naechster - 1

    def _schreiben(self, daten):
        """Lay out the data blocks and indirect blocks of a file -> the 13 addresses."""
        bloecke = []
        for off in range(0, len(daten), BSIZE):
            b = self._block()
            stueck = daten[off:off + BSIZE]
            self.d[b * BSIZE:b * BSIZE + len(stueck)] = stueck
            bloecke.append(b)
        adr = bloecke[:10] + [0] * (10 - min(10, len(bloecke))) + [0, 0, 0]
        rest = bloecke[10:]

        def indirekt(liste, stufe):
            b = self._block()
            je = 128 ** (stufe - 1)
            eintraege = liste if stufe == 1 else [indirekt(liste[i:i + je], stufe - 1) for i in range(0, len(liste), je)]
            struct.pack_into(">%dI" % len(eintraege), self.d, b * BSIZE, *eintraege)
            return b
        for stufe in (1, 2, 3):
            if rest:
                teil, rest = rest[:128 ** stufe], rest[128 ** stufe:]
                adr[9 + stufe] = indirekt(teil, stufe)
        return adr

    def abschliessen(self, leer=()):
        """Write directories, inodes, free list and super block.  leer: {directory path: free slots} -> empty entries
        (lost+found for fsck).  -> the image bytes."""
        leer = dict(leer)
        for nr, eintraege in self.verz.items():
            for n, name in eintraege:
                self.inodes[n]["nlink"] += 1
        for pfad, nr in self.pfade.items():
            if nr in self.verz:
                daten = b"".join(struct.pack(">H14s", n, name.encode("ascii")) for n, name in self.verz[nr])
                daten += bytes(16 * leer.get(pfad, 0))
                self.inodes[nr]["data"] = daten
        for nr, i in sorted(self.inodes.items()):
            if i["rdev"] is not None:
                adr, groesse = [i["rdev"][0] << 8 | i["rdev"][1]] + [0] * 12, 0
            else:
                adr, groesse = self._schreiben(i["data"]), len(i["data"])
            o = 2 * BSIZE + (nr - 1) * 64
            struct.pack_into(">HHHHI", self.d, o, i["mode"], i["nlink"], i["uid"], i["gid"], groesse)
            self.d[o + 12:o + 51] = b"".join(a.to_bytes(3, "big") for a in adr)
            struct.pack_into(">III", self.d, o + 52, i["mtime"], i["mtime"], i["mtime"])
        # free list: end mark 0, then the unused blocks from the top, so that the lowest block is handed out first
        frei, nfree = [0] * NICFREE, 0
        anzahl = 0
        for b in [0] + list(range(self.fsize - 1, self.naechster - 1, -1)):
            if nfree >= NICFREE:
                struct.pack_into(">H%dI" % NICFREE, self.d, b * BSIZE, nfree, *frei)
                nfree = 0
            frei[nfree] = b
            nfree += 1
            anzahl += b != 0
        sb = BSIZE
        struct.pack_into(">HIH%dI" % NICFREE, self.d, sb, self.isize, self.fsize, nfree, *frei)
        struct.pack_into(">I", self.d, sb + 0x19E, MTIME)
        struct.pack_into(">IHHH", self.d, sb + 0x1A2, anzahl, (self.isize - 2) * 8 - self.ino, 3, 500)
        self.frei = anzahl
        return bytes(self.d)


def lba(kopf, bn):
    """Sector of block bn of the GIDE drive on head `kopf` (E: = 0, F: = 1 ...): 63 sectors per track, 16 heads."""
    return ((bn // 32) * 16 + kopf) * 63 + bn % 32


def _speichern(ziel, bild):
    """gzip without time and name in the header: the same contents give the same file."""
    with open(ziel, "wb") as roh, gzip.GzipFile(filename="", mode="wb", compresslevel=1, fileobj=roh, mtime=0) as f:
        f.write(bild)


def schreiben(bild, lw, daten, bloecke=UNIT):
    """Put the file system image `daten` on drive `lw` of the GIDE image (bytearray); the rest of the unit becomes 00H."""
    kopf = ord(lw) - ord("E")
    if not 0 <= kopf < 8:
        raise Fehler("drive %s: is not on the hard disk (E:..L:)" % lw)
    daten = daten.ljust(bloecke * BSIZE, b"\0")
    for bn in range(bloecke):
        o = lba(kopf, bn) * BSIZE
        bild[o:o + BSIZE] = daten[bn * BSIZE:(bn + 1) * BSIZE]


def _quelle(name):
    p = emu.mutos_disk("a5120_mutos8000_%s_mfm.hfe" % name)
    if not os.path.isfile(p):
        raise FileNotFoundError(p)
    return p


def programme(ordner):
    """-> {name: bytes} of the changed programs (built in the guest when `ordner` does not hold them yet)."""
    aus = {}
    for name in NEU:
        fertig = os.path.join(ordner, name + ".bin")
        import pipeline
        if name in pipeline.FERTIG:
            aus[name] = pipeline.fertig_lesen(name)
            continue
        aus[name] = _gebaut(ordner, name)
    return aus


def _gebaut(ordner, name):
    """<ordner>/<name>.bin, built in the guest first when it is missing."""
    fertig = os.path.join(ordner, name + ".bin")
    if not os.path.isfile(fertig):
        arbeit = os.path.join(ordner, "bau_" + name)
        r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(HIER), "userspace", "pipeline.py"), "bau", name,
                            "--arbeit", arbeit], env=dict(os.environ, MUTOS_SYSTEM="plus"), capture_output=True, text=True,
                           timeout=1800)
        if r.returncode:
            raise Fehler("pipeline bau %s: %s" % (name, (r.stdout + r.stderr)[-2000:]))
        shutil.copyfile(os.path.join(arbeit, "bau", "neu.bin"), fertig)
    with open(fertig, "rb") as f:
        return f.read()


def fuellen(fs, neu, ausgabe=print):
    """The complete system into the Dateisystem `fs`; neu = programme()."""
    for d in ("bin", "dev", "etc", "tmp", "usr", "usr2", "mnt", "lost+found", "usr/adm"):
        fs.mkdir(d, mode=0o777 if d == "tmp" else 0o755, gid=1)
    for k in range(4):
        fs.mkdir("mnt/rk%d" % k, gid=1)
    with tempfile.TemporaryDirectory(prefix="wurzel_platte_") as tmp:
        for name in QUELLEN:
            kopie = os.path.join(tmp, name + ".hfe")
            shutil.copyfile(_quelle(name), kopie)
            praefix = "usr/" if name in ("usr", "nroff") else ""
            baum = WW.baum(kopie, os.path.join(tmp, name))
            n = 0
            for pfad, (f, inhalt) in sorted(baum.items()):          # sorted: a directory before what is in it
                if pfad == ".":
                    continue
                ziel = praefix + pfad
                mode, uid, gid, mtime = int(f["mode"], 8) & 0o7777, int(f["uid"]), int(f["gid"]), int(f["mtime"])
                if f["art"] == "d":
                    fs.mkdir(ziel, mode, uid, gid, mtime)
                    continue
                if f["art"] != "-" and f["art"] not in "bc":
                    raise Fehler("%s: %s of type %s is not handled" % (name, pfad, f["art"]))
                if f["art"] == "-" and f.get("nlink") != "1":
                    raise Fehler("%s: %s has %s links: the DiskTool does not carry hard links" % (name, pfad, f.get("nlink")))
                if ziel in fs.pfade and name == "cmd":
                    continue                                        # bin/cat, bin/ls: the programs of the root disk stay
                if f["art"] == "-":
                    fs.datei(ziel, inhalt, mode, uid, gid, mtime)
                else:
                    major, minor = (int(x) for x in f["rdev"].split(","))
                    fs.knoten(ziel, f["art"], major, minor, mode, uid, gid, mtime)
                n += 1
            ausgabe("%s: %d files and nodes" % (name, n))
    import bau_v7erg
    fs.mkdir("v7")
    n = 0
    for nr in bau_v7erg.SCHEIBEN[:4]:               # v7erg5/6 = liefern(): the files are at their places on this image
        for pfad, daten, mode in bau_v7erg.inhalt(nr, bau_v7erg.bauangaben(nr), userbin=False):
            fs.mkdir("v7/" + os.path.dirname(pfad))
            fs.datei("v7/" + pfad, daten, mode)
            n += 1
    ausgabe("v7erg1..4: %d files under /v7" % n)
    for name, ziel in NEU.items():
        if name in neu:                                     # else the original of the MUTOS disks stays
            fs.datei(ziel, neu[name], 0o755, 0, 1)
    liefern(fs)
    liefern_e1(fs)
    with open(pfade.ort("userspace", "ergaenzung", "fsck", "fertig", "fsck.bin"), "rb") as f:
        fs.datei("etc/fsck", f.read(), 0o755, 0, 1)
    # device nodes of the hard disk units; /dev/swap is the root unit (ps reads swapped processes through it)
    for k in range(4, 8):
        fs.knoten("dev/rk%d" % k, "b", 4, k)
        fs.knoten("dev/rrk%d" % k, "c", 13, k)
    fs.knoten("dev/swap", "b", 4, 4)
    fs.datei("etc/rc", RC + CRON_HINT, 0o644, 0, 1)
    fs.datei("etc/checklist", CHECKLIST, 0o644, 0, 1)
    fs.datei("etc/mtab", bytes(256), 0o664, 0, 1)
    fs.datei(".profile", PROFILE, 0o644, 0, 1)


# plan 71 E1: the rest of V7 (plan 56) at its V7 places.  folder of userspace/ergaenzung -> (path on the image, mode);
# at is not set-uid: its spool file must belong to the caller, atrun runs the job as that owner
E1 = {"random": ("usr/bin/random", 0o755), "ptx": ("usr/bin/ptx", 0o755), "calendar": ("usr/lib/calendar", 0o755),
      "cron": ("etc/cron", 0o755), "at": ("usr/bin/at", 0o755), "atrun": ("usr/lib/atrun", 0o4755), "mail": ("bin/mail", 0o4755),
      "ac": ("etc/ac", 0o755), "units": ("usr/bin/units", 0o755), "dump": ("etc/dump", 0o755), "dumpdir": ("etc/dumpdir", 0o755),
      "restor": ("etc/restor", 0o755), "arith": ("usr/games/arithmetic", 0o755), "backgam": ("usr/games/backgammon", 0o755),
      "fish": ("usr/games/fish", 0o755), "fortune": ("usr/games/fortune", 0o755), "hangman": ("usr/games/hangman", 0o755),
      "quiz": ("usr/games/quiz", 0o755), "wump": ("usr/games/wump", 0o755), "words1": ("usr/games/words1", 0o755)}
V7USR = os.path.join(WURZEL, "original", "unix-v7", "usr")
# V7 /usr/lib/crontab without dmesg (no message buffer the kernel exports) and calendar - (no mail form of the script)
CRONTAB = b"0,5,10,15,20,25,30,35,40,45,50,55 * * * * /usr/lib/atrun\n"
# cron is not started: remove the leading colon (a no-op command of sh, which has no comments)
CRON_HINT = b": /etc/cron\n"


def liefern_e1(fs):
    """plan 71 E1: the programs (checked-in builds), their data and the spool directories"""
    import erg

    def v7(pfad):
        with open(os.path.join(V7USR, pfad), "rb") as f:
            return f.read()

    for d, mode in (("usr/games", 0o755), ("usr/games/lib", 0o755), ("usr/games/quiz.k", 0o755), ("usr/dict", 0o755),
                    ("usr/spool", 0o755), ("usr/spool/at", 0o777), ("usr/spool/at/past", 0o777), ("usr/spool/mail", 0o755),
                    ("usr/adm", 0o755)):
        fs.mkdir(d, mode=mode)
    for name, (ziel, mode) in E1.items():
        with open(erg.bereitstellen(name), "rb") as f:
            fs.datei(ziel, f.read(), mode, 0, 1)
    for name, ziel in (("calendar.sh", "usr/bin/calendar"), ("words", "usr/games/words")):
        fs.datei(ziel, erg.libdatei(name), 0o755, 0, 1)
    for n in sorted(os.listdir(os.path.join(V7USR, "games", "quiz.k"))):
        fs.datei("usr/games/quiz.k/" + n, v7("games/quiz.k/" + n), 0o644, 0, 1)
    fs.datei("usr/games/lib/fortunes", v7("games/lib/fortunes"), 0o644, 0, 1)
    fs.datei("usr/dict/words", v7("dict/words"), 0o644, 0, 1)
    fs.datei("usr/lib/units", v7("lib/units"), 0o644, 0, 1)
    fs.datei("usr/lib/eign", v7("lib/eign"), 0o644, 0, 1)
    fs.datei("usr/lib/crontab", CRONTAB, 0o644, 0, 1)
    fs.datei("etc/ddate", b"", 0o644, 0, 1)
    fs.datei("usr/adm/wtmp", b"", 0o644, 0, 1)
    # ptx calls /bin/sort, calendar and words call egrep (also from cron, whose PATH has no /v7/bin)
    for alt, neu in (("v7/bin/sort", "bin/sort"), ("v7/bin/egrep", "usr/bin/egrep")):
        if neu not in fs.pfade:
            fs.link(alt, neu)


def nroff():
    """plan 71 E3b: the patched nroff of mutos-plus (checked in, userspace/nroff)"""
    import importlib.util
    s = importlib.util.spec_from_file_location("nroff_patch", pfade.ort("userspace", "nroff", "patch.py", system="plus"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m.lesen()


def liefern(fs):
    """plan 71 A3: libc.a, libm.a, c1, math.h, signal.h, jobctl.h and the programs linked again with that libc.a (all checked in)"""
    sys.path.insert(0, os.path.join(os.path.dirname(HIER), "plus"))
    import libcbau
    import neubind
    for ziel, (teil, mode) in KETTE.items():
        with open(libcbau.fertig_pfad(teil), "rb") as f:
            fs.datei(ziel, f.read(), mode, 0, 1)
    with open(pfade.ort("userspace", "libm", "math.h"), "rb") as f:
        fs.datei("usr/include/math.h", f.read(), 0o644, 0, 1)
    for n in ("signal.h", "jobctl.h"):      # plan 71 E3b: job control (plan 69); 1..15 and NSIG as V7
        with open(pfade.ort("userspace", "libc", "include", n), "rb") as f:
            fs.datei("usr/include/" + n, f.read(), 0o644, 0, 1)
    fs.datei("usr/bin/nroff", nroff(), 0o755, 0, 1)
    for name, ziel in neubind.NEUBIND.items():
        if ziel:
            fs.datei(ziel, neubind.lesen(name), 0o755, 0, 1)


def start_com(com, lw_root, lw_usr2):
    """The patch block of M8KBOOT.COM for a start from the hard disk: unit 4 = lw_root, unit 5 = lw_usr2 (type 4), root unit 4,
    autostart (no operator mask).  Offsets: mutos-plus/mutos_io/src/m8kboot.mac."""
    i = com.find(b"M8KCFG")
    if i < 0 or com.count(b"M8KCFG") != 1:
        raise Fehler("M8KBOOT.COM: no patch block")
    b = bytearray(com[i:i + 128])
    b[35] = 1
    for k, lw in enumerate((lw_root, lw_usr2)):
        b[52 + k] = ord(lw) - ord("A")
        b[56 + k] = 4
    b[60] = 4
    b[127] = -sum(b[:127]) % 256
    return com[:i] + bytes(b) + com[i + 128:]


def e_dateien(kernel, arbeit, lw_root="F", lw_usr2="G", kernel_em1024=None):
    """-> {name: bytes} of the files a startable image holds on E:.  kernel: file name of MUTOS.SYS; kernel_em1024: file
    name of MUTOS1M.SYS (None: no second kernel)."""
    import cpa_disk
    import cpa_system
    b = cpa_disk._build()
    with open(os.path.join(cpa_disk.CPA, "m8kboot.com"), "rb") as f:
        com = f.read()
    with open(os.path.join(cpa_disk.CPA, "m8kcfg.com"), "rb") as f:
        cfg = f.read()
    with open(kernel, "rb") as f:
        kern = f.read()
    dateien = {"@OS.COM": cpa_system.os_com(os.path.join(arbeit, "os"), "vier-m8k"),
               "M8KBOOT.COM": b.einbetten(start_com(com, lw_root, lw_usr2), b.abbild(None)),   # image = current mutoscpa.mac
               "M8KCFG.COM": cfg, "MUTOS.SYS": kern}
    if kernel_em1024:
        with open(kernel_em1024, "rb") as f:
            dateien["MUTOS1M.SYS"] = f.read()
    return dateien


def startfaehig_machen(bild, dateien, arbeit):
    """Put `dateien` on E: of the image file `bild` (changed in place) and write @OS.COM into the system tracks of E: with
    SYSWRCPA in the guest: booted from a floppy, @OS.COM read from a second floppy B:."""
    import cpa
    import cpa_disk
    import cpa_system
    dt = emu.binary("k1520disktool")
    for name, daten in dateien.items():
        p = os.path.join(arbeit, name)
        with open(p, "wb") as f:
            f.write(daten)
        subprocess.run([dt, "rm", bild, "lw0/" + name], capture_output=True)      # put does not overwrite
        r = subprocess.run([dt, "put", bild, p, "--as", "lw0/" + name], capture_output=True, text=True)
        if r.returncode:
            raise Fehler("disktool put %s: %s" % (name, r.stdout + r.stderr))
    boot = cpa_system.systemdiskette(os.path.join(arbeit, "os_a"))
    quelle = cpa.diskette(arbeit, "b.hfe", cpa.GIDE_SYS, {"@OS.COM": dateien["@OS.COM"]})
    zeilen = ['gscreen "A>" 300000000', "keys B:\\r", 'gscreen "B>" 300000000', "keys A:SYSWRCPA\\sE:\\r", "g 100000000",
              "keys S", "g 50000000", "keys @OS.COM\\r", "g 100000000", "keys Y", "g 200000000", "screen", "q"]
    skript = os.path.join(arbeit, "syswrcpa.dbg")
    with open(skript, "w") as f:
        f.write("\n".join(zeilen) + "\n")
    r = subprocess.run([emu.binary("k1520dbg"), "--em", "em256", "--rw", "--laderom", "ul4", "--gide=0xD0", "--gide-image", bild,
                        "--laufwerke", cpa_disk.LAUFWERKE, boot, "-b", quelle, "-x", skript],
                       capture_output=True, text=True, errors="replace", timeout=900, stdin=subprocess.DEVNULL)
    log = r.stdout + r.stderr
    with open(os.path.join(arbeit, "syswrcpa.log"), "w") as f:
        f.write(log)
    if "fertig" not in cpa.schirm(log):
        raise Fehler("SYSWRCPA did not report success:\n" + cpa.schirm(log))


def bauen(ziel, programm_ordner, basis=None, lw_root="F", lw_usr2="G", ausgabe=print, zusatz=None, kernel=None,
          kernel_em1024=None, ergaenzungen=False, programme_em1024=None):
    """Build the GIDE image `ziel` -> dict(used=, free=, inodes=) of the root file system.  zusatz: further files of the root
    {path: (bytes, mode)} (tests); missing directories are made.  kernel: file name of MUTOS.SYS -> the image is startable
    (--startfaehig).  kernel_em1024: file name of MUTOS1M.SYS, only together with kernel.  programm_ordner None: without the changed programs of NEU (nothing is built in the guest).
    ergaenzungen: the EM1024 supplements (ergaenzen(), programs from programme_em1024); with it or with kernel_em1024 the
    replacements of EM1024_ERSATZ, which need programm_ordner."""
    import cpa
    basis = basis or cpa.GIDE_PLATTE
    if not ziel.endswith(".gz"):
        raise Fehler("the target must be a .img.gz file")
    if lw_root == lw_usr2 or "E" in (lw_root, lw_usr2):
        raise Fehler("root and /usr2 need two different drives other than E: (CP/A)")
    if kernel_em1024 and not kernel:
        raise Fehler("a second kernel needs a startable image (kernel=)")
    if (ergaenzungen or kernel_em1024) and programm_ordner is None:
        raise Fehler("an image for the EM1024 needs programm_ordner (replaced programs)")
    neu = {}
    if programm_ordner is not None:
        os.makedirs(programm_ordner, exist_ok=True)
        neu = programme(programm_ordner)
    wurzel = Dateisystem(FSIZE)
    fuellen(wurzel, neu, ausgabe)
    if programm_ordner is not None:
        ersetzen(wurzel, programm_ordner, C2_AKTUELL)
    if ergaenzungen or kernel_em1024:
        ersetzen(wurzel, programm_ordner)
    if ergaenzungen:
        ergaenzen(wurzel, programme_em1024)
    grossprog(wurzel)
    if ergaenzungen:
        grossprog(wurzel, em1024=True)
    handbuch(wurzel)
    for pfad, (daten, mode) in sorted((zusatz or {}).items()):
        teile = pfad.split("/")
        for i in range(1, len(teile)):
            wurzel.mkdir("/".join(teile[:i]))
        wurzel.datei(pfad, daten, mode)
    abbild_wurzel = wurzel.abschliessen({"lost+found": 62})       # 2 + 62 entries: two blocks, room for fsck
    usr2 = Dateisystem(UNIT)
    usr2.mkdir("lost+found", gid=1)
    abbild_usr2 = usr2.abschliessen({"lost+found": 62})
    with gzip.open(basis, "rb") as f:
        bild = bytearray(f.read())
    schreiben(bild, lw_root, abbild_wurzel)                        # the swap area (13952..15999) is cleared
    schreiben(bild, lw_usr2, abbild_usr2)
    os.makedirs(os.path.dirname(os.path.abspath(ziel)), exist_ok=True)
    neu_bild = ziel[:-len(".img.gz")] + ".neu.img.gz"
    _speichern(neu_bild, bild)
    if kernel:
        with tempfile.TemporaryDirectory(prefix="wurzel_start_") as tmp:
            startfaehig_machen(neu_bild, e_dateien(kernel, tmp, lw_root, lw_usr2, kernel_em1024), tmp)
        with gzip.open(neu_bild, "rb") as f:               # the emulator wrote its own gzip header: normalise
            _speichern(neu_bild, f.read())
        if os.path.exists(neu_bild + "~"):                  # backup the emulator kept when it wrote the image
            os.remove(neu_bild + "~")
        ausgabe("E: startable (cold start command `M8KBOOT WAIT`)")
    os.replace(neu_bild, ziel)
    erg = dict(used=FSIZE - ISIZE - wurzel.frei, free=wurzel.frei, inodes=wurzel.ino)
    ausgabe("%s: root on %s: (%d data blocks used, %d free, %d inodes of %d), /usr2 on %s: (%d free), swap %d..%d" % (
        ziel, lw_root, erg["used"], erg["free"], erg["inodes"], (ISIZE - 2) * 8, lw_usr2, usr2.frei, FSIZE, UNIT - 1))
    return erg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ziel", help="default: mutos-plus/disks/gebaut/cpa/wurzel_platte.img.gz (wurzel_start.img.gz with --startfaehig)")
    ap.add_argument("--programme", help="folder for the guest-built date, ncheck, mkfs (default: a temporary one)")
    ap.add_argument("--basis", help="GIDE image to start from (default: the one of the emulator project)")
    ap.add_argument("--root", default="F", help="CP/A drive of unit 4")
    ap.add_argument("--usr2", default="G", help="CP/A drive of unit 5")
    ap.add_argument("--startfaehig", action="store_true", help="the machine starts from this image alone (plan 51 P6)")
    ap.add_argument("--kernel", help="with --startfaehig: the kernel file that becomes MUTOS.SYS")
    ap.add_argument("--kernel-em1024", help="with --startfaehig: the EM1024 kernel file that becomes MUTOS1M.SYS")
    ap.add_argument("--ergaenzungen", action="store_true", help="the EM1024 supplements under /m1 (plan 68 M7b)")
    ap.add_argument("--programme-em1024", help="folder of the finished EM1024 programs (default: mutos-plus/arbeit/em1024)")
    ap.add_argument("--ueberschreiben", action="store_true")
    a = ap.parse_args(argv)
    if a.startfaehig != bool(a.kernel):
        ap.error("--startfaehig and --kernel go together")
    if a.kernel_em1024 and not a.startfaehig:
        ap.error("--kernel-em1024 needs --startfaehig and --kernel")
    a.ziel = a.ziel or os.path.join(WURZEL, "mutos-plus", "disks", "gebaut", "cpa",
                                    "wurzel_start.img.gz" if a.startfaehig else "wurzel_platte.img.gz")
    if emu.fehlt():
        print("SKIP: emulator project not found (set K1520EMU)")
        return SKIP
    if os.path.exists(a.ziel) and not a.ueberschreiben:
        print("%s exists; use --ueberschreiben or another --ziel" % a.ziel)
        return 1
    tmp = None
    if not a.programme:
        tmp = tempfile.mkdtemp(prefix="wurzel_platte_p_")
    try:
        bauen(os.path.abspath(a.ziel), os.path.abspath(a.programme or tmp), a.basis, a.root.upper(), a.usr2.upper(), kernel=a.kernel,
              kernel_em1024=a.kernel_em1024, ergaenzungen=a.ergaenzungen, programme_em1024=a.programme_em1024)
    except FileNotFoundError as e:
        print("SKIP: missing", e)
        return SKIP
    except (Fehler, WW.Fehler, RuntimeError) as e:
        print("FAILED:", e)
        return 1
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
