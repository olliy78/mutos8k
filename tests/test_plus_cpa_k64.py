"""Guard for plan 54a K6.4: the V7 file system tools on format 1 disks (wega_ds80_9x512, 1440 blocks) as MUTOS unit 3.

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL like test_plus_cpa_k63.py (same boot set-up, imported from there).
icheck/dcheck/ncheck/df/mkfs/clri are the original binaries of the CMD disk; fsck is userspace/ergaenzung/fsck/fertig.

test_freiliste: icheck -s on a damaged free list of a partly filled and of a full disk; files unchanged, refill to ENOSPC.
test_alle_inodes_und_fsck: all 456 inodes of `mkfs /dev/rrk3 1440` in use, directories with indirect block, "Out of inodes";
  then a copy of that disk is damaged on the host and repaired by fsck.
test_grenzen: mkfs from a prototype with 1200 inodes and 1101 directories: ncheck HSIZE (1103), dcheck link count byte;
  mkfs with 11400 inodes: no table of icheck/dcheck/ncheck/fsck overflows (fsck without scratch file).
test_mkfs_proto_und_clri: mkfs from a prototype with files, the 128 block limit of mkfs, then clri + icheck -s + rm.
K64_ARBEIT=<dir> keeps the work files there.
"""
import os
import re
import shutil
import struct

import pytest

import test_plus_cpa_k63 as k63
from test_plus_cpa_k61 import _kern
from test_plus_cpa_lader import _need

gast = pytest.mark.gast
BLOECKE, FSNAME, ENOSPC = k63.BLOECKE, k63.FSNAME, k63.ENOSPC
WERKZEUGE = k63.WERKZEUGE + ("etc/clri",)
FSCK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "userspace", "ergaenzung", "fsck",
                    "fertig", "fsck.bin")
HSIZE = 1103                    # userspace/ncheck/ncheck.c
ZAEHLER = ("wega.inode.zaehler",)   # icheck -s writes s_tinode = 0 (V7 makefree); the kernel never recounts it

K64_C = """extern int errno;
char pfad[128], punkt[132];

/* k64 d|f parent prefix first count: directories (mknod/link, as mkdir does) or empty files parent/prefix<i> */
main(argc, argv)
char **argv;
{
	int i, n, fd, von;

	von = atoi(argv[4]);
	n = atoi(argv[5]);
	for (i = 0; i < n; i++) {
		sprintf(pfad, "%s/%s%d", argv[2], argv[3], von + i);
		errno = 0;
		if (argv[1][0] == 'd') {
			if (mknod(pfad, 040755, 0) < 0)
				break;
			sprintf(punkt, "%s/.", pfad);
			if (link(pfad, punkt) < 0)
				break;
			sprintf(punkt, "%s/..", pfad);
			if (link(argv[2], punkt) < 0)
				break;
		} else {
			fd = creat(pfad, 0644);
			if (fd < 0)
				break;
			close(fd);
		}
	}
	printf("k %s %s/%s %d errno=%d\\n", argv[1], argv[2], argv[3], i, errno);
	exit(0);
}
"""


def _k64(art, vater, prefix, von, n):
    return "k64 %s %s %s %d %d\n" % (art, vater, prefix, von, n)


def _angelegt(text):
    """-> {(kind, parent/prefix): [(count, errno), ...]}"""
    aus = {}
    for art, p, n, e in re.findall(r"^k (\w) (\S+) (\d+) errno=(\d+)", text, re.M):
        aus.setdefault((art, p), []).append((int(n), int(e)))
    return aus


# ---------------------------------------------------------------- host side view of the raw image

