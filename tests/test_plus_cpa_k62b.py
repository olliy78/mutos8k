"""Guard for plan 54a K6.2b: mutoscpa logs a unit off before it reads block 1 (super block), so the BIOS detects the format of
the disk again ("umount, change the disk, mount"); doc/plus/cpa.md section 10.4.

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL=<mutos_1216 built by tools/plus/gastbau.py>.  Unit 3 is on drive D:, the
disks with file systems are made on the host: w9 (wega_ds80_9x512, 9 x 512 double sided), s8 (8 x 512 single sided) and
s26 (26 x 128), each with a file `wer` (its name) and a file `gross` (20000 B of its own pattern).  The guest program k64
calls mount/umount itself and prints errno.

The kernel keeps block 1 in its buffer cache after umount (no invalidation, V7): a mount straight after the change need not
reach the device.  The tests that expect the protection therefore read 40 other blocks first (`k64 l`);
test_format1_mount_wechsel also measures the unprotected case.  Reading the 20000 B of `gross` pushes block 1 out, too
(and so does, in practice, starting a few commands).
"""
import os
import re
import subprocess

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import EIO, _kern
from test_plus_cpa_k62 import _block, _imd_lesen, _imd_ss8
from test_plus_cpa_lader import _need

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import emu  # noqa: E402  (tools)
import gastlauf  # noqa: E402  (tools/plus)

gast = pytest.mark.gast
GROSS = 20000
UHR = "536457600"
# name -> (file name, file system of k1520disktool, mount format of the emulator, seed of `gross`)
PLATTEN = {"w9": ("w9.img", "wega_ds80_9x512", "ds80_9x512", 1),
           "s8": ("s8.hfe", "mutos8k_ss77_8x512", "", 2),
           "s26": ("s26.hfe", "mutos8k_26x128_mfm", "", 3)}

K64_C = """extern int errno;
long lseek();
char buf[4096];

main(argc, argv)
char **argv;
{
	int k, fd, i, n, r, cnt, seed;
	long da;

	for (k = 1; k < argc; k++) {
		errno = 0;
		switch (argv[k][0]) {
		case 'm':
			r = mount("/dev/rk3", "/mnt", 0);
			printf("mount %d errno=%d\\n", r, errno);
			break;
		case 'u':
			r = umount("/dev/rk3");
			printf("umount %d errno=%d\\n", r, errno);
			break;
		case 'l':		/* push block 1 of unit 3 out of the buffer cache (NBUF = 20) */
			fd = open("/dev/rk0", 0);
			lseek(fd, 100L * 512, 0);
			for (n = i = 0; i < 40; i++)
				if (read(fd, buf, 512) == 512)
					n++;
			printf("leer %d\\n", n);
			close(fd);
			break;
		case 'w':		/* w <seed>: name of the disk and its big file */
			seed = atoi(argv[++k]);
			fd = open("/mnt/wer", 0);
			n = read(fd, buf, 15);
			buf[n > 0 ? n - 1 : 0] = 0;
			printf("wer %s errno=%d\\n", buf, errno);
			close(fd);
			fd = open("/mnt/gross", 0);
			r = 0;
			for (da = 0; (n = read(fd, buf, 512)) > 0; da += n)
				for (i = 0; i < n; i++)
					if ((buf[i] & 0377) != (((int)(da + i) * 7 + seed) & 0377))
						r++;
			printf("gross %ld bad=%d errno=%d\\n", da, r, errno);
			close(fd);
			break;
		case 'a':		/* super block of another drive: format detection there */
			fd = open("/dev/rrk0", 0);
			printf("anderes %d\\n", read(fd, buf, 1024));	/* covers block 1: login */
			close(fd);
			break;
		case 'b':		/* b <block> <count>: raw read */
		case 's':		/* s <block> <count>: raw write of a constant */
			n = atoi(argv[k + 1]);
			cnt = atoi(argv[k + 2]);
			fd = open("/dev/rrk3", 2);
			lseek(fd, (long)n << 9, 0);
			errno = 0;
			if (argv[k][0] == 'b')
				r = read(fd, buf, cnt << 9);
			else {
				for (i = 0; i < 4096; i++)
					buf[i] = 0x5A;
				r = write(fd, buf, cnt << 9);
			}
			printf("%s %d %d n=%d errno=%d", argv[k], n, cnt, r, errno);
			for (da = i = 0; i < r; i++)
				da += buf[i] & 0377;
			printf(" sum=%ld\\n", da);
			close(fd);
			k += 2;
			break;
		}
	}
	exit(0);
}
"""


def _disktool(*args):
    r = subprocess.run([emu.binary("k1520disktool")] + list(args), capture_output=True, env=dict(os.environ, K1520_FS_UHR=UHR))
    assert r.returncode == 0, (r.stdout + r.stderr).decode("utf-8", "replace")


