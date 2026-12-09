"""Guard for plan 54a K6.2c: smount of the mutos-plus kernel drops all buffers of the device (binval, kernel/c/bio.c) before
it reads the super block, so "umount, change the disk, mount" works without any other I/O in between (doc/plus/cpa.md 10.6).

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL=<mutos_1216 built by tools/plus/gastbau.py>.  The guest program k65 runs
all steps in ONE process; at a step `p` it prints WECHSEL<n> and waits for a line on the console, meanwhile the debugger
changes the disk in drive D: (unit 3).  So no program is started and no other block is read between umount and mount: block 1
of the old disk is still in the buffer cache.  With a kernel before K6.2c the two tests with a disk change FAIL.
K62C_ARBEIT=<dir> keeps the work files there instead of the pytest temp dir.
"""
import os
import re
import shutil

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import EIO, _kern
from test_plus_cpa_k62b import _marken
from test_plus_cpa_k63 import _disktool
from test_plus_cpa_lader import _need

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import gastlauf  # noqa: E402  (tools/plus)

gast = pytest.mark.gast
# name -> (file name, file system of k1520disktool, mount format of the emulator)
PLATTEN = {"a26": ("a26.hfe", "mutos8k_26x128_mfm", ""),
           "b26": ("b26.hfe", "mutos8k_26x128_mfm", ""),
           "s8": ("s8.hfe", "mutos8k_ss77_8x512", ""),
           "w9": ("w9.img", "wega_ds80_9x512", "ds80_9x512"),
           "x9": ("x9.img", "wega_ds80_9x512", "ds80_9x512")}
DATEI = 3300                    # delayed writes: some full blocks and a partial last one
ROHBLOCK = 700                  # free block of the nearly empty w9, written through the block device
ROHTEXT = b"delayed-write-of-unmounted-disk\n"

K65_C = """extern int errno;
long lseek();
char buf[512];

zeig(was, r)
char *was;
int r;
{
	printf("%%s %%d errno=%%d\\n", was, r, r < 0 ? errno : 0);
}

lies(name)
char *name;
{
	int fd, n;

	errno = 0;
	fd = open(name, 0);
	if (fd < 0) {
		zeig(name, -1);
		return;
	}
	n = read(fd, buf, 15);
	buf[n > 0 ? n - 1 : 0] = 0;
	printf("%%s = %%s\\n", name, buf);
	close(fd);
}

main(argc, argv)
char **argv;
{
	int k, fd, i, n, r, p;
	long da, len;

	p = 0;
	len = %(len)dL;
	for (k = 1; k < argc; k++) {
		errno = 0;
		switch (argv[k][0]) {
		case 'm':
			zeig("mount", mount("/dev/rk3", "/mnt", 0));
			break;
		case 'u':
			zeig("umount", umount("/dev/rk3"));
			break;
		case 'p':		/* wait for the disk change; stderr and stdin are the console */
			buf[0] = '\\n';
			write(2, buf, 1);
			buf[0] = 'W'; buf[1] = 'E'; buf[2] = 'C'; buf[3] = 'H'; buf[4] = 'S'; buf[5] = 'E';
			buf[6] = 'L'; buf[7] = '0' + ++p; buf[8] = '\\n';
			write(2, buf, 9);
			read(0, buf, 80);
			printf("wechsel %%d\\n", p);
			break;
		case 'w':
			lies("/mnt/wer");
			break;
		case 'n':
			lies("/mnt/neu");
			break;
		case 'c':		/* create a file, delayed writes */
			fd = creat("/mnt/dat", 0644);
			for (da = 0; da < len; da += n) {
				n = len - da < 100 ? (int)(len - da) : 100;
				for (i = 0; i < n; i++)
					buf[i] = (int)(da + i) * 11 + 5;
				if (write(fd, buf, n) != n)
					break;
			}
			close(fd);
			printf("created %%ld errno=%%d\\n", da, errno);
			break;
		case 'v':		/* verify it */
			fd = open("/mnt/dat", 0);
			r = 0;
			for (da = 0; (n = read(fd, buf, 512)) > 0; da += n)
				for (i = 0; i < n; i++)
					if ((buf[i] & 0377) != (((int)(da + i) * 11 + 5) & 0377))
						r++;
			printf("verify %%ld bad=%%d errno=%%d\\n", da, r, errno);
			close(fd);
			break;
		case 'd':		/* a delayed write through the block device of the unmounted disk */
			fd = open("/dev/rk3", 1);
			lseek(fd, %(block)dL * 512, 0);
			zeig("blockwrite", write(fd, "%(text)s", %(tlen)d));
			close(fd);
			break;
		case 'r':		/* raw read of that block: what is on the disk now */
			fd = open("/dev/rrk3", 0);
			lseek(fd, %(block)dL * 512, 0);
			n = read(fd, buf, 512);
			buf[%(tlen)d - 1] = 0;
			printf("raw %%d [%%s]\\n", n, buf);
			close(fd);
			break;
		}
	}
	exit(0);
}
""" % {"len": DATEI, "block": ROHBLOCK, "text": ROHTEXT.decode().replace("\n", "\\n"), "tlen": len(ROHTEXT)}


