"""Plan 71 C7: the disk cache of the EM1024 kernel takes the memory the processes do not need (kernel/c/rk.c, malloc.c).

  host    the cache section of rk.c and malloc.c compiled for the host, against a model: random reads, writes, raw writes,
          requests on the way while processes take and free memory (the region shrinks and grows), disk changes, the
          cache switched off and on.  Checked after every step: no hit delivers other data than the disk holds, every entry
          lies in the set of its block and holds what the disk holds, nothing is written outside the region, coremap,
          processes and region tile the memory.  Controls: without one measure each the test is red.
  guest   over CP/A on em1024+mapper, kernel $K1520_E831_KERNEL (else built)
"""
import os
import re
import shutil
import subprocess
import sys

import pytest

import pfade
import test_plus_em1024 as E

plus_c2 = E.plus_c2              # fixture: compile with the c2 of mutos-plus
gast = pytest.mark.gast
QUELLE_RK = pfade.pfad("kernel", "c", "rk.c", system="plus")
QUELLE_MALLOC = pfade.pfad("kernel", "c", "malloc.c", system="plus")

# ---------------------------------------------------------------------------------------------------------------- host

KOPF = {
    "param.h": """#define PGCL 16
#define CMAPSIZ 180
#define SMAPSIZ 180
#define MAPSIZ 180
#define BSIZE 512
#define BMASK 0777
#define BSHIFT 9
#define KCTHRF 0
#define KCTHRH 2
#define NTEXT 24
#ifndef KCMIN
#define KCMIN 28
#endif
#define FLOOR 28		/* the floor the kernel has to keep (param.h) */
#define caddr_t char *
#define daddr_t long
""",
    "systm.h": "extern int runin;\n",
    "map.h": "struct map { int m_size; int m_addr; };\nextern struct map coremap[], swapmap[];\n",
}

HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "param.h"
#include "map.h"

#define TOP	0x1000		/* clicks of a 1 MB board (KLEIN) or 4 MB */
#define MAXTOP	0x4000
#define FIRST	0x0200		/* first click of coremap */
#define NBLK	6000
#define NUNIT	5
#define NBUFS	6
#define NPROC	40
#define B_READ	1
#define B_PHYS	2
#define B_ERROR	4
#define RKFMT	0x4000
#define minor(d)	((d) & 0377)
#define KC_CREAD 0
#define KC_CHIT	1
#define KC_CINV	2

struct map coremap[CMAPSIZ + 2], swapmap[CMAPSIZ + 2];
struct text { char x_count; unsigned x_size; int x_daddr; } text[NTEXT];
struct proc { char p_stat, p_flag; unsigned p_size; struct text *p_textp; } proc[NPROC], *max_proc = &proc[0];
#define MAX_PROC max_proc
#define SZOMB	5
#define SLOAD	01
#define SSYS	02
#define ctod(x)	(((x) + 1) >> 1)
int maxmem;
int runin;
long ktime = 100;
long kcnt[8];
int rootdev = 2, swapdev = 2;
long swplo = 100000, nswap = 0;
wakeup() {}
panic(s) char *s; { printf("PANIC %s\n", s); exit(3); }
spl5() { return (0); }
splx(s) int s; {}

struct buf {
	int b_flags, b_dev, b_bcount, b_xmem, b_resid, b_error;
	long b_blkno;
	union { unsigned b_addr; } b_un;
};
struct munit { int mu_fmt, mu_drv; };
struct m8kc { char mc_mag[2]; int mc_ver, mc_n; struct munit mc_u[8]; };
struct m8kc table = { {'M', 'K'}, 1, 5, { {1,0}, {1,1}, {1,2}, {1,3}, {4,0} } };
#define M8KC	(&table)

unsigned short phys[MAXTOP + 64][128];
int top = TOP;
char owner[MAXTOP];		/* 1: a process has the click */
int disk[NUNIT][NBLK];		/* version of the block on the disk */
int bufsto[NBUFS];
long step;
int fehler_stale, fehler_map, meldungen;
int strict = 1;

fail(s, a, b)
char *s; long a, b;
{
	printf("FAIL step %ld: %s %lx %lx\n", step, s, a, b);
	exit(2);
}

unsigned rk_low();
inregion(c) unsigned c; { return (c >= rk_low() && c < (unsigned)top); }
isbuf(c) unsigned c; { return (c >= 1 && c < 1 + 2 * NBUFS); }

mcopyseg(s, d)
unsigned s, d;
{
	if (!(isbuf(s) || inregion(s)) || !(isbuf(d) || inregion(d)))
		fail("copy outside", s, d);
	memcpy(phys[d], phys[s], sizeof phys[0]);
}
mclrseg(c)
unsigned c;
{
	if (c < FIRST || c >= (unsigned)top || owner[c])
		fail("clear outside", c, 0);
	memset(phys[c], 0, sizeof phys[0]);
}
mpeek(c, off) unsigned c; int off; { if (!inregion(c)) fail("peek outside", c, off); return (phys[c + (off >> 8)][(off & 255) >> 1]); }
mpoke(c, off, w) unsigned c; int off, w; { if (!inregion(c)) fail("poke outside", c, off); phys[c + (off >> 8)][(off & 255) >> 1] = w; }
mfind(c, off, a, b, d)
unsigned c;
int off, a, b, d;
{
	register i;

	for (i = 0; i < 8; i++)
		if (mpeek(c, off + 2 * i) == (a & 0xFFFF) && mpeek(c, off + 2 * i + d) == (b & 0xFFFF))
			return (i);
	return (-1);
}
#define clearseg mclrseg

#include "section.c"

unsigned rk_low() { return (kccf.kc_low); }

/* a block holds unit, number and version in every word pair */
fill(c, u, bn, v)
unsigned c;
{
	register i;

	for (i = 0; i < 256; i++)
		phys[c + (i >> 7)][i & 127] = i & 1 ? v : (u << 13) + bn;
}
content(c, u, bn)
unsigned c;
{
	register i;
	int v = phys[c][1];

	for (i = 0; i < 256; i++)
		if (phys[c + (i >> 7)][i & 127] != (unsigned short)(i & 1 ? v : (u << 13) + bn))
			return (-1);
	return (v);
}

struct req { struct buf b; int ver, nblk, busy, nset, half; } rq[NBUFS];
int veraltet;
int queue[NBUFS], qn;
struct { int a, n; } pr[NPROC];
int nextver = 1;
long hits, reads, grown, shrunk0, maxpages;

pending(u, bn)
{
	register i;

	for (i = 0; i < qn; i++) {
		struct req *r = &rq[queue[i]];
		if (kcalias[r->b.b_dev] == u && bn >= r->b.b_blkno && bn < r->b.b_blkno + r->nblk && !(r->b.b_flags & B_PHYS))
			return (1);
	}
	return (0);
}

anyof(u)
{
	register i;

	for (i = 0; i < qn; i++)
		if (rq[queue[i]].b.b_dev == u)
			return (1);
	return (0);
}