class Bild:
    """Raw image (block n = byte n*512): inodes, directory tree, free list.  Never asserts by itself."""

    def __init__(self, d):
        self.d = d
        self.sb = k63.superblock(d)
        self.isize, self.fsize = self.sb["isize"], self.sb["fsize"]
        self.ninodes = (self.isize - 2) * 8
        self.inodes = {}                # allocated: number -> (mode, nlink, size, data blocks, indirect blocks)
        for i in range(1, self.ninodes + 1):
            p = d[1024 + (i - 1) * 64:1024 + i * 64]
            mode, nlink, size = struct.unpack(">HhxxxxI", p[:12])
            if mode:
                daten, ind = [], []
                if mode & 0o170000 in (0o040000, 0o100000):
                    for k in range(13):
                        self._baum(int.from_bytes(p[12 + 3 * k:15 + 3 * k], "big"), max(0, k - 9), daten, ind)
                self.inodes[i] = (mode, nlink, size, daten, ind)
        self.namen, self.eintraege, self.bezug = {}, [], {}
        self._gehe(2, "")

    def block(self, n):
        return self.d[n * 512:(n + 1) * 512]

    def _baum(self, a, tiefe, daten, ind):
        if not a:
            return
        if not tiefe:
            daten.append(a)
            return
        ind.append(a)
        if a < self.fsize:
            for w in struct.unpack(">128I", self.block(a)):
                self._baum(w, tiefe - 1, daten, ind)

    def inhalt(self, i):
        size, daten = self.inodes[i][2], self.inodes[i][3]
        return b"".join(self.block(a) for a in daten if a < self.fsize)[:size]

    def _gehe(self, i, pfad):
        roh = self.inhalt(i)
        for k in range(0, len(roh), 16):
            ino = int.from_bytes(roh[k:k + 2], "big")
            name = roh[k + 2:k + 16].rstrip(b"\0").decode("latin-1")
            if not ino:
                continue
            self.bezug[ino] = self.bezug.get(ino, 0) + 1
            if name in (".", ".."):
                continue
            self.namen[pfad + name] = ino
            if ino in self.inodes and self.inodes[ino][0] & 0o170000 == 0o040000:
                self._gehe(ino, pfad + name + "/")

    def benutzt(self):
        return [a for v in self.inodes.values() for a in v[3] + v[4]]

    def frei(self):
        aus, nfree, liste = [], self.sb["nfree"], list(self.sb["free"])
        while 0 < nfree <= 50:
            nfree -= 1
            b = liste[nfree]
            if b == 0:
                break
            aus.append(b)
            if nfree == 0 and b < self.fsize:
                nfree = struct.unpack(">h", self.block(b)[:2])[0]
                liste = list(struct.unpack(">50I", self.block(b)[2:202]))
        return aus

    def fehler(self):
        """Inconsistencies as a list of strings (empty = consistent)."""
        aus = []
        b, f = self.benutzt(), self.frei()
        if len(b) != len(set(b)):
            aus.append("block used twice")
        if len(f) != len(set(f)) or set(b) & set(f):
            aus.append("free list: duplicates")
        if set(b) | set(f) != set(range(self.isize, self.fsize)):
            aus.append("blocks missing/outside: %d/%d" % (len(set(range(self.isize, self.fsize)) - set(b) - set(f)),
                                                          len((set(b) | set(f)) - set(range(self.isize, self.fsize)))))
        for i in range(2, self.ninodes + 1):
            soll = self.inodes[i][1] if i in self.inodes else 0
            if soll != self.bezug.get(i, 0):
                aus.append("inode %d: nlink %d, entries %d" % (i, soll, self.bezug.get(i, 0)))
        return aus


def _lies(pfad):
    with open(pfad, "rb") as f:
        return Bild(f.read())


def _schreibe(pfad, d):
    with open(pfad, "wb") as f:
        f.write(bytes(d))


def _freiliste_setzen(d, liste):
    """Replace the free list of the super block by `liste` (alloc takes it from the end)."""
    d = bytearray(d)
    d[512 + 6:512 + 8] = struct.pack(">h", len(liste))
    d[512 + 8:512 + 208] = struct.pack(">50I", *(list(liste) + [0] * (50 - len(liste))))
    return d


def _unveraendert(vorher, nachher):
    """Inode area and every block in use are byte identical (icheck -s may only write free blocks and the super block)."""
    assert vorher.d[1024:vorher.isize * 512] == nachher.d[1024:nachher.isize * 512]
    for a in vorher.benutzt():
        assert vorher.block(a) == nachher.block(a), a


def _zahl(text, wort):
    m = re.search(r"^%s +(\d+)" % wort, text, re.M)
    assert m, (wort, text)
    return int(m.group(1))


def _df(text):
    return int(text.strip().splitlines()[-1].split()[-1])


def _sauber(ic, dc=None):
    assert not re.search(r"bad|dup|error|Bad", ic) and _zahl(ic, "missing") == 0, ic
    if dc is not None:
        assert dc.strip() == "/dev/rrk3:", dc


