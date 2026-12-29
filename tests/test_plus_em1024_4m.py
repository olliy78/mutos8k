"""Plan 71 C4, step 2 (plan 70 P3): the EM1024 kernel addresses and manages 4 MB (10 bit page numbers).

  host    MAPW of param.h and pgword of mapinit.s put a page into a mapper word the same way, for all 1024 pages
  guest   on em1024+mapper+4m (board of the emulator), kernel $K1520_E831_KERNEL (else built):
          test_gast_muster       40 children of 48 KB (more than 2 MB together), every page its own pattern: a mirrored page is
                                 seen.  Then with the free list cut to page 232, 488 and 744: a data piece crosses the pages
                                 255/256, 511/512, 767/768.  /dev/mem up to the last byte of 4 MB
          test_gast_swap         6 children in a window of free memory above 1 MB: swap out of and into segments above 15
          test_gast_overlay      E831 text across the pages 255/256 and 511/512 inside an overlay (_ovfast counts over it)
          test_gast_platte       raw I/O of the hard disk with buffers above 1 MB
          test_gast_diskette     raw I/O of the floppy with buffers above 2 MB
          test_gast_widerspruch  loader says 1 MB on the 4 MB card, 4 MB on the 1 MB card, or nothing (older loader):
                                 message and 1 MB
  controls (kernel variants of gastbau.py, must fail): hisureg (no page bits 8, 9 in the words C builds), hibits (nor in
          the assembler: the kernel finds 1 MB only), ovcarry (_ovfast without the carry from page 255 to 256)
Guest tests need K1520EMU with the board +4m and the CP/M tool chain.  Built kernels: $K1520_PLUS_EM1024DIR/<var>/{mutos_1216,lk}.
M4E_ARBEIT keeps the overlay programs.
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import seg0karte  # noqa: E402
import test_plus_em1024 as E  # noqa: E402
import test_plus_m4e as M4E  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402

plus_c2 = E.plus_c2              # autouse fixture: compile with the c2 of mutos-plus
m4e_bau = M4E.bau                # fixture: the overlay programs ovm and ov15
gast = pytest.mark.gast
VIER = "em1024+mapper+4m"
EINS = "em1024+mapper"
SEITEN_JE_MB = 256
MELDUNG = r"EM1024: %d MB found, %d MB from the loader: 1 MB used"


# ---------------------------------------------------------------------------------------------------------------- host

def mapw(pg, v):
    """MAPW of param.h, evaluated from its text"""
    t = pfade.pfad("kernel", "h", "param.h", system="plus").read_text()
    m = re.search(r"(?m)^#define\tMAPW\(pg,v\)\t(.*)$", t)
    ausdruck = re.sub(r"\b0([0-7]+)\b", r"0o\1", m.group(1))
    return eval(ausdruck, {}, {"pg": pg, "v": v}) & 0xFFFF


def pgword(klick):
    """pgword of mapinit.s, instruction by instruction"""
    s = pfade.pfad("kernel", "plus", "mapinit.s", system="plus").read_text()
    rumpf = s[s.index("\npgword:\n"):]
    rumpf = rumpf[:rumpf.index("\tret\n")].split()[1:]
    assert rumpf == ["rl", "r1,#2", "rl", "r1,#2", "andb", "rl1,#%03", "sllb", "rl1,#3"]
    r = klick
    for _ in range(4):
        r = ((r << 1) | (r >> 15)) & 0xFFFF
    return (r & 0xFF00) | (((r & 3) << 3) & 0xFF)


def test_seitennummer_10_bit():
    worte = set()
    for pg in range(1024):
        for v in (1, 3, 7):
            w = mapw(pg, v)
            assert (w >> 8, w & 7, ((w >> 3) & 3), w & 0xE0) == (pg & 255, v, pg >> 8, 0), (pg, v, hex(w))
        for off in (0, 5, 15):
            assert pgword((pg << 4) | off) == mapw(pg, 0), (pg, off)
        worte.add(mapw(pg, 1))
    assert len(worte) == 1024


def test_tabellen_in_der_luecke():
    u = dict((n, (a, g)) for n, a, g in seg0karte.unten("em1024"))
    assert u["_proc"] == (0x8568, 50 * 36) and u["_coremap"] == (0x8C70, 181 * 4) and u["_swapmap"] == (0x8F44, 181 * 4) and u["_mount"] == (0x9218, 10 * 6)
    # a free list has at most one hole more than allocations: 3 pieces per process, the texts, a piece being moved
    n = seg0karte.param
    assert n("CMAPSIZ", "em1024") >= 3 * n("NPROC", "em1024") + n("NTEXT", "em1024") + 2
    bss = seg0karte.bss_s_fuer(seg0karte.schalter(), ziel="em1024")
    assert not re.search(r"(?m)^G\t(_proc|_coremap|_swapmap|_mount)\t", bss)


# ---------------------------------------------------------------------------------------------------------------- guest

GR_C = r"""/* plan 71 C4: helper of test_plus_em1024_4m.py */
long lseek();
char *sbrk();
struct pr {
	char stat, flag, r[14];
	unsigned addr;
	int size, wchan, textp, link, clktim;
	unsigned daddr, dsize, saddr, ssize;
};
struct map { unsigned s, a; };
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
	unsigned kcadr;
} ex;
struct kcst { int kk_on, kk_npg, kk_nset; unsigned kk_data; } kk;
int fk, fm;
unsigned ptab;
struct map alt[200], neu[200];