start()
{
	if (qn) {
		kcsgen = kccf.kc_gen[kcalias[rq[queue[0]].b.b_dev]];
		rq[queue[0]].nset = kccf.kc_nset;
		rq[queue[0]].half = kccf.kc_half;
	}
}

enqueue(i)
{
	queue[qn++] = i;
	rq[i].busy = 1;
	if (qn == 1)
		start();
}

finish(err)
{
	struct req *r;
	register i, k;
	int u, v;

	if (qn == 0)
		return;
	r = &rq[queue[0]];
	u = kcalias[r->b.b_dev];
	i = queue[0];
	if (err)
		r->b.b_flags |= B_ERROR;
	else
		for (k = 0; k < r->nblk; k++) {
			if (r->b.b_flags & B_READ)
				fill(r->b.b_un.b_addr >> 8, u, (int)r->b.b_blkno + k, disk[u][r->b.b_blkno + k]);
			else
				disk[u][r->b.b_blkno + k] = r->ver;
		}
	if (!err && (r->b.b_flags & B_READ) && content(r->b.b_un.b_addr >> 8, u, (int)r->b.b_blkno) != disk[u][r->b.b_blkno])
		fail("model", 0, 0);
	if (veraltet) {		/* control: kcdone() works with the sets as they were when the request started */
		int n0 = kccf.kc_nset, h0 = kccf.kc_half;
		if (r->nset) {
			kccf.kc_nset = r->nset;
			kccf.kc_half = r->half;
		}
		kcdone(&r->b);
		kccf.kc_nset = n0;
		kccf.kc_half = h0;
	} else
		kcdone(&r->b);
	r->busy = 0;
	for (k = 1; k < qn; k++)
		queue[k - 1] = queue[k];
	qn--;
	start();
}

/* one request through the three lines of rkstrategy(); -> 1 hit */
io(u, bn, what, nblk)
{
	register i;
	struct req *r;

	for (i = 0; i < NBUFS && rq[i].busy; i++)
		;
	if (i == NBUFS)
		return (0);
	r = &rq[i];
	memset(r, 0, sizeof *r);
	r->b.b_dev = u;
	r->b.b_blkno = bn;
	r->b.b_un.b_addr = (1 + 2 * i) << 8;
	r->b.b_bcount = 512;
	r->nblk = 1;
	if (what == 0)
		r->b.b_flags = B_READ;
	else {
		r->ver = nextver++ & 0x3FFF;
		fill(1 + 2 * i, kcalias[u], bn, r->ver);
		if (what == 2) {
			r->b.b_flags = B_PHYS;
			r->b.b_bcount = 512 * nblk;
			r->nblk = nblk;
		}
	}
	kctune(&r->b);
	if (what == 0) {
		reads++;
		if (kcread(&r->b)) {
			hits++;
			if (content(1 + 2 * i, kcalias[u], bn) != disk[kcalias[u]][bn]) {
				if (strict)
					fail("stale hit", u, bn);
				fehler_stale++;
			}
			return (1);
		}
	} else
		kcout(&r->b);
	enqueue(i);
	return (0);
}

/* what must hold between the steps */
check(all)
{
	static char seen[MAXTOP];
	static int vorher;
	register struct map *m;
	register c, i;
	int s, w, k, bn, u, last;

	memset(seen, 0, top);
	last = -1;
	for (m = coremap; m->m_size; m++) {
		if (m->m_addr <= last)
			fail("coremap order", m->m_addr, last);
		last = m->m_addr + m->m_size;
		for (c = m->m_addr; c < last; c++)
			seen[c]++;
	}
	for (i = 0; i < NPROC; i++)
		for (c = pr[i].a; c < pr[i].a + pr[i].n; c++)
			seen[c]++;
	for (c = kccf.kc_low; c < top; c++)
		seen[c]++;
	for (c = FIRST; c < top; c++)
		if (seen[c] != 1)
			fail("memory not tiled", c, seen[c]);
	/* processes never take the region below the floor (switched off it goes back at once) */
	if (kccf.kc_on && kccf.kc_npage < vorher && kccf.kc_npage < FLOOR)
		fail("below the floor", kccf.kc_npage, vorher);
	vorher = kccf.kc_npage;
	if (kccf.kc_top != top || kccf.kc_low != top - kccf.kc_npage * PGCL || kccf.kc_nset != kccf.kc_npage - (kccf.kc_npage + 64) / 65)
		fail("geometry", kccf.kc_npage, kccf.kc_nset);
	if (kccf.kc_nset ? kccf.kc_half > kccf.kc_nset || kccf.kc_half * 2 <= kccf.kc_nset || (kccf.kc_half & (kccf.kc_half - 1)) : kccf.kc_half)
		fail("half", kccf.kc_half, kccf.kc_nset);
	if (!all)
		return;
	for (s = 0; s < kccf.kc_nset; s++) {
		kcloc(s);
		for (w = 0; w < 8; w++) {
			k = mpeek(kcdc, kcdo + 16 + 2 * w);
			if (k == 0)
				continue;
			u = (k >> 12) & 7;
			bn = mpeek(kcdc, kcdo + 2 * w);
			if ((k & 0x0FFF) != kccf.kc_gen[u])
				continue;
			if (u >= NUNIT || bn >= NBLK)
				fail("garbage entry", k, bn);
			if (kcnum(u, bn) != s) {
				if (strict)
					fail("entry in a foreign set", s, kcnum(u, bn));
				fehler_map++;
			}
			if (content(kcdp + 2 * w, u, bn) != disk[u][bn]) {
				if (strict)
					fail("entry differs from disk", s, bn);
				fehler_map++;
			}
		}
	}
}

zuf(n) { return (random() % n); }

scribble(a, n)
{
	register c, i;

	for (c = a; c < a + n; c++) {
		owner[c] = 1;
		for (i = 0; i < 128; i++)
			phys[c][i] = i % 24 < 8 ? zuf(64) : 0x8000 + (zuf(5) << 12) + zuf(2);
	}
}
release(i)
{
	memset(owner + pr[i].a, 0, pr[i].n);
	kfree(coremap, pr[i].n, pr[i].a);
	pr[i].n = 0;
}

/* processes: take a piece, grow it in place, or give one back; `big` = how large they get */
prozess(big)
{
	register i, n;
	int a, o;

	i = zuf(NPROC);
	if (pr[i].n == 0) {
		n = (1 + zuf(big)) * PGCL;
		if (a = kalloc(coremap, n)) {
			pr[i].a = a;
			pr[i].n = n;
			scribble(a, n);
		} else {
			/* a failure is only allowed when holes and region are really too small */
			register struct map *m;
			int h = 0;
			for (m = coremap; m->m_size; m++) {
				if (m->m_size >= n)
					fail("no memory although a hole fits", n, m->m_size);
				if (m->m_addr + m->m_size == kccf.kc_low)
					h = m->m_size;
			}
			if (kccf.kc_npage > KCMIN && h + (kccf.kc_npage - KCMIN) * PGCL >= n)
				fail("no memory although the cache has it", n, h + (kccf.kc_npage - KCMIN) * PGCL);
		}
	} else if (zuf(2)) {
		o = pr[i].n;
		n = (1 + zuf(3)) * PGCL;
		if (mallocat(coremap, n, pr[i].a + o)) {
			scribble(pr[i].a + o, n);
			pr[i].n += n;
		}
	} else
		release(i);
}

