"""Guard for plan 54a K6.2: mutoscpa reads and writes format 1 (wega_ds80_9x512, 1440 blocks of 512 B).

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL=<mutos_1216 built by tools/plus/gastbau.py> (K6.1 limit per unit).
The disk of unit 3 is a raw sector image (80 x 2 x 9 x 512, block n = byte n*512) with a pattern that differs from block to block.
Format 1 is set directly in the patch block of M8KBOOT.COM (the M8KCFG way: test_plus_cpa_k66.py).

test_format1_lesen_schreiben: the mask puts unit 3 on drive B: and unit 1 on drive D: (the format follows the MUTOS unit, not the drive).
  All blocks 0..1439 read through /dev/rrk3, 512 B and 4096 B per request, each compared with the image; selected blocks and a
  contiguous range written and checked in the image on the host (no other byte may change); requests that end behind block 1439
  fail.  /mnt is not mounted: program, markers and results are on /tmp (unit 0).
test_format1_falsche_diskette_zuerst, test_*_wechsel_nach_anmeldung: another disk in the drive of unit 3 and back, without a
  new operator mask (BIOS format detection, doc/plus/cpa.md section 10).
"""
import os
import re
import subprocess

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import EIO, ENXIO, _kern
from test_plus_cpa_lader import _need

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import emu  # noqa: E402  (tools)
import gastlauf  # noqa: E402  (tools/plus)

gast = pytest.mark.gast
BLOECKE = 1440
IMGFMT = "ds80_9x512"
# (first block, number of blocks) written by `k62 w`; 17/18 cross a BIOS track, 700..763 is a contiguous range
SCHREIBEN = [(0, 1), (8, 1), (9, 1), (17, 2), (100, 3)] + [(700 + 8 * k, 8) for k in range(8)] + [(1439, 1)]

K62_C = """extern int errno;
long atol();
long lseek();
int buf[2048];
int fd;

pat(n, i)
int n, i;
{
	return (n * 7 + i * 3 + (n >> 8));
}

/* read or write cnt blocks at block n; result of the system call */
xfer(wr, n, cnt)
int wr, n, cnt;
{
	lseek(fd, (long)n << 9, 0);
	errno = 0;
	if (wr)
		return (write(fd, buf, cnt << 9));
	return (read(fd, buf, cnt << 9));
}

/* 1 if buf holds the original pattern of the blocks n .. n+cnt-1 */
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

all(step)
int step;
{
	int n, bad, err, first;

	bad = err = 0;
	first = -1;
	for (n = 0; n < 1440; n += step) {
		if (xfer(0, n, step) != (step << 9))
			err++;
		else if (!good(n, step))
			bad++;
		else
			continue;
		if (first < 0)
			first = n;
	}
	printf("all step=%d bad=%d err=%d first=%d\\n", step, bad, err, first);
}

wrt(n, cnt)
int n, cnt;
{
	int b, i, r;

	for (b = 0; b < cnt; b++)
		for (i = 0; i < 256; i++)
			buf[b * 256 + i] = ~pat(n + b, i);
	r = xfer(1, n, cnt);
	printf("w %d %d n=%d errno=%d\\n", n, cnt, r, errno);
}

one(wr, n, cnt)
int wr, n, cnt;
{
	int r;

	r = xfer(wr, n, cnt);
	printf("p %d %d %d n=%d errno=%d good=%d\\n", wr, n, cnt, r, errno, r == (cnt << 9) && !wr ? good(n, cnt) : 0);
}

wr1(n)
int n;
{
	int i;

	for (i = 0; i < 256; i++)
		buf[i] = ~pat(n, i);
	one(1, n, 1);
}

main(argc, argv)
char **argv;
{
	int k;

	fd = open("/dev/rrk3", 2);
	if (fd < 0) {
		printf("open errno=%d\\n", errno);
		exit(1);
	}
	switch (argv[1][0]) {
	case 'r':
		all(1);
		all(8);
		break;
	case 'w':
@SCHREIBEN@		break;
	case 'e':
		one(0, 1440, 1);
		one(0, 1432, 8);
		one(0, 1436, 8);
		one(1, 1439, 2);
		break;
	case 'p':
		for (k = 2; k < argc; k++)
			one(0, atoi(argv[k]), 1);
		break;
	case 'q':
		for (k = 2; k < argc; k++)
			wr1(atoi(argv[k]));
		break;
	}
	exit(0);
}
""".replace("@SCHREIBEN@", "".join("\t\twrt(%d, %d);\n" % p for p in SCHREIBEN))