def _arbeit(tmp_path, name):
    d = os.environ.get("K62C_ARBEIT")
    if not d:
        return str(tmp_path)
    d = os.path.join(d, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    return d


def _platte(arbeit, name):
    """File system with `wer` (its name); the second disk of a pair has the additional file `neu`."""
    datei, fs, _ = PLATTEN[name]
    pfad = os.path.join(arbeit, datei)
    q = os.path.join(arbeit, "q_" + name)
    os.makedirs(q, exist_ok=True)
    dateien = {"wer": name + "\n"}
    if name in ("b26", "x9"):
        dateien["neu"] = "neu-" + name + "\n"
    for n, t in dateien.items():
        with open(os.path.join(q, n), "w") as f:
            f.write(t)
    _disktool("create", pfad, "--fs", fs, *(["--blocks", "1440"] if name in ("w9", "x9") else ["--inodes", "64"]))
    _disktool("put", pfad, *[os.path.join(q, n) for n in sorted(dateien)])
    return pfad


def _inhalt(pfad):
    with open(pfad, "rb") as f:
        return f.read()


def _lauf(arbeit, monkeypatch, disks, args, formate):
    """disks: [first disk, disk of change 1, disk of change 2, ...]; args: arguments of k65 (one process).
    -> (output, number of SELDSK calls with new format detection of unit 3 during k65, {disk: path}, {disk: changed})."""
    m = _marken()
    ruf = m["PL_SELDSK"] + 4
    pfade = {d: _platte(arbeit, d) for d in disks}
    vorher = {d: _inhalt(p) for d, p in pfade.items()}
    orig_disks, orig_skript = cpa_lauf._disks, cpa_lauf.skript

    def zeile(d):
        return ["eject D", ("mount D %s %s" % (pfade[d], PLATTEN[d][2])).rstrip()]

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in (("A", "tmp"), ("B", "usr"), ("C", "root")):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        return z + zeile(disks[0]) + ["keys r", 'gscreen "login:" 600000000', "g 3000000"]

    def gastdisks(a, disketten, bef, ausfuehrbar):
        tmp = orig_disks(a, disketten, bef, ausfuehrbar)
        q = os.path.join(a, "qk")
        os.makedirs(q, exist_ok=True)
        dateien = {"k65.c": K65_C, "fertig1": "END1\n", "fertig2": "END2\n"}
        for n, t in dateien.items():
            with open(os.path.join(q, n), "w") as f:
                f.write(t)
        gastlauf._put(tmp, [os.path.join(q, n) for n in sorted(dateien)])
        return tmp

    def skript(a, disketten, bef, frist, schirm=False):
        text, nr = orig_skript(a, disketten, bef, frist, schirm)
        z = text.splitlines()
        z.remove("keys /etc/mount\\s/dev/rk3\\s/mnt\\r")
        z[z.index("keys cd\\s/mnt\\r")] = "keys cd\\s/tmp\\r"
        i = next(j for j, ln in enumerate(z) if ln.startswith('gscreen "END2"'))
        neu = []
        for k, d in enumerate(disks[1:], 1):
            neu += ['gscreen "WECHSEL%d" 600000000' % k, "g 3000000"] + zeile(d) + ["g 10000000", "keys \\r"]
        z[i:i] = neu
        z[i - 1:i - 1] = ["logpoint 0x%04X E if [0x%04X]==0x03" % (ruf, m["V_UNIT"])]       # before the command is typed
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    monkeypatch.setattr(cpa_lauf, "_disks", gastdisks)
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    boot = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=_konfig(formate, (0xFF,) * 4))
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [], ["cc -o k65 k65.c >r0 2>&1", "./k65 %s >r1" % args], ["r0", "r1"],
                        boot_hfe=boot, schirm=True, frist=1_500_000_000, wanduhr=900)
    aus = (erg["r1"] or b"").decode("latin-1")
    print("cc: %r" % erg["r0"])
    print("k65 %s: %s" % (args, aus.strip().replace("\n", " | ")))
    with open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace") as f:
        log = f.read()
    anmeld = sum(1 for e in re.findall(r"(?m)^\[lp\] c\d+\s+%04X:.*?\bE=\$?([0-9A-F]+)" % ruf, log) if not int(e, 16) & 1)
    print("SELDSK with format detection (unit 3):", anmeld)
    geaendert = {d: _inhalt(p) != vorher[d] for d, p in pfade.items()}
    print("images changed:", geaendert)
    return aus, anmeld, pfade, geaendert