main(argc, argv)
char **argv;
{
	long n, nsteps;
	int u, bn, r, i, k, phase, span, big;

	nsteps = atol(argv[2]);
	srandom(atoi(argv[1]));
	if (argc > 3)
		top = strtol(argv[3], (char **)0, 0);
	veraltet = argc > 4 && argv[4][0] == 'a';
	strict = argc <= 4;
	ktime = 100;
	coremap[0].m_addr = FIRST;
	coremap[0].m_size = top - FIRST;
	maxmem = top - FIRST;
	kcinit(top);
	big = (top - FIRST) / PGCL / 12;
	for (n = 0; n < nsteps; n++) {
		step = n;
		phase = (n / 4000) % 4;	/* 0, 2: mostly files; 1: processes fill the memory; 3: they leave */
		span = phase == 2 ? NBLK : 80 + 400 * (zuf(4) == 0);
		r = zuf(100);
		u = 2 + zuf(3);
		bn = zuf(span);
		if (r < (phase == 1 ? 30 : 45)) {
			if (!pending(u, bn))
				io(u, bn, 0, 1);
		} else if (r < 60) {
			if (!pending(u, bn))
				io(u, bn, 1, 1);
		} else if (r < 63) {
			k = 1 + zuf(3);
			if (bn + k < NBLK && !pending(u, bn) && !pending(u, bn + 1) && !pending(u, bn + 2))
				io(u, bn, 2, k);
		} else if (r < 85)
			finish(zuf(50) == 0);
		else if (r < 98) {
			if (phase == 1)
				prozess(big * 3);
			else if (phase == 3) {
				i = zuf(NPROC);
				if (pr[i].n)
					release(i);
				else if (zuf(4) == 0)
					prozess(big);
			} else if (zuf(20) == 0)
				prozess(big);
		} else if (r == 98) {
			ktime += zuf(3);
		} else {
			switch (zuf(20)) {
			case 0:
				kccf.kc_on = 0;
				break;
			case 1:		/* a disk change: other contents, new generation */
				if (u != 2 && !anyof(u)) {
					for (i = 0; i < NBLK; i++)
						disk[u][i] = nextver++ & 0x3FFF;
					kcgone(u);
				}
				break;
			case 2:
				if (u != 2 && !anyof(u)) {
					kccf.kc_gen[u] = 0x0FFF;
					for (i = 0; i < NBLK; i++)
						disk[u][i] = nextver++ & 0x3FFF;
					kcgone(u);	/* wraps: the directory is emptied */
				}
				break;
			default:
				kccf.kc_on = 1;
			}
		}
		if (kccf.kc_npage > maxpages)
			maxpages = kccf.kc_npage;
		if (kccf.kc_npage == 0 && maxpages > 20)
			shrunk0++;
		check(n % 97 == 0 || !strict && n % 7 == 0);
	}
	printf("reads %ld hits %ld maxpages %ld empty %ld stale %d foreign %d\n", reads, hits, maxpages, shrunk0, fehler_stale, fehler_map);
	exit(0);
}
"""


def _abschnitt(text):
    a = text.index("#ifdef EM1024\n/*\n * Plan 71 C5")
    b = text.index("/*\n * V7 rkstrategy")
    return text[a:b].replace("#ifdef EM1024\n", "", 1).rstrip().removesuffix("#endif")


def host_bauen(d, aendern=(), flags=()):
    """compile cache section and malloc.c with the harness in d; aendern: [(old, new)] applied to the cache section"""
    if not shutil.which("gcc"):
        pytest.skip("no host compiler")
    os.makedirs(d, exist_ok=True)
    for n, t in KOPF.items():
        with open(os.path.join(d, n), "w") as f:
            f.write(t)
    s = _abschnitt(QUELLE_RK.read_text(encoding="latin-1"))
    for alt, neu in aendern:
        assert s.count(alt) == 1, alt
        s = s.replace(alt, neu)
    m = QUELLE_MALLOC.read_text(encoding="latin-1")
    for n, t in (("section.c", "#define mfree kfree\n#define time ktime\n" + s), ("kmalloc.c", "#include <stddef.h>\n#define malloc kalloc\n#define mfree kfree\n" + m), ("harness.c", HARNESS)):
        with open(os.path.join(d, n), "w", encoding="latin-1") as f:
            f.write(t)
    bef = ["gcc", "-std=gnu89", "-w", "-O1", "-fno-builtin", "-I" + d, "-DEM1024", "-DPLUSCFG"] + list(flags)
    r = subprocess.run(bef + ["-o", os.path.join(d, "m"), os.path.join(d, "harness.c"), os.path.join(d, "kmalloc.c")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-3000:]
    return os.path.join(d, "m")


def host_lauf(p, seed, schritte, *mehr):
    r = subprocess.run([p, str(seed), str(schritte)] + [str(x) for x in mehr], capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout.strip()


def _werte(t):
    w = t.split()
    return {w[i]: int(w[i + 1]) for i in range(0, len(w), 2)}


@pytest.mark.parametrize("top", [0x1000, 0x4000])
def test_host_modell(tmp_path, top):
    p = host_bauen(str(tmp_path))
    for seed in range(1, 7):
        rc, t = host_lauf(p, seed, 120000, hex(top))
        assert rc == 0, (seed, t)
        w = _werte(t)
        # the region was used: large, empty under pressure at times, and hits happened
        assert w["maxpages"] > (40 if top == 0x1000 else 70) and w["empty"] > 0 and w["hits"] > 1000, (seed, t)


@pytest.mark.parametrize("flag,was", [("KREGV_SP", "split"), ("KREGV_CL", "newset"), ("KREGV_NS", "shrink"), ("KREGV_WE", "write"),
                                      ("KCMIN=0", "floor")])
def test_host_gegenprobe(tmp_path, flag, was):
    """each measure is needed: without it the model fails"""
    p = host_bauen(str(tmp_path), flags=["-D" + flag])
    erg = [host_lauf(p, seed, 120000) for seed in range(1, 5)]
    assert any(rc == 2 for rc, _ in erg), (was, erg)


def test_host_auftrag_waehrend_des_schrumpfens(tmp_path):
    """the region shrinks while a request is on the way: with the sets of the start of the request the block would be written
    into pages given back"""
    p = host_bauen(str(tmp_path))
    erg = [host_lauf(p, seed, 120000, "0x1000", "alt") for seed in range(1, 5)]
    assert any(rc == 2 and "outside" in t for rc, t in erg), erg


def test_host_verfall_ohne_entwerten(tmp_path):
    """without removing the old entry at a split an outdated block is delivered after the region has shrunk: a data error"""
    p = host_bauen(str(tmp_path), flags=["-DKREGV_SP"])
    stale = 0
    for seed in range(1, 9):
        rc, t = host_lauf(p, seed, 150000, "0x1000", "weiter")
        assert rc == 0, t
        stale += _werte(t)["stale"]
    assert stale > 0


# ---------------------------------------------------------------------------------------------------------------- guest

C7_C = r"""/* plan 71 C7: helper of test_plus_c7.py, built as kc */
#include <stdio.h>
long lseek();
char *sbrk();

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
struct kcs { int k_on, k_npage, k_nset; unsigned k_low, k_top; int k_gen[8]; int k_half, k_bad, k_thr[2]; } kc;
int fk;
long cn[8];
struct { unsigned s, a; } cm[181];
char buf[512];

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
}