def _block(n, invers=False):
    return b"".join((((n * 7 + i * 3 + (n >> 8)) ^ (0xFFFF if invers else 0)) & 0xFFFF).to_bytes(2, "big") for i in range(256))


def _muster():
    return b"".join(_block(n) for n in range(BLOECKE))


def _lauf(arbeit, monkeypatch, platten, laufwerke, befehle, wechsel=None, frist=3_000_000_000, wanduhr=1800,
          formate=(1, 1, 1, 3), zusatz=()):
    """Boot over CP/A with disk type 3 on unit 3.  platten: {drive letter: (image file name in `arbeit`, mount format or "")};
    wechsel: {command number: (drive letter, file name, format)} changed before that command.  -> {k: output of command k}."""
    wechsel = wechsel or {}
    orig_disks, orig_skript = cpa_lauf._disks, cpa_lauf.skript

    def zeile(lw, datei, fmt):
        return ["eject " + lw, ("mount %s %s %s" % (lw, os.path.join(arbeit, datei), fmt)).rstrip()]

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw in "ABCD":
            datei, fmt = platten[lw]
            z += zeile(lw, os.path.join("boot", datei) if datei in ("tmp.hfe", "usr.hfe", "root.hfe") else datei, fmt)
        return z + ["keys r", 'gscreen "login:" 600000000', "g 3000000"]

    def disks(a, disketten, bef, ausfuehrbar):
        tmp = orig_disks(a, disketten, bef, ausfuehrbar)
        q = os.path.join(a, "qk")
        os.makedirs(q, exist_ok=True)
        dateien = {"k62.c": K62_C}
        dateien.update({"fertig%d" % i: "END%d\n" % i for i in range(1, len(bef) + 1)})
        for n, t in dateien.items():
            with open(os.path.join(q, n), "w") as f:
                f.write(t)
        gastlauf._put(tmp, [os.path.join(q, n) for n in sorted(dateien)])
        return tmp

    def skript(a, disketten, bef, frist_, schirm=False):
        text, nr = orig_skript(a, disketten, bef, frist_, schirm)
        z = text.splitlines()
        z.remove("keys /etc/mount\\s/dev/rk3\\s/mnt\\r")            # unit 3 is the disk under test, not mounted
        z[z.index("keys cd\\s/mnt\\r")] = "keys cd\\s/tmp\\r"
        for k, w in wechsel.items():
            i = next(j for j, ln in enumerate(z) if ln.endswith(";cat\\sfertig%d\\r" % (k + 1)))
            z[i:i] = zeile(*w) + ["g 10000000"]
        i = next(j for j, ln in enumerate(z) if ln.startswith("keys ./k62\\s"))
        z[i:i] = list(zusatz)
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    monkeypatch.setattr(cpa_lauf, "_disks", disks)
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    platte = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=_konfig(formate, laufwerke))
    alle = ["cc -o k62 k62.c >r0 2>&1"] + ["./k62 %s >r%d 2>&1" % (b, k + 1) for k, b in enumerate(befehle)]
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [], alle, ["r%d" % k for k in range(len(alle))], boot_hfe=platte,
                        schirm=True, frist=frist, wanduhr=wanduhr)
    aus = [(erg["r%d" % k] or b"").decode("latin-1") for k in range(len(alle))]
    for k, t in enumerate(aus):
        print("r%d: %s" % (k, t.strip()))
    return aus[1:]


