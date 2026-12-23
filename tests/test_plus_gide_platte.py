"""Guard for plan 51 P2/P3: the hard disk units 4..7 through mutoscpa and the kernel (GIDE drives of the CP/A BIOS).

Guest (`gast`), over CP/A with a COPY of the GIDE image of the emulator project; needs K1520_PLUS_KERNEL=<mutos_1216 built by
tools/plus/gastbau.py> (optional K1520_PLUS_KERNEL_ALT: an older mutos-plus kernel).  The device nodes /dev/rk4..7 and rrk4..7 are
made in the guest with mknod (majors 4 and 13).  Image layout: hard disk drive h (E: = 0, F: = 1 ..) block bn is the 512 byte
sector LBA = ((bn div 32) * 16 + h) * 63 + bn mod 32.

test_alle_bloecke: all 16000 blocks of unit 4 written and read back with a pattern, single blocks around track boundaries,
  unit 5 on another head; host check that no other sector of the image changed; block 16000, a request behind the end, the
  format ioctl, the format command in the mailbox (injected with the debugger), drive E:, a missing unit.
test_mkfs_und_neustart: mkfs of 16000 blocks on units 4 and 5, mounted together with the floppies, files copied and compared,
  a second boot from the same image reads them again; a floppy and a drive that does not exist behind a hard disk unit give EIO.
test_alter_kernel: an older mutos-plus kernel boots with the new loader and refuses unit 4 with ENXIO.
"""
import gzip
import os
import re
import shutil

import pytest

from test_plus_cpa_k61 import EIO, ENXIO, _kern
from test_plus_cpa_lader import _need
from test_plus_gide import hd_com

import cpa  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402  (tools)
import gast_as  # noqa: E402

gast = pytest.mark.gast
BLOECKE = 16000
CMD_HFE = "a5120_mutos8000_cmd_mfm.hfe"
PROGRAMME = ("etc/mknod", "etc/mkfs", "bin/cmp", "bin/mkdir", "bin/echo")       # none of them is on the root disk
LW_E, LW_F, LW_G, LW_B, LW_P = 4, 5, 6, 1, 15

GIDE_C = """extern int errno;
long atol();
long lseek();
int buf[2048];
int fd;

pat(n, i)
int n, i;
{
	return (n * 7 + i * 3 + (n >> 8));
}

fill(n, cnt, inv)
int n, cnt, inv;
{
	int b, i, v;

	for (b = 0; b < cnt; b++)
		for (i = 0; i < 256; i++) {
			v = pat(n + b, i);
			buf[b * 256 + i] = inv ? ~v : v;
		}
}

good(n, cnt)
int n, cnt;
{
	int b, i;

	for (b = 0; b < cnt; b++)
		for (i = 0; i < 256; i++)
			if (buf[b * 256 + i] != pat(n + b, i))
				return (0);
	return (1);
}

/* read or write cnt blocks at block n */
xfer(wr, n, cnt)
int wr, n, cnt;
{
	lseek(fd, (long)n << 9, 0);
	errno = 0;
	if (wr)
		return (write(fd, buf, cnt << 9));
	return (read(fd, buf, cnt << 9));
}

result(op, n, cnt)
char *op;
int n, cnt;
{
	int r;

	r = xfer(*op == 'q', n, cnt);
	printf("%s %d %d n=%d errno=%d\\n", op, n, cnt, r, errno);
}

main(argc, argv)
char **argv;
{
	static char name[] = "/dev/rrk4";
	int n, k, r, bad, err, first;

	name[8] = argv[2][0];
	fd = open(name, 2);
	if (fd < 0) {
		printf("open %s errno=%d\\n", argv[2], errno);
		exit(0);
	}
	switch (argv[1][0]) {
	case 'w':
		err = 0;
		for (n = 0; n < 16000; n += 8) {
			fill(n, 8, 0);
			if (xfer(1, n, 8) != 4096)
				err++;
		}
		printf("write err=%d\\n", err);
		break;
	case 'r':
		bad = err = 0;
		first = -1;
		for (n = 0; n < 16000; n += 8) {
			r = xfer(0, n, 8);
			if (r != 4096)
				err++;
			else if (!good(n, 8))
				bad++;
			else
				continue;
			if (first < 0)
				first = n;
		}
		printf("read bad=%d err=%d first=%d\\n", bad, err, first);
		break;
	case 's':
		for (k = 3; k < argc; k++) {
			n = atoi(argv[k]);
			fill(n, 1, 1);
			r = xfer(1, n, 1);
			printf("s %d n=%d errno=%d\\n", n, r, errno);
		}
		break;
	case 'p':
		result("p", atoi(argv[3]), atoi(argv[4]));
		break;
	case 'q':
		fill(atoi(argv[3]), atoi(argv[4]), 1);
		result("q", atoi(argv[3]), atoi(argv[4]));
		break;
	case 'i':
		buf[0] = 0;		/* track 0; the request takes a 512 byte buffer */
		errno = 0;
		r = ioctl(fd, 0x6D10, buf);
		printf("ioctl n=%d errno=%d\\n", r, errno);
		break;
	}
	exit(0);
}
"""


