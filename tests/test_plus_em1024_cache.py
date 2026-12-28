"""Plan 71 C5: the fixed disk cache of the EM1024 kernel below the V7 buffer cache (kernel/c/rk.c, write through).

  host    size of the region per memory size, variants of gastbau.py apply to the sources
  guest   over CP/A on em1024+mapper (and +4m), kernel $K1520_E831_KERNEL (else built); drive D: is unit 3, not mounted at
          the start; every program on drive A: (/tmp):
          test_gast_daten        data through the cache against raw reads (second read found in the cache), raw writes drop the
                                 blocks (unit 3 and the root, which has no other protection), switched off and on again,
                                 wrap of a generation number
          test_gast_wechsel      disk changes: umount/mount and a closed block device never deliver blocks of the old disk
          test_gast_fehler       a failed write leaves nothing in the cache, a failed read is not kept (blocks not on the medium)
          test_gast_last         several processes on two file systems, cache on and off give the same; fsck after it
          test_gast_alias        two hard disk units on one CP/A drive
          test_gast_daten_4m     the cache in pages above 1 MB (10 bit page numbers)
  controls (kernel variants of gastbau.py, each must fail): kcraw, kcmedia, kcwerr, kcalias, kcpage
Built kernels: $K1520_PLUS_EM1024DIR/<var>/{mutos_1216,lk}.  KC_ARBEIT=<dir> keeps the work files.
"""
import os
import re
import shutil
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import gastbau  # noqa: E402
import gastlauf  # noqa: E402
import seg0karte  # noqa: E402
import test_plus_em1024 as E  # noqa: E402
from test_plus_cpa_k63 import _disktool  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_gide import hd_com  # noqa: E402

plus_c2 = E.plus_c2              # autouse fixture: compile with the c2 of mutos-plus
gast = pytest.mark.gast
EINS = "em1024+mapper"
VIER = "em1024+mapper+4m"
GROSS = 100                      # blocks of the file `big` of a test disk
NEIN = "nothing"


# ---------------------------------------------------------------------------------------------------------------- host

def groesse(frei, klein, teil):
    """kcinit() of rk.c: pages of the region for `frei` free pages -> (pages, data pages)"""
    n = frei // teil if frei > 256 else min(klein, frei >> 2)
    if n < 2:
        return 0, 0
    d = (n + 64) // 65
    return n, n - d


def test_groesse_und_verzeichnis():
    klein, teil = seg0karte.param("KCSMALL", "em1024"), seg0karte.param("KCDIV", "em1024")
    for frei in (8, 100, 228, 256, 257, 996):
        n, sets = groesse(frei, klein, teil)
        if n:
            assert (n - sets) * 64 >= sets, (frei, n, sets)         # 64 sets of 64 B per directory page
            assert n <= frei // 2, (frei, n)


def test_varianten_passen_zu_den_quellen():
    for var in ("kcraw", "kcmedia", "kcwerr", "kcpage", "kcalias", "hochmem"):
        datei, alt, neu = gastbau.QUELL_VARIANTEN[var]
        ort = "c" if datei.endswith(".c") else "h"
        t = pfade.pfad("kernel", ort, datei, system="plus").read_text()
        assert t.count(alt) == 1 and alt != neu, var


# ---------------------------------------------------------------------------------------------------------------- guest