def _p(text):
    """Output lines of `k62 p` / `k62 e` -> {(write, block, count): (result, errno, good)}."""
    return {(int(m[0]), int(m[1]), int(m[2])): (int(m[3]), int(m[4]), int(m[5]))
            for m in re.findall(r"p (\d+) (\d+) (\d+) n=(-?\d+) errno=(\d+) good=(\d+)", text)}


@gast
def test_format1_lesen_schreiben(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = str(tmp_path)
    vorher = _muster()
    wega = os.path.join(arbeit, "wega.img")
    with open(wega, "wb") as f:
        f.write(vorher)
    platten = {"A": ("tmp.hfe", ""), "B": ("wega.img", IMGFMT), "C": ("root.hfe", ""), "D": ("usr.hfe", "")}
    lesen, schreiben, ende = _lauf(arbeit, monkeypatch, platten, (0xFF, 3, 0xFF, 1), ["r", "w", "e"])
    assert "all step=1 bad=0 err=0 first=-1" in lesen and "all step=8 bad=0 err=0 first=-1" in lesen, lesen
    for n, cnt in SCHREIBEN:
        assert "w %d %d n=%d errno=0" % (n, cnt, cnt * 512) in schreiben, schreiben
    e = _p(ende)
    assert e[(0, 1440, 1)][:2] == (-1, ENXIO), ende             # kernel limit
    assert e[(0, 1432, 8)][:2] == (4096, 0), ende               # the last 8 blocks in one request
    assert e[(0, 1436, 8)][:2] == (-1, EIO), ende               # mutoscpa: request ends behind the disk
    assert e[(1, 1439, 2)][:2] == (-1, EIO), ende
    soll = bytearray(vorher)
    for n, cnt in SCHREIBEN:
        soll[n * 512:(n + cnt) * 512] = b"".join(_block(n + b, True) for b in range(cnt))
    with open(wega, "rb") as f:
        nachher = f.read()
    assert len(nachher) == len(soll)
    falsch = [n for n in range(BLOECKE) if nachher[n * 512:(n + 1) * 512] != soll[n * 512:(n + 1) * 512]]
    print("blocks written:", sum(c for _, c in SCHREIBEN), " blocks of the image that differ from the expectation:", len(falsch))
    assert not falsch, falsch[:20]


def _imd_ss8(pfad):
    """Single sided 8 x 512 disk in the MUTOS layout (cylinder 0: 26 x 128, blocks 0..607 on cylinders 1..76) with the
    same block pattern as the 9 x 512 disk, as an ImageDisk file."""
    o = bytearray(b"IMD 1.18: 07/12/2026 12:00:00\r\n\x1a")
    o += bytes([5, 0, 0, 26, 0]) + bytes(range(1, 27)) + b"\x02\xe5" * 26
    for c in range(1, 77):
        o += bytes([5, c, 0, 8, 2]) + bytes(range(1, 9))
        for s in range(8):
            o += b"\x01" + _block((c - 1) * 8 + s)
    with open(pfad, "wb") as f:
        f.write(o)


def _imd_lesen(pfad):
    """ImageDisk file -> {(cylinder, head, sector id): data}."""
    with open(pfad, "rb") as f:
        d = f.read()
    i, aus = d.index(b"\x1a") + 1, {}
    while i < len(d):
        _, c, h, n, code = d[i:i + 5]
        ids = d[i + 5:i + 5 + n]
        i += 5 + n + (n if h & 0x80 else 0) + (n if h & 0x40 else 0)
        for s in ids:
            typ = d[i]
            i += 1
            lang = 128 << code
            if typ == 0:
                aus[(c, h & 1, s)] = None
            elif typ in (1, 3, 5, 7):
                aus[(c, h & 1, s)] = d[i:i + lang]
                i += lang
            else:
                aus[(c, h & 1, s)] = d[i:i + 1] * lang
                i += 1
    return aus


def _folge(arbeit, monkeypatch, schritte, formate=(1, 1, 1, 3), zusatz=()):
    """schritte: [(disk, k62 arguments)] on the drive of unit 3, in this order; disk "wega" (9 x 512) or "ss8".
    -> (list of _p results, sorted (cylinder, sector) of the changed sectors of the ss8 disk, ss8 file unchanged)."""
    with open(os.path.join(arbeit, "wega.img"), "wb") as f:
        f.write(_muster())
    ss8 = os.path.join(arbeit, "ss8.imd")
    _imd_ss8(ss8)
    vorher = _imd_lesen(ss8)
    with open(ss8, "rb") as f:
        datei = f.read()
    platte = {"wega": ("wega.img", IMGFMT), "ss8": ("ss8.imd", "")}
    platten = {"A": ("tmp.hfe", ""), "B": ("usr.hfe", ""), "C": ("root.hfe", ""), "D": platte[schritte[0][0]]}
    wechsel = {k + 1: ("D",) + platte[d] for k, (d, _) in enumerate(schritte) if k and d != schritte[k - 1][0]}
    aus = _lauf(arbeit, monkeypatch, platten, (0xFF,) * 4, [b for _, b in schritte], wechsel=wechsel,
                frist=1_500_000_000, wanduhr=900, formate=formate, zusatz=zusatz)
    nachher = _imd_lesen(ss8)
    anders = sorted((c, s) for (c, h, s), v in nachher.items() if vorher.get((c, h, s)) != v)
    with open(ss8, "rb") as f:
        gleich = f.read() == datei
    werte = [_p(x) for x in aus]
    print("results:", werte)
    print("changed sectors of the 8 x 512 disk (cylinder, sector):", anders, " file unchanged:", gleich)
    return werte, anders, gleich


def _alle(werte, wr, bloecke, soll):
    assert werte == {(wr, n, 1): soll for n in bloecke}, werte


# results are (system call result, errno, data equals the pattern of that block number)
GUT, FALSCH, FEHLER, GESCHRIEBEN = (512, 0, 1), (512, 0, 0), (-1, EIO, 0), (512, 0, 0)


@gast
def test_format1_falsche_diskette_zuerst(tmp_path, monkeypatch):
    """Single sided 8 x 512 disk in the format 1 unit at the first access: EIO for reading and writing, not a single SETTRK,
    the disk stays byte for byte; then the 9 x 512 disk works without a new start."""
    _need()
    _kern()
    arbeit = str(tmp_path)
    m = cpa_disk._build().marken()
    lp = "logpoint 0x%04X if [0x%04X]==0x03" % (m["B_SETTRK"], m["V_UNIT"])
    schritte = [("ss8", "p 0 9 20"), ("ss8", "q 0 9 20"), ("wega", "p 0 9 20 1439")]
    w, anders, gleich = _folge(arbeit, monkeypatch, schritte, zusatz=[lp])
    _alle(w[0], 0, (0, 9, 20), FEHLER)
    _alle(w[1], 1, (0, 9, 20), FEHLER)
    _alle(w[2], 0, (0, 9, 20, 1439), GUT)
    assert not anders and gleich
    with open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace") as f:
        log = f.read()
    wechsel = log.index("wega.img")
    treffer = [len(re.findall(r"^\[lp\] c\d+\s+%04X:" % m["B_SETTRK"], x, re.M)) for x in (log[:wechsel], log[wechsel:])]
    print("SETTRK of unit 3 with the wrong disk / with the right disk:", treffer)
    assert treffer[0] == 0 and treffer[1] > 0, treffer


@gast
def test_format1_wechsel_nach_anmeldung(tmp_path, monkeypatch):
    """Limit, measured: 9 x 512 logged in, then the single sided disk.  The BIOS does not notice it: until the first error
    reads succeed (from its buffer or with data of other blocks) and writes reach the wrong disk.  The first error logs the
    unit off, from then on everything is EIO; the 9 x 512 disk works again."""
    _need()
    _kern()
    schritte = [("wega", "p 20"), ("ss8", "p 20"), ("ss8", "q 20"), ("ss8", "p 9"), ("ss8", "p 20"), ("ss8", "q 20"),
                ("wega", "p 0 9 20 1439")]
    w, anders, _ = _folge(str(tmp_path), monkeypatch, schritte)
    _alle(w[0], 0, (20,), GUT)
    _alle(w[1], 0, (20,), GUT)              # stale buffer of the BIOS: not even the disk is read
    _alle(w[2], 1, (20,), GESCHRIEBEN)      # silently on the wrong disk
    _alle(w[3], 0, (9,), FEHLER)            # side 1 does not exist: error, unit logged off
    _alle(w[4], 0, (20,), FEHLER)
    _alle(w[5], 1, (20,), FEHLER)
    _alle(w[6], 0, (0, 9, 20, 1439), GUT)
    assert anders == [(1, 3), (1, 4)], "only the write before the first error"


@gast
def test_typ1_nur_26x128(tmp_path, monkeypatch):
    """Type 1 unit (plan 54c): the single sided 8 x 512 disk and the 9 x 512 disk are both rejected for reading and writing
    (before, format 0 took the 8 x 512 disk), the disks stay byte for byte."""
    _need()
    _kern()
    schritte = [("ss8", "p 4 20"), ("ss8", "q 20"), ("wega", "p 4 20")]
    w, anders, gleich = _folge(str(tmp_path), monkeypatch, schritte, formate=(1, 1, 1, 1))
    _alle(w[0], 0, (4, 20), FEHLER)
    _alle(w[1], 1, (20,), FEHLER)
    _alle(w[2], 0, (4, 20), FEHLER)
    assert not anders and gleich


@gast
def test_typ2_wechsel_nach_anmeldung(tmp_path, monkeypatch):
    """Type 2 unit, the double sided 9 x 512 disk first: rejected for reading and writing (K6.2b; before, it was read with
    wrong data without an error), the disk stays byte for byte.  Then the single sided 8 x 512 disk: right data at once."""
    _need()
    _kern()
    arbeit = str(tmp_path)
    schritte = [("wega", "p 4 20"), ("wega", "q 20"), ("ss8", "p 4 12 20 28")]
    w, anders, gleich = _folge(arbeit, monkeypatch, schritte, formate=(1, 1, 1, 2))
    _alle(w[0], 0, (4, 20), FEHLER)
    _alle(w[1], 1, (20,), FEHLER)
    _alle(w[2], 0, (4, 12, 20, 28), GUT)
    assert not anders and gleich
    with open(os.path.join(arbeit, "wega.img"), "rb") as f:
        assert f.read() == _muster()


@gast
def test_typ2_8x512_lesen_schreiben(tmp_path, monkeypatch):
    """Type 2 on a single sided 8 x 512 disk (/mnt, unit 3): a file copied in the guest is equal on the host (original kernel)."""
    _need()
    arbeit = str(tmp_path)
    create = gastlauf._create

    def create_8x512(img, inodes):
        if os.path.basename(img) != "d0.hfe":
            return create(img, inodes)
        subprocess.run([emu.binary("k1520disktool"), "create", img, "--fs", "mutos8k_ss77_8x512", "--inodes", str(inodes)],
                       check=True, capture_output=True)

    monkeypatch.setattr(gastlauf, "_create", create_8x512)
    daten = bytes((i * 11 + (i >> 9)) % 256 for i in range(100_000))
    boot = cpa_disk.bootdiskette(arbeit, com=_konfig((1, 1, 1, 2), (0xFF,) * 4))
    cpa_lauf.lauf(arbeit, [{"a.dat": daten}], ["cat a.dat >b.dat", "sync"], [], boot_hfe=boot, wanduhr=900)
    holen = os.path.join(arbeit, "holen")
    os.makedirs(holen)
    subprocess.run([emu.binary("k1520disktool"), "get", os.path.join(arbeit, "d0.hfe"), "b.dat", "--to", holen],
                   check=True, capture_output=True)
    with open(os.path.join(holen, "b.dat"), "rb") as f:
        assert f.read() == daten