kr(a, b, n)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	read(fk, b, n);
}

init()
{
	unsigned w, tab;

	fk = open("/dev/kmem", 2);
	kr(0x23C, (char *)&w, 2);
	kr(w + 2, (char *)&ptab, 2);
	kr(w + 2 + 22 * 2, (char *)&tab, 2);
	kr(tab, (char *)&ex, sizeof ex);
}

unsigned
hex(s)
register char *s;
{
	register unsigned n;

	for (n = 0; *s; s++)
		n = n * 16 + (*s <= '9' ? *s - '0' : *s - 'a' + 10);
	return (n);
}

/* leave only the free memory inside [lo, hi) clicks */
cut(lo, hi)
unsigned lo, hi;
{
	register i, n;
	unsigned a, e;

	for (i = 0; i < 199; i++) {
		kr(ex.cmap + i * 4, (char *)&alt[i], 4);
		if (alt[i].s == 0)
			break;
	}
	for (n = 0, i = 0; alt[i].s; i++) {
		a = alt[i].a;
		e = a + alt[i].s;
		if (a < lo)
			a = lo;
		if (e > hi)
			e = hi;
		if (a < e) {
			neu[n].a = a;
			neu[n].s = e - a;
			n++;
		}
	}
	neu[n].s = neu[n].a = 0;
	lseek(fk, (long)ex.cmap, 0);
	write(fk, (char *)neu, (n + 1) * 4);
}

/*
 * The disk cache (plan 71 C5) has the top pages of the memory.  These tests want processes there: switch it off for good
 * and put its pages into coremap (they end where the free memory of the kernel ends).
 */
kcfrei()
{
	register i;
	int null[2];

	kr(ex.kcadr, (char *)&kk, sizeof kk);
	if (kk.kk_npg == 0)
		return;
	null[0] = null[1] = 0;
	lseek(fk, (long)(ex.kcadr + 2), 0);
	write(fk, (char *)null, 4);
	for (i = 0; i < 199; i++) {
		kr(ex.cmap + i * 4, (char *)&alt[i], 4);
		if (alt[i].s == 0)
			break;
	}
	if (i && alt[i - 1].a + alt[i - 1].s == kk.kk_data)
		alt[--i].s += kk.kk_npg * 16;
	else {
		alt[i].a = kk.kk_data;
		alt[i].s = kk.kk_npg * 16;
	}
	alt[++i].s = 0;
	alt[i].a = 0;
	lseek(fk, (long)ex.cmap, 0);
	write(fk, (char *)alt, (i + 1) * 4);
}

/* does the piece a, l cross the page b? */
quer(a, l, b)
unsigned a, l, b;
{
	return (l && a < b && a + l > b);
}

char *feld;

muster(tag, pruefen)
unsigned tag;
{
	register unsigned *p;
	register unsigned k, v;
	unsigned n;
	int bad;

	bad = 0;
	p = (unsigned *)feld;
	for (n = 0; n < nworte; n += 2048) {		/* one mapper page */
		v = (tag + n / 2048) * 313;
		for (k = 0; k < 2048; k++, p++)
			if (pruefen) {
				if (*p != v + k)
					bad++;
			} else
				*p = v + k;
	}
	return (bad);
}