look()
{
	kr(ex.kc, (char *)&kc, sizeof kc);
	kr(ex.cnt, (char *)cn, sizeof cn);
}

/* free clicks and holes of coremap */
unsigned
frei(pn)
int *pn;
{
	register i;
	unsigned s;

	kr(ex.cmap, (char *)cm, sizeof cm);
	s = 0;
	for (i = 0; i < 180 && cm[i].s; i++)
		s += cm[i].s;
	*pn = i;
	return (s);
}

state(tag)
char *tag;
{
	int n;
	unsigned f;

	f = frei(&n);
	look();
	printf("state %s on %d pages %d sets %d low %u free %u holes %d", tag, kc.k_on, kc.k_npage, kc.k_nset, kc.k_low, f, n);
	printf(" swout %ld swin %ld reads %ld hits %ld bad %d\n", cn[3], cn[4], cn[5], cn[6], kc.k_bad);
}

blk(u)
{
	char n[12];
	int f;

	sprintf(n, "/dev/rk%d", u);
	if ((f = open(n, 2)) < 0) {
		printf("open %s fails\n", n);
		exit(1);
	}
	return (f);
}

/* read the blocks a .. a+n-1 */
hole(f, a, n)
unsigned a, n;
{
	register unsigned b;

	lseek(f, (long)a * 512, 0);
	for (b = 0; b < n; b++)
		if (read(f, buf, 512) != 512)
			return;
}

schreib(f, a, n, tag)
unsigned a, n, tag;
{
	register unsigned b;
	register k;
	register unsigned *p;

	lseek(f, (long)a * 512, 0);
	for (b = a; b < a + n; b++) {
		p = (unsigned *)buf;
		for (k = 0; k < 256; k++)
			*p++ = (b + tag * 131) * 257 + k;
		write(f, buf, 512);
	}
	sync();
}

falsch(f, a, n, tag)
unsigned a, n, tag;
{
	register unsigned b;
	register k;
	register unsigned *p;
	int bad;

	bad = 0;
	lseek(f, (long)a * 512, 0);
	for (b = a; b < a + n; b++) {
		if (read(f, buf, 512) != 512) {
			bad++;
			continue;
		}
		p = (unsigned *)buf;
		for (k = 0; k < 256; k++)
			if (*p++ != (b + tag * 131) * 257 + k) {
				bad++;
				break;
			}
	}
	return (bad);
}

/* words of new memory that are not zero */
nichtnull(p, n)
register int *p;
register unsigned n;
{
	register bad;

	for (bad = 0; n; n--)
		if (*p++)
			bad++;
	return (bad);
}

/* 1 KB of stack per level; only the levels deep below what was used before the fork are new */
tief(n)
{
	int a[512];
	register bad, i;

	bad = n < 6 ? nichtnull(a, 512) : 0;
	for (i = 0; i < 512; i++)
		a[i] = -1;
	if (n)
		bad += tief(n - 1);
	return (bad);
}

#define	STK	12288	/* words of a child, 24 KB */

kind(rfd, gfd)
{
	register int *p;
	register unsigned i;
	int pid, bad;
	char c;

	pid = getpid();
	p = (int *)sbrk(STK * 2);
	bad = nichtnull(p, STK) != 0;
	bad |= (tief(12) != 0) << 1;
	for (i = 0; i < STK; i++)
		p[i] = pid + i;
	c = '0' + bad;
	write(rfd, &c, 1);
	read(gfd, &c, 1);
	for (i = 0; i < STK; i++)
		if (p[i] != pid + i)
			exit(1);
	exit(0);
}

struct pr {
	char p_stat, p_flag, p_pri, p_time, p_cpu, p_nice;
	int p_sig, p_uid, p_pgrp, p_pid, p_ppid;
	unsigned p_addr, p_size;
};
struct tx { int x_daddr; unsigned x_caddr, x_size; char *x_iptr; char x_count, x_ccount, x_flag; };

/* free clicks + loaded processes + texts in core + region of the cache: all of the memory, constant */
unsigned
summe()
{
	struct pr q;
	struct tx t;
	unsigned n, tab;
	int i, h;

	n = frei(&h);
	look();
	n += kc.k_top - kc.k_low;
	kr(0x23C, (char *)&tab, 2);
	kr(tab + 2, (char *)&tab, 2);
	for (i = 0; i < ex.nproc; i++) {
		kr(tab + i * ex.psize, (char *)&q, sizeof q);
		if (q.p_stat && q.p_stat != 5 && (q.p_flag & 1))
			n += q.p_size;
	}
	for (i = 0; i < ex.ntext; i++) {
		kr(ex.text + i * ex.tsize, (char *)&t, sizeof t);
		if (t.x_iptr && t.x_ccount)
			n += t.x_size;
	}
	return (n);
}

/* 1: the sum is `soll`; a swap on the way may hold memory that is in no table yet, so look again */
gleich(soll)
unsigned soll;
{
	register i;
	unsigned n;

	for (i = 0; i < 4; i++) {
		if ((n = summe()) == soll)
			return (1);
		sleep(1);
	}
	printf("sum %u expected %u\\n", n, soll);
	return (0);
}

/* children of 24 KB, one after the other, until the region has at most `ziel` pages or `max` are there */
druck(ziel, max)
{
	int rfd[2], gfd[2];
	int n, st, gut, unrein, pid, frueh;
	long aus;
	unsigned soll;
	int falsche;
	char c;

	pipe(rfd);
	pipe(gfd);
	soll = summe();
	falsche = 0;
	unrein = frueh = 0;
	look();
	aus = cn[3];
	for (n = 0; n < max; n++) {
		look();
		if (kc.k_npage <= ziel)
			break;
		fflush(stdout);
		if ((pid = fork()) == 0) {
			close(gfd[1]);
			kind(rfd[1], gfd[0]);
		}
		if (pid < 0)
			break;
		read(rfd[0], &c, 1);
		unrein |= c - '0';
		falsche += !gleich(soll);
		look();
		if (kc.k_npage > 28 && cn[3] != aus)
			frueh = 1;		/* somebody went out although the cache had pages */
	}
	look();
	printf("druck children %d pages %d early %d zero %d\n", n, kc.k_npage, frueh, unrein);
	state("full");
	close(gfd[1]);
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	printf("druck good %d of %d\n", gut, n);
	falsche += !gleich(soll);
	printf("sum %u wrong %d\n", soll, falsche);
}

