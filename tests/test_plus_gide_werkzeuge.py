"""Plan 51 P4: the file system tools on a full hard disk unit of 16000 blocks (isize 642, 5120 inodes).

Guest (`gast`), over CP/A like test_plus_gide_platte.py; needs K1520_PLUS_KERNEL.  One guest run (module fixture) makes a file system
with mkfs, runs the tools on it while empty, fills it (fill.c: 1444 directories, inodes up to about 5070, files with direct, single
and double indirect blocks, the last files on the blocks next to 15999) and every other test works on a COPY of that image.
The host reads the image with its own small V7 reader (class FS) and judges tool output and repairs against it.

  test_ncheck_nur_hsize       (host) the only change of a tool: HSIZE of ncheck (mutos-plus/userspace/ncheck)
  test_ncheck_auf_diskette    new ncheck = original ncheck on floppy file systems (laufprobe and the usr disk)
  test_leere_platte           icheck dcheck ncheck df fsck on the fresh file system
  test_volle_platte           the same on the filled one; the original ncheck fails there, the new one lists every name
  test_fsck_schaeden          six kinds of damage, fsck -y repairs each, second run clean, undamaged files unchanged
  test_checkliste             fsck without arguments with /etc/checklist
"""
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT
from test_plus_cpa_k61 import _kern
from test_plus_cpa_lader import _need
from test_plus_gide import hd_com
from test_plus_gide_platte import BLOECKE, LW_F, LW_G, _abbild, _knoten, _lba, _programme

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import gast_as  # noqa: E402  (tools/kernel)

gast = pytest.mark.gast
WERKZEUGE = ("etc/icheck", "etc/dcheck", "etc/ncheck", "etc/clri", "bin/df", "bin/wc")   # originals of the command disk
ISIZE = 642
INODES = 5120
MARKE_ALT = "ncheck: out of core-- increase HSIZE"