KC_C = r"""/* plan 71 C5: helper of test_plus_em1024_cache.py */
long lseek();
extern int errno;

struct cfem {
	int ver;
	unsigned uslb;
	int npage, nproc, ninod, nfile, nbuf, ncnt;
	unsigned cnt;
	int psize;
	unsigned cmap;
	int ntext;
	unsigned text;
	int tsize;
	unsigned kc;
} ex;
struct { int k_on, k_npage, k_nset; unsigned k_data, k_dir; int k_gen[8]; } kc;
int fk, fc;
long z[8], v[8];
char buf[4096];

kr(a, b, n)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	read(fk, b, n);
}

kw(a, w)
unsigned a;
{
	lseek(fk, (long)a, 0);
	write(fk, (char *)&w, 2);
}

init()
{
	unsigned w, tab;

	fk = open("/dev/kmem", 2);
	kr(0x23C, (char *)&w, 2);
	kr(w + 2 + 22 * 2, (char *)&tab, 2);
	kr(tab, (char *)&ex, sizeof ex);
	kr(ex.kc, (char *)&kc, sizeof kc);
	kr(ex.cnt, (char *)z, sizeof z);
}

zahlen(was)
char *was;
{
	kr(ex.cnt, (char *)v, sizeof v);
	printf("%s reads %ld hits %ld drops %ld\n", was, v[5] - z[5], v[6] - z[6], v[7] - z[7]);
	kr(ex.cnt, (char *)z, sizeof z);
}

state()
{
	kr(ex.kc, (char *)&kc, sizeof kc);
	printf("state on %d pages %d sets %d data %u ncnt %d\n", kc.k_on, kc.k_npage, kc.k_nset, kc.k_data, ex.ncnt);
}

char *
dev(c, u)
char *c;
{
	static char n[2][12];
	static int k;

	k = !k;
	sprintf(n[k], "/dev/%s%d", c, u);
	return (n[k]);
}

oeffne(name, modus)
char *name;
{
	int f;

	if ((f = open(name, modus)) < 0) {
		printf("open %s errno %d\n", name, errno);
		exit(1);
	}
	return (f);
}

/* 64 other blocks: none of the 48 buffers of the system keeps what was read before */
churn()
{
	register i;

	lseek(fc, 0L, 0);
	for (i = 0; i < 64; i++)
		read(fc, buf, 512);
}

fuellen(p, b, tag)
register unsigned *p;
unsigned b, tag;
{
	register k;

	for (k = 0; k < 256; k++)
		*p++ = (b + tag * 131) * 257 + k;
}

/* words of block b that are not the pattern tag */
falsch(p, b, tag)
register unsigned *p;
unsigned b, tag;
{
	register k, n;

	for (n = 0, k = 0; k < 256; k++)
		if (*p++ != (b + tag * 131) * 257 + k)
			n++;
	return (n != 0);
}

/* write the blocks a .. a+n-1 one at a time (block or raw device) -> failed writes */
schreib(f, a, n, tag)
unsigned a, n, tag;
{
	register unsigned b;
	register bad;

	bad = 0;
	lseek(f, (long)a * 512, 0);
	for (b = a; b < a + n; b++) {
		fuellen((unsigned *)buf, b, tag);
		if (write(f, buf, 512) != 512)
			bad++;
	}
	return (bad);
}

/* raw write of 8 blocks in one request */
block8(f, a, tag)
unsigned a, tag;
{
	register i;

	for (i = 0; i < 8; i++)
		fuellen((unsigned *)(buf + i * 512), a + i, tag);
	lseek(f, (long)a * 512, 0);
	return (write(f, buf, 4096) != 4096);
}

/* -> blocks that could not be read or are wrong */
lies(f, a, n, tag)
unsigned a, n, tag;
{
	register unsigned b;
	register bad;

	bad = 0;
	lseek(f, (long)a * 512, 0);
	for (b = a; b < a + n; b++) {
		if (read(f, buf, 512) != 512)
			bad++;
		else if (falsch((unsigned *)buf, b, tag))
			bad++;
	}
	return (bad);
}

/* daten unit start n */
daten(u, a, n)
unsigned a, n;
{
	int f, r, bad;

	f = oeffne(dev("rk", u), 2);
	r = oeffne(dev("rrk", u), 2);
	bad = schreib(f, a, n, 1);
	sync();
	churn();
	zahlen("written");
	bad += lies(f, a, n, 1);
	zahlen("first");
	churn();
	zahlen("churn");
	bad += lies(f, a, n, 1);
	zahlen("second");
	printf("data bad %d raw %d\n", bad, lies(r, a, n, 1));
}

/* roh unit start n: raw writes over blocks the cache holds */
roh(u, a, n)
unsigned a, n;
{
	int f, r, bad, i;

	f = oeffne(dev("rk", u), 2);
	r = oeffne(dev("rrk", u), 2);
	bad = schreib(f, a, n, 2);
	sync();
	churn();
	bad += lies(f, a, n, 2);
	zahlen("before");
	for (i = 0; i + 8 <= n; i += 8)
		bad += block8(r, a + i, 3);
	bad += schreib(r, a + i, n - i, 3);
	zahlen("rawwrite");
	churn();
	printf("raw coherence %s unit %d bad %d block %d\n", dev("rk", u), u, bad, lies(f, a, n, 3));
}

/* aus unit start n: switched off nothing is found or stored; switched on again nothing old comes back */
aus(u, a, n)
unsigned a, n;
{
	int f, bad;

	f = oeffne(dev("rk", u), 2);
	bad = schreib(f, a, n, 4);
	sync();
	churn();
	bad += lies(f, a, n, 4);
	zahlen("on");
	kw(ex.kc, 0);
	bad += schreib(f, a, n, 5);
	sync();
	churn();
	bad += lies(f, a, n, 5);
	zahlen("off");
	kw(ex.kc, 1);
	churn();
	printf("off and on bad %d block %d\n", bad, lies(f, a, n, 5));
}

/* wrap unit start n: the generation number of the unit runs over */
wrap(u, a, n)
unsigned a, n;
{
	int f, g, bad;

	f = oeffne(dev("rk", u), 2);
	kw(ex.kc + 10 + u * 2, 0x0FFF);
	g = oeffne(dev("rk", u), 0);
	kr(ex.kc + 10 + u * 2, (char *)&bad, 2);
	printf("generation %d\n", bad);
	bad = schreib(f, a, n, 6);
	sync();
	churn();
	bad += lies(f, a, n, 6);
	churn();
	printf("wrap bad %d\n", bad + lies(f, a, n, 6));
}

warte(n)
{
	char l[80];

	printf("\n");
	sprintf(l, "\nWECHSEL%d\n", n);
	write(2, l, strlen(l));
	read(0, l, 80);
}

/* contents of the mounted test disk: the name in `wer`, the sum of `big` */
platte()
{
	int f, n, i;
	unsigned s;
	char w[16];

	f = open("/mnt/wer", 0);
	n = f < 0 ? 0 : read(f, w, 15);
	w[n > 0 ? n - 1 : 0] = 0;
	close(f);
	s = 0;
	if ((f = open("/mnt/big", 0)) >= 0) {
		while ((n = read(f, buf, 512)) > 0)
			for (i = 0; i < n; i++)
				s = s * 3 + (buf[i] & 0377);
		close(f);
	}
	printf("disk %s sum %u\n", w, s);
}

/* the sum of 60 blocks through the block device */
unsigned
summe(f, a)
{
	register i, k;
	register unsigned s;

	s = 0;
	lseek(f, (long)a * 512, 0);
	for (i = 0; i < 60; i++) {
		if (read(f, buf, 512) != 512)
			return (0);
		for (k = 0; k < 512; k++)
			s = s * 3 + (buf[k] & 0377);
	}
	return (s);
}

wechsel()
{
	int f;
	unsigned s, t;

	printf("mount %d\n", mount("/dev/rk3", "/mnt", 0));
	platte();
	zahlen("first");
	churn();
	platte();
	zahlen("mounted");
	printf("umount %d\n", umount("/dev/rk3"));
	warte(1);
	printf("mount %d\n", mount("/dev/rk3", "/mnt", 0));
	platte();
	printf("umount %d\n", umount("/dev/rk3"));
	f = oeffne("/dev/rk3", 0);
	s = summe(f, 20);
	churn();
	printf("sum again %u %u\n", s, summe(f, 20));
	close(f);
	warte(2);
	churn();
	f = oeffne("/dev/rk3", 0);
	s = summe(f, 20);
	close(f);
	f = oeffne("/dev/rrk3", 0);
	t = summe(f, 20);
	close(f);
	printf("block %u raw %u\n", s, t);
}

/* blocks behind 493 are not on a 26x128 floppy (77 tracks), they fail by themselves; here behind the swap of the root */
fehler()
{
	int f, n, fehlt, a, b;
	unsigned bn;

	f = oeffne("/dev/rk2", 2);
	schreib(f, 510, 3, 8);
	sync();
	churn();
	fehlt = 0;
	for (bn = 510; bn < 513; bn++) {
		lseek(f, (long)bn * 512, 0);
		errno = 0;
		if (read(f, buf, 512) == -1 && errno)
			fehlt++;
		churn();
	}
	printf("after failed write %d of 3 fail\n", fehlt);
	lseek(f, 520L * 512, 0);
	a = read(f, buf, 512);
	churn();
	lseek(f, 520L * 512, 0);
	b = read(f, buf, 512);
	printf("failed read %d again %d\n", a, b);
}

/* a file of a mounted file system, overwritten through the raw device of the same unit (2: the root, mounted anyway) */
eingeh(u)
{
	char *name;
	int f, r, bad;
	unsigned b, erst;

	name = u == 2 ? "/kcdat" : "/mnt/dat";
	if (u != 2)
		printf("mount %d\n", mount("/dev/rk3", "/mnt", 0));
	r = oeffne(dev("rrk", u), 2);
	f = creat(name, 0666);
	bad = schreib(f, 0, 8, 12);
	close(f);
	sync();
	f = oeffne(name, 0);
	churn();
	bad += lies(f, 0, 8, 12);
	churn();
	bad += lies(f, 0, 8, 12);
	for (erst = 0, b = 2; b < 608 && erst == 0; b++) {	/* the first block of the file on the disk */
		lseek(r, (long)b * 512, 0);
		if (read(r, buf, 512) == 512 && falsch((unsigned *)buf, 0, 12) == 0)
			erst = b;
	}
	printf("found %d\n", erst != 0);
	if (erst == 0)
		return;
	fuellen((unsigned *)buf, 0, 13);
	lseek(r, (long)erst * 512, 0);
	bad += write(r, buf, 512) != 512;
	churn();
	printf("mounted %d bad %d block %d\n", u, bad, lies(f, 0, 1, 13));
	unlink(name);
}

alias()
{
	int f, g, r, bad;

	mknod("/tmp/h4", 060666, 0x404);
	mknod("/tmp/h5", 060666, 0x405);
	mknod("/tmp/r5", 020666, 0x0D05);
	f = oeffne("/tmp/h4", 2);
	r = oeffne("/tmp/r5", 2);
	g = oeffne("/tmp/h5", 0);
	bad = schreib(f, 200, 24, 10);
	sync();
	churn();
	bad += lies(f, 200, 24, 10);
	churn();
	bad += lies(g, 200, 24, 10);
	zahlen("alias");
	bad += schreib(r, 200, 24, 11);
	churn();
	printf("alias bad %d unit4 %d", bad, lies(f, 200, 24, 11));
	churn();
	printf(" unit5 %d\n", lies(g, 200, 24, 11));
}

/* n processes, each with its own files on /tmp and (einfach = 0) /mnt, runs rounds */
last(n, runden, einfach)
{
	int i, j, k, f, st, gut, bad, kb;
	char name[32];

	for (i = 0; i < n; i++)
		if (fork() == 0) {
			sbrk(8192);
			bad = 0;
			for (j = 0; j < runden; j++) {
				sprintf(name, "%s/l%d.%d", i & 1 && !einfach ? "/mnt" : "/tmp", i, j & 1);
				kb = 24 + 4 * i;
				if ((f = creat(name, 0666)) < 0)
					exit(2);
				bad += schreib(f, 0, kb, j + i * 8);
				close(f);
				if (j & 2)
					sync();
				f = oeffne(name, 2);
				bad += lies(f, 0, kb, j + i * 8);
				lseek(f, 512L * 3, 0);
				fuellen((unsigned *)buf, 7, j);
				write(f, buf, 512);
				lseek(f, 512L * 3, 0);
				if (read(f, buf, 512) != 512 || falsch((unsigned *)buf, 7, j))
					bad++;
				close(f);
				if (j & 1)
					unlink(name);
			}
			exit(bad != 0);
		}
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	sync();
	printf("load good %d of %d\n", gut, n);
}

main(argc, argv)
char **argv;
{
	int a, b, c;

	init();
	fc = oeffne("/dev/rk1", 0);
	a = argc > 2 ? atoi(argv[2]) : 0;
	b = argc > 3 ? atoi(argv[3]) : 0;
	c = argc > 4 ? atoi(argv[4]) : 0;
	if (strcmp(argv[1], "state") == 0)
		state();
	else if (strcmp(argv[1], "daten") == 0)
		daten(a, b, c);
	else if (strcmp(argv[1], "roh") == 0)
		roh(a, b, c);
	else if (strcmp(argv[1], "aus") == 0)
		aus(a, b, c);
	else if (strcmp(argv[1], "wrap") == 0)
		wrap(a, b, c);
	else if (strcmp(argv[1], "wechsel") == 0)
		wechsel();
	else if (strcmp(argv[1], "fehler") == 0)
		fehler();
	else if (strcmp(argv[1], "eingeh") == 0)
		eingeh(a);
	else if (strcmp(argv[1], "alias") == 0)
		alias();
	else if (strcmp(argv[1], "last") == 0)
		last(a, b, c);
	else if (strcmp(argv[1], "on") == 0)
		kw(ex.kc, a);
	zahlen("end");
	exit(0);
}
"""