def _programme():
    """The original tools of PROGRAMME from the command disk."""
    import tempfile
    aus = {}
    with tempfile.TemporaryDirectory() as tmp:
        for p in PROGRAMME:
            rc, o = gast_as._lauf([gast_as.disktool(), "get", gast_as.disk(CMD_HFE), p, "--to", tmp])
            assert rc == 0, o
            with open(os.path.join(tmp, p), "rb") as f:         # `get` keeps the directory
                aus[os.path.basename(p)] = f.read()
    return aus


def _knoten(einheiten=(4, 5, 6, 7)):
    return ["./mknod /dev/rk%d b 4 %d;./mknod /dev/rrk%d c 13 %d" % (u, u, u, u) for u in einheiten]


def _boot(arbeit, platten, befehle, rueck, kernel=None, gide=None, frist=6_000_000_000, wanduhr=3600):
    """One boot with the hard disk units `platten` (CP/A drive or None for unit 4..7).  -> ({name: text}, log, image path)."""
    os.makedirs(arbeit, exist_ok=True)
    platte = cpa_disk.bootdiskette(arbeit, kernel=kernel or _kern(), com=hd_com(platten))
    quellen = dict(_programme())
    quellen["gide.c"] = GIDE_C
    aus = {}
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [quellen], befehle, rueck, boot_hfe=platte, ausgabe=aus, schirm=True,
                        ausfuehrbar=[os.path.basename(p) for p in PROGRAMME], frist=frist, wanduhr=wanduhr, gide=gide)
    texte = {n: (erg[n] or b"").decode("latin-1") for n in rueck}
    for n in rueck:
        print("%s: %s" % (n, texte[n].strip()[:2000]))
    print("wall clock %.0f s" % aus["dauer"])
    with open(aus["log"], errors="replace") as f:
        log = f.read()
    return texte, log, os.path.join(arbeit, "boot", "platte.img.gz")


def _abbild(pfad):
    with gzip.open(pfad, "rb") as f:
        return f.read()