FILL_C = """extern int errno;
long lseek();
int buf[2048];
char name[64], two[80];

struct sbk {
	unsigned s_isize;
	long s_fsize;
	int s_nfree;
	long s_free[50];
	int s_rest[152];
} sb;
struct fbk {
	int df_nfree;
	long df_free[50];
	int df_rest[155];
} fb;

fail(s, t)
char *s, *t;
{
	printf("FAIL %s %s errno=%d\\n", s, t, errno);
	exit(1);
}

mkd(dir, up)
char *dir, *up;
{
	if (mknod(dir, 040777, 0) < 0)
		fail("mknod", dir);
	sprintf(two, "%s/.", dir);
	if (link(dir, two) < 0)
		fail("link", two);
	sprintf(two, "%s/..", dir);
	if (link(up, two) < 0)
		fail("link", two);
}

/* n blocks and rest bytes, the content depends on id */
datei(path, id, n, rest)
char *path;
int id, n, rest;
{
	int fd, b, c, i, k;

	fd = creat(path, 0644);
	if (fd < 0)
		fail("creat", path);
	for (b = 0; b < n; b += c) {
		c = n - b > 8 ? 8 : n - b;
		for (k = 0; k < c; k++)
			for (i = 0; i < 256; i++)
				buf[k * 256 + i] = id * 131 + (b + k) * 7 + i;
		if (write(fd, buf, c << 9) != (c << 9))
			fail("write", path);
	}
	if (rest) {
		for (i = 0; i < 256; i++)
			buf[i] = id * 131 - i;
		if (write(fd, buf, rest) != rest)
			fail("write", path);
	}
	close(fd);
}

/* number of free blocks, from the free list on the disk (as df) */
frei()
{
	int fd, n, i, k;
	long b;

	sync();
	sync();
	fd = open("/dev/rrk4", 0);
	lseek(fd, 512L, 0);
	if (read(fd, &sb, 512) != 512)
		fail("read", "super block");
	for (k = 0;; k++) {
		n = --sb.s_nfree;
		b = sb.s_free[n];
		if (b == 0)
			break;
		if (n == 0) {
			lseek(fd, b << 9, 0);
			if (read(fd, &fb, 512) != 512)
				fail("read", "free block");
			sb.s_nfree = fb.df_nfree;
			for (i = 0; i < 50; i++)
				sb.s_free[i] = fb.df_free[i];
		}
	}
	close(fd);
	return (k);
}

/* blocks a file of n data blocks takes */
total(n)
int n;
{
	int t;

	t = n;
	if (n > 10)
		t++;
	if (n > 138)
		t += 1 + (n - 138 + 127) / 128;
	return (t);
}

main()
{
	static int gross[] = { 0, 0, 10, 11, 138, 139, 400, 30 };
	static int rest[] = { 0, 100, 0, 0, 0, 0, 17, 0 };
	static char *keep[] = { "a", "b", "c", "d", "e", "f", "g", "victim" };
	int i, d, s, f, n, free, fd;

	if (chdir("/tmp/m4") < 0)
		fail("chdir", "/tmp/m4");
	mkd("lost+found", ".");
	for (i = 0; i < 30; i++) {		/* empty slots for fsck */
		sprintf(name, "lost+found/x%d", i);
		close(creat(name, 0644));
	}
	for (i = 0; i < 30; i++) {
		sprintf(name, "lost+found/x%d", i);
		unlink(name);
	}
	mkd("keep", ".");
	for (i = 0; i < 8; i++) {
		sprintf(name, "keep/%s", keep[i]);
		datei(name, 1000 + i, gross[i], rest[i]);
	}
	mkd("oben", ".");
	for (d = 0; d < 40; d++) {
		sprintf(name, "d%02d", d);
		mkd(name, ".");
		if (chdir(name) < 0)
			fail("chdir", name);
		for (s = 0; s < 35; s++) {
			sprintf(name, "s%02d", s);
			mkd(name, ".");
		}
		for (f = 0; f < 90; f++) {
			sprintf(name, "f%03d", f);
			if (f % 30 == 0)
				datei(name, d * 100 + f, 1, 20);
			else {
				fd = creat(name, 0644);
				if (fd < 0)
					fail("creat", name);
				close(fd);
			}
		}
		chdir("..");
		printf("%d ", d);
	}
	free = frei();
	n = free - 20;
	while (total(n) > free - 20)
		n--;
	printf("\\nfree=%d filler=%d\\n", free, n);
	datei("filler", 2000, n, 0);
	for (i = 0; i < 10; i++) {		/* the last blocks of the disk */
		sprintf(name, "oben/t%d", i);
		datei(name, 3000 + i, 2, 0);
	}
	printf("free=%d\\n", frei());
	if (unlink("keep/victim") < 0)
		fail("unlink", "victim");
	sync();
	printf("free=%d\\nDONE\\n", frei());
	exit(0);
}
"""

POKE_C = """long atol();
long lseek();
char buf[512];

hex(c)
int c;
{
	return (c <= '9' ? c - '0' : c - 'a' + 10);
}

/* poke DEVICE block offset hexbytes: change bytes on the raw device */
main(argc, argv)
char **argv;
{
	int fd, o;
	long at;
	char *p;

	fd = open(argv[1], 2);
	at = atol(argv[2]) << 9;
	lseek(fd, at, 0);
	if (fd < 0 || read(fd, buf, 512) != 512) {
		printf("poke: cannot read %s\\n", argv[2]);
		exit(1);
	}
	o = atoi(argv[3]);
	for (p = argv[4]; *p; p += 2)
		buf[o++] = hex(p[0]) * 16 + hex(p[1]);
	lseek(fd, at, 0);
	if (write(fd, buf, 512) != 512) {
		printf("poke: cannot write %s\\n", argv[2]);
		exit(1);
	}
	exit(0);
}
"""


# -------------------------------------------------------------------- host side view of a file system in the image