def _kernel(tmp_path, var="em1024"):
    k = os.environ.get("K1520_E831_KERNEL")
    if var == "em1024" and k and os.path.isfile(k):
        return k
    return os.path.join(E._kern(tmp_path, var), "mutos_1216")


def _arbeit(tmp_path, name):
    d = os.environ.get("KC_ARBEIT")
    if not d:
        return str(tmp_path)
    d = os.path.join(d, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    return d


def _scheibe(arbeit, name):
    """a test disk (26x128, 608 blocks) with `wer` = its name and `big`; all disks have the same layout"""
    q = os.path.join(arbeit, "q_" + name)
    os.makedirs(q, exist_ok=True)
    with open(os.path.join(q, "wer"), "w") as f:
        f.write(name + "\n")
    with open(os.path.join(q, "big"), "wb") as f:
        f.write(bytes((i * 7 + ord(name[0]) * 13 + (i >> 9)) & 255 for i in range(GROSS * 512)))
    pfad = os.path.join(arbeit, name + ".hfe")
    _disktool("create", pfad, "--fs", "mutos8k_26x128_mfm", "--inodes", "64")
    _disktool("put", pfad, os.path.join(q, "big"), os.path.join(q, "wer"))
    return pfad


def _lauf(arbeit, monkeypatch, kern, befehle, scheiben=("aa",), wechsel=None, em=EINS, com=None, programme=()):
    """Boot over CP/A; `scheiben`: test disks, the first is in drive D: at the start; `wechsel`: {command number: [debugger
    lines of the 1st change, of the 2nd ..]}, "{name}" = path of that disk.  programme: (name on /tmp, host file).
    -> (outputs of the commands, debugger log)."""
    wechsel = wechsel or {}
    pf = {n: _scheibe(arbeit, n) for n in scheiben}
    orig_disks, orig_skript = cpa_lauf._disks, cpa_lauf.skript

    def vorspann(a):
        z = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "ready (r)" 300000000']
        for lw, img in (("A", "tmp"), ("B", "usr"), ("C", "root")):
            z += ["eject " + lw, "mount %s %s/%s.hfe" % (lw, a, img)]
        return z + ["eject D", "mount D %s" % pf[scheiben[0]], "keys r", 'gscreen "login:" 600000000', "g 3000000"]

    def disks(a, disketten, bef, ausfuehrbar):
        tmp = orig_disks(a, disketten, bef, ausfuehrbar)
        q = os.path.join(a, "qk")
        os.makedirs(q, exist_ok=True)
        dateien = {"kc.c": KC_C.encode("ascii")}
        dateien.update({"fertig%d" % i: b"END%d\n" % i for i in range(1, len(bef) + 1)})
        for n, quelle in programme:
            with open(quelle, "rb") as f:
                dateien[n] = f.read()
        for n, t in dateien.items():
            with open(os.path.join(q, n), "wb") as f:
                f.write(t)
        gastlauf._put(tmp, [os.path.join(q, n) for n in sorted(dateien)])
        for n, _ in programme:
            cpa_lauf.gast_as._lauf([cpa_lauf.gast_as.disktool(), "attr", tmp, n, "--mode", "0755"])
        return tmp

    def skript(a, disketten, bef, frist, schirm=False):
        text, nr = orig_skript(a, disketten, bef, frist, schirm)
        z = text.splitlines()
        z.remove("keys /etc/mount\\s/dev/rk3\\s/mnt\\r")            # unit 3 is the disk under test, not mounted
        z[z.index("keys cd\\s/mnt\\r")] = "keys cd\\s/tmp\\r"
        for k, schritte in wechsel.items():
            i = next(j for j, ln in enumerate(z) if ln.startswith('gscreen "END%d"' % k))
            neu = []
            for m, zeilen in enumerate(schritte, 1):
                neu += ['gscreen "WECHSEL%d" 600000000' % m, "g 3000000"] + [s.format(**pf) for s in zeilen] + ["g 10000000", "keys \\r"]
            z[i:i] = neu
        return "\n".join(z) + "\n", nr

    monkeypatch.setattr(cpa_lauf, "vorspann", vorspann)
    monkeypatch.setattr(cpa_lauf, "_disks", disks)
    monkeypatch.setattr(cpa_lauf, "skript", skript)
    with open(kern, "rb") as f:
        platte = cpa_disk.bootdiskette(arbeit, kernel=f.read(), com=com)
    # a command that waits for disk changes keeps stderr on the console (the WECHSEL lines)
    alle = ["cc -o kc kc.c >r0 2>&1"] + ["%s >r%d%s" % (b, k, "" if k in wechsel else " 2>&1") for k, b in enumerate(befehle, 1)]
    aus = {}
    wechsel = {k + 1: v for k, v in wechsel.items()}                 # command 1 is the cc
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [], alle, ["r%d" % k for k in range(len(alle))], boot_hfe=platte,
                        schirm=True, ausgabe=aus, haenger=True, em=em, frist=3_000_000_000, wanduhr=1800)
    with open(aus["log"], errors="replace") as f:
        log = f.read()
    texte = [(erg["r%d" % k] or b"").decode("latin-1") for k in range(len(alle))]
    for k, t in enumerate(texte):
        print("r%d: %s" % (k, t.strip()))
    assert not aus["haenger"], (aus["haenger"], texte, log[-3000:])
    return texte[1:], log