/* n children with kb KB each; while all wait the parent looks at proc[] */
kinder(n, kb, runden)
{
	int ready[2], go[3][2], i, j, st, gut, in, hoch, q1, q2, q3, aus;
	unsigned max;
	long z[5];
	struct pr q;
	char c;

	nworte = kb * 512;
	pipe(ready);
	for (j = 0; j < runden; j++)	/* one pipe each round: a fast child must not take another one's byte */
		pipe(go[j]);
	for (i = 0; i < n; i++) {
		if ((st = fork()) == 0) {
			for (j = 0; j < runden; j++)
				close(go[j][1]);
			close(ready[0]);
			feld = sbrk(kb * 512);
			if ((int)sbrk(kb * 512) == -1 || (int)feld == -1)
				exit(2);
			muster(i * 40, 0);
			for (j = 0; j < runden; j++) {
				write(ready[1], "r", 1);
				read(go[j][0], &c, 1);
				if (muster(i * 40 + j * 7, 1))
					exit(1);
				muster(i * 40 + (j + 1) * 7, 0);
			}
			exit(0);
		}
		if (st < 0) {		/* else the parent would wait for ever */
			printf("fork %d failed\\n", i);
			write(2, "F", 1);
			break;
		}
		write(2, "f", 1);
	}
	n = i;
	close(ready[1]);
	for (j = 0; j < runden; j++) {
		for (i = 0; i < n; i++) {
			if (read(ready[0], &c, 1) != 1)
				break;
			write(2, "r", 1);
		}
		in = hoch = q1 = q2 = q3 = aus = 0;
		max = 0;
		for (i = 0; i < ex.nproc; i++) {
			kr(ptab + i * ex.psize, (char *)&q, sizeof q);
			if (q.stat == 0 || q.stat == 5)
				continue;
			if ((q.flag & 1) == 0) {
				aus++;
				continue;
			}
			in++;
			if (q.dsize && q.daddr >= 0x1000)
				hoch++;
			if (q.daddr + q.dsize > max)
				max = q.daddr + q.dsize;
			if (q.saddr + q.ssize > max)
				max = q.saddr + q.ssize;
			q1 += quer(q.daddr, q.dsize, 0x1000) + quer(q.saddr, q.ssize, 0x1000);
			q2 += quer(q.daddr, q.dsize, 0x2000) + quer(q.saddr, q.ssize, 0x2000);
			q3 += quer(q.daddr, q.dsize, 0x3000) + quer(q.saddr, q.ssize, 0x3000);
		}
		printf("round %d in %d out %d high %d max %u cross %d %d %d\n", j, in, aus, hoch, max, q1, q2, q3);
		for (i = 0; i < n; i++)
			write(go[j][1], "g", 1);
	}
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	kr(ex.cnt, (char *)z, sizeof z);
	printf("good %d of %d swout %ld swin %ld\n", gut, n, z[3], z[4]);
}

/* /dev/mem: the last word of the memory, and the first one behind it */
devmem()
{
	unsigned a, b;
	int n;
	long oben;

	oben = (long)ex.npage > 300 ? 0x400000L : 0x100000L;
	fm = open("/dev/mem", 2);
	a = 0x1234;
	lseek(fm, oben - 2, 0);
	printf("write top %d\n", write(fm, (char *)&a, 2));
	lseek(fm, oben - 2, 0);
	b = 0;
	n = read(fm, (char *)&b, 2);
	printf("read top %d %x\n", n, b);
	lseek(fm, oben, 0);
	printf("behind %d\n", read(fm, (char *)&b, 2));
}

/* the text table: size and click of every entry that was used */
texte()
{
	register i;
	struct { int daddr; unsigned caddr, size; } x;

	for (i = 0; i < ex.ntext; i++) {
		kr(ex.text + i * ex.tsize, (char *)&x, sizeof x);
		if (x.size)
			printf("text %u %u\n", x.caddr, x.size);
	}
}

unsigned *raus, *rein;
extern int errno;