/* a chunk of kb KB of new memory, -> 1 it is not empty; the program ends without it (status 8) */
holen(kb, pp)
int kb;
int **pp;
{
	register int *p;

	p = (int *)sbrk(kb * 1024);
	if (p == (int *)-1)
		exit(8);
	*pp = p;
	return (nichtnull(p, kb * 512) != 0);
}

/* n processes: files on /tmp and /mnt, memory that changes its size; together the cache has to give way */
misch(n, runden)
{
	int i, j, f, st, gut, bad, pid, kb;
	int *p[2];
	char name[32];
	register int *q;
	register unsigned k;

	fflush(stdout);
	for (i = 0; i < n; i++)
		if (fork() == 0) {
			pid = getpid();
			bad = 0;
			sbrk(256 - ((int)sbrk(0) & 255));	/* the break on a click: what is taken and given back is whole clicks */
			for (j = 0; j < runden; j++) {
				kb = 4 + 4 * ((i + j) % 3);	/* 4 .. 12, twice */
				if (holen(kb, &p[0]))
					bad |= 1;
				if (holen(kb, &p[1]))
					bad |= 1;
				q = p[0];
				for (k = 0; k < kb * 1024; k++)
					q[k] = pid + j + k;
				sprintf(name, "%s/m%d.%d", i & 1 ? "/mnt" : "/tmp", i, j & 1);
				if ((f = creat(name, 0666)) < 0)
					exit(2);
				close(f);
				f = open(name, 2);
				schreib(f, 0, 12 + i, j + i * 8);
				if (k = falsch(f, 0, 12 + i, j + i * 8)) {
					printf("misch file %d round %d blocks %d\n", i, j, k);
					fflush(stdout);
					bad |= 2;
				}
				close(f);
				if (j & 1)
					unlink(name);
				for (k = 0; k < kb * 1024; k++)
					if (q[k] != pid + j + k) {
						bad |= 4;
						break;
					}
				sbrk(-kb * 1024);
				sbrk(-kb * 1024);
			}
			exit(bad);
		}
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
		else
			printf("misch status %d\n", st >> 8);
	sync();
	printf("misch good %d of %d\n", gut, n);
}

main(argc, argv)
char **argv;
{
	int a, b, c, f, g, i;
	char *w;

	init();
	w = argv[1];
	a = argc > 2 ? atoi(argv[2]) : 0;
	b = argc > 3 ? atoi(argv[3]) : 0;
	c = argc > 4 ? atoi(argv[4]) : 0;
	if (strcmp(w, "state") == 0)
		state("now");
	else if (strcmp(w, "fill") == 0) {	/* fill unit blocks passes */
		f = blk(a);
		state("before");
		for (i = 0; i < c; i++)
			hole(f, 0, b);
		state("filled");
	} else if (strcmp(w, "druck") == 0)	/* druck pages children */
		druck(a, b);
	else if (strcmp(w, "wieder") == 0) {
		sleep(4);
		f = blk(1);
		hole(f, 0, 608);
		hole(f, 0, 608);
		state("again");
	} else if (strcmp(w, "verfall") == 0) {	/* blocks rewritten after their sets were split, then the region halves */
		f = blk(3);
		g = blk(1);
		kw(ex.kc, 0);			/* a small region again */
		hole(g, 0, 1);
		kw(ex.kc, 1);
		sleep(3);
		schreib(f, 0, 200, 1);
		a = falsch(f, 0, 200, 1);
		state("small");
		hole(g, 0, 608);
		a += falsch(f, 0, 200, 1);
		state("grown");
		schreib(f, 0, 200, 2);
		hole(g, 0, 100);
		a += falsch(f, 0, 200, 2);
		look();
		druck(kc.k_npage / 3, 30);
		state("halved");
		hole(g, 100, 64);
		printf("verfall before %d after %d\n", a, falsch(f, 0, 200, 2));
	} else if (strcmp(w, "quote") == 0) {	/* floppy threshold 1 of 4 */
		kw(ex.kc + 30, 2);
		f = blk(1);
		hole(f, 0, 600);
		state("cold");
		g = blk(3);
		hole(g, 0, 200);		/* new blocks, seen while only the sample is filled */
		state("new");
		hole(g, 0, 200);
		state("twice");
		for (i = 0; i < 16; i++)
			hole(f, 0, 80);
		state("hot");
		hole(f, 0, 80);
		state("last");
	} else if (strcmp(w, "misch") == 0)
		misch(a, b);
	else if (strcmp(w, "off") == 0 || strcmp(w, "on") == 0) {
		kw(ex.kc, w[1] == 'n');
		f = open("/dev/rrk1", 0);
		read(f, buf, 512);		/* the next request of a disk */
		state(w);
	}
	exit(0);
}
"""


def _zustand(text, tag):
    for z in text.splitlines():
        w = z.split()
        if len(w) > 2 and w[0] == "state" and w[1] == tag:
            return {w[i]: int(w[i + 1]) for i in range(2, len(w) - 1, 2)}
    raise AssertionError((tag, text))


@pytest.fixture
def gast_c7(tmp_path, monkeypatch, plus_c2):
    """-> run(commands, var) over CP/A with C7_C as ./kc; var: kernel variant of gastbau.py"""
    import test_plus_em1024_cache as C

    def run(befehle, var=None, programme=()):
        C._need()
        monkeypatch.setattr(C, "KC_C", C7_C)
        kern = C._kernel(tmp_path) if var is None else os.path.join(C.E._kern(tmp_path, var), "mutos_1216")
        return C._lauf(C._arbeit(tmp_path, "c7"), monkeypatch, kern, befehle, programme=programme)
    return run


KCMIN = 28


def _druck_pruefen(aus):
    """start, fill, pressure, again"""
    start, voll, druck, wieder, aus_, an = aus
    s = _zustand(start, "now")
    v = _zustand(voll, "filled")
    assert v["pages"] > 100 and v["pages"] > s["pages"], (start, voll)           # the region grows into free memory
    assert v["free"] + v["pages"] * 16 > 0x0B00, voll                            # nothing is reserved besides it
    m = re.search(r"druck children (\d+) pages (\d+) early (\d+) zero (\d+)", druck)
    assert m, druck
    kinder, seiten, frueh, unrein = (int(x) for x in m.groups())
    assert KCMIN - 2 <= seiten <= KCMIN and frueh == 0 and kinder >= 8, druck                  # down to the floor first; with the floppy swap short it gives way (kcfloor)
    assert re.search(r"(?m)^sum \d+ wrong 0$", druck), druck                      # coremap + processes + texts + region stay the same
    assert unrein == 0, druck                                                    # pages from the cache arrive empty
    assert "druck good %d of %d" % (kinder, kinder) in druck, druck
    w = _zustand(wieder, "again")
    assert w["pages"] > 60 and w["holes"] <= s["holes"] + 1, wieder               # it grows again
    o = _zustand(aus_, "off")
    assert o["on"] == 0 and o["pages"] == 0 and o["free"] >= w["free"] + w["pages"] * 16, aus_     # switched off: all back
    assert _zustand(an, "on")["on"] == 1, an


# druck 27 13: one page below the floor of 28.  A kernel that keeps the floor takes all 13 children (the last one by
# swapping), one without it goes below.
DRUCK = ["./kc state", "./kc fill 1 608 2", "./kc druck 20 13", "./kc wieder", "./kc off", "./kc on"]


@gast
def test_gast_druck(gast_c7):
    aus, log = gast_c7(DRUCK)
    _druck_pruefen(aus)
    m = re.search(r"(?m)^\s*\|mem = (\d+) MUTOS-PLUS", log)
    assert m and int(m.group(1)) == 925696, m       # 226 pages: all of a 1 MB board behind the kernel text (13 pages), none set aside


# ./gr pages [g]: writes an E831 program with `pages` pages of text from the E811 program ./g811 and runs it between two
# states of ./kc.  Own programs, so that ./kc and with it the sizes `druck` is made for stay as they are.
GR_C = r"""/* plan 71 C7b: helper of test_plus_c7.py, an E831 program whose overlays are holes of the file */
#include <stdio.h>
#define	NCODE	8192