def _zahl(text, was):
    m = re.search(r"(?m)^%s reads (\d+) hits (\d+) drops (\d+)$" % was, text)
    assert m, (was, text)
    return tuple(int(x) for x in m.groups())


def _zustand(text):
    m = re.search(r"state on (\d+) pages (\d+) sets (\d+) data (\d+) ncnt (\d+)", text)
    assert m, text
    return tuple(int(x) for x in m.groups())


DATEN = ["./kc state", "./kc daten 3 100 120", "./kc roh 3 260 43", "./kc eingeh 2", "./kc aus 3 320 40",
         "./kc wrap 3 370 24", "./kc eingeh 3"]


def _daten_pruefen(aus):
    st, daten, roh3, wurzel, aus_, wrap, eingeh = aus
    on, seiten, sets, erste, ncnt = _zustand(st)
    assert on == 1 and ncnt == 8 and 0 < sets < seiten, st
    assert "data bad 0 raw 0" in daten, daten
    reads, hits, _ = _zahl(daten, "second")
    assert reads >= 120 and hits >= 110, daten                      # found in the cache, no request to the U880
    assert "raw coherence /dev/rk3 unit 3 bad 0 block 0" in roh3 and _zahl(roh3, "rawwrite")[2] >= 40, roh3
    assert "found 1" in wurzel and "mounted 2 bad 0 block 0" in wurzel, wurzel      # the root: no new generation, only drops
    assert "found 1" in eingeh and "mounted 3 bad 0 block 0" in eingeh, eingeh
    assert "off and on bad 0 block 0" in aus_, aus_
    assert _zahl(aus_, "off")[:2] == (0, 0), aus_
    assert "generation 0" in wrap and "wrap bad 0" in wrap, wrap
    return seiten, sets, erste


