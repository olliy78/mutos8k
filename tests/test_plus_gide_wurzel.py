"""Plan 51 P5: root and swap on the GIDE hard disk (unit 4; /usr2 on unit 5).

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL (a capability-4 kernel built by tools/plus/gastbau.py).  The image is built by
tools/disks/bau_wurzel_platte.py from the MUTOS disks; the scripts a test runs in the guest are put into the image (/t/s<n>), the
results are written to /tmp/r on the hard disk and read by the host from the image after the run (class FS of
test_plus_gide_werkzeuge.py).  The drives A: to D: are EMPTY after the start unless a test says otherwise.
G5_PROGRAMME=<dir> keeps the guest-built date, ncheck and mkfs between runs.

  test_abbild                 the built image: consistent, contents, device nodes, /etc files, E: untouched
  test_arbeit                 single and multi user; mount, df, mtab; cc, make, nroff, sort, pipes; /usr2
  test_swap                   more processes than memory: results right, their pages only in blocks 13952..15999
  test_fsck_wurzel            fsck of the mounted root repairs damage ("BOOT UNIX (NO SYNC!)"), clean after the next boot
  test_disketten_dazu         floppies on /mnt/rk0..3 beside the hard disk root
  test_wurzelpruefung         M8KBOOT/mutoscpa check of unit 4: no file system, file system into the swap area, limit
  test_lader_abweisungen      bad values of patch block byte 60; kernels that cannot take the root from the hard disk
  test_tabelle_wurzel         mc_res high byte and CFGTAB+30
  test_m8kcfg_wurzel          the M8KCFG question
  test_mkfs_freizaehler       mkfs of mutos-plus: s_tfree = number of free blocks (the original is one too high)
"""
import gzip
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
from test_plus_cpa_lader import (_block, _cfg_lauf, _com, _com_von, _dialog, _kernel, _lauf, _mit_block, _need, _neu_summe,
                                 _release_adr, cpa, markiert)
from test_plus_gide import hd_com, tabelle
from test_plus_gide_platte import _abbild, _lba
from test_plus_gide_werkzeuge import FS

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import emu  # noqa: E402  (tools)
import gast_as  # noqa: E402  (tools/kernel)

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
import bau_wurzel_platte as BAU  # noqa: E402

gast = pytest.mark.gast
LW_F, LW_G = 5, 6
FSIZE, SWAPENDE = 13952, 16000
HZ = 2457600                        # emulator cycles per second (c-cyc of k1520dbg)


@pytest.fixture(scope="module")
def programme(tmp_path_factory):
    _need()
    ordner = os.environ.get("G5_PROGRAMME") or str(tmp_path_factory.mktemp("programme"))
    os.makedirs(ordner, exist_ok=True)
    BAU.programme(ordner)
    return ordner


def abbild_bauen(ziel, programme, zusatz=None, basis=None):
    BAU.bauen(ziel, programme, basis=basis, zusatz=zusatz)
    return ziel


def wurzel_com(wurzel=4, com=None):
    """M8KBOOT.COM with units 4 (F:) and 5 (G:) and the root unit `wurzel`."""
    def a(b):
        b[60] = wurzel
        _neu_summe(b)
    return _mit_block(hd_com((LW_F, LW_G, None, None), com=com), a)


