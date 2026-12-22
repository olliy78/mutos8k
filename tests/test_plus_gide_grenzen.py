"""Limits of the file system on the GIDE hard disk (disk type 4): full disk, no inodes left, icheck -s.

Guest (`gast`), over CP/A like test_plus_gide_wurzel.py; needs K1520_PLUS_KERNEL (capability 4) and takes the guest-built programs
from G5_PROGRAMME when set.  Root on F: (unit 4), data unit on G: (unit 5); every test builds its own image below tmp_path, so the
tests can run in parallel.  The nearly full file systems are written by the host (bau_wurzel_platte.Dateisystem), the guest only
does the last stretch; the result is judged by the guest tools AND by the host reader (class FS).

  test_voll_datendiskette     data unit (16000 blocks) to ENOSPC, delete, refill; older files unchanged
  test_voll_wurzel            the same on the root (13952 blocks), with swapping while it is full; the swap area stays apart
  test_inodes_alle            all 5120 inodes in use: creat/mkdir/mknod fail with ENOSPC, free some, use them again
  test_icheck_s               icheck -s repairs a damaged free list of a partly filled and of a full unit
  test_inode1_belegt          host: the builder allocates inode 1 as mkfs does, s_tinode counts it
  test_inode1_frei            running out of inodes on the builder's root and /usr2 file systems ends with ENOSPC
  test_verzeichnis_voll       (xfail) full disk and a directory that needs a new block: inode without a name (V7 wdir)
"""
import re
import struct

import pytest

import test_plus_cpa_k63 as k63
import test_plus_cpa_k64 as k64
from test_plus_cpa_lader import _need
from test_plus_gide_platte import _abbild, _lba
from test_plus_gide_werkzeuge import FS
from test_plus_gide_wurzel import (BAU, FSIZE, SWAPENDE, SWAP_C, Lauf, abbild_bauen, ergebnis, meldungen_fsck, muster,
                                   programme, sauber)  # noqa: F401  (programme is a fixture)

gast = pytest.mark.gast
UNIT, ISIZE, ENOSPC = BAU.UNIT, BAU.ISIZE, 28
INODES = (ISIZE - 2) * 8
REST = 250                          # blocks the host leaves free for the guest
ALT = {"old/a": (700, 31), "old/b": (20 * 512, 32), "old/c": (200 * 512 + 7, 33), "old/sub/d": (40000, 34)}
CAP = 60_000_000_000


# ------------------------------------------------------------------------------------------------------------- host side

def soll(size, seed):
    return k63.soll(size, seed)


def belegung(n):
    """Blocks of a file of n data blocks (indirect blocks included)."""
    t = n + (1 if n > 10 else 0)
    if n > 138:
        t += 1 + (n - 138 + 127) // 128
    return t


def fueller(frei, rest=REST):
    """Data blocks of the file that leaves about `rest` of `frei` blocks free."""
    n = frei - rest
    while belegung(n) > frei - rest:
        n -= 1
    return n


def einheit5(alt=None, rest=None, extra=None):
    """A file system for unit 5.  alt: {path: (size, seed)}; rest: leave about that many blocks free (file "fill"), 0: not one
    block (files "fill" and "last"); extra(fs): more entries.  -> (Dateisystem, image bytes)."""
    def einmal(n, m=0):
        fs = BAU.Dateisystem(UNIT)
        for d in ("lost+found", "new"):
            fs.mkdir(d)
        for pfad, (size, seed) in (alt or {}).items():
            teile = pfad.split("/")
            for i in range(1, len(teile)):
                fs.mkdir("/".join(teile[:i]))
            fs.datei(pfad, soll(size, seed))
        if extra:
            extra(fs)
        if n:
            fs.datei("fill", soll(n * 512, 30))
        if m:
            fs.datei("last", soll(m * 512, 30))
        return fs, fs.abschliessen({"lost+found": 62})
    fs, d = einmal(0)
    if rest is not None:
        n = fueller(fs.frei, rest)
        fs, d = einmal(n)
        if rest == 0 and fs.frei:
            fs, d = einmal(n, fueller(fs.frei, 0))
    return fs, d