class FS:
    """The V7 file system (big endian, 512 byte blocks) of the hard disk unit on head `kopf` (F: = 1) of a GIDE image."""

    def __init__(self, bild, kopf=1):
        d = _abbild(bild)
        self.d = b"".join(d[_lba(kopf, bn) * 512:_lba(kopf, bn) * 512 + 512] for bn in range(BLOECKE))
        sb = self.block(1)
        self.isize, self.fsize, self.nfree = struct.unpack_from(">HIH", sb, 0)
        self.sfree = list(struct.unpack_from(">50I", sb, 8))
        self.tfree, = struct.unpack_from(">I", sb, 418)

    def block(self, n):
        return self.d[n * 512:n * 512 + 512]

    def inode(self, i):
        """-> (mode, nlink, size, 13 block addresses)."""
        o = 2 * 512 + (i - 1) * 64
        mode, nlink, _, _, size = struct.unpack_from(">HHHHI", self.d, o)
        return mode, nlink, size, [int.from_bytes(self.d[o + 12 + 3 * k:o + 15 + 3 * k], "big") for k in range(13)]

    def blocks(self, i):
        """-> (data blocks in file order, indirect blocks)."""
        mode, _, _, addr = self.inode(i)
        if mode & 0o170000 not in (0o100000, 0o040000):
            return [], []
        daten, ind = [b for b in addr[:10] if b], []

        def stufe(b, tiefe):
            ind.append(b)
            for e in struct.unpack(">128I", self.block(b)):
                if e:
                    daten.append(e) if tiefe == 1 else stufe(e, tiefe - 1)
        for t in (1, 2, 3):
            if addr[9 + t]:
                stufe(addr[9 + t], t)
        return daten, ind

    def data(self, i):
        return b"".join(self.block(b) for b in self.blocks(i)[0])[:self.inode(i)[2]]

    def entries(self, i):
        """-> [(ino, name, block, offset in the block)] of directory i."""
        daten = self.blocks(i)[0]
        aus = []
        for off in range(0, self.inode(i)[2], 16):
            b, o = daten[off // 512], off % 512
            ino, name = struct.unpack_from(">H14s", self.block(b), o)
            if ino:
                aus.append((ino, name.rstrip(b"\0").decode("latin-1"), b, o))
        return aus

    def walk(self):
        """-> {path: inode} of everything below the root."""
        aus, todo = {}, [("", 2)]
        while todo:
            pfad, i = todo.pop()
            for ino, name, _, _ in self.entries(i):
                if name in (".", ".."):
                    continue
                p = pfad + "/" + name
                aus[p] = ino
                if ino <= INODES and self.inode(ino)[0] & 0o170000 == 0o040000:
                    todo.append((p, ino))
        return aus

    def snapshot(self):
        """-> {path: (mode, size, hash of the content)}; directories without content."""
        aus = {}
        for p, i in self.walk().items():
            mode, _, size, _ = self.inode(i)
            aus[p] = (mode, 0, "") if mode & 0o170000 == 0o040000 else (mode, size, hashlib.sha1(self.data(i)).hexdigest())
        return aus

    def chain(self):
        """The free list as [(block that holds the list, its entries)]; 1 = the super block."""
        wo, liste = 1, self.sfree[:self.nfree]
        while liste:
            yield wo, liste
            wo = liste[0]
            if not wo:
                return
            n, = struct.unpack_from(">H", self.block(wo), 0)
            liste = list(struct.unpack_from(">50I", self.block(wo), 2))[:n]

    def free(self):
        return [b for _, l in self.chain() for b in l if b]

    def check(self):
        """Independent consistency check -> list of complaints (empty = consistent)."""
        aus, belegt, refs = [], {}, {}
        for i in range(2, INODES + 1):
            mode, nlink, _, _ = self.inode(i)
            if not mode:
                continue
            daten, ind = self.blocks(i)
            for b in daten + ind:
                if not self.isize <= b < self.fsize:
                    aus.append("bad block %d inode %d" % (b, i))
                elif b in belegt:
                    aus.append("block %d in inodes %d and %d" % (b, belegt[b], i))
                belegt[b] = i
            if mode & 0o170000 == 0o040000:
                for ino, _, _, _ in self.entries(i):
                    refs[ino] = refs.get(ino, 0) + 1
        for i in range(2, INODES + 1):
            mode, nlink, _, _ = self.inode(i)
            if (mode and refs.get(i, 0) != nlink) or (not mode and i in refs):
                aus.append("inode %d: mode %o, nlink %d, entries %d" % (i, mode, nlink, refs.get(i, 0)))
        frei = self.free()
        if len(frei) != len(set(frei)):
            aus.append("duplicate blocks in the free list")
        rest = set(range(self.isize, self.fsize)) - set(belegt) - set(frei)
        if rest or set(frei) & set(belegt) or any(not self.isize <= b < self.fsize for b in frei):
            aus.append("free list: %d missing, %d in use, list of %d" % (len(rest), len(set(frei) & set(belegt)), len(frei)))
        return aus


def used(fs):
    """Inodes in use (inode 1 included, as icheck and fsck count it)."""
    return [i for i in range(1, INODES + 1) if fs.inode(i)[0]]


def ncheck_soll(fs):
    """The lines `ncheck` prints: every directory entry except . and .., directories with the suffix /."""
    return sorted("%u\t%s%s" % (i, p, "/." if fs.inode(i)[0] & 0o170000 == 0o040000 else "") for p, i in fs.walk().items())


# -------------------------------------------------------------------- guest

def originale(namen=WERKZEUGE):
    """{name: bytes} of tools of the command disk."""
    import tempfile
    aus = {}
    with tempfile.TemporaryDirectory() as tmp:
        for p in namen:
            rc, o = gast_as._lauf([gast_as.disktool(), "get", gast_as.disk("a5120_mutos8000_cmd_mfm.hfe"), p, "--to", tmp])
            assert rc == 0, o
            with open(os.path.join(tmp, p), "rb") as f:
                aus[os.path.basename(p)] = f.read()
    return aus


def bauen(arbeit, name="ncheck"):
    """The mutos-plus program, built in the guest (cc -O -s)."""
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "userspace" / "pipeline.py"), "bau", name, "--arbeit", arbeit],
                       env=dict(os.environ, MUTOS_SYSTEM="plus"), capture_output=True, text=True, timeout=1200)
    assert r.returncode == 0, r.stdout + r.stderr
    with open(os.path.join(arbeit, "bau", "neu.bin"), "rb") as f:
        return f.read()