@gast
def test_gast_daten(tmp_path, monkeypatch):
    _need()
    a = _arbeit(tmp_path, "daten")
    aus, log = _lauf(a, monkeypatch, _kernel(tmp_path), DATEN)
    seiten, sets, erste = _daten_pruefen(aus)
    m = re.search(r"(?m)^\s*\|mem = (\d+) MUTOS-PLUS", log)
    frei = int(m.group(1)) // 4096 + seiten
    assert (seiten, sets) == groesse(frei, seg0karte.param("KCSMALL", "em1024"), seg0karte.param("KCDIV", "em1024")), (frei, aus[0])
    assert erste == 0x1000 - seiten * 16, aus[0]                     # the region is at the top of the memory


@gast
def test_gast_daten_4m(tmp_path, monkeypatch):
    """the cache pages lie above 1 MB (page numbers with 10 bits)"""
    _need()
    a = _arbeit(tmp_path, "daten4m")
    aus, log = _lauf(a, monkeypatch, _kernel(tmp_path), DATEN[:3] + ["./kc last 4 4 1"], em=VIER)
    on, seiten, sets, erste, _ = _zustand(aus[0])
    assert erste >= 0x1000 and erste == 0x4000 - seiten * 16 and seiten > 256, aus[0]
    assert "data bad 0 raw 0" in aus[1] and _zahl(aus[1], "second")[1] >= 115, aus[1]
    assert "raw coherence /dev/rk3 unit 3 bad 0 block 0" in aus[2], aus[2]
    assert "load good 4 of 4" in aus[3], aus[3]