def abbild(tmp_path, programme, dateien, einheit=None, zusatz=None, name="start.img.gz"):
    """Start image: root from the MUTOS disks plus `dateien` (scripts), unit 5 replaced by `einheit` (bytes)."""
    import gzip
    ziel = abbild_bauen(str(tmp_path / name), programme, zusatz=dict(dateien, **(zusatz or {})))
    if einheit is not None:
        bild = bytearray(_abbild(ziel))
        BAU.schreiben(bild, "G", einheit)
        with gzip.open(ziel, "wb", compresslevel=1) as f:
            f.write(bild)
    return ziel


def ablegen(fs, pfad):
    nr = fs.walk().get(pfad)
    assert nr, "no file %s in the image" % pfad
    return fs.data(nr)


def gleich(fs, dateien, praefix="/"):
    """Every file of `dateien` on the file system equals its pattern."""
    for pfad, (size, seed) in dateien.items():
        assert ablegen(fs, praefix + pfad) == soll(size, seed), pfad


def geschrieben(text):
    """-> {path: (bytes, errno)} of the k63 `w` lines."""
    return {m[0]: (int(m[1]), int(m[2])) for m in re.findall(r"w (\S+) (\d+) errno=(\d+)", text)}


def verifiziert(text, dateien, praefix):
    ok = {m[0]: int(m[1]) for m in re.findall(r"v (\S+) ok (\d+)", text)}
    assert ok == {praefix + n: s for n, (s, _) in dateien.items()}, text


def k63_v(dateien, praefix):
    return ["./k63 v %s%s %d %d" % (praefix, n, s, k) for n, (s, k) in dateien.items()]


def anhaengen(befehle, datei):
    """The commands with their output appended to `datei` (no sub shell)."""
    return [b + " >>%s 2>&1" % datei for b in befehle]


def pruefen(dev, wohin):
    return ["sync", "/etc/icheck %s >%s/icheck 2>&1" % (dev, wohin), "/etc/dcheck %s >%s/dcheck 2>&1" % (dev, wohin),
            "/bin/df %s >%s/df 2>&1" % (dev, wohin), "/etc/fsck -n %s >%s/fsck 2>&1" % (dev, wohin)]


def werkzeuge_sauber(lies, frei, dev, zaehler_eins_zu_hoch=False):
    """zaehler_eins_zu_hoch: after `icheck -s` of the original icheck s_tfree counts the end mark of the free list as well
    (V7 makefree; the same as in test_plus_cpa_k64.py), so fsck reports the free block count and nothing else."""
    ic = lies("icheck")
    assert not re.search(r"bad|dup|error|Bad", ic), ic
    assert k64._zahl(ic, "missing") == 0 and k64._zahl(ic, "free") == frei, ic
    assert lies("dcheck").strip() == dev + ":", lies("dcheck")
    assert k64._df(lies("df")) == frei, lies("df")
    fsck = lies("fsck")
    if zaehler_eins_zu_hoch:
        assert "FREE BLK COUNT WRONG IN SUPERBLK" in fsck, fsck
        fsck = fsck.replace("FREE BLK COUNT WRONG IN SUPERBLK", "")
    meldungen_fsck(fsck)


def neu_lauf(*programme_c):
    lf = Lauf()
    for n, t in programme_c:
        lf.datei("tmp/w/" + n, t)
    return lf


def nicht_in_dateien(bild, meldung=""):
    """No block of the swap area holds a block of one of the pattern files."""
    saaten = {s for _, s in ALT.values()} | {30, 51, 52, 53}
    treffer = []
    for bn in range(FSIZE, SWAPENDE):
        b = bild[_lba(1, bn) * 512:_lba(1, bn) * 512 + 512]
        seed, nr = struct.unpack(">HH", b[:4])
        if seed in saaten and b == k63.soll_block(seed, nr):
            treffer.append((bn, seed, nr))
    assert not treffer, (meldung, treffer[:10])


# ------------------------------------------------------------------------------------------------------------- full disk