def fsck_bin():
    with open(pfade.ort("userspace", "ergaenzung", "fsck", "fertig", "fsck.bin", system="plus"), "rb") as f:
        return f.read()


def boot(arbeit, befehle, rueck, extra=None, gide=None, platten=(LW_F, LW_G, None, None), frist=40_000_000_000, wanduhr=14400):
    """One boot with hard disk units; `extra` = further files {name: bytes|str} on the source disk (programs: bytes)."""
    os.makedirs(arbeit, exist_ok=True)
    platte = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=hd_com(platten))
    quellen = dict(_programme())
    quellen.update(originale())
    quellen["fsck"] = fsck_bin()
    quellen.update(extra or {})
    aus = {}
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [quellen], befehle, rueck, boot_hfe=platte, ausgabe=aus, schirm=True,
                        ausfuehrbar=[n for n, v in quellen.items() if isinstance(v, bytes)], frist=frist, wanduhr=wanduhr,
                        gide=gide, haenger=True)
    t = {n: (erg[n] or b"").decode("latin-1") for n in rueck}
    print("wall clock %.0f s" % aus["dauer"])
    for n in rueck:
        print("--- %s:\n%s" % (n, t[n].strip()[-1500:]))
    assert not aus["haenger"], (aus["haenger"], aus["log"])
    return t, os.path.join(arbeit, "boot", "platte.img.gz")


class Schritte:
    """Command list with the guest time (date) before and after every measured command."""

    def __init__(self):
        self.befehle, self.rueck, self.zeit = [], [], []

    def add(self, befehl):
        self.befehle.append(befehl)

    def messen(self, name, befehl):
        """Run `befehle`, output and exit status into /tmp/name."""
        self.befehle += ["date >/tmp/%s.a" % name, "%s >/tmp/%s 2>&1;echo st=$? >>/tmp/%s" % (befehl, name, name),
                         "date >/tmp/%s.e" % name]
        self.rueck += [name, name + ".a", name + ".e"]
        self.zeit.append(name)

    def dauer(self, t):
        def sek(s):
            h, m, sec = map(int, re.search(r"(\d\d):(\d\d):(\d\d)", s).groups())
            return 3600 * h + 60 * m + sec
        d = {n: (sek(t[n + ".e"]) - sek(t[n + ".a"])) % 86400 for n in self.zeit}
        print("guest seconds:", d)
        return d