@gast
def test_gast_wechsel(tmp_path, monkeypatch):
    _need()
    a = _arbeit(tmp_path, "wechsel")
    aus, _ = _lauf(a, monkeypatch, _kernel(tmp_path), ["./kc wechsel"], scheiben=("aa", "bb"),
                   wechsel={1: [["eject D", "mount D {bb}"], ["eject D", "mount D {aa}"]]})
    t = aus[0]
    platten = re.findall(r"disk (\w+) sum (\d+)", t)
    assert [p[0] for p in platten] == ["aa", "aa", "bb"] and platten[0] == platten[1] and platten[2][1] != platten[0][1], t
    assert _zahl(t, "mounted")[1] > 50, t                             # the cache was really used
    m = re.search(r"sum again (\d+) (\d+)", t)
    assert m and m.group(1) == m.group(2) != "0", t
    n = re.search(r"block (\d+) raw (\d+)", t)
    assert n and n.group(1) == n.group(2) != "0" and n.group(2) != m.group(1), t


@gast
def test_gast_fehler(tmp_path, monkeypatch):
    _need()
    a = _arbeit(tmp_path, "fehler")
    aus, log = _lauf(a, monkeypatch, _kernel(tmp_path), ["./kc fehler"])
    t = aus[0]
    assert "after failed write 3 of 3 fail" in t, (t, log[-3000:])   # nothing of the failed writes is in the cache
    assert "failed read -1 again -1" in t, t                           # a read error is not kept