char *sbrk();
long lseek();
int hd[24];

kc()
{
	int st;

	if (fork() == 0) {
		execl("kc", "kc", "state", 0);
		exit(9);
	}
	wait(&st);
}

main(argc, argv)
char **argv;
{
	register char *code;
	int f, g, i, n, ts, ds, tp, rest, st, pid, pages;

	pages = atoi(argv[1]);
	code = sbrk(NCODE);
	if ((f = open("g811", 0)) < 0 || read(f, (char *)hd, 16) != 16 || hd[0] != 0xE811) {
		printf("no g811\n");
		exit(1);
	}
	ts = hd[1];
	ds = hd[2];
	tp = ((unsigned)ts + 4095) >> 12;
	if ((unsigned)ts + ds > NCODE || read(f, code, ts + ds) != ts + ds) {
		printf("g811 too large\n");
		exit(1);
	}
	close(f);
	hd[0] = 0xE831;
	hd[1] = tp << 12;
	rest = pages - tp;
	for (i = 9; i < 24; i++) {	/* longest overlay in hd[8], then the lengths */
		n = rest < 16 - tp ? rest : 16 - tp;
		rest -= n;
		hd[i] = n << 12;
		if ((unsigned)hd[i] > (unsigned)hd[8])
			hd[8] = hd[i];
	}
	g = creat("big", 0755);
	write(g, (char *)hd, 48);
	write(g, code, ts);
	lseek(g, 48L + pages * 4096L, 0);
	write(g, code + ts, ds);
	for (i = 0; i < 16; i++)
		code[i] = 0;
	write(g, code, 16);
	close(g);
	sync();
	kc();
	if ((pid = fork()) == 0) {
		execl("big", "big", argc > 2 ? argv[2] : "s", 0);
		exit(9);
	}
	while (wait(&st) != pid)
		;
	printf("gross %d left %d status %d signal %d\n", pages, rest, st >> 8, st & 0177);
	fflush(stdout);
	kc();
}
"""

# the root of that program: with g it takes 56 KB more data, writes and checks them; ends with status 7
G811_C = r"""/* plan 71 C7b: helper of test_plus_c7.py, root of the overlay program of ./gr */
char *sbrk();

main(argc, argv)
char **argv;
{
	register char *p;
	register unsigned i;

	if (argc > 1 && argv[1][0] == 'g') {
		p = sbrk(28672);
		if ((int)p == -1 || (int)sbrk(28672) == -1)
			exit(2);
		for (i = 0; i < 56; i++)
			p[i << 10] = i + 1;
		for (i = 0; i < 56; i++)
			if (p[i << 10] != i + 1)
				exit(3);
	}
	exit(7);
}
"""


@pytest.fixture(scope="module")
def gross(tmp_path_factory):
    """the programs ./g811 (E811, linked with the ld of mutos-plus) and ./gr -> `programme` of the guest run"""
    import test_plus_overlay_ld as OV
    from kernbau import uebersetzen
    dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(), "b/g.c": G811_C, "b/gr.c": GR_C}
    bef = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1", "cc -O -c g.c >/tmp/cc.log 2>&1",
           "/tmp/ldn -u _etext %s -i -o /tmp/g811 g.o -lc" % OV.LINK, "cc -s -o /tmp/gr gr.c >/tmp/gr.log 2>&1"]
    d = tmp_path_factory.mktemp("gross")
    erg = uebersetzen(str(d / "bau"), dateien, bef, ["g811", "gr"], frist=20_000_000_000)
    for n in ("g811", "gr"):
        assert erg[n] is not None, n
        (d / n).write_bytes(erg[n])
    return tuple((n, str(d / n)) for n in ("g811", "gr"))


# 1 MB: 227 pages, floor 28, the other processes about 22.  The three texts are more than half of memory, so the floor gives
# way.  176 pages: grown to 60 KB of data the program fits beside an empty cache, not beside the floor.  192 pages stay
# below 227 - 28, 210 pages do not.
GROSS = ["./kc fill 1 608 2", "./gr 176 g", "./kc fill 1 608 2", "./gr 192", "./kc fill 1 608 2", "./gr 210"]


def _gross_pruefen(aus):
    for k, seiten in ((1, 176), (3, 192), (5, 210)):
        assert _zustand(aus[k - 1], "filled")["pages"] > 100, aus[k - 1]
        assert _zustand(aus[k], "now")["pages"] >= 28, aus[k]                 # the region holds its floor or more
        assert "gross %d left 0 status 7 signal 0" % seiten in aus[k], aus[k]    # loaded and run, neither ENOMEM nor stuck


@gast
def test_gast_gross(gast_c7, gross):
    aus, log = gast_c7(GROSS, programme=gross)
    _gross_pruefen(aus)
    assert "panic" not in log


@gast
def test_gast_gross_gegenprobe(gast_c7, gross):
    """control: a floor that never gives way (not to a large text, not to a full swap, not to a stuck sched())"""
    with pytest.raises(AssertionError):
        _gross_pruefen(gast_c7(GROSS, var="kcfirm", programme=gross)[0])


# ---------------------------------------------------------------------------------- swap full and memory full (plan 71 C7b)

# ./vs g|s|f: children of 24 KB wait in read(), one after the other, until the first is on the swap device.  Then, through
# /dev/kmem, the free piece of swapmap and the free core are taken away: swap and memory are full, only the cache is left
# (at its floor).  One step follows that needs more of it than the floor leaves: growth of a child in core (g), the child
# that is out has to come in (s), fork (f: 40 blocks of swap stay free, enough for the copy of the small parent).  w: growth
# with nobody on the swap device (the spawning stops at the floor): sched() is never stuck, only the swap rule can help.
VS_C = r"""/* plan 71 C7b: helper of test_plus_c7.py, swap and memory full */
#include <stdio.h>
long lseek();
char *sbrk();