def status(text):
    return int(re.findall(r"st=(\d+)\s*$", text)[0])


def pruefen_mit_allen(s, kuerzel, neu=True):
    """icheck, dcheck, df, ncheck (original and, if neu, the mutos-plus one) and fsck -n on unit 4."""
    s.messen(kuerzel + "ich", "./icheck /dev/rrk4")
    s.messen(kuerzel + "dch", "./dcheck /dev/rrk4")
    s.messen(kuerzel + "df", "./df /dev/rrk4")
    s.messen(kuerzel + "nco", "./ncheck /dev/rrk4")
    if neu:
        s.messen(kuerzel + "ncn", "./ncheck2 /dev/rrk4")
    s.messen(kuerzel + "fsk", "./fsck -n /dev/rrk4")


# -------------------------------------------------------------------- fixtures

@pytest.fixture(scope="module")
def ncheck_neu(tmp_path_factory):
    _need()
    return bauen(str(tmp_path_factory.mktemp("ncheck")))


def fuellen(arbeit, ncheck_neu):
    """mkfs, tools on the empty file system, fill, unmount.  -> (texts, durations, image path)."""
    s = Schritte()
    for b in _knoten((4, 5)):
        s.add(b)
    s.messen("mkfs", "./mkfs /dev/rrk4 16000")
    pruefen_mit_allen(s, "l.")
    s.add("cc -o fill fill.c >/tmp/cc 2>&1;./mkdir /tmp/m4")
    s.add("/etc/mount /dev/rk4 /tmp/m4 >/tmp/mnt 2>&1")
    s.messen("fill", "./fill")
    s.add("/etc/umount /dev/rk4 >/tmp/um 2>&1;sync")
    t, bild = boot(arbeit, s.befehle, s.rueck + ["cc", "mnt", "um"], extra={"ncheck2": ncheck_neu, "fill.c": FILL_C}, frist=200_000_000_000,
                   wanduhr=36000)
    assert not t["cc"].strip() and not t["mnt"].strip(), (t["cc"], t["mnt"])
    assert "DONE" in t["fill"] and "FAIL" not in t["fill"], t["fill"]
    return t, s.dauer(t), bild


@pytest.fixture(scope="module")
def platte(tmp_path_factory, ncheck_neu):
    _need()
    _kern()
    return fuellen(str(tmp_path_factory.mktemp("voll")), ncheck_neu)


@pytest.fixture(scope="module")
def modell(platte):
    return FS(platte[2])


def _kopie(platte, tmp_path):
    ziel = str(tmp_path / "platte_voll.img.gz")
    shutil.copyfile(platte[2], ziel)
    return ziel


# -------------------------------------------------------------------- tests

def test_ncheck_nur_hsize():
    """mutos-plus/userspace/ncheck is the original with another HSIZE line (and nothing else)."""
    a = pfade.pfad("userspace", "ncheck", "ncheck.c", system="mutos8000").read_text(encoding="latin-1").splitlines()
    b = pfade.pfad("userspace", "ncheck", "ncheck.c", system="plus").read_text(encoding="latin-1").splitlines()
    weg = [z for z in a if z not in b]
    neu = [z for z in b if z not in a]
    assert len(weg) == 1 and weg[0].startswith("#define\tHSIZE\t1103"), weg
    assert [z for z in neu if z.startswith("#define")] and all(z.startswith(("#define\tHSIZE\t2503", " *", "/*")) for z in neu), neu