LAST = ["./fsck -y /dev/rrk3", "/etc/mount /dev/rk3 /mnt", "./kc last 4 6", "./kc on 0", "./kc last 4 6", "./kc on 1", "./kc last 6 4",
        "sync;/etc/umount /dev/rk3;sync", "./fsck -n /dev/rrk3", "./fsck -n /dev/rrk0"]


def _fsck_sauber(t):
    """no complaint; the two totals of the super block are left out, the V7 kernel never updates them"""
    assert "Phase 5" in t and re.search(r"\d+ files \d+ blocks \d+ free", t), t
    boese = [z for z in t.splitlines() if re.search(r"(?i)bad|dup|unref|missing|wrong|corrupt|unalloc|salvage|possible|error", z)
             and not re.search(r"FREE (INODE|BLK) COUNT WRONG", z)]
    assert not boese, t


@gast
def test_gast_last(tmp_path, monkeypatch):
    _need()
    a = _arbeit(tmp_path, "last")
    fsck = str(pfade.ort("userspace", "ergaenzung", "fsck", "fertig", "fsck.bin"))
    aus, log = _lauf(a, monkeypatch, _kernel(tmp_path), LAST, programme=(("fsck", fsck),))
    aus = aus[1:]                                                    # behind the fsck of the fresh disk
    for i, n in ((1, 4), (3, 4), (5, 6)):
        assert "load good %d of %d" % (n, n) in aus[i], (i, aus[i])
    assert _zahl(aus[1], "end")[1] > 0, aus[1]
    assert _zahl(aus[3], "end")[:2] == (0, 0), aus[3]                # switched off: nothing looked up
    _fsck_sauber(aus[7])
    _fsck_sauber(aus[8])
    assert "panic" not in log


@gast
def test_gast_alias(tmp_path, monkeypatch):
    _need()
    a = _arbeit(tmp_path, "alias")
    aus, _ = _lauf(a, monkeypatch, _kernel(tmp_path), ["./kc alias"], com=hd_com((5, 5, None, None)))
    assert "alias bad 0 unit4 0 unit5 0" in aus[0], aus[0]
    assert _zahl(aus[0], "alias")[1] >= 40, aus[0]


@gast
@pytest.mark.parametrize("var,test", [("kcraw", "test_gast_daten"), ("kcmedia", "test_gast_wechsel"),
                                      ("kcwerr", "test_gast_fehler"), ("kcalias", "test_gast_alias"),
                                      ("kcpage", "test_gast_daten_4m")])
def test_gast_gegenprobe(var, test, tmp_path, monkeypatch):
    """every measure is needed: the kernel without it fails its test"""
    _need()
    kern = os.path.join(E._kern(tmp_path, var), "mutos_1216")
    monkeypatch.setattr(sys.modules[__name__], "_kernel", lambda t, v="em1024": kern)
    with pytest.raises(AssertionError):
        globals()[test](tmp_path, monkeypatch)