class Lauf:
    """A sequence of guest steps.  Each step is a shell script /t/s<n> of the image; its last line prints a marker."""

    def __init__(self):
        self.dateien = {"tmp/r/.keep": (b"", 0o666), "tmp/w/.keep": (b"", 0o666)}
        self.zeilen = []
        self.n = 0

    def datei(self, pfad, daten, mode=0o644):
        self.dateien[pfad] = (daten if isinstance(daten, bytes) else daten.encode("ascii"), mode)

    def schritt(self, *befehle, cap=30_000_000_000):
        self.n += 1
        marke = "X%03dQ" % self.n
        self.datei("t/m%d" % self.n, marke + "\n")
        self.datei("t/s%d" % self.n, "cd /tmp/w\n%s\ncat /t/m%d\n" % ("\n".join(befehle), self.n))
        # the marker is printed before the shell prompts again; keys typed while output runs are lost
        self.zeilen += ["keys sh\\s/t/s%d\\r" % self.n, 'gscreen "%s" %d' % (marke, cap), "g 100000000"]

    def mehrbenutzer(self):
        """^Z ends the single user shell; init runs /etc/rc and starts the getty processes; log in again as root.  A fixed run
        instead of a wait for `login: `: the old single user prompt is still on the screen, and CP/A stops the console output after
        a full screen until a key is pressed (so the old text cannot be scrolled away either)."""
        self.zeilen += ["keys \\x1a", "g 900000000", "screen", "keys root\\r", "g 200000000"]

    def starten(self, arbeit, programme, vor=(), nach=("sync", "sync"), bild=None, com=None, wanduhr=7200):
        """Boot from the image `bild` (default: freshly built) and run the steps.  -> (log, screen text, FS of unit 4, image path)."""
        os.makedirs(arbeit, exist_ok=True)
        if bild is None:
            bild = abbild_bauen(os.path.join(arbeit, "start.img.gz"), programme, zusatz=self.dateien)
        boot = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=com or wurzel_com())
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        z += ["eject A", "eject B", "eject C", "eject D"] + list(vor)
        z += ["keys r", 'gscreen "login:" 1200000000', "g 10000000", "screen", "keys root\\r", "g 200000000"]
        z += self.zeilen
        for befehl in nach:
            z += ["keys %s\\r" % befehl, "g 100000000"]
        z += ["g 60000000", "screen", "q"]
        dbg = os.path.join(arbeit, "lauf.dbg")
        with open(dbg, "w") as f:
            f.write("\n".join(z) + "\n")
        platte = os.path.join(arbeit, "platte.img.gz")
        shutil.copyfile(bild, platte)
        log = os.path.join(arbeit, "lauf.log")
        cmd = [emu.binary("k1520dbg"), "--em", "em256", "--rw", "--laderom", "ul4", "--gide=0xD0", "--gide-image", platte,
               "--laufwerke", cpa_disk.LAUFWERKE, boot, "-x", dbg]
        with open(log, "w") as lf:
            h = cpa_lauf.lauf_ueberwacht(cmd, lf, log, wanduhr)
        with open(log, errors="replace") as f:
            text = f.read()
        assert not h, (h, cpa.schirm(text))
        return text, cpa.schirm(text), FS(platte, 1), platte


def ergebnis(fs, name):
    nr = fs.walk().get("/tmp/r/" + name)
    assert nr, "no result file /tmp/r/%s" % name
    return fs.data(nr).decode("latin-1")


def zyklen(log, nach='gscreen "login:"'):
    """c-cyc of the first state line after the first `gscreen "login:"`."""
    i = log.index(nach)
    return int(re.search(r"c-cyc=(\d+)", log[i:]).group(1))


def sauber(fs):
    """Independent consistency check of the image and the free counter."""
    assert fs.check() == [], fs.check()[:10]
    assert fs.tfree == len(fs.free()), (fs.tfree, len(fs.free()))


def meldungen_fsck(t):
    """No complaint of fsck.  Left out: FREE INODE COUNT WRONG, the V7 kernel never updates s_tinode of a mounted file system."""
    t = t.replace("FREE INODE COUNT WRONG IN SUPERBLK", "")
    for wort in ("BAD", "DUP", "UNREF", "WRONG", "INCORRECT", "MODIFIED", "NO SYNC"):
        assert wort not in t, t


def uhr(text):
    h, m, s = map(int, re.search(r"(\d\d):(\d\d):(\d\d)", text).groups())
    return 3600 * h + 60 * m + s


# ------------------------------------------------------------------------------------------------------------- the image