@gast
def test_ncheck_auf_diskette(tmp_path, ncheck_neu):
    """On floppies the new ncheck prints what the original prints: the laufprobe catalogue and the usr and root disks."""
    _need()
    kand = tmp_path / "bin"
    kand.mkdir()
    (kand / "ncheck").write_bytes(ncheck_neu)
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "laufprobe.py"), "pruefen", "ncheck", "--bin", str(kand),
                        "--arbeit", str(tmp_path / "lp")], env=dict(os.environ, MUTOS_SYSTEM="plus"), capture_output=True, text=True, timeout=1800)
    print(r.stdout[-3000:])
    assert r.returncode == 0, r.stdout + r.stderr
    s = Schritte()
    for name, args in (("usr", "/dev/rrk1"), ("root", "-a /dev/rrk2"), ("spec", "-s /dev/rrk2"), ("zwei", "-a -i 2 3 /dev/rrk1")):
        s.messen("o" + name, "./ncheck %s" % args)
        s.messen("n" + name, "./ncheck2 %s" % args)
    t, _ = boot(str(tmp_path / "g"), s.befehle, s.rueck, extra={"ncheck2": ncheck_neu})
    s.dauer(t)
    for name in ("usr", "root", "spec", "zwei"):
        assert t["o" + name].count("\n") > 3 and t["n" + name] == t["o" + name], (name, t["o" + name][:500], t["n" + name][:500])


@gast
def test_leere_platte(platte):
    t = platte[0]
    assert "isize = 5120" in t["mkfs"] and "m/n = 3 500" in t["mkfs"], t["mkfs"]
    frei = BLOECKE - ISIZE - 1          # the root directory
    assert re.search(r"files +2 \(r=1,d=1,b=0,c=0\)", t["l.ich"]) or re.search(r"files +1 \(r=0,d=1,b=0,c=0\)", t["l.ich"]), t["l.ich"]
    assert re.search(r"free +%d\b" % frei, t["l.ich"]) and re.search(r"missing +0\b", t["l.ich"]), t["l.ich"]
    assert t["l.dch"].split() == ["/dev/rrk4:", "st=0"], t["l.dch"]
    assert "/dev/rrk4 %d" % frei in t["l.df"], t["l.df"]
    for n in ("l.nco", "l.ncn"):
        assert t[n].split() == ["/dev/rrk4:", "st=0"], (n, t[n])
    assert "Phase 5" in t["l.fsk"] and "SCRATCH" not in t["l.fsk"], t["l.fsk"]
    assert re.findall(r"\n(\w+)\? +no", t["l.fsk"]) == ["FIX"] and "FREE BLK COUNT WRONG" in t["l.fsk"], t["l.fsk"]


@gast
def test_volle_platte(tmp_path, platte, modell, ncheck_neu):
    fs = modell
    wege = fs.walk()
    dirs = [i for i in wege.values() if fs.inode(i)[0] & 0o170000 == 0o040000]
    frei = fs.free()
    # the fill did what it should
    assert fs.check() == [], fs.check()[:20]
    assert fs.tfree == len(frei) + 1
    assert len(dirs) > 1102 and max(wege.values()) > 5000, (len(dirs), max(wege.values()))
    oben = [b for p, i in wege.items() if p.startswith("/oben/t") for b in fs.blocks(i)[0]]
    assert 15999 in oben and min(oben) > 15900, sorted(oben)
    assert len(fs.blocks(wege["/filler"])[1]) > 100, "double indirect"
    assert len(fs.blocks(wege["/keep/f"])[1]) == 3 and len(fs.blocks(wege["/keep/g"])[1]) >= 4

    s = Schritte()
    for b in _knoten((4,)):
        s.add(b)
    pruefen_mit_allen(s, "v.")
    s.messen("blk", "./fsck -n /dev/rk4")
    t, _ = boot(str(tmp_path), s.befehle, s.rueck, extra={"ncheck2": ncheck_neu}, gide=_kopie(platte, tmp_path))
    s.dauer(t)
    n = len(used(fs))
    assert re.search(r"files +%d " % (n - 1), t["v.ich"]) or re.search(r"files +%d " % n, t["v.ich"]), (n, t["v.ich"])
    assert re.search(r"free +%d\b" % len(frei), t["v.ich"]) and re.search(r"missing +0\b", t["v.ich"]), (len(frei), t["v.ich"])
    assert " bad" not in t["v.ich"] and " dup" not in t["v.ich"], t["v.ich"][:2000]
    assert t["v.dch"].split() == ["/dev/rrk4:", "st=0"], t["v.dch"][:2000]
    assert "/dev/rrk4 %d" % len(frei) in t["v.df"], (len(frei), t["v.df"])
    assert MARKE_ALT in t["v.nco"] and status(t["v.nco"]) == 1, t["v.nco"][-500:]
    zeilen = t["v.ncn"].splitlines()
    assert zeilen[0] == "/dev/rrk4:" and zeilen[-1] == "st=0"
    soll = ncheck_soll(fs)
    assert sorted(zeilen[1:-1]) == soll, (len(zeilen), len(soll), sorted(set(soll) ^ set(zeilen))[:10])
    for name in ("v.fsk", "blk"):
        assert "Phase 5" in t[name] and "SCRATCH" not in t[name], t[name]
        # mkfs counts the end mark of the free list in s_tfree (V7: one too many); nothing else to complain about
        assert re.findall(r"\n(\w+)\? +no", t[name]) == ["FIX"], t[name]
        assert "FREE BLK COUNT WRONG" in t[name], t[name]
        assert "%d files" % n in t[name] and "%d free" % len(frei) in t[name], (n, len(frei), t[name])