@gast
def test_voll_datendiskette(tmp_path, programme):
    _need()
    fs0, d = einheit5(ALT, rest=REST)
    assert REST - 3 <= fs0.frei <= REST + 3, fs0.frei
    lf = neu_lauf(("k63.c", k63.K63_C))
    lf.schritt("cc -o k63 k63.c >/tmp/r/cc 2>&1", "/etc/mount /dev/rk5 /usr2")
    lf.schritt("./k63 w /usr2/new/n1 -1 51 >/tmp/r/w1 2>&1", *anhaengen(k63_v(ALT, "/usr2/"), "/tmp/r/v1"))
    lf.zeilen.append("screen")
    lf.schritt("/bin/df /dev/rk5 >/tmp/r/dfvoll 2>&1", "ls -l /usr2/new >/tmp/r/ls 2>&1")
    bleibt = {n: v for n, v in ALT.items() if n != "old/c"}
    lf.schritt("/bin/rm /usr2/old/c /usr2/new/n1", "./k63 w /usr2/new/n2 100000 52 >/tmp/r/w2 2>&1",
               "./k63 w /usr2/new/n3 -1 53 >/tmp/r/w3 2>&1")
    lf.schritt(*anhaengen(k63_v(bleibt, "/usr2/") + ["./k63 v /usr2/new/n2 100000 52", "./k63 v /usr2/new/n3 -1 53"], "/tmp/r/v2"))
    lf.schritt("/etc/umount /dev/rk5", *pruefen("/dev/rrk5", "/tmp/r"))
    start = abbild(tmp_path, programme, lf.dateien, einheit=d)
    log, schirm, wurzel, bild = lf.starten(str(tmp_path), programme, bild=start)
    r = lambda n: ergebnis(wurzel, n)
    for n in ("w1", "w2", "w3", "dfvoll", "icheck", "dcheck", "df", "fsck"):
        print("--- %s:\n%s" % (n, r(n).strip()))
    n1, fehler = geschrieben(r("w1"))["/usr2/new/n1"]
    assert fehler == ENOSPC and (REST - 6) * 512 <= n1 <= REST * 512, (n1, fehler)
    assert "no space on dev 4/5" in log
    verifiziert(r("v1"), ALT, "/usr2/")
    assert k64._df(r("dfvoll")) == 0, r("dfvoll")
    assert geschrieben(r("w2"))["/usr2/new/n2"] == (100000, 0), r("w2")
    n3, fehler = geschrieben(r("w3"))["/usr2/new/n3"]
    assert fehler == ENOSPC and n3 > 0, r("w3")
    neu = dict(bleibt, **{"new/n2": (100000, 52), "new/n3": (n3, 53)})
    verifiziert(r("v2"), neu, "/usr2/")
    u5 = FS(bild, 2)
    assert u5.check() == [], u5.check()[:10]
    assert u5.free() == [], len(u5.free())
    gleich(u5, neu)
    assert ablegen(u5, "/fill") == soll(len(ablegen(u5, "/fill")), 30)
    belegt = {b for i in range(2, INODES + 1) if u5.inode(i)[0] for t in u5.blocks(i) for b in t}
    assert max(belegt) == UNIT - 1 and len(belegt) == UNIT - ISIZE
    werkzeuge_sauber(r, 0, "/dev/rrk5")