def _abschnitte(aus):
    """output split at the disk changes"""
    return re.split(r"(?m)^wechsel \d+\n", aus)


def _mounted(text):
    return re.search(r"(?m)^mount 0 errno=0", text)


@gast
def test_sofortiger_wechsel_typ1(tmp_path, monkeypatch):
    """(1) type 1 unit: 26 x 128 -> another 26 x 128 (no format change: only the kernel cache matters) -> 8 x 512 (rejected)."""
    _need()
    _kern()
    aus, anmeld, _, geaendert = _lauf(_arbeit(tmp_path, "f0"), monkeypatch, ["a26", "b26", "s8"],
                              "m w n u p m w n u p m w n u", (1, 1, 1, 1))
    a, b, c = _abschnitte(aus)
    assert _mounted(a) and "/mnt/wer = a26" in a and "/mnt/neu -1 errno=2" in a, a
    assert _mounted(b) and "/mnt/wer = b26" in b and "/mnt/neu = neu-b26" in b, b
    assert c.startswith("mount -1 errno=%d" % EIO) and not geaendert["s8"], c
    assert anmeld == 6, "every mount has to read block 1 from the device: %d" % anmeld


@gast
def test_sofortiger_wechsel_format1(tmp_path, monkeypatch):
    """(1) format 1 unit: w9 -> wrong disk (mount fails, nothing changed) -> another 9 x 512."""
    _need()
    _kern()
    aus, _, _, geaendert = _lauf(_arbeit(tmp_path, "f1"), monkeypatch, ["w9", "s8", "x9"],
                                 "m w u p m p m w n u", (1, 1, 1, 3))
    a, b, c = _abschnitte(aus)
    assert _mounted(a) and "/mnt/wer = w9" in a, a
    assert b.strip() == "mount -1 errno=%d" % EIO, b
    assert _mounted(c) and "/mnt/wer = x9" in c and "/mnt/neu = neu-x9" in c, c
    assert not geaendert["s8"], "the wrong disk was written"


@gast
def test_verzoegerte_schreibdaten(tmp_path, monkeypatch):
    """(2) nothing is lost by dropping the buffers: file written, umount, mount, same contents; a delayed write through
    the block device of the unmounted disk is on the disk right after the mount (binval writes before it drops)."""
    _need()
    _kern()
    aus, _, pfade, _ = _lauf(_arbeit(tmp_path, "dw"), monkeypatch, ["w9"], "m c u m v u d m r w u", (1, 1, 1, 3))
    assert aus.count("mount 0") == 6 and "created %d errno=0" % DATEI in aus, aus       # 3 mount + 3 umount
    assert "verify %d bad=0 errno=0" % DATEI in aus, aus
    assert "blockwrite %d errno=0" % len(ROHTEXT) in aus, aus
    assert "raw 512 [%s]" % ROHTEXT.decode()[:-1] in aus, aus
    assert "/mnt/wer = w9" in aus, aus
    abbild = _inhalt(pfade["w9"])
    assert abbild[ROHBLOCK * 512:ROHBLOCK * 512 + len(ROHTEXT)] == ROHTEXT
    ziel = os.path.join(os.path.dirname(pfade["w9"]), "zurueck_w9")
    os.makedirs(ziel, exist_ok=True)
    _disktool("get", pfade["w9"], "dat", "--to", ziel)
    assert _inhalt(os.path.join(ziel, "dat")) == bytes((i * 11 + 5) & 255 for i in range(DATEI))
    print(_disktool("check", pfade["w9"], "--full").rstrip())