def _poke(bn, off, daten):
    return "./poke /dev/rrk4 %d %d %s" % (bn, off, daten.hex())


def _ipos(i, feld=0):
    return 2 + (i - 1) // 8, (i - 1) % 8 * 64 + feld


@gast
def test_fsck_schaeden(tmp_path, platte, modell):
    fs = modell
    wege = fs.walk()
    vorher = fs.snapshot()
    cl, unref, link, dup1, dup2 = "/d39/f060", "/d38/f030", "/d37/f060", "/d36/f000", "/oben/t9"
    ci, ui, li = wege[cl], wege[unref], wege[link]
    eintrag = next((b, o) for i, n, b, o in fs.entries(wege["/d38"]) if n == "f030")
    fremd = fs.blocks(wege[dup2])[0][-1]                    # a block next to 15999
    assert fremd > 15900
    # free list: one entry gets a block that is in use, one a block outside the volume (never the link entry 0)
    wo, liste = next((w, l) for w, l in fs.chain() if len(l) >= 3)
    basis = 8 if wo == 1 else 2
    benutzt = fs.blocks(wege["/filler"])[0][-100]

    schaden = ["./clri /dev/rrk4 %d >/tmp/clri" % ci,
               _poke(*eintrag, b"\0\0") + " >>/tmp/pk",
               _poke(*_ipos(li, 2), (3).to_bytes(2, "big")) + " >>/tmp/pk",
               _poke(*_ipos(wege[dup1], 12), fremd.to_bytes(3, "big")) + " >>/tmp/pk",
               _poke(wo, basis + 4 * 1, benutzt.to_bytes(4, "big")) + " >>/tmp/pk",
               _poke(wo, basis + 4 * 2, (20000).to_bytes(4, "big")) + " >>/tmp/pk"]
    s = Schritte()
    for b in _knoten((4,)):
        s.add(b)
    s.add("cc -o poke poke.c >/tmp/cc 2>&1;>/tmp/pk")
    for b in schaden:
        s.add(b)
    s.messen("n1", "./fsck -n /dev/rrk4")
    s.messen("y1", "./fsck -y /dev/rrk4")
    s.messen("n2", "./fsck -n /dev/rrk4")
    s.add(_poke(1, 418, (12345).to_bytes(4, "big")) + " >>/tmp/pk")     # only the free block count
    s.messen("y2", "./fsck -y /dev/rrk4")
    s.messen("n3", "./fsck -n /dev/rrk4")
    s.messen("ich", "./icheck /dev/rrk4")
    s.messen("dch", "./dcheck /dev/rrk4")
    s.add("sync")
    t, bild = boot(str(tmp_path), s.befehle, s.rueck + ["cc", "pk", "clri"], extra={"poke.c": POKE_C}, gide=_kopie(platte, tmp_path))
    s.dauer(t)
    assert not t["cc"].strip() and not t["pk"].strip(), (t["cc"], t["pk"])
    assert "clearing %d" % ci in t["clri"]

    # -n finds everything and changes nothing
    for name in ("n1", "y1"):
        a = t[name]
        assert re.search(r"UNALLOCATED +I=%d " % ci, a) and "NAME=%s" % cl in a, a[:3000]
        assert re.search(r"UNREF FILE +I=%d " % ui, a), a
        assert re.search(r"LINK COUNT FILE +I=%d [^?]*COUNT 3 SHOULD BE 1" % li, a), a
        for i in (wege[dup1], wege[dup2]):
            assert "%d DUP I=%d" % (fremd, i) in a, a
        assert "1 BAD BLKS IN FREE LIST" in a and re.search(r"\d+ DUP BLKS IN FREE LIST", a), a
        assert "BAD FREE LIST" in a and "SCRATCH" not in a, a
    assert "Phase 6" not in t["n1"] and "yes" not in t["n1"]
    assert "Phase 6" in t["y1"] and "FILE SYSTEM WAS MODIFIED" in t["y1"], t["y1"]
    for name in ("n2", "n3"):
        assert "?" not in t[name] and "Phase 5" in t[name] and "Phase 1b" not in t[name], (name, t[name])
    assert "FREE BLK COUNT WRONG" in t["y2"] and re.findall(r"\n(\w+)\? +yes", t["y2"]) == ["FIX"], t["y2"]
    assert re.search(r"missing +0\b", t["ich"]) and " bad" not in t["ich"] and " dup" not in t["ich"], t["ich"]
    assert t["dch"].split() == ["/dev/rrk4:", "st=0"], t["dch"]

    neu = FS(bild)
    assert neu.check() == [], neu.check()[:20]
    assert neu.tfree == len(neu.free())
    nachher = neu.snapshot()
    gefunden = "/lost+found/%06d" % ui
    weg = {cl, unref, dup1, dup2}
    assert set(vorher) - set(nachher) == weg, sorted(set(vorher) ^ set(nachher))[:20]
    assert set(nachher) - set(vorher) == {gefunden}, sorted(set(nachher) - set(vorher))
    assert nachher[gefunden] == vorher[unref]                  # the unreferenced file is back with its content
    anders = [p for p in set(vorher) - weg if vorher[p] != nachher[p]]
    assert not anders, anders[:20]
    assert neu.inode(li)[1] == 1 and not neu.inode(ci)[0]