def _platte(arbeit, name):
    datei, fs, _, seed = PLATTEN[name]
    pfad = os.path.join(arbeit, datei)
    q = os.path.join(arbeit, "q_" + name)
    os.makedirs(q, exist_ok=True)
    for n, d in (("wer", name.encode() + b"\n"), ("gross", bytes((i * 7 + seed) & 255 for i in range(GROSS)))):
        with open(os.path.join(q, n), "wb") as f:
            f.write(d)
    _disktool("create", pfad, "--fs", fs, *(["--blocks", "1440"] if name == "w9" else ["--inodes", "64"]))
    _disktool("put", pfad, os.path.join(q, "wer"), os.path.join(q, "gross"))
    return pfad


def _marken():
    return cpa_disk._build().marken()


def _lauf(arbeit, monkeypatch, schritte, formate):
    """schritte: [(disk name or path to a ready image, k64 arguments)]; the disk is changed in drive D: (unit 3) before
    its step.  -> (output per step, [(step, E, cycles of SELDSK)] of unit 3, {disk: image changed by the run})."""
    m = _marken()
    ruf = m["PL_SELDSK"] + 4                                    # LD A,(V_CPA) / LD C,A / CALL B_SELDSK
    pfade = {d: _platte(arbeit, d) if d in PLATTEN else d for d, _ in schritte}

    def inhalt(p):
        with open(p, "rb") as f:
            return f.read()

    vorher = {d: inhalt(p) for d, p in pfade.items()}
    orig_disks, orig_skript = cpa_lauf._disks, cpa_lauf.skript

    def zeile(d):
        fmt = PLATTEN[d][2] if d in PLATTEN else ""
        return ["eject D", ("mount D %s %s" % (pfade[d], fmt)).rstrip()]

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in (("A", "tmp"), ("B", "usr"), ("C", "root")):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        return z + zeile(schritte[0][0]) + ["keys r", 'gscreen "login:" 600000000', "g 3000000"]

    def disks(a, disketten, bef, ausfuehrbar):
        tmp = orig_disks(a, disketten, bef, ausfuehrbar)
        q = os.path.join(a, "qk")
        os.makedirs(q, exist_ok=True)
        dateien = {"k64.c": K64_C}
        dateien.update({"fertig%d" % i: "END%d\n" % i for i in range(1, len(bef) + 1)})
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
        for k, (d, _) in enumerate(schritte):                   # step k is command k + 1 (command 0 compiles)
            i = next(j for j, ln in enumerate(z) if ln.endswith(";cat\\sfertig%d\\r" % (k + 2)))
            neu = zeile(d) + ["g 10000000"] if k and d != schritte[k - 1][0] else []
            z[i:i] = neu + ["STEP%d" % k]          # unknown debugger command: marker in the log
        i = next(j for j, ln in enumerate(z) if ln.startswith("STEP0"))
        z[i:i] = ["logpoint 0x%04X E [0x%04X] [0x%04X] if [0x%04X]==0x03" % (ruf, m["V_CMD"], m["V_BN"], m["V_UNIT"]),
                  "logpoint 0x%04X HL if [0x%04X]==0x03" % (ruf + 3, m["V_UNIT"])]
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    monkeypatch.setattr(cpa_lauf, "_disks", disks)
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    boot = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=_konfig(formate, (0xFF,) * 4))
    alle = ["cc -o k64 k64.c >r0 2>&1"] + ["./k64 %s >r%d 2>&1" % (b, k + 1) for k, (_, b) in enumerate(schritte)]
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [], alle, ["r%d" % k for k in range(len(alle))], boot_hfe=boot,
                        schirm=True, frist=1_500_000_000, wanduhr=900)
    aus = [(erg["r%d" % k] or b"").decode("latin-1") for k in range(len(alle))][1:]
    for k, t in enumerate(aus):
        print("step %d (%s): %s" % (k, os.path.basename(schritte[k][0]), t.strip().replace("\n", " | ")))
    with open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace") as f:
        log = f.read()
    logins, step, offen = [], -1, None
    for ln in log.splitlines():
        s = re.search(r"unknown command .STEP(\d+).", ln)
        t = re.match(r"\[lp\] c(\d+)\s+([0-9A-F]{4}):(.*)", ln)
        if s:
            step = int(s.group(1))
        elif t and int(t.group(2), 16) == ruf:
            offen = (int(t.group(1)), int(re.search(r"E=\$?([0-9A-F]+)", t.group(3)).group(1), 16) & 1)
        elif t and int(t.group(2), 16) == ruf + 3 and offen:
            logins.append((step, offen[1], int(t.group(1)) - offen[0]))
            offen = None
    for e in (0, 1):
        takte = [c for _, x, c in logins if x == e]
        if takte:
            print("SELDSK E=%d of unit 3: %d calls, cycles min %d max %d" % (e, len(takte), min(takte), max(takte)))
    print("logins (step, cycles):", [(s, c) for s, e, c in logins if e == 0])
    geaendert = {d: inhalt(p) != vorher[d] for d, p in pfade.items()}
    print("images changed:", geaendert)
    return aus, logins, geaendert


def _ok(text, name):
    seed = PLATTEN[name][3]
    assert "mount 0 errno=0" in text and "wer %s " % name in text, text
    assert "gross %d bad=0" % GROSS in text and "umount 0" in text, (seed, text)


def _mount(name):
    return "m w %d u" % PLATTEN[name][3]