#define	NK	40
#define	HALB	24576	/* bytes */
#define	MEHR	16384	/* bytes of the growth in g */

struct pr {
	char p_stat, p_flag, p_pri, p_time, p_cpu, p_nice;
	int p_sig, p_uid, p_pgrp, p_pid, p_ppid;
	unsigned p_addr, p_size;
};
struct mp { unsigned s, a; };
int ex[15];		/* export table: [3] nproc, [9] size of a proc entry, [10] coremap, [14] the cache */
int fk, n, kind[NK];
int fd[2], tor[2];	/* tor: the children wait in read(), nobody writes; pause() sleeps on &u, which all processes share */
int heraus, wachs;

kr(a, b, l)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	read(fk, b, l);
}

kw(a, b, l)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	write(fk, b, l);
}

/* pages of the cache */
seiten()
{
	int k[2];

	kr((unsigned)ex[14], (char *)k, 4);
	return (k[1]);
}

/* the first child that is out (p_stat set, SLOAD clear) -> its number, -1: none; *zahl: how many are */
draussen(zahl)
int *zahl;
{
	struct pr q;
	unsigned w, tab;
	int i, j, erster;

	kr(0x23C, (char *)&w, 2);
	kr(w + 2, (char *)&tab, 2);
	erster = -1;
	*zahl = 0;
	for (i = 0; i < ex[3]; i++) {
		kr(tab + i * ex[9], (char *)&q, sizeof q);
		if (q.p_stat == 0 || q.p_stat == 5 || (q.p_flag & 1))
			continue;
		for (j = 0; j <= n && j < NK; j++)
			if (kind[j] == q.p_pid) {
				(*zahl)++;
				if (erster < 0)
					erster = j;
			}
	}
	return (erster);
}

/* free clicks of coremap */
unsigned
frei()
{
	struct mp m[181];
	unsigned s;
	int i;

	kr((unsigned)ex[10], (char *)m, sizeof m);
	s = 0;
	for (i = 0; i < 180 && m[i].s; i++)
		s += m[i].s;
	return (s);
}

/* free clicks, the largest free piece and the size of the child that is out */
aus_info(e)
{
	struct mp m[181];
	struct pr q;
	unsigned w, tab, s, g, a;
	int i;

	kr((unsigned)ex[10], (char *)m, sizeof m);
	s = g = 0;
	for (i = 0; i < 180 && m[i].s; i++) {
		s += m[i].s;
		if (m[i].s > g)
			g = m[i].s;
	}
	kr(0x23C, (char *)&w, 2);
	kr(w + 2, (char *)&tab, 2);
	a = 0;
	for (i = 0; e >= 0 && i < ex[3]; i++) {
		kr(tab + i * ex[9], (char *)&q, sizeof q);
		if (q.p_stat && q.p_pid == kind[e])
			a = q.p_size;
	}
	printf("vs free %u largest %u out size %u\n", s, g, a);
}

/* wait until nobody is on the way: no process out that wants to run, none being swapped out */
ruhig()
{
	struct pr q;
	unsigned w, tab;
	int i, k, los;

	for (k = 0; k < 40; k++) {
		kr(0x23C, (char *)&w, 2);
		kr(w + 2, (char *)&tab, 2);
		los = 0;
		for (i = 1; i < ex[3]; i++) {
			kr(tab + i * ex[9], (char *)&q, sizeof q);
			if (q.p_stat && q.p_stat != 5 && (q.p_flag & 1) == 0 && (q.p_stat == 3 || (q.p_flag & 4)))
				los = 1;
		}
		if (los == 0)
			return;
		sleep(1);
	}
	printf("vs not quiet\n");
}

hsig()
{
	heraus = 1;
}

wsig()
{
	wachs = 1;
}

melde(c)
char c;
{
	write(fd[1], &c, 1);
}

arbeit()
{
	register int *p, *q;
	register unsigned i;
	int pid;
	char c;

	signal(1, hsig);
	signal(15, wsig);
	pid = getpid();
	p = (int *)sbrk(HALB);
	if ((int)p == -1) {
		melde('F');
		exit(8);
	}
	for (i = 0; i < HALB / 2; i++)
		p[i] = pid + i;
	melde('k');
	for (;;) {
		while (heraus == 0 && wachs == 0)
			read(tor[0], &c, 1);
		if (wachs) {
			wachs = 0;
			q = (int *)sbrk(MEHR);
			if ((int)q == -1)
				melde('n');
			else {
				for (i = 0; i < MEHR / 2; i++)
					q[i] = i;
				melde('j');
			}
			continue;
		}
		for (i = 0; i < HALB / 2; i++)
			if (p[i] != pid + i)
				exit(1);
		exit(0);
	}
}

/* wait for child pid -> its status word; the others that die on the way are reported */
warte(pid)
{
	int p, st;

	while ((p = wait(&st)) != pid && p != -1)
		printf("vs early %d status %d signal %d\n", p, st >> 8, st & 0177);
	return (p == -1 ? -1 : st);
}