@gast
def test_checkliste(tmp_path, platte):
    """/etc/checklist: the block device for the root (only so fsck knows it is mounted), the raw device for /usr2; here root is on
    a floppy, so units 4 and 5 stand for both.  fsck without arguments checks both."""
    s = Schritte()
    for b in _knoten((4, 5)):
        s.add(b)
    s.messen("ohne", "./fsck -n")
    s.messen("mkfs5", "./mkfs /dev/rrk5 16000")
    s.add("./echo /dev/rk4 >/etc/checklist;./echo /dev/rrk5 >>/etc/checklist")
    s.messen("mit", "./fsck -y")
    s.messen("nach", "./fsck -n")
    s.add("sync")
    t, bild = boot(str(tmp_path), s.befehle, s.rueck, gide=_kopie(platte, tmp_path))
    s.dauer(t)
    assert "Can't open checklist file: /etc/checklist" in t["ohne"] and status(t["ohne"]) == 8, t["ohne"]
    for name in ("mit", "nach"):
        a = t[name]
        assert re.search(r"\n/dev/rk4\b", a) and re.search(r"\n/dev/rrk5\b", a) and a.index("/dev/rk4") < a.index("/dev/rrk5"), a
        assert a.count("Phase 5") == 2 and status(a) == 0, a
    assert "?" not in t["nach"], t["nach"]
    assert FS(bild).check() == []