@gast
def test_voll_wurzel(tmp_path, programme):
    _need()
    zusatz = {n: (soll(s, k), 0o644) for n, (s, k) in ALT.items()}
    frei = BAU.bauen(str(tmp_path / "mass.img.gz"), programme, zusatz=zusatz, ausgabe=lambda *a: None)["free"]
    # the guest compiles two programs and writes its scripts into the same root: leave more than on the data unit
    nfill = fueller(frei, 3 * REST)
    zusatz["fill"] = (soll(nfill * 512, 30), 0o644)
    lf = neu_lauf(("k63.c", k63.K63_C), ("swap.c", SWAP_C))
    lf.schritt("cc -o k63 k63.c", "cc -o swap swap.c", "/etc/mount /dev/rk5 /usr2", "mkdir /usr2/r")
    lf.schritt("./k63 w /tmp/w/n1 -1 51 >/usr2/r/w1 2>&1", *anhaengen(k63_v(ALT, "/"), "/usr2/r/v1"))
    lf.zeilen.append("screen")
    lf.schritt("sync", "/bin/df /dev/rk4 >/usr2/r/dfvoll 2>&1", "./swap >/usr2/r/swap 2>&1", cap=CAP)
    # the full system still works: read, list, start programs, write to the other unit; a new file in the full root stays empty
    lf.schritt("ls -l / >/usr2/r/ls 2>&1", "cp /etc/motd /usr2/r/motd", "echo hallo >/tmp/w/klein", "date >/usr2/r/date")
    bleibt = {n: v for n, v in ALT.items() if n != "old/c"}
    lf.schritt("/bin/rm /old/c /tmp/w/n1", "./k63 w /tmp/w/n2 -1 52 >/usr2/r/w2 2>&1")
    lf.schritt(*anhaengen(k63_v(bleibt, "/") + ["./k63 v /tmp/w/n2 -1 52"], "/usr2/r/v2"))
    lf.schritt("/bin/rm /tmp/w/klein", *pruefen("/dev/rrk4", "/usr2/r"))
    start = abbild(tmp_path, programme, lf.dateien, zusatz=zusatz)
    log, schirm, fs, bild = lf.starten(str(tmp_path), programme, bild=start)
    u5 = FS(bild, 2)
    r = lambda n: ablegen(u5, "/r/" + n).decode("latin-1")
    for n in ("w1", "w2", "dfvoll", "swap", "icheck", "dcheck", "df", "fsck"):
        print("--- %s:\n%s" % (n, r(n).strip()))
    n1, fehler = geschrieben(r("w1"))["/tmp/w/n1"]
    assert fehler == ENOSPC and n1 > 100 * 512, r("w1")
    assert "no space on dev 4/4" in log
    verifiziert(r("v1"), ALT, "/")
    assert k64._df(r("dfvoll")) == 0, r("dfvoll")
    assert "ok 10 of 10" in r("swap") and r("swap").count("bad 0") == 10, r("swap")
    assert r("ls").count("\n") > 8 and r("date").strip() and r("motd") == ablegen(fs, "/etc/motd").decode("latin-1")
    n2, fehler = geschrieben(r("w2"))["/tmp/w/n2"]
    assert fehler == ENOSPC and n2 > 200 * 512, r("w2")           # /old/c and n1 are free again
    neu = dict(bleibt, **{"tmp/w/n2": (n2, 52)})
    verifiziert(r("v2"), neu, "/")
    assert fs.fsize == FSIZE and fs.check() == [], fs.check()[:10]      # check(): no block at or above 13952
    gleich(fs, neu)
    assert ablegen(fs, "/fill") == soll(nfill * 512, 30)
    d = _abbild(bild)
    nicht_in_dateien(d, "file data in the swap area")
    fundorte = {(k, bn) for bn in range(FSIZE, SWAPENDE) for k in range(10)
                if muster(k) in d[_lba(1, bn) * 512:_lba(1, bn) * 512 + 512]}
    assert len({k for k, _ in fundorte}) >= 5, "hardly anything was swapped"
    # /tmp/w/klein was removed again: exactly the blocks it did not take are free
    werkzeuge_sauber(r, len(fs.free()), "/dev/rrk4")


# ---------------------------------------------------------------------------------------------------------------- inodes