@gast
def test_format1_mount_wechsel(tmp_path, monkeypatch):
    """Format 1 unit: w9 mounted, s8 -> mount fails with EIO and s8 stays byte for byte, w9 again works.  Last step: the
    limit of the kernel buffer cache, two mounts in one process read block 1 from the device only once -- the second mount
    would not notice a changed disk."""
    _need()
    _kern()
    schritte = [("w9", _mount("w9")), ("s8", "l m"), ("w9", "l " + _mount("w9")), ("w9", "l m u m u")]
    aus, logins, geaendert = _lauf(str(tmp_path), monkeypatch, schritte, (0, 0, 0, 1))
    _ok(aus[0], "w9")
    assert "leer 40" in aus[1] and "mount -1 errno=%d" % EIO in aus[1], aus[1]
    _ok(aus[2], "w9")
    assert not geaendert["s8"], "the wrong disk was written"
    assert len(re.findall(r"(?m)^mount 0 errno=0", aus[3])) == 2, aus[3]
    assert len([x for x in logins if x[0] == 3 and x[1] == 0]) == 1, \
        "the second mount read block 1 from the device: update doc/plus/cpa.md 10.3"


@gast
def test_format0_8x512_gegen_9x512(tmp_path, monkeypatch):
    """Format 0 unit: s8, then w9 (double sided: rejected, nothing silently wrong, w9 unchanged), then s8 again."""
    _need()
    _kern()
    schritte = [("s8", _mount("s8")), ("w9", "l m b 4 1"), ("s8", "l " + _mount("s8"))]
    aus, _, geaendert = _lauf(str(tmp_path), monkeypatch, schritte, (0, 0, 0, 0))
    _ok(aus[0], "s8")
    assert "mount -1 errno=%d" % EIO in aus[1] and "b 4 1 n=-1 errno=%d" % EIO in aus[1], aus[1]
    _ok(aus[2], "s8")
    assert not geaendert["w9"]


@gast
def test_format0_26x128_gegen_8x512(tmp_path, monkeypatch):
    """Format 0 unit, the usual change: 26 x 128 <-> 8 x 512, both directions, every mount sees the new disk.  Last
    steps: which raw requests log in again (SELDSK with E bit 0 = 0): those that cover block 1, only when reading."""
    _need()
    _kern()
    schritte = [("s26", _mount("s26")), ("s8", "l " + _mount("s8")), ("s26", "l " + _mount("s26")),
                ("s26", "b 2 1"), ("s26", "b 0 1"), ("s26", "b 0 8"), ("s26", "b 1 1"), ("s26", "b 1 8"),
                ("s26", "s 400 1")]
    aus, logins, _ = _lauf(str(tmp_path), monkeypatch, schritte, (0, 0, 0, 0))
    _ok(aus[0], "s26")
    _ok(aus[1], "s8")
    _ok(aus[2], "s26")
    for k in range(3, 9):
        assert "errno=0" in aus[k], aus[k]
    art = {k: [e for s, e, _ in logins if s == k] for k in range(3, 9)}
    print("E of the SELDSK calls per raw step:", art)
    assert art == {3: [1], 4: [1], 5: [0], 6: [0], 7: [0], 8: [1]}, art


@gast
def test_schreibfehler_laesst_keinen_puffer(tmp_path, monkeypatch):
    """A write whose preread fails must not stay as a modified buffer in the BIOS: it would be written out at the next
    access to any drive, onto whatever disk is in the drive then.  The BIOS buffer holds two sectors; sector 2 of cylinder
    2 is missing, so writing block 8 (sector 1) fails with EIO -- and sector 1 must stay as it was."""
    _need()
    _kern()
    arbeit = str(tmp_path)
    imd = os.path.join(arbeit, "defekt.imd")
    _imd_ss8(imd)
    with open(imd, "rb") as f:
        d = f.read()
    kopf = bytes([5, 2, 0, 8, 2]) + bytes(range(1, 9))                  # track header of cylinder 2
    i = d.index(kopf)
    j = i + len(kopf) + 513                                             # data record of sector 2
    d = d[:i] + bytes([5, 2, 0, 7, 2, 1, 3, 4, 5, 6, 7, 8]) + d[i + len(kopf):j] + d[j + 513:]
    with open(imd, "wb") as f:
        f.write(d)
    vorher = _imd_lesen(imd)
    assert (2, 0, 2) not in vorher and vorher[(2, 0, 1)] == _block(8)
    aus, _, _ = _lauf(arbeit, monkeypatch, [(imd, "b 12 1 s 8 1 a"), (imd, "b 12 1")], (0, 0, 0, 0))
    assert "b 12 1 n=512 errno=0" in aus[0] and "s 8 1 n=-1 errno=%d" % EIO in aus[0], aus[0]
    assert "anderes 1024" in aus[0] and "b 12 1 n=512 errno=0" in aus[1], aus[1]
    nachher = _imd_lesen(imd)
    anders = sorted(k for k in nachher if nachher[k] != vorher.get(k))
    print("changed sectors (cylinder, head, id):", anders)
    assert not anders, anders