main(argc, argv)
char **argv;
{
	int i, pid, aus, erster, st, gut, was;
	unsigned w, tab, smap;
	struct mp alt[8], voll[8];
	int j;
	char c;

	was = argv[1][0];
	fk = open("/dev/kmem", 2);
	kr(0x23C, (char *)&w, 2);
	kr(w + 2 + 22 * 2, (char *)&tab, 2);
	kr(tab, (char *)ex, sizeof ex);
	smap = ex[10] + 181 * 4;		/* swapmap lies behind coremap (CMAPSIZ 180) */
	pipe(fd);
	pipe(tor);
	aus = 0;
	erster = -1;
	for (n = 0; n < NK && aus == 0 && !(was == 'w' && seiten() <= 29); n++) {
		if ((pid = fork()) == 0)
			arbeit();
		if (pid < 0)
			break;
		kind[n] = pid;
		read(fd[0], &c, 1);
		if (c != 'k')
			break;
		sleep(1);
		erster = draussen(&aus);
	}
	sleep(3);
	n--;
	erster = draussen(&aus);
	n++;
	kr(smap, (char *)alt, sizeof alt);
	for (j = 0, i = 0; i < 8; i++) {	/* j: the largest free piece of swap */
		if (alt[i].s == 0)
			break;
		if (alt[i].s > alt[j].s)
			j = i;
	}
	printf("vs children %d out %d pages %d swap holes %d largest %u at %u\n", n, aus, seiten(), i, alt[j].s, alt[j].a);
	ruhig();
	erster = draussen(&aus);	/* a child that is out and sleeps */
	printf("vs quiet out %d child %d pages %d\n", aus, erster, seiten());
	aus_info(erster);
	fflush(stdout);
	if ((was == 'w' ? aus != 0 : aus == 0) || i == 8 || alt[j].s > 244 || (was == 'f' && alt[j].s < 40)) {
		printf("vs setup wrong\n");
		exit(1);
	}
	for (i = 0; i < 8; i++)
		voll[i].s = voll[i].a = 0;
	if (was == 'f') {
		voll[0].s = 40;
		voll[0].a = alt[j].a;
	}
	kw(smap, (char *)voll, sizeof voll);
	voll[0].s = voll[0].a = 0;		/* and the free core: lost until the next boot */
	kw((unsigned)ex[10], (char *)voll, 4);
	if (was == 'g' || was == 'w') {	/* a child in core grows by 16 KB */
		i = erster == n - 1 ? n - 2 : n - 1;
		kill(kind[i], 15);
		c = '?';
		read(fd[0], &c, 1);
		printf("vs grow %c pages %d\n", c, seiten());
	} else if (was == 's') {		/* the child that is out has to come in */
		kill(kind[erster], 1);
		st = warte(kind[erster]);
		printf("vs in status %d signal %d pages %d\n", st >> 8, st & 0177, seiten());
		kind[erster] = 0;
	} else {
		if ((pid = fork()) == 0)
			exit(5);
		st = pid < 0 ? -1 : warte(pid);
		printf("vs fork %d status %d pages %d\n", pid > 0, st >> 8, seiten());
	}
	kw(smap, (char *)alt, sizeof alt);
	fflush(stdout);
	gut = 0;
	for (i = 0; i < n; i++)
		if (kind[i]) {
			kill(kind[i], 1);
			if (warte(kind[i]) == 0)
				gut++;
		}
	printf("vs good %d\n", gut);
}
"""


@pytest.fixture(scope="module")
def voll(tmp_path_factory):
    """the program ./vs -> `programme` of the guest run"""
    from kernbau import uebersetzen
    d = tmp_path_factory.mktemp("voll")
    erg = uebersetzen(str(d / "bau"), {"b/vs.c": VS_C}, ["cd /b && cc -s -o /tmp/vs vs.c >/tmp/vs.log 2>&1"], ["vs"],
                      frist=20_000_000_000)
    assert erg["vs"] is not None
    (d / "vs").write_bytes(erg["vs"])
    return (("vs", str(d / "vs")),)


VOLL = {"g": r"vs grow j ", "w": r"vs grow j ", "s": r"vs in status 0 signal 0 ", "f": r"vs fork 1 status 5 "}


def _voll_pruefen(aus, was):
    t = aus[1]
    m = re.search(r"vs children (\d+) out (\d+) pages (\d+) ", t)
    assert m, t
    kinder, draussen, seiten = map(int, m.groups())
    assert seiten >= 1 and "vs setup" not in t and "not quiet" not in t, t                  # memory and swap full
    assert re.search(r"vs quiet out 0 " if was == "w" else r"vs quiet out [1-3] child \d+ ", t) and (draussen == 0) == (was == "w"), t                    # memory full, an image on the swap
    assert re.search(VOLL[was], t), t                                                   # the step worked
    assert "vs early" not in t and "vs good %d\n" % (kinder - (was == "s")) in t, t      # nobody killed, the memory intact


def _voll_lauf(gast_c7, voll, was, var=None):
    aus, log = gast_c7(["./kc fill 1 400 2", "./vs " + was], programme=voll, var=var)
    assert "panic" not in log and "out of swap" not in log
    _voll_pruefen(aus, was)


@gast
@pytest.mark.parametrize("was", sorted(VOLL))
def test_gast_voll(gast_c7, voll, was):
    _voll_lauf(gast_c7, voll, was)


@gast
@pytest.mark.parametrize("var,was", [("kcswfr", "w"), ("kcbare", "g"), ("kcbare", "s")])
def test_gast_voll_gegenprobe(gast_c7, voll, var, was):
    """controls: the floor holds with swap full (kcswfr, w); and sched() does not lift it either (kcbare)"""
    with pytest.raises(AssertionError):
        _voll_lauf(gast_c7, voll, was, var=var)


@gast
def test_gast_voll_sched(gast_c7, voll):
    """sched() alone brings the child in: without the swap rule of kcfloor() it lifts the floor itself"""
    _voll_lauf(gast_c7, voll, "s", var="kcswfr")


def _verfall_pruefen(aus):
    t = aus[0]
    a, b, c = (_zustand(t, x)["pages"] for x in ("small", "grown", "halved"))
    assert 10 < a < 100 and b > a + 40 and 0 < c < b // 2, t                           # grown, then shrunk in part
    assert "verfall before 0 after 0" in t, t


@gast
def test_gast_verfall(gast_c7):
    aus, _ = gast_c7(["./kc verfall"])
    _verfall_pruefen(aus)


def _quote_pruefen(aus):
    t = aus[0]
    k, n, z, h, l = (_zustand(t, x) for x in ("cold", "new", "twice", "hot", "last"))
    assert k["bad"] & 1, t                                                       # nothing hits: only the sample is filled
    assert (z["hits"] - n["hits"]) * 2 < z["reads"] - n["reads"], t             # the new blocks were not all kept
    assert h["bad"] & 1 == 0, t                                                  # the sample hits again: all sets are filled
    assert (l["hits"] - h["hits"]) * 4 >= (l["reads"] - h["reads"]) * 3, t


@gast
def test_gast_quote(gast_c7):
    aus, _ = gast_c7(["./kc quote"])
    _quote_pruefen(aus)


@gast
def test_gast_misch(gast_c7):
    """files and memory at the same time, more than the machine has: data right, file system clean, memory whole again"""
    import test_plus_em1024_cache as C
    fsck = str(pfade.ort("userspace", "ergaenzung", "fsck", "fertig", "fsck.bin"))
    aus, log = gast_c7(["./fsck -y /dev/rrk3", "./kc state", "/etc/mount /dev/rk3 /mnt", "./kc misch 10 5", "./kc state",
                        "sync;/etc/umount /dev/rk3;sync", "./fsck -n /dev/rrk3", "./fsck -n /dev/rrk0", "./kc off"],
                       programme=(("fsck", fsck),))
    assert "misch good 10 of 10" in aus[3], aus[3]
    v, n = _zustand(aus[1], "now"), _zustand(aus[4], "now")
    assert n["pages"] < v["pages"], (aus[1], aus[4])                             # the cache gave memory away
    C._fsck_sauber(aus[6])
    C._fsck_sauber(aus[7])
    o = _zustand(aus[8], "off")
    assert o["holes"] <= v["holes"] + 1, (aus[1], aus[8])                        # coremap is in one piece again
    assert "panic" not in log


@gast
@pytest.mark.parametrize("var,befehle,pruefen", [("kcshrk", DRUCK, _druck_pruefen), ("kcsplit", ["./kc verfall"], _verfall_pruefen),
                                                 ("kcrule", ["./kc quote"], _quote_pruefen), ("kcnoclr", DRUCK, _druck_pruefen),
                                                 ("kcmin", DRUCK, _druck_pruefen), ("kclost", DRUCK, _druck_pruefen)])
def test_gast_gegenprobe(var, befehle, pruefen, gast_c7):
    """every measure is needed: the kernel without it fails"""
    with pytest.raises(AssertionError):
        aus, _ = gast_c7(befehle, var=var)
        pruefen(aus)