def viele(fs, frei):
    """Empty files in directories v0.. until only `frei` inodes are unused."""
    k = 0
    while INODES - fs.ino > frei:
        if k % 500 == 0:
            fs.mkdir("v%d" % (k // 500))
        else:
            fs.datei("v%d/f%d" % (k // 500, k), b"")
        k += 1


@gast
def test_inodes_alle(tmp_path, programme):
    _need()
    fs0, d = einheit5(ALT, extra=lambda fs: viele(fs, 40))
    frei = INODES - fs0.ino
    assert frei == 40
    lf = neu_lauf(("k64.c", k64.K64_C))
    lf.schritt("cc -o k64 k64.c >/tmp/r/cc 2>&1", "/etc/mount /dev/rk5 /usr2")
    lf.schritt("./k64 f /usr2/new f 0 100 >/tmp/r/a 2>&1", cap=CAP)
    lf.zeilen.append("screen")
    lf.schritt("./k64 d /usr2/new d 0 1 >/tmp/r/b 2>&1", "./k64 f /usr2/new h 0 1 >>/tmp/r/b 2>&1",
               "/etc/mknod /usr2/new/x c 1 1 >/tmp/r/mknod 2>&1", "echo y >/usr2/new/y", "ls /usr2/new >/tmp/r/ls1", cap=CAP)
    lf.schritt("/bin/rm /usr2/new/f0 /usr2/new/f1 /usr2/new/f2", "./k64 f /usr2/new g 0 100 >/tmp/r/c 2>&1",
               "/bin/rm /usr2/new/g0", "mkdir /usr2/new/m >/tmp/r/mkdir 2>&1", "./k64 f /usr2/new i 0 1 >/tmp/r/e 2>&1", cap=CAP)
    lf.schritt(*anhaengen(["./k64 f /usr2/new j 0 1"], "/tmp/r/e"), cap=CAP)
    lf.schritt("/etc/umount /dev/rk5", *pruefen("/dev/rrk5", "/tmp/r"), cap=CAP)
    start = abbild(tmp_path, programme, lf.dateien, einheit=d)
    log, schirm, wurzel, bild = lf.starten(str(tmp_path), programme, bild=start)
    r = lambda n: ergebnis(wurzel, n)
    for n in ("a", "b", "c", "e", "mknod", "mkdir", "icheck", "dcheck", "df", "fsck"):
        print("--- %s:\n%s" % (n, r(n).strip()))
    assert k64._angelegt(r("a"))[("f", "/usr2/new/f")] == [(frei, ENOSPC)], r("a")
    assert "Out of inodes on dev 4/5" in log
    b = k64._angelegt(r("b"))
    assert b[("d", "/usr2/new/d")] == [(0, ENOSPC)] and b[("f", "/usr2/new/h")] == [(0, ENOSPC)], r("b")
    namen = r("ls1").split()
    assert not {"x", "y", "d0", "h0"} & set(namen) and len(namen) == frei, namen
    assert k64._angelegt(r("c"))[("f", "/usr2/new/g")] == [(3, ENOSPC)], r("c")
    e = k64._angelegt(r("e"))                       # g0 removed: mkdir takes its inode, nothing is left
    assert e[("f", "/usr2/new/i")] == [(0, ENOSPC)] and e[("f", "/usr2/new/j")] == [(0, ENOSPC)], r("e")
    u5 = FS(bild, 2)
    assert u5.check() == [], u5.check()[:10]
    w = u5.walk()
    assert "/new/m" in w and "/new/g1" in w and "/new/g0" not in w
    assert all(u5.inode(i)[0] for i in range(1, INODES + 1)), "an inode is unused"
    gleich(u5, ALT)
    assert re.search(r"files +%d " % INODES, r("icheck")), r("icheck")
    werkzeuge_sauber(r, len(u5.free()), "/dev/rrk5")


# --------------------------------------------------------------------------------------------------------------- icheck -s

def freiliste(d, liste):
    return bytes(k64._freiliste_setzen(d, liste))


@gast
@pytest.mark.parametrize("fall", ["teils", "voll"])
def test_icheck_s(tmp_path, programme, fall):
    _need()
    fs0, d = einheit5(ALT, rest=0 if fall == "voll" else None)
    assert fall != "voll" or fs0.frei == 0, fs0.frei
    # the damaged list: blocks of files (they would be handed out again), one block twice, one outside the disk; the rest is lost
    c = fs0.pfade["old/c"]
    drin = struct.unpack(">I", b"\0" + d[1024 + (c - 1) * 64 + 12:1024 + (c - 1) * 64 + 15])[0]
    if fall == "teils":
        erster = struct.unpack(">I", d[512 + 8 + 4 * 1:512 + 8 + 4 * 2])[0]
        boese = [0, 20000, drin, erster, erster]
    else:
        boese = [0, drin, drin + 1, ISIZE]
    d = freiliste(d, boese)
    nfrei = fs0.frei
    lf = neu_lauf(("k63.c", k63.K63_C))
    lf.schritt("cc -o k63 k63.c >/tmp/r/cc 2>&1", "/etc/icheck /dev/rrk5 >/tmp/r/vorher 2>&1",
               "/etc/icheck -s /dev/rrk5 >/tmp/r/s 2>&1")
    lf.schritt("mkdir /tmp/r/1", *pruefen("/dev/rrk5", "/tmp/r/1"))
    lf.schritt("/etc/mount /dev/rk5 /usr2")
    lf.schritt(*anhaengen(k63_v(ALT, "/usr2/"), "/tmp/r/v1"))
    bleibt = dict(ALT)
    if fall == "voll":
        del bleibt["old/c"]
        lf.schritt("/bin/rm /usr2/old/c")
        laenge = -1
    else:
        laenge = 300000
    lf.schritt("./k63 w /usr2/new/n1 %d 51 >/tmp/r/w 2>&1" % laenge)
    lf.schritt(*anhaengen(k63_v(bleibt, "/usr2/") + ["./k63 v /usr2/new/n1 %d 51" % laenge], "/tmp/r/v2"))
    lf.schritt("/etc/umount /dev/rk5", *pruefen("/dev/rrk5", "/tmp/r"))
    start = abbild(tmp_path, programme, lf.dateien, einheit=d)
    vorher = FS(start, 2)
    assert vorher.check() != []
    log, schirm, wurzel, bild = lf.starten(str(tmp_path), programme, bild=start)
    r = lambda n: ergebnis(wurzel, n)
    for n in ("vorher", "s", "1/icheck", "1/fsck", "w", "icheck", "df", "fsck"):
        print("--- %s:\n%s" % (n, r(n).strip()[:1500]))
    assert re.search(r"\d+ dup; inode=", r("vorher")), r("vorher")
    werkzeuge_sauber(lambda n: r("1/" + n), nfrei, "/dev/rrk5", zaehler_eins_zu_hoch=True)
    verifiziert(r("v1"), ALT, "/usr2/")
    n1, fehler = geschrieben(r("w"))["/usr2/new/n1"]
    assert fehler == (ENOSPC if fall == "voll" else 0) and n1 > 0, r("w")
    neu = dict(bleibt, **{"new/n1": (n1, 51)})
    verifiziert(r("v2"), neu, "/usr2/")
    u5 = FS(bild, 2)
    assert u5.check() == [], u5.check()[:10]
    gleich(u5, neu)
    assert "no space" not in log or fall == "voll"
    assert not re.search(r"bad block|dup on|bad count|Bad free", log, re.I)
    # on the full unit alloc() sets the counter to 0 at "no space" and it is right again; else it stays one too high
    zuviel = 0 if fall == "voll" else 1
    assert u5.tfree == len(u5.free()) + zuviel, (u5.tfree, len(u5.free()))
    werkzeuge_sauber(r, len(u5.free()), "/dev/rrk5", zaehler_eins_zu_hoch=bool(zuviel))


# -------------------------------------------------------------------------------------------- kept evidence of defects

def test_inode1_belegt():
    """mkfs bflist: inode 1 is a regular file without permissions, links and blocks, and s_tinode does not count it as free."""
    fs = BAU.Dateisystem(UNIT)
    d = fs.abschliessen()
    ino1 = d[1024:1088]
    assert struct.unpack(">HHHHI", ino1[:12]) == (0o100000, 0, 0, 0, 0) and not any(ino1[12:52]), ino1.hex()
    belegt = sum(1 for i in range(INODES) if d[1024 + i * 64:1026 + i * 64] != b"\0\0")
    assert belegt == 2 and struct.unpack(">H", d[512 + 0x1A6:512 + 0x1A8])[0] == INODES - belegt


@gast
@pytest.mark.parametrize("wo", ["usr2", "wurzel"])
def test_inode1_frei(tmp_path, programme, wo):
    """A free inode 1 would be found again and again by ialloc() (V7 code) once no other inode is free: the creating process
    would loop in the kernel.  The builder's file systems, filled with empty files to the last few inodes."""
    _need()
    lf = neu_lauf(("k64.c", k64.K64_C))
    if wo == "usr2":
        fs0, d = einheit5(extra=lambda fs: viele(fs, 3))
        ziel, dev, zusatz = "/usr2/new", "4/5", {}
        lf.schritt("cc -o k64 k64.c >/tmp/r/cc 2>&1", "/etc/fsck -n /dev/rrk5 >/tmp/r/fsck 2>&1", "/etc/mount /dev/rk5 /usr2")
    else:
        d, ziel, dev = None, "/tmp/w", "4/4"
        lf.schritt("cc -o k64 k64.c >/tmp/r/cc 2>&1")
        lf.datei("tmp/r/a", b"")
    lf.schritt("./k64 f %s f 0 100 >/tmp/r/a 2>&1" % ziel, cap=3_000_000_000)
    if wo == "wurzel":                          # fill the root: empty files until about 20 inodes are unused (cc needs some)
        lf.datei("tmp/w/k64.c", k64.K64_C)
        belegt = BAU.bauen(str(tmp_path / "mass.img.gz"), programme, zusatz=lf.dateien, ausgabe=lambda *a: None)["inodes"]
        zusatz, k = {}, 0
        while INODES - belegt > 20:
            if k % 500 == 0:
                belegt += 1                     # the new directory
            zusatz["z%d/f%d" % (k // 500, k)] = (b"", 0o644)
            belegt, k = belegt + 1, k + 1
    start = abbild(tmp_path, programme, lf.dateien, einheit=d, zusatz=zusatz)
    log, schirm, wurzel, bild = lf.starten(str(tmp_path), programme, bild=start, wanduhr=3600)
    angelegt = k64._angelegt(ergebnis(wurzel, "a"))[("f", "%s/f" % ziel)]
    print(angelegt)
    assert angelegt[0][1] == ENOSPC and angelegt[0][0] > 0, angelegt
    assert "Out of inodes on dev %s" % dev in log
    u = FS(bild, 2 if wo == "usr2" else 1)
    assert u.check() == [], u.check()[:10]
    assert all(u.inode(i)[0] for i in range(1, INODES + 1)), "an inode is unused"
    if wo == "usr2":                            # the fresh file system, before it was mounted: not one complaint of fsck
        meldung = ergebnis(wurzel, "fsck")
        assert not re.search("BAD|DUP|UNREF|WRONG|INCORRECT|MODIFIED", meldung), meldung


@gast
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="V7 wdir() ignores the error of writei(): on a full disk a directory "
                   "that needs a new block keeps no entry, but the inode stays allocated with link count 1.")
def test_verzeichnis_voll(tmp_path, programme):
    """Full unit, directory "eng" with exactly one block of entries: creating a file there fails and must leave the disk consistent."""
    _need()

    def eng(fs):
        fs.mkdir("eng")
        for i in range(30):                     # . and .. and 30 names: the block of 32 entries is full
            fs.datei("eng/f%d" % i, b"")
    fs0, d = einheit5(rest=0, extra=eng)
    assert fs0.frei == 0, fs0.frei
    lf = neu_lauf(("k63.c", k63.K63_C))
    lf.schritt("cc -o k63 k63.c >/tmp/r/cc 2>&1", "/etc/mount /dev/rk5 /usr2")
    lf.schritt("./k63 w /usr2/eng/neu 0 52 >/tmp/r/neu 2>&1", "ls /usr2/eng >/tmp/r/ls", "/etc/umount /dev/rk5",
               *pruefen("/dev/rrk5", "/tmp/r"))
    start = abbild(tmp_path, programme, lf.dateien, einheit=d)
    log, schirm, wurzel, bild = lf.starten(str(tmp_path), programme, bild=start)
    r = lambda n: ergebnis(wurzel, n)
    print(r("neu"), r("fsck"), r("dcheck"))
    assert "errno=%d" % ENOSPC in r("neu") and "neu" not in r("ls").split(), (r("neu"), r("ls"))
    u5 = FS(bild, 2)
    assert u5.check() == [], u5.check()[:10]