def _lba(kopf, bn):
    return ((bn // 32) * 16 + kopf) * 63 + bn % 32


def _block(n, invers=False):
    return b"".join((((n * 7 + i * 3 + (n >> 8)) ^ (0xFFFF if invers else 0)) & 0xFFFF).to_bytes(2, "big") for i in range(256))


def _p(text):
    """'p|q block count n=r errno=e' lines -> {(op, block, count): (result, errno)}."""
    return {(m[0], int(m[1]), int(m[2])): (int(m[3]), int(m[4])) for m in re.findall(r"([pq]) (\d+) (\d+) n=(-?\d+) errno=(\d+)", text)}


EINZELN_4 = (0, 31, 32, 33, 8191, 15967, 15968, 15999)
EINZELN_5 = (0, 100, 15999)


@gast
def test_alle_bloecke(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = str(tmp_path)
    b = cpa_disk._build()
    m = b.marken()
    dcb0, platte_marke = m["DCB0"], m["PLATTE"]
    with open(os.path.join(arbeit, "zwei.bin"), "wb") as f:
        f.write(b"\x02")
    orig = cpa_lauf.skript

    def skript(a, disketten, befehle, frist, schirm=False):
        """Inject the format command (direction 2) into the next requests for unit 4: the first try and the 3 retries."""
        text, nr = orig(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        i = next(j for j, ln in enumerate(z) if ln.startswith("keys ./gide\\sp\\s4\\s5\\s1\\s>/tmp/fmt"))
        nach = []
        for _ in range(4):
            nach += ["g 600000000", "load %s 0x%04X" % (os.path.join(arbeit, "zwei.bin"), dcb0 + 8)]
        nach.append("bd 0x%04X" % platte_marke)
        z[i:i + 1] = ["b 0x%04X if [0x%04X]==4" % (platte_marke, dcb0 + 7), z[i]] + nach
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "skript", skript)
    befehle = _knoten() + [
        "cc -o gide gide.c >/tmp/cc 2>&1",
        "./gide p 4 0 1 >/tmp/erst 2>&1",
        "date >/tmp/d1;./gide w 4 >/tmp/w 2>&1;date >/tmp/d2",
        "./gide r 4 >/tmp/r 2>&1;date >/tmp/d3",
        "./gide s 4 %s >/tmp/s4 2>&1" % " ".join(map(str, EINZELN_4)),
        "./gide s 5 %s >/tmp/s5 2>&1" % " ".join(map(str, EINZELN_5)),
        "./gide p 4 16000 1 >/tmp/e1 2>&1;./gide q 4 16000 1 >>/tmp/e1 2>&1",
        "./gide p 4 15999 1 >/tmp/e2 2>&1;./gide p 4 15999 2 >>/tmp/e2 2>&1",
        "./gide q 4 15999 2 >>/tmp/e2 2>&1;./gide i 4 >>/tmp/e2 2>&1",
        "./gide p 6 0 1 >/tmp/e6 2>&1;./gide q 6 0 1 >>/tmp/e6 2>&1",
        "./gide p 7 0 1 >/tmp/e7 2>&1",
        "./gide p 4 5 1 >/tmp/fmt 2>&1",
        "sync",
    ]
    namen = ["cc", "erst", "d1", "d2", "d3", "w", "r", "s4", "s5", "e1", "e2", "e6", "e7", "fmt"]
    t, log, bild = _boot(arbeit, (LW_F, LW_G, LW_E, None), befehle, namen, frist=40_000_000_000, wanduhr=10800)
    assert "bp" in log and "PC=%04X" % platte_marke in log.upper().replace("0X", ""), "the injection breakpoint was not hit"
    assert "write err=0" in t["w"], t["w"]
    assert "read bad=0 err=0 first=-1" in t["r"], t["r"]
    for n in EINZELN_4:
        assert "s %d n=512 errno=0" % n in t["s4"], t["s4"]
    for n in EINZELN_5:
        assert "s %d n=512 errno=0" % n in t["s5"], t["s5"]
    e1, e2, e6 = _p(t["e1"]), _p(t["e2"]), _p(t["e6"])
    assert e1[("p", 16000, 1)] == (-1, ENXIO) and e1[("q", 16000, 1)] == (-1, ENXIO), t["e1"]          # kernel limit
    assert e2[("p", 15999, 1)] == (512, 0), t["e2"]
    assert e2[("p", 15999, 2)] == (-1, EIO) and e2[("q", 15999, 2)] == (-1, EIO), t["e2"]              # mutoscpa range check
    assert "ioctl n=-1 errno=%d" % ENXIO in t["e2"], t["e2"]                                           # kernel: no formatting
    assert e6[("p", 0, 1)] == (-1, EIO) and e6[("q", 0, 1)] == (-1, EIO), t["e6"]                      # E: has OFF 2
    assert "open 7 errno=%d" % ENXIO in t["e7"], t["e7"]
    assert _p(t["fmt"])[("p", 5, 1)] == (-1, EIO), t["fmt"]                                            # mutoscpa: command 2

    vorher, nachher = _abbild(cpa.GIDE_PLATTE), _abbild(bild)
    assert len(vorher) == len(nachher)
    soll = bytearray(vorher)
    for bn in range(BLOECKE):
        i = _lba(1, bn) * 512
        soll[i:i + 512] = _block(bn, bn in EINZELN_4)
    for bn in EINZELN_5:
        i = _lba(2, bn) * 512
        soll[i:i + 512] = _block(bn, True)
    falsch = [s for s in range(len(soll) // 512) if nachher[s * 512:(s + 1) * 512] != soll[s * 512:(s + 1) * 512]]
    print("sectors written: %d, sectors that differ from the expectation: %d" % (BLOECKE + len(EINZELN_5), len(falsch)))
    assert not falsch, falsch[:20]


@gast
def test_mkfs_und_neustart(tmp_path):
    """The kernel has 5 mount slots (NMOUNT) and / and the floppies on /tmp, /usr, /mnt take four: a second hard disk unit is
    mounted after `umount /dev/rk1` (/usr).  There is no cp on the root disk: files are copied with cat."""
    _need()
    _kern()
    arbeit = str(tmp_path)
    m4 = "/etc/mount /dev/rk4 /tmp/m4 >>/tmp/mnt 2>&1"
    m5 = "/etc/mount /dev/rk5 /tmp/m5 >>/tmp/mnt 2>&1"
    u4, u5 = "/etc/umount /dev/rk4 >>/tmp/um 2>&1", "/etc/umount /dev/rk5 >>/tmp/um 2>&1"
    usr_ab, usr_an = "/etc/umount /dev/rk1 >>/tmp/um 2>&1", "/etc/mount /dev/rk1 /usr >>/tmp/mnt 2>&1"

    def vergleich(a, b, n):
        return "./cmp %s %s >/tmp/%s 2>&1;echo st=$? >>/tmp/%s" % (a, b, n, n)

    platten = (LW_F, LW_G, LW_B, LW_P)
    befehle = _knoten() + [
        "cc -o gide gide.c >/tmp/cc 2>&1",
        "date >/tmp/d1;./mkfs /dev/rrk4 16000 >/tmp/mkfs4 2>&1;date >/tmp/d2",
        "./mkfs /dev/rrk5 16000 >/tmp/mkfs5 2>&1",
        "./mkdir /tmp/m4 /tmp/m5",
        # floppies and hard disk mounted at the same time
        m4, "cat /usr/lib/c1 >/tmp/m4/c1", "./mkdir /tmp/m4/d;cat gide.c >/tmp/m4/d/g.c", vergleich("/usr/lib/c1", "/tmp/m4/c1", "c1"),
        u4, m5, "cat /usr/lib/c0 >/tmp/m5/c0", vergleich("/usr/lib/c0", "/tmp/m5/c0", "c2"),
        # two hard disk units at the same time
        usr_ab, m4, "cat /tmp/m5/c0 >/tmp/m4/c0", vergleich("/tmp/m5/c0", "/tmp/m4/c0", "c3"),
        "ls -l /tmp/m4 /tmp/m5 /tmp/m4/d >/tmp/ls 2>&1",
        "./gide p 6 0 1 >/tmp/e6 2>&1", "./gide p 7 0 1 >/tmp/e7 2>&1",
        u4, u5, "sync",
    ]
    namen = ["cc", "d1", "d2", "mkfs4", "mkfs5", "mnt", "um", "c1", "c2", "c3", "ls", "e6", "e7"]
    t, log, bild = _boot(os.path.join(arbeit, "eins"), platten, befehle, namen, frist=40_000_000_000, wanduhr=7200)
    assert "isize = 5120" in t["mkfs4"] and "m/n = 3 500" in t["mkfs4"], t["mkfs4"]       # 16000 / 25 = 640 i-list blocks of 8 inodes
    assert not t["mnt"].strip() and not t["um"].strip(), (t["mnt"], t["um"])
    for n in ("c1", "c2", "c3"):
        assert t[n].strip() == "st=0", (n, t[n])
    assert "c1" in t["ls"] and "c0" in t["ls"] and "g.c" in t["ls"], t["ls"]
    assert _p(t["e6"])[("p", 0, 1)] == (-1, EIO), t["e6"]           # a floppy behind a hard disk unit
    assert _p(t["e7"])[("p", 0, 1)] == (-1, EIO), t["e7"]           # a drive the BIOS does not have

    kopie = os.path.join(arbeit, "platte_eins.img.gz")
    shutil.copyfile(bild, kopie)
    befehle = _knoten((4, 5)) + [
        "./mkdir /tmp/m4 /tmp/m5",
        m4, vergleich("/usr/lib/c1", "/tmp/m4/c1", "c1"), vergleich("gide.c", "/tmp/m4/d/g.c", "c2"),
        usr_ab, m5, vergleich("/tmp/m5/c0", "/tmp/m4/c0", "c3"),
        "ls -l /tmp/m4 /tmp/m5 /tmp/m4/d >/tmp/ls 2>&1",
        u4, u5, usr_an, vergleich("/usr/lib/c1", "/usr/lib/c1", "c4"), "sync",
    ]
    namen = ["mnt", "um", "c1", "c2", "c3", "c4", "ls"]
    t2, log, _ = _boot(os.path.join(arbeit, "zwei"), platten, befehle, namen, gide=kopie)
    assert not t2["mnt"].strip() and not t2["um"].strip(), (t2["mnt"], t2["um"])
    for n in ("c1", "c2", "c3", "c4"):
        assert t2[n].strip() == "st=0", (n, t2[n])
    for name in ("c1", "c0", "g.c"):
        assert name in t2["ls"], t2["ls"]


@gast
def test_alter_kernel(tmp_path):
    """The new loader with a configured hard disk and an older mutos-plus kernel (4 units): boot works, unit 4 is ENXIO."""
    _need()
    alt = os.environ.get("K1520_PLUS_KERNEL_ALT")
    if not alt:
        pytest.skip("set K1520_PLUS_KERNEL_ALT to an older mutos-plus kernel")
    with open(alt, "rb") as f:
        kern = f.read()
    befehle = _knoten((4,)) + ["cc -o gide gide.c >/tmp/cc 2>&1", "./gide p 4 0 1 >/tmp/e4 2>&1", "ls / >/tmp/ls"]
    t, log, _ = _boot(str(tmp_path), (LW_F, None, None, None), befehle, ["e4", "ls"], kernel=kern)
    assert "open 4 errno=%d" % ENXIO in t["e4"], t["e4"]
    assert "usr" in t["ls"].split(), t["ls"]