@gast
def test_abbild(tmp_path, programme):
    ziel = abbild_bauen(str(tmp_path / "w.img.gz"), programme)
    fs, usr2 = FS(ziel, 1), FS(ziel, 2)
    assert (fs.isize, fs.fsize) == (642, FSIZE) and usr2.fsize == 16000
    sauber(fs)
    sauber(usr2)
    w = fs.walk()
    for p in ("/bin/sh", "/bin/cp", "/bin/date", "/etc/init", "/etc/mount", "/etc/mkfs", "/etc/fsck", "/etc/ncheck", "/etc/checklist",
              "/usr/bin/cc", "/usr/lib/c1", "/usr/lib/libc.a", "/usr/include/stdio.h", "/usr/bin/nroff", "/usr/lib/tmac/tmac.s",
              "/v7/bin/sort", "/v7/bin/vmake", "/v7/lib/yaccpar", "/usr2", "/mnt/rk0", "/mnt/rk3", "/tmp", "/lost+found", "/.profile"):
        assert p in w, p
    knoten = {p: (fs.inode(i)[0] & 0o170000, fs.inode(i)[3][0]) for p, i in w.items() if p.startswith("/dev/")}
    for k in range(8):
        assert knoten["/dev/rk%d" % k] == (0o060000, 4 << 8 | k) and knoten["/dev/rrk%d" % k] == (0o020000, 13 << 8 | k), k
    assert knoten["/dev/swap"] == (0o060000, 4 << 8 | 4)
    assert fs.data(w["/etc/checklist"]) == b"/dev/rk4\n/dev/rrk5\n"
    assert fs.data(w["/etc/mtab"]) == bytes(256)
    assert b"/dev/rk5 /usr2" in fs.data(w["/etc/rc"]) and b"rk1" not in fs.data(w["/etc/rc"])
    vorher, nachher = _abbild(cpa.GIDE_PLATTE), _abbild(ziel)
    assert len(vorher) == len(nachher)
    fremd = [s for s in range(len(vorher) // 512)                     # sector = (cylinder * 16 + head) * 63 + sector - 1
             if (s // 63) % 16 not in (1, 2) and vorher[s * 512:s * 512 + 512] != nachher[s * 512:s * 512 + 512]]
    assert not fremd, "sectors of other drives changed: %s" % fremd[:10]
    assert not any(nachher[_lba(1, bn) * 512:_lba(1, bn) * 512 + 512].strip(b"\0") for bn in range(FSIZE, SWAPENDE))


# ------------------------------------------------------------------------------------------------------------------ work

HALLO_C = """main()
{
	printf("hallo %d\\n", 6 * 7);
}
"""
ZUFALL_C = """main()
{
	int i;
	long x;

	x = 1;
	for (i = 0; i < 4000; i++) {
		x = (x * 75 + 74) % 65537;
		printf("%ld line %d\\n", x, i);
	}
	exit(0);
}
"""
MAKEFILE = """all: prog
prog: a.o b.o
	cc -o prog a.o b.o
a.o: a.c
	cc -c a.c
b.o: b.c
	cc -c b.c
"""
NROFF_IN = """.ll 40
.po 0
MUTOS
on
the
hard
disk
prints
this
filled
paragraph
with
nroff.
"""


def zufallszeilen():
    x, aus = 1, []
    for i in range(4000):
        x = (x * 75 + 74) % 65537
        aus.append("%d line %d" % (x, i))
    return aus


@gast
def test_arbeit(tmp_path, programme):
    """Single user: the root is rk4, mtab empty, no floppy.  Multi user: rc mounts /usr2; compile, make, nroff, sort, pipes."""
    lf = Lauf()
    for n, t in (("hallo.c", HALLO_C), ("zufall.c", ZUFALL_C), ("Makefile", MAKEFILE), ("a.c", "int b();\nmain()\n{\n\tprintf(\"sum %d\\n\", b(40) + 2);\n}\n"),
                 ("b.c", "b(x)\nint x;\n{\n\treturn x;\n}\n"), ("nr", NROFF_IN)):
        lf.datei("tmp/w/" + n, t)
    lf.schritt("/etc/mount >/tmp/r/mt0 2>&1", "/bin/df /dev/rk4 >/tmp/r/df0 2>&1", "ls / >/tmp/r/ls")
    lf.mehrbenutzer()
    lf.schritt("/etc/mount >/tmp/r/mt1 2>&1", "/bin/df /dev/rk4 /dev/rk5 >/tmp/r/df1 2>&1", "cp /etc/mtab /tmp/r/mtab")
    lf.schritt("date >/tmp/r/d1", "cc -o hallo hallo.c >/tmp/r/cc 2>&1", "date >/tmp/r/d2", "./hallo >/tmp/r/hallo 2>&1")
    lf.schritt("/v7/bin/vmake >/tmp/r/make 2>&1", "./prog >>/tmp/r/make 2>&1", "/v7/bin/vmake >/tmp/r/make2 2>&1")
    lf.schritt("nroff -T1152 nr >/tmp/r/nroff 2>&1")      # the MUTOS nroff disk has the tables 1152 and 1157 only (no tab37)
    lf.schritt("cc -o zufall zufall.c >/tmp/r/cc2 2>&1", "./zufall >big", "date >/tmp/r/d3", "/v7/bin/sort -n big >/tmp/r/sort 2>&1",
               "date >/tmp/r/d4")
    lf.schritt("cat big | /v7/bin/sort -n | /v7/bin/uniq | wc >/tmp/r/pipe 2>&1",
               "cat big | cat | cat | /v7/bin/grep 'line 39' | wc >>/tmp/r/pipe 2>&1")
    lf.schritt("cp big /usr2/big", "cmp big /usr2/big >/tmp/r/cmp 2>&1", "ls -l /usr2 >/tmp/r/usr2")
    log, schirm, fs, bild = lf.starten(str(tmp_path), programme)
    r = lambda n: ergebnis(fs, n)
    print("boot to login: %.1f s (emulated)" % (zyklen(log) / HZ))
    for n in ("mt0", "mt1", "df0", "df1", "cc", "hallo", "make", "make2", "nroff", "pipe", "cmp", "usr2"):
        print("--- %s:\n%s" % (n, r(n).strip()[:900]))
    print("compile %d s, sort of 4000 lines %d s (guest clock)" % (uhr(r("d2")) - uhr(r("d1")), uhr(r("d4")) - uhr(r("d3"))))
    assert "rk5" not in r("mt0") and "usr" not in r("mt0"), r("mt0")
    assert re.search(r"rk5 on /usr2|/usr2 on|rk5", r("mt1")), r("mt1")
    assert "rk1" not in r("mt1") and "rk0" not in r("mt1"), r("mt1")
    assert "rk5" in r("mtab") and "usr2" in r("mtab") and not re.search("rk[0-3]|/usr(?!2)", r("mtab")), repr(r("mtab"))
    assert "/dev/rk4" in r("df0") and "/dev/rk5" in r("df1"), (r("df0"), r("df1"))
    for n in ("bin", "dev", "etc", "tmp", "usr", "usr2", "v7", "lost+found"):
        assert n in r("ls").split(), r("ls")
    assert r("cc").strip() == "" and r("hallo") == "hallo 42\n", (r("cc"), r("hallo"))
    assert "sum 42" in r("make"), r("make")
    assert "cc -c" not in r("make2"), r("make2")
    assert "MUTOS on the hard disk prints this" in " ".join(r("nroff").split()), r("nroff")      # nroff fills the line
    zeilen = zufallszeilen()
    assert r("sort").splitlines() == sorted(zeilen, key=lambda z: (int(z.split()[0]), z)), "sort differs"
    pipe = r("pipe").split()
    assert pipe[:2] == ["4000", "12000"], pipe
    assert int(pipe[3]) == sum("line 39" in z for z in zeilen), pipe
    assert r("cmp").strip() == "", r("cmp")
    sauber(fs)
    sauber(FS(bild, 2))


# ------------------------------------------------------------------------------------------------------------------ swap

SWAP_C = """#define N 10
#define L 30000
char b[L];

main()
{
	int i, k, s, bad, n;

	for (k = 0; k < N; k++)
		if (fork() == 0) {
			for (i = 0; i < L; i++)
				b[i] = (i * 37 + k * 11) & 127;
			sleep(20);
			bad = 0;
			for (i = 0; i < L; i++)
				if (b[i] != ((i * 37 + k * 11) & 127))
					bad++;
			sleep(k);
			for (i = 0; i < L; i++)
				if (b[i] != ((i * 37 + k * 11) & 127))
					bad++;
			printf("child %d bad %d\\n", k, bad);
			exit(bad != 0);
		}
	n = 0;
	while (wait(&s) > 0)
		if (s == 0)
			n++;
	printf("ok %d of %d\\n", n, N);
	exit(0);
}
"""


def muster(k):
    return bytes((i * 37 + k * 11) & 127 for i in range(128))


@gast
def test_swap(tmp_path, programme):
    """10 children of 30000 bytes each (memory: 192 KB): they are swapped.  Their data appear in the image only in the blocks of
    the swap area; the file system is clean afterwards (host check and fsck -n)."""
    lf = Lauf()
    lf.datei("tmp/w/swap.c", SWAP_C)
    lf.schritt("cc -o swap swap.c >/tmp/r/cc 2>&1")
    lf.schritt("./swap >/tmp/r/swap 2>&1", cap=60_000_000_000)
    lf.schritt("sync", "/etc/fsck -n /dev/rk4 >/tmp/r/fsck 2>&1")
    log, schirm, fs, bild = lf.starten(str(tmp_path), programme)
    print(ergebnis(fs, "swap"), ergebnis(fs, "fsck"))
    assert "ok 10 of 10" in ergebnis(fs, "swap"), ergebnis(fs, "swap")
    assert ergebnis(fs, "swap").count("bad 0") == 10
    d = _abbild(bild)
    einheit = b"".join(d[_lba(1, bn) * 512:_lba(1, bn) * 512 + 512] for bn in range(SWAPENDE))
    fundorte = [(k, m.start() // 512) for k in range(10) for m in re.finditer(re.escape(muster(k)), einheit)]
    bloecke = sorted({b for _, b in fundorte})
    print("children found in blocks %s..%s (%d blocks of the swap area)" % (bloecke[:1], bloecke[-1:], len(bloecke)))
    assert {k for k, _ in fundorte} == set(range(10)) or len({k for k, _ in fundorte}) >= 5, "hardly anything was swapped"
    assert bloecke and bloecke[0] >= FSIZE and bloecke[-1] < SWAPENDE, bloecke[:20]
    meldungen_fsck(ergebnis(fs, "fsck"))
    sauber(fs)


# ------------------------------------------------------------------------------------------------------------------ fsck

def schaden(bild):
    """Three kinds of damage in the root on F:: a link count of 3 for /etc/motd, a file without name (its entry removed), a wrong
    free counter.  -> {path: contents} of the two files."""
    d = bytearray(_abbild(bild))
    fs = FS(bild, 1)
    w = fs.walk()
    motd, verloren = w["/etc/motd"], w["/tmp/w/verloren"]
    inhalt = {"motd": fs.data(motd), "verloren": fs.data(verloren)}

    def poke(bn, off, daten):
        o = _lba(1, bn) * 512 + off
        d[o:o + len(daten)] = daten
    poke(2 + (motd - 1) // 8, ((motd - 1) % 8) * 64 + 2, struct.pack(">H", 3))
    verz = [(b, o) for ino, name, b, o in fs.entries(w["/tmp/w"]) if name == "verloren"]
    assert len(verz) == 1
    poke(verz[0][0], verz[0][1], b"\0\0")
    poke(1, 0x1A2, struct.pack(">I", fs.tfree - 7))
    with gzip.open(bild, "wb", compresslevel=1) as f:
        f.write(d)
    return inhalt


@gast
def test_fsck_wurzel(tmp_path, programme):
    """Boot 1: fsck of the mounted root on its block device, output on the console; it ends with "BOOT UNIX (NO SYNC!)" and the
    machine is stopped.  Boot 2 from the resulting image: fsck -n finds nothing; fsck without arguments reads /etc/checklist."""
    zwei = Lauf()                                             # the scripts of boot 2 go into the image before the damage
    zwei.schritt("/etc/fsck -n /dev/rk4 >/tmp/r/n 2>&1")
    zwei.mehrbenutzer()
    # without arguments: /etc/checklist.  /usr2 is unmounted first (fsck of the raw device); -n, so fsck never waits for an answer
    zwei.schritt("/etc/umount /dev/rk5", "/etc/fsck -n >/tmp/r/c 2>&1")
    zwei.datei("tmp/w/verloren", "this file loses its name\n" * 40)
    start = abbild_bauen(str(tmp_path / "start.img.gz"), programme, zusatz=zwei.dateien)
    inhalt = schaden(start)
    assert FS(start, 1).check() != []
    erst = Lauf()
    erst.zeilen = ["keys sync\\r", "g 100000000", "keys /etc/fsck\\s-y\\s/dev/rk4\\r", "g 800000000",
                   "keys \\s", 'gscreen "BOOT UNIX" 6000000000', "screen"]      # the key: CP/A holds a full screen
    log, schirm, fs, bild1 = erst.starten(str(tmp_path / "a"), programme, nach=(), bild=start)
    print(schirm)
    assert "BOOT UNIX (NO SYNC!)" in schirm, schirm
    sauber(fs)
    w = fs.walk()
    assert fs.inode(w["/etc/motd"])[1] == 1 and fs.data(w["/etc/motd"]) == inhalt["motd"]
    lost = [p for p in w if p.startswith("/lost+found/")]
    assert len(lost) == 1 and fs.data(w[lost[0]]) == inhalt["verloren"], lost
    log, schirm, fs, bild2 = zwei.starten(str(tmp_path / "b"), programme, bild=bild1)
    n, c = ergebnis(fs, "n"), ergebnis(fs, "c")
    print(n, c)
    meldungen_fsck(n)
    meldungen_fsck(c)
    assert "/dev/rk4" in c and "/dev/rrk5" in c, c
    sauber(fs)


# ------------------------------------------------------------------------------------------------------------- floppies

@gast
def test_disketten_dazu(tmp_path, programme):
    """Floppies in A: to D: (units 0..3) mounted on /mnt/rk0..3 beside the root and /usr2: read, write, unmount."""
    arbeit = str(tmp_path)
    bilder = []
    for k, lw in enumerate("ABCD"):
        d = {"wer": "disk %s\n" % lw}
        q = os.path.join(arbeit, "q%d" % k)
        os.makedirs(q, exist_ok=True)
        with open(os.path.join(q, "wer"), "w") as f:
            f.write(d["wer"])
        img = os.path.join(arbeit, "fd%d.hfe" % k)
        cpa_lauf.gastlauf._create(img, 40)
        cpa_lauf.gastlauf._put(img, [os.path.join(q, "wer")])
        bilder.append(img)
    lf = Lauf()
    lf.mehrbenutzer()
    lf.schritt(*["/etc/mount /dev/rk%d /mnt/rk%d >>/tmp/r/mnt 2>&1" % (k, k) for k in range(4)])
    # NMOUNT = 5: root, /usr2 and three floppies; the fourth is refused until /usr2 is unmounted
    lf.schritt("/etc/umount /dev/rk5 >/tmp/r/um5 2>&1", "/etc/mount /dev/rk3 /mnt/rk3 >>/tmp/r/mnt2 2>&1")
    lf.schritt(*["cat /mnt/rk%d/wer >>/tmp/r/wer 2>&1\ncp /mnt/rk%d/wer /mnt/rk%d/neu 2>>/tmp/r/wer" % (k, k, k) for k in range(4)])
    lf.schritt("/etc/mount >/tmp/r/mt 2>&1", *["/etc/umount /dev/rk%d >>/tmp/r/um 2>&1" % k for k in range(4)])
    vor = ["mount %s %s" % (lw, img) for lw, img in zip("ABCD", bilder)]
    log, schirm, fs, bild = lf.starten(arbeit, programme, vor=vor)
    print("mnt: %s mnt2: %s mount: %s" % (ergebnis(fs, "mnt"), ergebnis(fs, "mnt2"), ergebnis(fs, "mt")))
    assert ergebnis(fs, "wer") == "".join("disk %s\n" % lw for lw in "ABCD"), ergebnis(fs, "wer")
    assert not ergebnis(fs, "um").strip(), ergebnis(fs, "um")
    for k, img in enumerate(bilder):
        aus = os.path.join(arbeit, "g%d" % k)
        rc, o = gast_as._lauf([gast_as.disktool(), "get", img, "neu", "--to", aus])
        assert rc == 0, o
        with open(os.path.join(aus, "neu")) as f:
            assert f.read() == "disk %s\n" % "ABCD"[k]
    sauber(fs)


# ----------------------------------------------------------------------------------------------- the check before the start

def _platte_mit(tmp_path, name, fsize=None):
    """A copy of the built root with s_fsize changed -> path (fsize None: the image of the emulator project, no file system)."""
    if fsize is None:
        return cpa.GIDE_PLATTE
    d = bytearray(gzip.open(tmp_path / "w.img.gz", "rb").read())
    o = _lba(1, 1) * 512 + 2
    d[o:o + 4] = struct.pack(">I", fsize)
    p = str(tmp_path / (name + ".img.gz"))
    with gzip.open(p, "wb", compresslevel=1) as f:
        f.write(d)
    return p


@gast
def test_wurzelpruefung(tmp_path, programme):
    abbild_bauen(str(tmp_path / "w.img.gz"), programme)
    faelle = [("leer", None, "no file system"), ("gross", FSIZE + 1, "file system reaches into the swap area"),
              ("sehr_gross", 16000, "file system reaches into the swap area"), ("grenze", FSIZE, None)]
    for name, fsize, grund in faelle:
        arbeit = str(tmp_path / name)
        os.makedirs(arbeit)
        boot = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=wurzel_com())
        warte = "press a key." if grund else "mem = "
        z = ["keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000', "eject A", "keys r", 'gscreen "%s" 900000000' % warte,
             "g 20000000", "screen"]
        if grund:       # a key tries again: the same message
            z += ["keys x", "g 60000000", "screen"]
        platte = _platte_mit(tmp_path, name, fsize)
        kopie = os.path.join(arbeit, "platte.img.gz")
        shutil.copyfile(platte, kopie)
        skf = os.path.join(arbeit, "lauf.dbg")
        with open(skf, "w") as f:
            f.write("\n".join(['gscreen "A>" 300000000'] + z + ["q"]) + "\n")
        r = subprocess.run([emu.binary("k1520dbg"), "--em", "em256", "--rw", "--laderom", "ul4", "--gide=0xD0", "--gide-image", kopie,
                              "--laufwerke", cpa_disk.LAUFWERKE, boot, "-x", skf], capture_output=True, text=True, errors="replace",
                             stdin=subprocess.DEVNULL, timeout=1800)
        log = r.stdout + r.stderr
        bilder = cpa.schirme(log)
        t = "\n".join(bilder[-1])
        print(name, "->", t[-600:])
        if grund:
            for b in bilder[-2:]:
                t = "\n".join(b)
                assert "root disk: " + grund in t and "Check drive F:, press a key." in t, (name, t)
            assert "Insert the MUTOS root disk" not in t and "mem = " not in t, t
        else:
            assert "mem = " in t and "root disk:" not in t and "Do not remove the root disk" not in t, t


@gast
def test_lader_abweisungen(tmp_path):
    """Byte 60: only 0 and a unit 4..7 with a type; a kernel of capability < 4 (also the original one) is refused."""
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)

    def fall(name, com, kernel, text):
        a = os.path.join(arbeit, name)
        log = _lauf(a, {"M8KBOOT.COM": com, "MUTOS.SYS": kernel},
                    ["keys M8KBOOT\\r", 'gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"])
        t = cpa.schirm(log)
        assert "M8KBOOT: " + text in t, (name, t)
        assert re.search(r"A>\.?$", t.rstrip()), (name, "warm boot back to the prompt", t)

    for wert in (1, 2, 3, 6, 8, 255):                      # 6 = a unit without type (only 4 and 5 exist)
        fall("wert%d" % wert, wurzel_com(wert), markiert(kern, 4), "PATCH BLOCK INVALID")
    fall("original", wurzel_com(), kern, "KERNEL CANNOT USE THIS FORMAT")
    fall("kap3", wurzel_com(), markiert(kern, 3), "KERNEL CANNOT USE THIS FORMAT")
    p3 = os.path.join(str(PROJECT_ROOT), "mutos-plus", "disks", "gebaut", "mutos_1216.plus-p3")
    if os.path.isfile(p3):                                  # the kernel of P2/P3 itself
        with open(p3, "rb") as f:
            fall("p3", wurzel_com(), f.read(), "KERNEL CANNOT USE THIS FORMAT")


@gast
@pytest.mark.parametrize("modus", ["K", "voll"])
def test_tabelle_wurzel(tmp_path, modus):
    """mc_res: high byte = root unit, low byte = flags; CFGTAB+30 = root unit (full mode)."""
    _need()
    arbeit = str(tmp_path)
    kern = markiert(_kernel(arbeit), 4)
    platten = (LW_F, LW_G, None, None)
    soll = bytearray(tabelle(platten))
    soll[6] = 5
    com = wurzel_com(5)
    halt = "0x%04X" % _release_adr() if modus == "K" else "0x9000"
    zeilen = ["keys M8KBOOT\\sK\\r" if modus == "K" else "keys M8KBOOT\\r", "b " + halt, "g 80000000", "save %s/em.bin em:0 65536" % arbeit]
    if modus == "voll":
        cfgtab = cpa_disk._build().marken()["CFGTAB"]
        zeilen.append("save %s/cfg.bin 0x%04X 9" % (arbeit, cfgtab + 22))
    _lauf(arbeit, {"M8KBOOT.COM": com, "MUTOS.SYS": kern}, zeilen)
    with open(os.path.join(arbeit, "em.bin"), "rb") as f:
        em = f.read()
    assert em[0xEB80:0xEB80 + 128] == bytes(soll), em[0xEB80:0xEB80 + 40].hex(" ")
    if modus == "voll":
        with open(os.path.join(arbeit, "cfg.bin"), "rb") as f:
            assert f.read()[8] == 5


@gast
def test_m8kcfg_wurzel(tmp_path):
    """The root question: only 2 or a hard disk unit that exists; 4 is stored in byte 60, 2 as 0; Return keeps."""
    _need()
    arbeit = str(tmp_path / "a")
    dlg = _dialog("", "", "Y", platte=("f", "g", "", ""), wurzel="7", wurzelfehler=("x", "1", "3", "4"))
    log, plat = _cfg_lauf(arbeit, {"M8KBOOT.COM": _com()}, dlg, rw=True, name="eins")
    assert log.count("Invalid root unit") >= 4, log[-3000:]
    com = _com_von(arbeit, plat)
    assert com[_block(com) + 60] == 4 and "Root unit   : 4" in log, log[-2000:]
    log2, plat2 = _cfg_lauf(str(tmp_path / "b"), {"M8KBOOT.COM": com}, _dialog("", "", "Y"), rw=True, name="zwei")
    assert _com_von(str(tmp_path / "b"), plat2) == com, "Return keeps every value"
    log3, plat3 = _cfg_lauf(str(tmp_path / "c"), {"M8KBOOT.COM": com}, _dialog("", "", "Y", wurzel="2"), rw=True, name="drei")
    neu = _com_von(str(tmp_path / "c"), plat3)
    assert neu[_block(neu) + 60] == 0 and "Root unit   : 2" in log3


# ------------------------------------------------------------------------------------------------------------------ mkfs

def freie_bloecke(fsys):
    """-> (s_tfree, number of blocks in the free list) of a V7 file system given as bytes."""
    tfree = struct.unpack_from(">I", fsys, 512 + 0x1A2)[0]
    n = struct.unpack_from(">H", fsys, 512 + 6)[0]
    liste = list(struct.unpack_from(">50I", fsys, 512 + 8)[:n])
    anzahl = 0
    while liste:
        anzahl += sum(b != 0 for b in liste)
        kette = liste[0]                    # free[0] is the block with the next part of the list; 0 = the end mark
        if not kette:
            break
        n = struct.unpack_from(">H", fsys, kette * 512)[0]
        liste = list(struct.unpack_from(">50I", fsys, kette * 512 + 2)[:n])
    return tfree, anzahl


@gast
def test_mkfs_freizaehler(tmp_path, programme):
    """mkfs of mutos-plus: s_tfree = number of blocks in the free list; the original counts the end mark as well (red).  Both
    make a file system of 100 blocks in a file; the host walks the free list."""
    _need()
    with open(os.path.join(programme, "mkfs.bin"), "rb") as f:
        neu = f.read()
    d = str(tmp_path)
    rc, o = gast_as._lauf([gast_as.disktool(), "get", gast_as.disk("a5120_mutos8000_cmd_mfm.hfe"), "etc/mkfs", "--to", d])
    assert rc == 0, o
    with open(os.path.join(d, "etc", "mkfs"), "rb") as f:
        alt = f.read()
    befehle = ["/mnt/%smkfs /tmp/%s 100 >/tmp/%s.msg 2>&1" % (n, n, n) for n in ("alt", "neu")]
    befehle = ["cd /tmp;" + b + ";cd /mnt" for b in befehle]
    erg = gast_as.gast_befehle(d, {"altmkfs": alt, "neumkfs": neu}, befehle, ["alt", "neu"], ausfuehrbar=["altmkfs", "neumkfs"],
                               frist=20_000_000_000)
    a, b = freie_bloecke(erg["alt"]), freie_bloecke(erg["neu"])
    print("(s_tfree, free list): original", a, "mutos-plus", b)
    assert a[0] == a[1] + 1, a
    assert b[0] == b[1] and b[1] == a[1], b
