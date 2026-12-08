"""Guard for plan 54a K6.3: a format 1 data disk (wega_ds80_9x512, 1440 blocks) as MUTOS unit 3, mounted on /mnt.

Guest (`gast`), over CP/A; needs K1520_PLUS_KERNEL=<mutos_1216 built by tools/plus/gastbau.py> (K6.1 limit per unit).
The disk image is a raw sector image (block n = byte n*512), so the host can parse it without the DiskTool; the DiskTool is
the second, independent reader (get, check --full).  Format 1 is set in the patch block of M8KBOOT.COM.

test_datendiskette: disk made on the host (k1520disktool create).  Guest run 1: write files of several sizes (one with a
  double indirect block) in subdirectories until ENOSPC, verify, delete a part (including the file that holds the high
  blocks), fill again until ENOSPC, umount, icheck/dcheck/ncheck/df on /dev/rrk3.  Host: every file equals its pattern
  (own parser and `k1520disktool get`), no block lost or used twice, block 1439 belongs to a file.  Guest run 2 (new
  boot, same disk): verify all files, icheck/dcheck/df; then delete everything and check that all blocks are free again.
test_mkfs_im_gast: the same medium made by `mkfs /dev/rrk3 1440` in the guest, filled until ENOSPC, checked the same way.
K63_ARBEIT=<dir> keeps the work files there instead of the pytest temp dir.
"""
import os
import re
import shutil
import struct
import subprocess

import pytest

from test_plus_cpa_k5 import _konfig
from test_plus_cpa_k61 import _kern
from test_plus_cpa_lader import _need

import cpa_disk  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)
import cpa_lauf  # noqa: E402
import emu  # noqa: E402  (tools)
import gast_as  # noqa: E402  (tools/kernel)
import gastlauf  # noqa: E402  (tools/plus)

gast = pytest.mark.gast
BLOECKE = 1440
IMGFMT = "ds80_9x512"
FSNAME = "wega_ds80_9x512"
UHR = "536457600"               # 1987-01-01, host side time stamps
ENOSPC = 28
ISIZE = 59                      # 2 + 1440/25: DiskTool default and mkfs agree
DATEN = BLOECKE - ISIZE         # data blocks including the root directory
FRIST = 12_000_000_000
WANDUHR = 3000
WERKZEUGE = ("bin/mkdir", "bin/rm", "bin/rmdir", "bin/echo", "etc/mkfs", "etc/icheck", "etc/dcheck", "etc/ncheck", "bin/df")

K63_C = """extern int errno;
long atol();
long lseek();
int buf[256];

/* contents of block b of the file with this seed (big endian words on host and guest) */
muster(seed, b)
int seed, b;
{
	int i;

	for (i = 2; i < 256; i++)
		buf[i] = seed * 251 + b * 7 + i * 3;
	buf[0] = seed;
	buf[1] = b;
}

/* write size bytes (size < 0: until the first error) */
schreib(name, size, seed)
char *name;
long size;
int seed;
{
	int fd, b, n, r;
	long da;

	fd = creat(name, 0644);
	if (fd < 0) {
		printf("w %s creat errno=%d\\n", name, errno);
		return;
	}
	errno = 0;
	da = 0;
	for (b = 0; size < 0 || da < size; b++) {
		n = 512;
		if (size >= 0 && size - da < 512)
			n = size - da;
		muster(seed, b);
		r = write(fd, (char *)buf, n);
		if (r > 0)
			da += r;
		if (r != n)
			break;
	}
	printf("w %s %ld errno=%d\\n", name, da, errno);
	close(fd);
}

pruefe(name, size, seed)
char *name;
long size;
int seed;
{
	int fd, b, i, n, r;
	long da;
	char ist[512], *soll;

	fd = open(name, 0);
	if (fd < 0) {
		printf("v %s open errno=%d\\n", name, errno);
		return;
	}
	soll = (char *)buf;
	if (size < 0) {			/* the whole file, however long */
		size = lseek(fd, 0L, 2);
		lseek(fd, 0L, 0);
	}
	da = 0;
	for (b = 0; da < size; b++) {
		n = 512;
		if (size - da < 512)
			n = size - da;
		muster(seed, b);
		errno = 0;
		r = read(fd, ist, 512);
		if (r != n) {
			printf("v %s block %d read %d errno=%d\\n", name, b, r, errno);
			return;
		}
		for (i = 0; i < n; i++)
			if (ist[i] != soll[i]) {
				printf("v %s block %d byte %d differs\\n", name, b, i);
				return;
			}
		da += n;
	}
	if (read(fd, ist, 512) != 0)
		printf("v %s too long\\n", name);
	else
		printf("v %s ok %ld\\n", name, da);
	close(fd);
}

main(argc, argv)
char **argv;
{
	if (argv[1][0] == 'w')
		schreib(argv[2], atol(argv[3]), atoi(argv[4]));
	else
		pruefe(argv[2], atol(argv[3]), atoi(argv[4]));
	exit(0);
}
"""