/* raw write and read back of 8 * 4 KB at block blk of the raw device r; the same blocks through the block device b */
phys(r, b, blk)
char *r, *b;
{
	register i, k;
	int f, g, bad, bb;
	unsigned max;
	struct pr q;
	char s[512];

	raus = (unsigned *)sbrk(4096);
	rein = (unsigned *)sbrk(4096);
	sbrk(30000);		/* the data piece grows: it is moved to where 12 pages are free */
	max = 0;
	for (i = 0; i < ex.nproc; i++) {
		kr(ptab + i * ex.psize, (char *)&q, sizeof q);
		if (q.stat && (q.flag & 1) && q.dsize > 0x80 && q.daddr > max)
			max = q.daddr;
	}
	printf("data at %u\n", max);
	f = open(r, 2);
	if (f < 0)
		printf("open errno %d\n", errno);
	bad = bb = 0;
	lseek(f, (long)blk * 512, 0);
	for (i = 0; i < 8; i++) {
		for (k = 0; k < 2048; k++)
			raus[k] = i * 2048 + k + blk;
		if ((k = write(f, (char *)raus, 4096)) != 4096) {
			if (bad == 0)
				printf("write %d errno %d\\n", k, errno);
			bad++;
		}
	}
	lseek(f, (long)blk * 512, 0);
	for (i = 0; i < 8; i++) {
		if (read(f, (char *)rein, 4096) != 4096)
			bad++;
		for (k = 0; k < 2048; k++)
			if (rein[k] != i * 2048 + k + blk)
				bad++;
	}
	g = open(b, 0);
	lseek(g, (long)blk * 512, 0);
	for (i = 0; i < 64; i++) {
		if (read(g, s, 512) != 512)
			bb++;
		for (k = 0; k < 256; k++)
			if (((unsigned *)s)[k] != (i / 8) * 2048 + (i % 8) * 256 + k + blk)
				bb++;
	}
	printf("phys %s raw %d block %d\n", r, bad, bb);
}