def _pruefen(titel=""):
    return "".join("echo = %s%s\n%s /dev/rrk3\n" % (w, titel, w) for w in ("icheck", "dcheck", "df"))


def _arbeit(tmp_path, name):
    d = os.path.join(os.environ.get("K64_ARBEIT") or str(tmp_path), name)
    os.makedirs(d, exist_ok=True)
    return d


def _lauf(arbeit, monkeypatch, name, platte, skripte, extra=None):
    ex = {"k64.c": (K64_C.encode(), False)}
    ex.update(extra or {})
    erste = "cc -o k64 k64.c\n" + skripte[0]
    return k63._lauf(arbeit, monkeypatch, name, platte, [erste] + skripte[1:], extra=ex, werkzeug=WERKZEUGE)


def _fsck():
    with open(FSCK, "rb") as f:
        return {"fsck": (f.read(), True)}


def _konsole(arbeit, name):
    with open(os.path.join(arbeit, name, "lauf.log"), encoding="latin-1") as f:
        return f.read()


MOUNT, UMOUNT = "/etc/mount /dev/rk3 /mnt\n", "/etc/umount /dev/rk3\nsync\n"


# ---------------------------------------------------------------- (1) icheck -s

@gast
def test_freiliste(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = _arbeit(tmp_path, "frei")
    platte = os.path.join(arbeit, "daten.img")
    if os.path.exists(platte):
        os.remove(platte)
    k63._disktool("create", platte, "--fs", FSNAME, "--blocks", str(BLOECKE), "--label", "k64")
    alle = {"d1/a": (20 * 512, 31), "d1/b": (150 * 512 + 7, 32), "c": (700, 33), "d1/e": (60 * 512, 34),
            "f": (90 * 512, 35), "g": (5120, 36), "h": (40000, 37)}
    weg = ("d1/e", "g", "d1/a")
    bleibt = {n: v for n, v in alle.items() if n not in weg}

    s = (MOUNT + "mkdir /mnt/d1\n" + "".join(k63._w(n, *v) for n, v in alle.items())
         + "".join("rm -f /mnt/%s\n" % n for n in weg) + UMOUNT + _pruefen())
    aus, = _lauf(arbeit, monkeypatch, "fuellen", platte, [s])
    _sauber(k63._teil(aus, "icheck"), k63._teil(aus, "dcheck"))
    vorher = _lies(platte)
    assert not vorher.fehler(), vorher.fehler()
    nfrei = len(vorher.frei())
    assert nfrei > 800 and _df(k63._teil(aus, "df")) == nfrei

    # partly filled disk: duplicate inside the list, a block of a file, a bad number; the rest of the chain is lost
    x = vorher.inodes[vorher.namen["h"]][3][3]
    f1 = vorher.frei()[0]
    _schreibe(platte, _freiliste_setzen(vorher.d, [0, 5000, x, f1, f1]))
    kaputt = _lies(platte)
    s1 = ("echo = vorher\nicheck /dev/rrk3\necho = s\nicheck -s /dev/rrk3\necho rc=$?\n" + _pruefen())
    aus, = _lauf(arbeit, monkeypatch, "reparieren", platte, [s1])
    v = k63._teil(aus, "vorher")
    assert "%d dup; inode=0, class=free" % f1 in v and "%d dup; inode=0, class=free" % x in v, v
    assert "5000 bad; inode=0, class=free" in v and _zahl(v, "missing") == nfrei - 1, v
    assert k63._teil(aus, "s").split() == ["/dev/rrk3:", "rc=0"], aus
    _sauber(k63._teil(aus, "icheck"), k63._teil(aus, "dcheck"))
    assert _zahl(k63._teil(aus, "icheck"), "free") == nfrei == _df(k63._teil(aus, "df"))
    neu = _lies(platte)
    _unveraendert(kaputt, neu)
    assert not neu.fehler(), neu.fehler()
    print("partly filled: free %d; super block after icheck -s:" % nfrei, {k: neu.sb[k] for k in ("tfree", "tinode", "m", "n")})
    assert neu.sb["tinode"] == 0 and neu.sb["tfree"] == nfrei + 1, neu.sb     # makefree: bfree(0) counts too
    k63._host(arbeit, platte, bleibt, ("d1",), "nach_s", warnung=ZAEHLER)

    # refill with the rebuilt list
    s2 = (MOUNT + "echo = lesen\n" + k63._v(bleibt) + "echo = schreiben\n" + k63._w("fill", -1, 38) + UMOUNT + _pruefen())
    aus, = _lauf(arbeit, monkeypatch, "nachfuellen", platte, [s2])
    k63._verifiziert(k63._teil(aus, "lesen"), bleibt)
    w = k63._geschrieben(k63._teil(aus, "schreiben"))
    assert w["fill"][1] == ENOSPC, w
    _sauber(k63._teil(aus, "icheck"), k63._teil(aus, "dcheck"))
    assert _zahl(k63._teil(aus, "icheck"), "free") == 0
    konsole = _konsole(arbeit, "nachfuellen")
    assert not re.search(r"bad block|dup|bad count|Bad free", konsole, re.I), konsole[-3000:]
    voll_dateien = dict(bleibt, fill=(w["fill"][0], 38))
    ist, frei, benutzt = k63._host(arbeit, platte, voll_dateien, ("d1",), "voll", warnung=ZAEHLER)
    assert not frei and len(benutzt) == BLOECKE - k63.ISIZE

    # full disk: the damaged list hands out blocks in use
    voll = _lies(platte)
    b = voll.inodes[voll.namen["d1/b"]]
    boese = [b[4][0], voll.inodes[voll.namen["d1"]][3][0], b[3][100]]       # indirect, directory, data block
    _schreibe(platte, _freiliste_setzen(voll.d, [0] + boese))
    kaputt = _lies(platte)
    s3 = ("echo = vorher\nicheck /dev/rrk3\necho = s\nicheck -s /dev/rrk3\n" + _pruefen("0")
          + MOUNT + "echo = nochvoll\n" + k63._w("x", 100, 39) + "rm -f /mnt/x\n" + UMOUNT)
    s4 = (MOUNT + "rm -f /mnt/d1/b /mnt/c\necho = schreiben\n" + k63._w("fill2", -1, 40) + "echo = lesen\n"
          + k63._v({n: v for n, v in voll_dateien.items() if n not in ("d1/b", "c", "fill")}) + UMOUNT + _pruefen("1"))
    aus1, aus2 = _lauf(arbeit, monkeypatch, "voll_rep", platte, [s3, s4])
    v = k63._teil(aus1, "vorher")
    for a in boese:
        assert "%d dup; inode=0, class=free" % a in v, v
    _sauber(k63._teil(aus1, "icheck0"), k63._teil(aus1, "dcheck0"))
    assert _zahl(k63._teil(aus1, "icheck0"), "free") == 0
    print("df after icheck -s on the full disk:", k63._teil(aus1, "df0").strip())
    assert k63._geschrieben(k63._teil(aus1, "nochvoll"))["x"] == (0, ENOSPC), aus1
    w = k63._geschrieben(k63._teil(aus2, "schreiben"))
    assert w["fill2"][1] == ENOSPC and w["fill2"][0] > 100 * 512, w
    _sauber(k63._teil(aus2, "icheck1"), k63._teil(aus2, "dcheck1"))
    konsole = _konsole(arbeit, "voll_rep")
    assert not re.search(r"bad block|dup on|bad count|Bad free", konsole, re.I), konsole[-3000:]
    ende = {n: v for n, v in voll_dateien.items() if n not in ("d1/b", "c")}
    ende["fill2"] = (w["fill2"][0], 40)
    k63._verifiziert(k63._teil(aus2, "lesen"), {n: v for n, v in voll_dateien.items() if n not in ("d1/b", "c", "fill")})
    ist, frei, benutzt = k63._host(arbeit, platte, ende, ("d1",), "ende", warnung=ZAEHLER)
    assert not frei


# ---------------------------------------------------------------- (2) all inodes, (5) fsck

@gast
def test_alle_inodes_und_fsck(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = _arbeit(tmp_path, "inodes")
    platte = os.path.join(arbeit, "inodes.img")
    _schreibe(platte, b"\xe5" * (BLOECKE * 512))
    daten = {"dat/a": (20 * 512, 41), "dat/b": (150 * 512, 42), "dat/c": (700, 43)}
    kette = "".join(_k64("d", "/mnt" + "/t0" * k, "t", 0, 1) for k in range(12))
    s1 = ("date 8706011200\necho = mkfs\nmkfs /dev/rrk3 %d\n" % BLOECKE + MOUNT
          + "mkdir /mnt/lost+found /mnt/gross /mnt/sub /mnt/dat /mnt/rest\n"
          + _k64("f", "/mnt/lost+found", "x", 0, 40) + "rm -f /mnt/lost+found/*\n"    # 40 empty slots for fsck
          + _k64("f", "/mnt/gross", "g", 0, 340) + _k64("d", "/mnt/sub", "s", 0, 40) + kette
          + "".join(k63._w(n, *v) for n, v in daten.items()))
    s2 = ("echo = rest\n" + _k64("f", "/mnt/rest", "r", 0, 200) + "echo = mehr\nmkdir /mnt/zuviel\n"
          + k63._w("zuviel2", 10, 44) + k63._w("dat/c", *daten["dat/c"]) + _k64("d", "/mnt/sub", "u", 0, 1)
          + "rm -f /mnt/rest/r0\necho = wieder\n" + _k64("f", "/mnt/rest", "n", 0, 2)
          + UMOUNT + _pruefen() + "echo = ncheck\nncheck /dev/rrk3\necho = lesen\n" + MOUNT + k63._v(daten) + UMOUNT
          + "echo = fsck\nfsck -n /dev/rrk3\n")
    aus1, aus2 = _lauf(arbeit, monkeypatch, "anlegen", platte, [s1, s2], extra=_fsck())
    assert "isize = 456" in aus1, aus1
    a = _angelegt(aus1)
    assert a[("f", "/mnt/gross/g")] == [(340, 0)] and a[("d", "/mnt/sub/s")] == [(40, 0)], a
    nrest, err = _angelegt(aus2)[("f", "/mnt/rest/r")][0]
    # inodes: 1 (bad blocks), root, 5 + 340 + 40 + 12 + 3 directories and files
    assert (nrest, err) == (456 - 2 - 5 - 340 - 40 - 12 - 3, ENOSPC), (nrest, err)
    assert _angelegt(aus2)[("d", "/mnt/sub/u")] == [(0, ENOSPC)], aus2
    assert _angelegt(aus2)[("f", "/mnt/rest/n")] == [(1, ENOSPC)], aus2
    assert "w /mnt/zuviel2 creat errno=%d" % ENOSPC in aus2, aus2
    print("messages when out of inodes:", k63._teil(aus2, "mehr"))
    assert "Out of inodes on dev 4/3" in _konsole(arbeit, "anlegen")
    b = _lies(platte)
    assert len(b.inodes) == 456 and not b.fehler(), (len(b.inodes), b.fehler())
    assert len(b.inodes[b.namen["gross"]][3]) == 11 and len(b.inodes[b.namen["gross"]][4]) == 1
    ic = k63._teil(aus2, "icheck")
    _sauber(ic, k63._teil(aus2, "dcheck"))
    assert re.search(r"files +456 ", ic), ic
    gefunden = {re.sub(r"/\.$", "", p).lstrip("/") for p in re.findall(r"^\d+\t(\S+)", k63._teil(aus2, "ncheck"), re.M)}
    assert gefunden == set(b.namen), set(b.namen) ^ gefunden
    print("ncheck of the 12 level path:", [p for p in gefunden if p.count("/") >= 10])
    k63._verifiziert(k63._teil(aus2, "lesen"), daten)
    k63._disktool("check", platte, "--full")
    print("fsck -n on the intact disk:\n" + k63._teil(aus2, "fsck"))
    print("super block:", {k: b.sb[k] for k in ("tfree", "tinode", "ninode")})
    shutil.copyfile(platte, os.path.join(arbeit, "inodes_gut.img"))

    # damage for fsck: cleared directory, block shared by two files, bad block number, wrong link count, broken free list
    d = bytearray(b.d)
    ino = lambda n: 1024 + (b.namen[n] - 1) * 64
    d[ino("t0/t0/t0"):ino("t0/t0/t0") + 64] = bytes(64)                      # like clri of a directory
    d[ino("dat/c") + 12:ino("dat/c") + 15] = b.inodes[b.namen["dat/a"]][3][2].to_bytes(3, "big")    # dup
    d[ino("dat/b") + 15:ino("dat/b") + 18] = (5000).to_bytes(3, "big")        # bad: second block of dat/b
    d[ino("gross/g7") + 2:ino("gross/g7") + 4] = struct.pack(">h", 3)         # link count
    f = b.frei()
    _schreibe(platte, _freiliste_setzen(d, [0, f[0], f[0], b.inodes[b.namen["dat/a"]][3][0]]))
    shutil.copyfile(platte, os.path.join(arbeit, "inodes_kaputt.img"))
    s = ("echo = vorher\nfsck -n /dev/rrk3\necho = repair\nfsck -y /dev/rrk3\necho rc=$?\necho = nachher\n"
         "fsck -n /dev/rrk3\n" + _pruefen())
    aus, = _lauf(arbeit, monkeypatch, "fsck", platte, [s], extra=_fsck())
    for t in ("vorher", "repair", "nachher"):
        print("== %s\n%s" % (t, k63._teil(aus, t)))
    rep = k63._teil(aus, "repair")
    for t in ("BAD I=", "DUP I=", "UNALLOCATED", "RECONNECT", "LINK COUNT", "SALVAGE", "Salvage Free List", "rc=0"):
        assert t in rep, (t, rep)
    assert "SCRATCH" not in aus and "?  yes" not in k63._teil(aus, "nachher") and "?  no" not in k63._teil(aus, "nachher")
    _sauber(k63._teil(aus, "icheck"), k63._teil(aus, "dcheck"))
    r = _lies(platte)
    assert not r.fehler(), r.fehler()
    k63._disktool("check", platte, "--full")
    weg = sorted(set(b.namen) - set(r.namen))
    print("names gone:", [n for n in weg if not n.startswith("t0/t0/t0")], "\nlost+found:",
          sorted(n for n in r.namen if n.startswith("lost+found/")))
    for n in set(b.namen) & set(r.namen):
        if b.namen[n] in b.inodes and not b.inodes[b.namen[n]][0] & 0o040000 and n not in ("dat/a", "dat/b", "dat/c"):
            assert r.inhalt(r.namen[n]) == b.inhalt(b.namen[n]), n


# ---------------------------------------------------------------- limits of the tables

def _proto(inodes, zeilen):
    return ("/dev/null\n%d %d\nd--755 0 0\n" % (BLOECKE, inodes) + "".join(z + "\n" for z in zeilen) + "$\n").encode()


def _verzeichnis(name, n):
    z = ["%s d--755 0 0" % name]
    for k in range(n):
        z += ["s%d d--755 0 0" % k, "$"]
    return z + ["$"]


@gast
def test_grenzen(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = _arbeit(tmp_path, "grenzen")
    platte = os.path.join(arbeit, "verz.img")
    _schreibe(platte, b"\xe5" * (BLOECKE * 512))
    # root + 1101 directories = 1102 = HSIZE - 1; "w" has 260 subdirectories (link count 262 > 255)
    zahlen = {"w": 260, "p0": 200, "p1": 200, "p2": 200, "p3": 200, "p4": 35}
    assert len(zahlen) + sum(zahlen.values()) + 1 == HSIZE - 1
    proto = _proto(1200, [z for n, k in zahlen.items() for z in _verzeichnis(n, k)])
    s1 = ("date 8706011200\necho = mkfs\nmkfs /dev/rrk3 proto\necho rc=$?\nsync\n" + _pruefen()
          + "echo = ncheck\nncheck /dev/rrk3 >nc\necho rc=$?\ncat nc\necho = fsck\nfsck -n /dev/rrk3\n")
    s2 = (MOUNT + _k64("d", "/mnt/p4", "z", 0, 1) + UMOUNT
          + "echo = ncheck2\nncheck /dev/rrk3 >nc2\necho rc=$?\ncat nc2\necho = dcheck2\ndcheck /dev/rrk3\n")
    extra = dict(_fsck(), proto=(proto, False))
    aus1, aus2 = _lauf(arbeit, monkeypatch, "verz", platte, [s1, s2], extra=extra)
    print(k63._teil(aus1, "mkfs"))
    assert "rc=0" in k63._teil(aus1, "mkfs")
    _sauber(k63._teil(aus1, "icheck"))
    w = _lies(platte)
    dc = k63._teil(aus1, "dcheck")
    print("dcheck:", dc)
    wino = w.namen["w"]
    assert re.findall(r"^(\d+)\t(\d+)\t(\d+)", dc, re.M) == [(str(wino), "255", "262")], dc
    nc = k63._teil(aus1, "ncheck")
    assert "rc=0" in nc and "out of core" not in nc, nc
    assert len(re.findall(r"^\d+\t/\S+/\.$", nc, re.M)) == 1101, len(nc.splitlines())
    print("fsck -n:", k63._teil(aus1, "fsck"))
    assert "SCRATCH" not in aus1 and "LINK COUNT" not in aus1, aus1
    assert _angelegt(aus2)[("d", "/mnt/p4/z")] == [(1, 0)], aus2
    nc2 = k63._teil(aus2, "ncheck2")
    print("ncheck with %d directories:" % HSIZE, nc2)
    assert "ncheck: out of core-- increase HSIZE" in nc2 and "rc=1" in nc2, nc2
    r = _lies(platte)
    assert not r.fehler(), r.fehler()

    # as many inodes as 1440 blocks can carry (11408): icheck, dcheck, ncheck, fsck
    platte = os.path.join(arbeit, "viele.img")
    _schreibe(platte, b"\xe5" * (BLOECKE * 512))
    s = ("date 8706011200\necho = mkfs\nmkfs /dev/rrk3 proto\necho rc=$?\nsync\n" + _pruefen()
         + "echo = ncheck\nncheck /dev/rrk3\necho = fsck\nfsck -n /dev/rrk3\n" + MOUNT + "echo = anlegen\n"
         + _k64("f", "/mnt", "v", 0, 150) + UMOUNT + _pruefen("2") + "echo = fsck2\nfsck -n /dev/rrk3\n")
    aus, = _lauf(arbeit, monkeypatch, "viele", platte, [s],
                 extra=dict(_fsck(), proto=(_proto(11400, ["eins ---644 0 0 /dev/null"]), False)))
    for t in ("mkfs", "icheck", "ncheck", "fsck", "anlegen", "icheck2", "fsck2"):
        print("== %s\n%s" % (t, k63._teil(aus, t)))
    assert "rc=0" in k63._teil(aus, "mkfs") and "SCRATCH" not in aus
    _sauber(k63._teil(aus, "icheck"), k63._teil(aus, "dcheck"))
    _sauber(k63._teil(aus, "icheck2"), k63._teil(aus, "dcheck2"))
    assert _angelegt(aus)[("f", "/mnt/v")] == [(150, 0)], aus
    r = _lies(platte)
    assert r.ninodes == 11408 and not r.fehler(), (r.ninodes, r.fehler()[:5])


# ---------------------------------------------------------------- (3) mkfs with prototype, (4) clri

@gast
def test_mkfs_proto_und_clri(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = _arbeit(tmp_path, "proto")
    platte = os.path.join(arbeit, "proto.img")
    _schreibe(platte, b"\xe5" * (BLOECKE * 512))
    quellen = {"m1": (1, 51), "m10": (10 * 512, 52), "m11": (10 * 512 + 1, 53), "m127": (127 * 512, 54),
               "m128": (128 * 512, 55)}
    im_bild = {"d1/f1": "m1", "d1/f10": "m10", "d1/f11": "m11", "d1/f127": "m127", "d1/d2/x": "m11"}
    zeilen = ["lost+found d--755 0 0", "$", "d1 d--755 0 0", "leer ---644 0 0 /dev/null"]
    zeilen += ["%s ---644 0 0 /tmp/%s" % (n[3:], q) for n, q in im_bild.items() if n.count("/") == 1]
    zeilen += ["tty c--622 0 0 0 0", "d2 d--755 0 0", "x ---644 0 0 /tmp/m11", "$", "$", "gross d--755 0 0"]
    zeilen += ["g%d ---644 0 0 /dev/null" % k for k in range(330)] + ["$"]
    s0 = ("date 8706011200\n" + "k63 w /tmp/m128 %d %d\n" % quellen["m128"]
          + "echo = zugross\nmkfs /dev/rrk3 proto2\necho rc=$?\nsync\n" + _pruefen("z"))
    aus0, = _lauf(arbeit, monkeypatch, "zugross", platte, [s0],
                  extra={"proto2": (_proto(64, ["riese ---644 0 0 /tmp/m128"]), False)})
    z = k63._teil(aus0, "zugross")
    print("mkfs with a 128 block file:\n" + z + k63._teil(aus0, "icheckz"))
    assert "indirect block full" in z and "rc=1" in z, z
    assert _zahl(k63._teil(aus0, "icheckz"), "missing") == 128, aus0            # all blocks of the file are lost
    r = _lies(platte)
    assert r.inhalt(r.namen["riese"]) != k63.soll(*quellen["m128"])

    s1 = ("date 8706011200\n" + "".join("k63 w /tmp/%s %d %d\n" % ((n,) + v) for n, v in quellen.items() if n != "m128")
          + "echo = mkfs\nmkfs /dev/rrk3 proto\necho rc=$?\nsync\n" + _pruefen()
          + "echo = ncheck\nncheck /dev/rrk3\n" + MOUNT + "echo = lesen\n"
          + "".join("k63 v /mnt/%s %d %d\n" % ((n,) + quellen[q]) for n, q in im_bild.items())
          + "echo = schreiben\n" + k63._w("gross/neu", 3000, 56) + k63._w("fill", -1, 57) + UMOUNT + _pruefen("2"))
    aus1, = _lauf(arbeit, monkeypatch, "proto", platte, [s1], extra={"proto": (_proto(600, zeilen), False)})
    print(k63._teil(aus1, "mkfs") + k63._teil(aus1, "icheck"))
    m = k63._teil(aus1, "mkfs")
    assert "rc=0" in m and not re.search(r"full|too small|cannot open$|out of", m), m
    _sauber(k63._teil(aus1, "icheck"), k63._teil(aus1, "dcheck"))
    k63._verifiziert(k63._teil(aus1, "lesen"), {n: quellen[q] for n, q in im_bild.items()})
    w = k63._geschrieben(k63._teil(aus1, "schreiben"))
    assert w["gross/neu"] == (3000, 0) and w["fill"][1] == ENOSPC, w
    _sauber(k63._teil(aus1, "icheck2"), k63._teil(aus1, "dcheck2"))
    b = _lies(platte)
    assert not b.fehler(), b.fehler()
    assert len(b.inodes[b.namen["gross"]][4]) == 1 and len(b.namen) == 330 + 13, len(b.namen)
    for n, q in im_bild.items():
        assert b.inhalt(b.namen[n]) == k63.soll(*quellen[q]), n
    k63._disktool("check", platte, "--full")

    # (4) clri d1/f127
    nr = b.namen["d1/f127"]
    weg = len(b.inodes[nr][3] + b.inodes[nr][4])
    s = ("echo = clri\nclri /dev/rrk3 %d\necho rc=$?\n" % nr + _pruefen("1") + "echo = s\nicheck -s /dev/rrk3\n"
         + _pruefen("2") + MOUNT + "echo = rm\nrm -f /mnt/d1/f127\necho rc=$?\n" + UMOUNT + _pruefen("3")
         + "echo = fsck\nfsck -n /dev/rrk3\n")
    aus, = _lauf(arbeit, monkeypatch, "clri", platte, [s], extra=_fsck())
    for t in ("clri", "icheck1", "dcheck1", "df1", "icheck2", "dcheck2", "df2", "rm", "icheck3", "dcheck3", "df3", "fsck"):
        print("== %s\n%s" % (t, k63._teil(aus, t).rstrip()))
    assert "clearing %d" % nr in k63._teil(aus, "clri")
    assert _zahl(k63._teil(aus, "icheck1"), "missing") == weg
    for t in ("dcheck1", "dcheck2"):                # the directory entry stays until rm
        assert re.findall(r"^(\d+)\t(\d+)\t(\d+)", k63._teil(aus, t), re.M) == [(str(nr), "1", "0")], aus
    _sauber(k63._teil(aus, "icheck2"))
    _sauber(k63._teil(aus, "icheck3"), k63._teil(aus, "dcheck3"))
    assert _df(k63._teil(aus, "df3")) == weg
    r = _lies(platte)
    assert not r.fehler(), r.fehler()
    assert "d1/f127" not in r.namen
    k63._disktool("check", platte, "--full", warnung=ZAEHLER)        # s_tinode = 2: icheck -s, then rm