# phase 1: path (below /mnt) -> (size, seed); "d3/big" (400 blocks) and "d1/d2/f139" use the double indirect block
VERZ = ("d1", "d1/d2", "d3")
RUNDE1 = {"f0": (0, 1), "f1": (1, 2), "f511": (511, 3), "f512": (512, 4), "f513": (513, 5), "d1/f10b": (5120, 6),
          "d1/f11b": (5121, 7), "d1/d2/f138": (138 * 512, 8), "d1/d2/f139": (138 * 512 + 1, 9), "d3/big": (204800, 10),
          "d3/m1": (40000, 11), "d3/m2": (30001, 12)}
FUELL1 = ("fill1", 13)
WEG = ("d3/big", "f513", "d1/f11b", "d1/d2/f138", "fill1")
RUNDE2 = {"d3/g1": (100000, 14), "d1/g2": (12345, 15), "d1/d2/g3": (80000, 16)}
FUELL2 = ("fill2", 17)


def _w(name, size, seed):
    return "k63 w /mnt/%s %d %d\n" % (name, size, seed)


def _v(dateien):
    return "".join("k63 v /mnt/%s %d %d\n" % (n, s, k) for n, (s, k) in sorted(dateien.items()))


def _schluss(titel):
    return ("echo = %s\n" % titel + "/etc/umount /dev/rk3\nsync\necho = icheck\nicheck /dev/rrk3\necho = dcheck\n"
            "dcheck /dev/rrk3\necho = ncheck\nncheck /dev/rrk3\necho = df\ndf /dev/rrk3\n")


def soll_block(seed, b):
    w = [seed, b] + [(seed * 251 + b * 7 + i * 3) & 0xFFFF for i in range(2, 256)]
    return struct.pack(">256H", *[x & 0xFFFF for x in w])