main(argc, argv)
char **argv;
{
	init();
	kcfrei();
	if (argv[1][0] == 'c')
		cut(hex(argv[2]), argc > 3 ? hex(argv[3]) : 0x7000);
	else if (argv[1][0] == 'k')
		kinder(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]));
	else if (argv[1][0] == 'd')
		devmem();
	else if (argv[1][0] == 't')
		texte();
	else if (argv[1][0] == 'p')
		phys(argv[2], argv[3], atoi(argv[4]));
	exit(0);		/* hdrun looks at the status */
}
""".replace("char *feld;\n", "char *feld;\nunsigned nworte;\n")
BAUE = "cc -O -o /tmp/gr gr.c >/tmp/cc.log 2>&1"


def _kernel(tmp_path, var="em1024"):
    k = os.environ.get("K1520_E831_KERNEL")
    if var == "em1024" and k and os.path.isfile(k):
        return k
    return os.path.join(E._kern(tmp_path, var), "mutos_1216")


def _lauf(tmp_path, kern, befehle, rueck, em=VIER, programme=None, frist=6_000_000_000, io_quelle=None):
    """the commands run in /mnt (GR_C and the programs) on a floppy root -> ({name: text}, log, hang record)"""
    arbeit = str(tmp_path / "lauf")
    os.makedirs(arbeit, exist_ok=True)
    with open(kern, "rb") as f:
        platte = cpa_disk.bootdiskette(arbeit, kernel=f.read(), io_quelle=io_quelle)
    aus = {}
    dateien = dict(programme or {})
    dateien["gr.c"] = GR_C
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [dateien], befehle, rueck, boot_hfe=platte, ausgabe=aus, schirm=True,
                        em=em, haenger=True, frist=frist, ausfuehrbar=list(programme or {}))
    with open(aus["log"], errors="replace") as f:
        log = f.read()
    return {n: (erg.get(n) or b"").decode("latin-1") for n in rueck}, log, aus["haenger"]


def _mem(log):
    m = re.search(r"(?m)^\s*\|mem = (\d+) MUTOS-PLUS \S+ \d EM1024", log)
    assert m, log[-3000:]
    return int(m.group(1))


def _runden(text):
    return [dict(zip("runde inn out high max q1 q2 q3".split(), map(int, m))) for m in
            re.findall(r"round (\d+) in (\d+) out (\d+) high (\d+) max (\d+) cross (\d+) (\d+) (\d+)", text)]


# free memory from 24 pages below the boundary: the 48 KB data piece of the one child is moved twice while it grows and then
# starts about 18 pages behind the cut, 13 pages long: across the boundary
GRENZEN = [("0e80", "q1", 0x1000), ("1e80", "q2", 0x2000), ("2e80", "q3", 0x3000)]


def _muster(tmp_path, kern, grenzen=GRENZEN):
    befehle = [BAUE, "/tmp/gr kinder 40 48 1 >/tmp/alle 2>&1", "/tmp/gr devmem >/tmp/dm 2>&1"]
    for lo, _, _ in grenzen:
        befehle.append("/tmp/gr cut %s; /tmp/gr kinder 1 48 1 >/tmp/g%s 2>&1" % (lo, lo))
    return _lauf(tmp_path, kern, befehle, ["cc.log", "alle", "dm"] + ["g" + lo for lo, _, _ in grenzen])


def _pruefe_muster(t, log, haenger, grenzen=GRENZEN):
    assert not haenger and "panic" not in log, (haenger, t, log[-3000:])
    assert 2_000_000 < _mem(log) < 2_100_000, log[-3000:]      # half of the free memory is the disk cache (C5)
    r = _runden(t["alle"])
    assert "good 40 of 40" in t["alle"] and r, t
    assert r[0]["inn"] >= 41 and r[0]["out"] == 0 and r[0]["max"] > 0x2000 and r[0]["high"] >= 20, t
    assert "write top 2\nread top 2 1234\nbehind -1" in t["dm"], t
    for lo, q, seite in grenzen:
        g = t["g" + lo]
        r = _runden(g)
        assert "good 1 of 1" in g and r and r[0][q] >= 1 and r[0]["max"] > seite, (lo, g, t)


@gast
def test_gast_muster(tmp_path):
    _need()
    t, log, h = _muster(tmp_path, _kernel(tmp_path))
    print(t)
    _pruefe_muster(t, log, h)


@gast
@pytest.mark.parametrize("var", ["hisureg", "hibits"])
def test_gast_muster_gegenprobe(tmp_path, var):
    _need()
    t, log, h = _muster(tmp_path, _kernel(tmp_path, var), GRENZEN[:1])
    print(var, _mem(log) if "mem = " in log else None, t)
    with pytest.raises(AssertionError):
        _pruefe_muster(t, log, h, GRENZEN[:1])
    if var == "hibits":
        assert MELDUNG % (1, 4) in log, log[-3000:]


@gast
def test_gast_swap(tmp_path):
    """the window [1800H, 1980H) has 24 pages, 6 children need about 36: they swap, out of and into segments above 15"""
    _need()
    t, log, h = _lauf(tmp_path, _kernel(tmp_path), [BAUE, "/tmp/gr cut 1800 1980; /tmp/gr kinder 6 8 3 >/tmp/sw 2>&1"],
                      ["cc.log", "sw"])
    print(t["sw"])
    assert not h and "panic" not in log, (h, t, log[-3000:])
    m = re.search(r"good 6 of 6 swout (\d+) swin (\d+)", t["sw"])
    assert m and int(m.group(1)) >= 2 and int(m.group(2)) >= 2, t
    assert any(x["high"] >= 1 and x["out"] >= 1 and x["max"] > 0x1800 for x in _runden(t["sw"])), t


def _overlay(tmp_path, kern, bau, lo, art, name="ovm"):
    groessen = "".join(str(n) for n in M4E.GROESSEN[name])
    t, log, h = _lauf(tmp_path, kern, [BAUE, "/tmp/gr cut %s; ./%s %s %s >/tmp/ov 2>&1 || echo tot >>/tmp/ov" % (lo, name, art, groessen),
                                       "/tmp/gr texte >/tmp/tx 2>&1"], ["cc.log", "ov", "tx"], programme={name: bau[name]},
                      frist=3_000_000_000)
    pages = 1 + sum(M4E.GROESSEN[name])
    lage = [int(a) >> 4 for a, s in re.findall(r"text (\d+) (\d+)", t["tx"]) if int(s) == pages * 16]
    return t, lage, log, h


@gast
@pytest.mark.parametrize("lo,seite,name,art", [("0fc0", 256, "ovm", "s"), ("1fc0", 512, "ovm", "s"), ("0fc0", 256, "ovm", "p"),
                                               ("0f80", 256, "ov15", "r")])
def test_gast_overlay(tmp_path, m4e_bau, lo, seite, name, art):
    _need()
    t, lage, log, h = _overlay(tmp_path, _kernel(tmp_path), m4e_bau, lo, art, name)
    print(t["ov"], lage)
    assert not h and "panic" not in log, (h, t, log[-3000:])
    # the page boundary lies behind the first page of an overlay: s + 1 < seite <= s + the pages of the text - 1
    assert lage and any(s + 1 < seite <= s + sum(M4E.GROESSEN[name]) for s in lage), (lage, seite, t)
    assert t["ov"].endswith("ende\n") and "tot" not in t["ov"], t
    if art == "p":
        assert sorted(t["ov"].split("\n")[:-2]) == M4E.PROZESSE, t
    else:
        assert "fehler 0\n" in t["ov"], t


@gast
def test_gast_overlay_gegenprobe(tmp_path, m4e_bau):
    _need()
    t, lage, log, h = _overlay(tmp_path, _kernel(tmp_path, "ovcarry"), m4e_bau, "0fc0", "s")
    print(t["ov"], lage)
    assert lage and any(s + 1 < 256 <= s + 12 for s in lage), (lage, t, log[-3000:])
    assert h or "panic" in log or not t["ov"].endswith("fehler 0\nende\n"), t


@gast
def test_gast_platte(tmp_path):
    """hard disk (root on unit 4, raw writes on unit 5): buffers above 1 MB"""
    _need()
    import hdrun
    kern = _kernel(tmp_path)
    erg = hdrun.lauf(str(tmp_path / "hd"), {"mnt/gr.c": GR_C},
                     ["cc -o gr /mnt/gr.c >cc.log 2>&1", "./gr cut 1800 4000", "./gr phys /dev/rrk5 /dev/rk5 100 >hd 2>&1",
                      "./gr cut 3000 4000", "./gr phys /dev/rrk5 /dev/rk5 300 >hd2 2>&1"], ["hd", "hd2"], kernel=kern, em=VIER,
                     wanduhr=3000)
    t = {n: (v or b"").decode("latin-1") for n, v in erg.items()}
    print(t)
    for n, ab in (("hd", 0x1000), ("hd2", 0x2000)):
        m = re.match(r"data at (\d+)\nphys \S+ raw 0 block 0\n", t[n])
        assert m and int(m.group(1)) >= ab, (n, t)


@gast
def test_gast_diskette(tmp_path):
    """raw writes on the floppy of /tmp (rk0, blocks far behind the few files) from buffers above 2 MB"""
    _need()
    t, log, h = _lauf(tmp_path, _kernel(tmp_path), [BAUE, "/tmp/gr cut 3000 4000; /tmp/gr phys /dev/rrk0 /dev/rk0 400 >/tmp/fd 2>&1"],
                      ["cc.log", "fd"])
    print(t)
    assert not h and "panic" not in log, (h, t, log[-3000:])
    m = re.match(r"data at (\d+)\nphys \S+ raw 0 block 0\n", t["fd"])
    assert m and int(m.group(1)) >= 0x3000, t


def _lader(tmp_path, alt, neu):
    """mutoscpa.mac with one other line"""
    q = PROJECT_ROOT / "mutos-plus" / "mutos_io" / "src" / "mutoscpa.mac"
    t = q.read_bytes()
    assert t.count(alt) == 1, alt
    ziel = tmp_path / "mutoscpa.mac"
    ziel.write_bytes(t.replace(alt, neu))
    return str(ziel)


@gast
@pytest.mark.parametrize("fall,em,gefunden,gesagt,alt,neu", [
    ("sagt1", VIER, 4, 1, b"LD C,4", b"LD C,1"),
    ("sagt4", EINS, 1, 4, b"LD C,1\n", b"LD C,4\n"),
    ("alt", VIER, 4, 0, b"LD (HL),C\n\tLD A,3CH", b"LD (HL),00H\n\tLD A,3CH"),
])
def test_gast_widerspruch(tmp_path, fall, em, gefunden, gesagt, alt, neu):
    _need()
    t, log, h = _lauf(tmp_path, _kernel(tmp_path), [BAUE, "/tmp/gr kinder 4 16 1 >/tmp/k 2>&1", "/tmp/gr devmem >/tmp/dm 2>&1"],
                      ["cc.log", "k", "dm"], em=em, io_quelle=_lader(tmp_path, alt, neu))
    assert not h and "panic" not in log, (h, t, log[-3000:])
    assert MELDUNG % (gefunden, gesagt) in log, log[-3000:]
    assert 800_000 < _mem(log) < 1024 * 1024, log[-3000:]
    assert "good 4 of 4" in t["k"] and "read top 2 1234\nbehind -1" in t["dm"], t