def soll(size, seed):
    return b"".join(soll_block(seed, b) for b in range((size + 511) // 512))[:size]


# ---------------------------------------------------------------- host side view of the raw image

def superblock(d):
    sb = d[512:1024]
    isize, fsize, nfree = struct.unpack(">HIh", sb[0:8])
    time, tfree, tinode, m, n = struct.unpack(">IIHHH", sb[414:428])
    return {"isize": isize, "fsize": fsize, "nfree": nfree, "free": struct.unpack(">50I", sb[8:208]),
            "ninode": struct.unpack(">h", sb[208:210])[0], "flags": sb[410:414], "time": time, "tfree": tfree,
            "tinode": tinode, "m": m, "n": n}


def parse(d):
    """-> (files {path: (bytes, data blocks, indirect blocks)}, directories, free blocks, used blocks).  Asserts consistency."""
    assert len(d) == BLOECKE * 512
    sb = superblock(d)
    assert sb["fsize"] == BLOECKE and sb["isize"] == ISIZE, sb
    block = lambda n: d[n * 512:(n + 1) * 512]
    benutzt = []

    def inode(i):
        p = d[2 * 512 + (i - 1) * 64:2 * 512 + i * 64]
        mode, nlink, uid, gid, size = struct.unpack(">HhhhI", p[:12])
        return mode, size, [int.from_bytes(p[12 + 3 * k:15 + 3 * k], "big") for k in range(13)]

    def inhalt(i):
        mode, size, addr = inode(i)
        daten, ind = [], []

        def baum(a, tiefe):
            if tiefe == 0:
                daten.append(a)
                return
            if a:
                ind.append(a)
            werte = struct.unpack(">128I", block(a)) if a else (0,) * 128
            for w in werte:
                baum(w, tiefe - 1)

        for k, a in enumerate(addr):
            baum(a, max(0, k - 9))
        nb = (size + 511) // 512
        assert all(daten[:nb]) and not any(daten[nb:]), ("hole or block behind the end", i)
        daten = daten[:nb]
        benutzt.extend(daten + ind)
        return b"".join(block(a) for a in daten)[:size], daten, ind

    dateien, verz = {}, []

    def gehe(i, pfad):
        roh = inhalt(i)[0]
        for k in range(0, len(roh), 16):
            ino = int.from_bytes(roh[k:k + 2], "big")
            name = roh[k + 2:k + 16].rstrip(b"\0").decode()
            if not ino or name in (".", ".."):
                continue
            if inode(ino)[0] & 0o170000 == 0o040000:
                verz.append(pfad + name)
                gehe(ino, pfad + name + "/")
            else:
                dateien[pfad + name] = inhalt(ino)

    gehe(2, "")
    frei, nfree, liste = [], sb["nfree"], list(sb["free"])
    while nfree > 0:
        nfree -= 1
        b = liste[nfree]
        if b == 0:
            break
        frei.append(b)
        if nfree == 0:
            nfree = struct.unpack(">h", block(b)[:2])[0]
            liste = list(struct.unpack(">50I", block(b)[2:202]))
    assert len(benutzt) == len(set(benutzt)), "block used twice"
    assert not set(benutzt) & set(frei) and len(frei) == len(set(frei)), "free list overlaps the files"
    assert set(benutzt) | set(frei) == set(range(ISIZE, BLOECKE)), "blocks missing or outside the data area"
    return dateien, sorted(verz), frei, benutzt


# ---------------------------------------------------------------- guest run

def _werkzeuge(arbeit, namen):
    d = os.path.join(arbeit, "werkzeug")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    aus = {}
    for w in namen:
        gast_as._lauf([gast_as.disktool(), "get", gast_as.disk("a5120_mutos8000_cmd_mfm.hfe"), w, "--to", d])
        with open(os.path.join(d, w), "rb") as f:
            aus[os.path.basename(w)] = f.read()
    return aus


def _lauf(arbeit, monkeypatch, name, platte, skripte, extra=None, werkzeug=WERKZEUGE):
    """Boot over CP/A with format 1 on unit 3 = image `platte` in drive D:, compile k63, run the shell scripts one after the
    other.  extra: further files {name: (contents, executable)} for /tmp.  -> list of their outputs (run directory <arbeit>/<name>)."""
    lauf_dir = os.path.join(arbeit, name)
    os.makedirs(lauf_dir, exist_ok=True)
    werkzeuge = _werkzeuge(lauf_dir, werkzeug)
    extra = extra or {}
    werkzeuge.update({n: t for n, (t, x) in extra.items() if x})
    orig_disks, orig_skript = cpa_lauf._disks, cpa_lauf.skript

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in (("A", "tmp"), ("B", "usr"), ("C", "root")):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        z += ["eject D", "mount D %s %s" % (platte, IMGFMT)]
        return z + ["keys r", 'gscreen "login:" 600000000', "g 3000000"]

    def disks(a, disketten, befehle, ausfuehrbar):
        tmp = orig_disks(a, disketten, befehle, ausfuehrbar)
        q = os.path.join(a, "qk")
        shutil.rmtree(q, ignore_errors=True)
        os.makedirs(q)
        dateien = {"k63.c": K63_C.encode()}
        dateien.update({"fertig%d" % i: b"END%d\n" % i for i in range(1, len(befehle) + 1)})
        dateien.update({"s%d" % (k + 1): s.encode() for k, s in enumerate(skripte)})
        dateien.update(werkzeuge)
        dateien.update({n: t for n, (t, x) in extra.items() if not x})
        for n, t in dateien.items():
            with open(os.path.join(q, n), "wb") as f:
                f.write(t)
        gastlauf._put(tmp, [os.path.join(q, n) for n in sorted(dateien)])
        for n in sorted(dateien):
            args = ["--mtime", gastlauf.MTIME_1987] + (["--mode", "0755"] if n in werkzeuge else [])
            rc, o = gast_as._lauf([gast_as.disktool(), "attr", tmp, n] + args)
            assert rc == 0, o
        return tmp

    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = orig_skript(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        z.remove("keys /etc/mount\\s/dev/rk3\\s/mnt\\r")        # the scripts mount the disk under test themselves
        z[z.index("keys cd\\s/mnt\\r")] = "keys cd\\s/tmp\\r"
        return "\n".join(z) + "\n", nr

    with monkeypatch.context() as m:
        m.setattr(cpa_lauf, "vorspann", vorspann)
        m.setattr(cpa_lauf, "_disks", disks)
        m.setattr(cpa_lauf, "skript", skript)
        boot = cpa_disk.bootdiskette(arbeit, kernel=_kern(), com=_konfig((0, 0, 0, 1), (0xFF,) * 4))
        befehle = ["cc -o k63 k63.c >r0 2>&1"] + ["sh s%d >r%d 2>&1" % (k, k) for k in range(1, len(skripte) + 1)]
        info = {}
        erg = cpa_lauf.lauf(lauf_dir, [], befehle, ["r%d" % k for k in range(len(befehle))], boot_hfe=boot, schirm=True,
                            frist=FRIST, wanduhr=WANDUHR, ausgabe=info)
    aus = [(erg["r%d" % k] or b"").decode("latin-1") for k in range(len(befehle))]
    print("== run %s (%.0f s)" % (name, info["dauer"]))
    for k, t in enumerate(aus):
        print("-- r%d:\n%s" % (k, t.rstrip()))
    return aus[1:]


# ---------------------------------------------------------------- evaluation of guest output

def _geschrieben(text):
    return {m[0]: (int(m[1]), int(m[2])) for m in re.findall(r"w /mnt/(\S+) (\d+) errno=(\d+)", text)}


def _verifiziert(text, dateien):
    ok = {m[0]: int(m[1]) for m in re.findall(r"v /mnt/(\S+) ok (\d+)", text)}
    assert ok == {n: s for n, (s, _) in dateien.items()}, text


def _teil(text, titel):
    m = re.search(r"^= %s\n(.*?)(?=^= |\Z)" % titel, text, re.M | re.S)
    assert m, (titel, text)
    return m.group(1)


def _pruefer(text, belegt, frei, ndateien, nverz, namen=None):
    """icheck, dcheck, ncheck and df of the guest on the raw device against the counts of the host parser."""
    ic = _teil(text, "icheck")
    assert not re.search(r"bad|dup|error|missing +[1-9]|Not enough|Check fsize", ic), ic
    # inode 1 (bad block file, empty) counts as a regular file; nverz includes the root
    assert re.search(r"files +%d \(r=%d,d=%d,b=0,c=0\)" % (ndateien + 1 + nverz, ndateien + 1, nverz), ic), ic
    assert re.search(r"used +%d " % belegt, ic) and re.search(r"free +%d\n" % frei, ic) and re.search(r"missing +0\n", ic), ic
    assert _teil(text, "dcheck").strip() == "/dev/rrk3:", text
    df = _teil(text, "df").strip().splitlines()
    assert df[-1] == "/dev/rrk3 %d" % frei, df
    # V7 df on a full file system prints "bad free count" before the 0 when the super block on the disk has s_nfree = 0
    # (userspace/df/df.c alloc); alloc() of the kernel does not set s_fmod on "no space", so either form may be on the disk
    assert df[:-1] == [] or (frei == 0 and df[:-1] == ["bad free count, b=1"]), df
    if namen is not None:
        nc = _teil(text, "ncheck")
        gefunden = {re.sub(r"/\.$", "", p).lstrip("/") for p in re.findall(r"^\d+\t(\S+)", nc, re.M)}    # directories: "/d1/."
        assert gefunden == set(namen), (sorted(gefunden), nc)


def _disktool(*args, warnung=()):
    """warnung: codes of k1520disktool warnings that may be the only findings (exit code 1)."""
    r = subprocess.run([emu.binary("k1520disktool")] + list(args), capture_output=True, env=dict(os.environ, K1520_FS_UHR=UHR))
    text = (r.stdout + r.stderr).decode("utf-8", "replace")
    befunde = re.findall(r"^(Warnung|Fehler) .*?(\S+\.\S+\.\S+)", text, re.M)
    assert r.returncode == 0 or (befunde and all(a == "Warnung" and c in warnung for a, c in befunde)), text
    return text


def _host(arbeit, platte, dateien, verz, name, warnung=()):
    """Own parser and DiskTool: every file equals its pattern.  -> (files of the parser, free blocks, used blocks)."""
    with open(platte, "rb") as f:
        d = f.read()
    ist, v, frei, benutzt = parse(d)
    assert v == sorted(verz) and sorted(ist) == sorted(dateien), (v, sorted(ist))
    holen = os.path.join(arbeit, "get_" + name)
    shutil.rmtree(holen, ignore_errors=True)
    os.makedirs(holen)
    _disktool("get", platte, *sorted(dateien), "--to", holen)
    summe = 0
    for n, (size, seed) in sorted(dateien.items()):
        s = soll(size, seed)
        assert ist[n][0] == s, ("parser", n)
        with open(os.path.join(holen, n), "rb") as f:
            assert f.read() == s, ("k1520disktool get", n)
        summe += size
    pruef = _disktool("check", platte, "--full", warnung=warnung)
    print("host %s: %d files, %d bytes equal (parser and k1520disktool get); used %d, free %d blocks; highest used %d"
          % (name, len(dateien), summe, len(benutzt), len(frei), max(benutzt)))
    print(pruef.rstrip())
    return ist, frei, benutzt


def _besitzer(ist, bn):
    for n, (_, daten, ind) in ist.items():
        if bn in daten:
            return n, daten.index(bn)
        if bn in ind:
            return n, "indirect"
    return None


def _arbeit(tmp_path):
    d = os.environ.get("K63_ARBEIT") or str(tmp_path)
    os.makedirs(d, exist_ok=True)
    return d


@gast
def test_datendiskette(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = os.path.join(_arbeit(tmp_path), "daten")
    os.makedirs(arbeit, exist_ok=True)
    platte = os.path.join(arbeit, "daten.img")
    if os.path.exists(platte):
        os.remove(platte)
    _disktool("create", platte, "--fs", FSNAME, "--blocks", str(BLOECKE), "--label", "k63")
    with open(platte, "rb") as f:
        sb = superblock(f.read())
    print("superblock of k1520disktool create:", {k: v for k, v in sb.items() if k != "free"})
    assert (sb["isize"], sb["fsize"], sb["tfree"]) == (ISIZE, BLOECKE, DATEN - 1 + 1), sb

    s1 = ("date 8706011200\n/etc/mount /dev/rk3 /mnt\necho = leer\ndf /dev/rrk3\n"
          + "".join("mkdir /mnt/%s\n" % v for v in VERZ) + "echo = schreiben\n"
          + "".join(_w(n, s, k) for n, (s, k) in RUNDE1.items()) + _w(FUELL1[0], -1, FUELL1[1])
          + _w("zuviel", 100, 20) + "echo = voll\ndf /dev/rrk3\necho = lesen\n" + _v(RUNDE1) + "k63 v /mnt/%s -1 %d\n" % FUELL1 + "rm -f /mnt/zuviel\n")
    s2 = ("".join("rm -f /mnt/%s\n" % n for n in WEG) + "sync\necho = nachrm\ndf /dev/rrk3\necho = schreiben\n"
          + "".join(_w(n, s, k) for n, (s, k) in RUNDE2.items()) + _w(FUELL2[0], -1, FUELL2[1])
          + "echo = voll\ndf /dev/rrk3\n")
    aus1, aus2, aus3 = _lauf(arbeit, monkeypatch, "lauf1", platte, [s1, s2, _schluss("ende")])

    assert _teil(aus1, "leer").split()[-1] == str(DATEN - 1), aus1          # the root directory has one block
    w1 = _geschrieben(_teil(aus1, "schreiben"))
    for n, (s, _) in RUNDE1.items():
        assert w1[n] == (s, 0), (n, w1)
    fuell1, errno = w1[FUELL1[0]]
    assert errno == ENOSPC and fuell1 > 100 * 512 and fuell1 % 512 == 0, w1
    assert w1["zuviel"] == (0, ENOSPC), w1
    assert _teil(aus1, "voll").split()[-1] == "0", aus1
    stand1 = dict(RUNDE1)
    stand1[FUELL1[0]] = (fuell1, FUELL1[1])
    _verifiziert(_teil(aus1, "lesen"), stand1)

    frei_nach_rm = int(_teil(aus2, "nachrm").split()[-1])
    w2 = _geschrieben(_teil(aus2, "schreiben"))
    for n, (s, _) in RUNDE2.items():
        assert w2[n] == (s, 0), (n, w2)
    fuell2, errno = w2[FUELL2[0]]
    assert errno == ENOSPC and fuell2 % 512 == 0, w2
    assert _teil(aus2, "voll").split()[-1] == "0", aus2
    print("fill1 %d B, free after rm %d blocks, fill2 %d B" % (fuell1, frei_nach_rm, fuell2))

    dateien = {n: v for n, v in RUNDE1.items() if n not in WEG}
    dateien.update(RUNDE2)
    dateien[FUELL2[0]] = (fuell2, FUELL2[1])
    ist, frei, benutzt = _host(arbeit, platte, dateien, VERZ, "lauf1")
    assert not frei and len(benutzt) == DATEN and max(benutzt) == BLOECKE - 1
    print("block 1439:", _besitzer(ist, 1439), " double indirect files:",
          sorted(n for n, (s, _) in dateien.items() if s > 138 * 512))
    assert any(s > 138 * 512 for s, _ in dateien.values())
    namen = sorted(dateien) + sorted(VERZ)
    _pruefer(aus3, DATEN, 0, len(dateien), len(VERZ) + 1, namen)
    with open(platte, "rb") as f:
        print("superblock after run 1:", {k: v for k, v in superblock(f.read()).items() if k != "free"})
    shutil.copyfile(platte, os.path.join(arbeit, "daten_voll.img"))

    s4 = "/etc/mount /dev/rk3 /mnt\necho = lesen\n" + _v(dateien) + _schluss("ende")
    s5 = ("/etc/mount /dev/rk3 /mnt\n" + "".join("rm -f /mnt/%s\n" % n for n in sorted(dateien))
          + "".join("rmdir /mnt/%s\n" % v for v in reversed(VERZ)) + _schluss("ende"))
    aus4, aus5 = _lauf(arbeit, monkeypatch, "lauf2", platte, [s4, s5])
    _verifiziert(_teil(aus4, "lesen"), dateien)                              # after a new boot
    _pruefer(aus4, DATEN, 0, len(dateien), len(VERZ) + 1, namen)
    _pruefer(aus5, 1, DATEN - 1, 0, 1)                                       # all blocks back in the free list
    with open(platte, "rb") as f:
        ist, v, frei, benutzt = parse(f.read())
    assert not ist and not v and len(frei) == DATEN - 1 and len(benutzt) == 1


@gast
def test_mkfs_im_gast(tmp_path, monkeypatch):
    _need()
    _kern()
    arbeit = os.path.join(_arbeit(tmp_path), "mkfs")
    os.makedirs(arbeit, exist_ok=True)
    platte = os.path.join(arbeit, "mkfs.img")
    with open(platte, "wb") as f:
        f.write(b"\xe5" * (BLOECKE * 512))                                   # like a freshly formatted disk
    big = {"d1/big": (300 * 512, 21), "d1/klein": (700, 22)}
    s1 = ("date 8706011200\necho = mkfs\nmkfs /dev/rrk3 %d\nsync\n" % BLOECKE
          + _schluss("neu").replace("/etc/umount /dev/rk3\n", ""))           # nothing mounted yet
    s2 = ("/etc/mount /dev/rk3 /mnt\nmkdir /mnt/d1\necho = schreiben\n" + "".join(_w(n, s, k) for n, (s, k) in big.items())
          + _w("fill", -1, 23) + _schluss("ende"))
    aus1, aus2 = _lauf(arbeit, monkeypatch, "lauf1", platte, [s1, s2])
    assert "isize = 456" in aus1 and "m/n = 3 500" in aus1, aus1
    _pruefer(aus1, 1, DATEN - 1, 0, 1)
    w = _geschrieben(_teil(aus2, "schreiben"))
    for n, (s, _) in big.items():
        assert w[n] == (s, 0), w
    assert w["fill"][1] == ENOSPC, w
    dateien = dict(big)
    dateien["fill"] = (w["fill"][0], 23)
    ist, frei, benutzt = _host(arbeit, platte, dateien, ("d1",), "mkfs")
    assert not frei and len(benutzt) == DATEN and max(benutzt) == BLOECKE - 1
    print("block 1439:", _besitzer(ist, 1439))
    _pruefer(aus2, DATEN, 0, len(dateien), 2, sorted(dateien) + ["d1"])
