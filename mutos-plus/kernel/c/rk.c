/* rk.c -- devices behind the mailbox and /dev/mem (kernel mutos_1216, 69CE..6D44): mmread, mmwrite (cdevsw[2]),
 * rkopen, rkclose, rkstrategy, rkstart, rkintr, rkread, rkwrite (major 4, disk replacement through the mailbox D532 to the U880 side),
 * syopen, syread, sywrite, syioctl (/dev/tty).
 *
 * Origin:   partial
 * Source:   syopen, syread, sywrite, syioctl: UNIX V7 usr/sys/dev/sys.c (V7 text; V7 calls the last one sysioctl, MUTOS syioctl).
 *           mmread, mmwrite: UNIX V7 usr/sys/dev/mem.c in Z8001 form (user segment selection through usrseg instead of the PDP-11
 *           registers UISA/UISD; the V7 text is kept as a comment).  rkstrategy, rkintr, rkread, rkwrite: skeleton of V7
 *           usr/sys/dev/rk.c (queue handling, physio calls) with a different hardware access (mailbox instead of RK11 registers);
 *           rkopen, rkclose, rkstart: MUTOS own (no counterpart).  System III PDP-11 uts/pdp11/io/rk.c and sys.c: same skeleton as V7,
 *           no System III feature present.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): syread, sywrite, syioctl 100% against V7 sys.c, syopen 79%;
 *           mmread 45%, mmwrite 41% (mem.c); rkstrategy 42%, rkintr 24% (rk.c), rkread, rkwrite 100%; rkstart 15%, rkopen 31% (noise);
 *           file similarity 51% (V7 sys.c; ref-in-mut 90%).
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/rk.md.
 * Deviations: see the comments before each function; the mailbox protocol and rkstart are own.
 *           mutos-plus: with -DPLUSCFG the block limit is per unit (rkblks, kernel/h/m8kc.h, doc/plus/abweichungen.md K6.1)
 *           and swapcfg() moves the swap area for a type 2 or 3 root (K6.5, K9.2) or takes a root on the hard disk (plan 51 P5).
 *
 * Data: rktab 8E82 (layout as devtab, behind it: flag "command active" 8E8E, error counter 8E98), mailbox D532 (layout below),
 * rrkbuf CE94 (buffer for physio), usrseg 8DC0, cdevsw 8796.
 * Mailbox (design 39 sect. 11): +0 command, +1 unit, +2 direction (0 = read, 1 = write), +3 status (1 = ok, C8 = unit missing),
 * +4 segment, +6 address, +8 count, +A block number (long); rkstart starts it through mapalloc(mp, 0) (5CAE). */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "inode.h"
#include "proc.h"
#include "buf.h"
#include "conf.h"
#include "mbx.h"
#ifdef EM1024
#include "map.h"
#include "text.h"
#endif

struct rkt {
	char		rk_active;
	char		rk_errcnt;
	struct buf	*rk_forw;
	struct buf	*rk_back;
	struct buf	*rk_actf;
	struct buf	*rk_actl;
	int		rk_x;
	int		rk_busy;	/* 8E8E */
	int		rk_y[4];
	unsigned	rk_errs;	/* 8E98 */
};
extern struct rkt rktab;
extern struct buf rrkbuf;
extern int usrseg;
#ifdef PLUSCFG
extern struct rkmbx rkmbox;			/* plan 61 M0b: absolute symbol of kernel/plus/abs.s (was the literal D532) */
#define MBX	(&rkmbox)
#else
#define MBX	((struct rkmbx *)0xD532)
#endif
#ifdef PLUSCFG
extern char rkmnt[8];			/* plan 57 F4: block device opens (mount, root) per unit, kept by rkopen/rkclose */
#endif

/*
 *	Memory special file
 *	minor device 0 is physical memory
 *	minor device 1 is kernel memory
 *	minor device 2 is EOF/RATHOLE
 *
 * MUTOS: V7 programs the PDP-11 segment registers (UISA->r[0] = bn and so on);
 * here usrseg selects the Z8001 segment for the user byte access: bn = offset >> 16
 * is the segment number, on = offset & 0xFFFF the offset (minor 1: segment 0).
 * V7 text of the access:
 *	bn = u.u_offset >> 6;
 *	on = u.u_offset & 077;
 *	a = UISA->r[0];
 *	d = UISD->r[0];
 *	spl7();
 *	UISA->r[0] = bn;
 *	UISD->r[0] = 077406;
 *	if(minor(dev) == 1)
 *		UISA->r[0] = (ka6-6)->r[(bn>>7)&07] + (bn & 0177);
 *	if ((c = fuibyte((caddr_t)on)) < 0)
 *		u.u_error = ENXIO;
 *	UISA->r[0] = a;
 *	UISD->r[0] = d;
 *	spl0();
 */
#ifdef EM1024
/*
 * plan 68 M1: a byte of physical memory (/dev/mem) through the copy window, segment 3.  The pages of the kernel text at
 * the start of block 1 are not reachable; segments from memseg on do not exist.  Called at spl7 (the window must stay until the access
 * is done).
 */
extern char etext[];
extern int memseg;		/* plan 71 C4: 64 KB segments of physical memory (machdep.c) */

/* is the byte (bn, on) of physical memory readable through /dev/mem? */
physok(bn, on)
unsigned bn, on;
{
	if (bn == 1)
		return ((on >> 12) >= (((unsigned)etext + 0x0FFF) >> 12));
	return (bn < memseg);
}

physrd(bn, on)
unsigned bn, on;
{
	register c;

	if (physok(bn, on) == 0)
		return (-1);
	memwin(MAPW(bn << 4 | on >> 12, 3));
	usrseg = 0x0300;
	c = fubyte(on & 0x0FFF);
	memwin(0);
	return (c);
}

physwr(bn, on, c)
unsigned bn, on;
{
	register r;

	if (physok(bn, on) == 0)
		return (-1);
	memwin(MAPW(bn << 4 | on >> 12, 3));
	usrseg = 0x0300;
	r = subyte(on & 0x0FFF, c);
	memwin(0);
	return (r);
}
#endif

/* KERNEL 69CE */
mmread(dev)
dev_t dev;
{
	register c, bn, on;
	int a, d;

	if (minor(dev) == 2)
		return;
	do {
		bn = u.u_offset >> 16;
		on = u.u_offset;
		a = usrseg;
		spl7();
#ifdef EM1024
		if (minor(dev) == 1) {
			usrseg = 0;	/* kernel memory: segment 0 as the kernel sees it */
			c = fubyte(on);
		} else
			c = physrd(bn, on);
#else
		usrseg = bn << 8;
		if (minor(dev) == 1)
			usrseg = 0;
		c = fubyte(on);
#endif
		if (c < 0)
			u.u_error = ENXIO;
		usrseg = a;
		spl0();
	} while (u.u_error == 0 && passc(c) >= 0);
}

/* KERNEL 6A52 */
mmwrite(dev)
dev_t dev;
{
	register c, bn, on;
	int a, d;

	if (minor(dev) == 2) {
		u.u_count = 0;
		return;
	}
	for (;;) {
		bn = u.u_offset >> 16;
		on = u.u_offset;
		c = cpass();
		if (c < 0)
			return;
		if (u.u_error)
			return;
		a = usrseg;
		spl7();
#ifdef EM1024
		if (minor(dev) == 1) {
			usrseg = 0;
			if (subyte(on, c) < 0)
				u.u_error = ENXIO;
		} else if (physwr(bn, on, c) < 0)
			u.u_error = ENXIO;
#else
		usrseg = bn << 8;
		if (minor(dev) == 1)
			usrseg = 0;
		if (subyte(on, c) < 0)
			u.u_error = ENXIO;
#endif
		usrseg = a;
		spl0();
	}
}

/*
 * MUTOS: no V7 counterpart (V7 rk.c has no open; the driver is entered
 * through rkstrategy).  Four units.
 */
/* KERNEL 6ADA */
rkopen(dev)
dev_t dev;
{
	int d, x;
#ifdef PLUSCFG
	unsigned rkblks();
#endif

	d = minor(dev);
#ifdef PLUSCFG
	if (d >= 8 || (d >= 4 && rkblks(d) == 0))	/* plan 51: 4..7 only with a table entry */
		u.u_error = ENXIO;
	else {
		if (major(dev) == 4)
			rkmnt[d]++;
#ifdef EM1024
#ifndef KREGV_MW
		kcgone(d);	/* plan 71 C5: the floppy may have been changed */
#endif
#endif
	}
#else
	if (d >= 4)
		u.u_error = ENXIO;
#endif
}

/* MUTOS: empty */
/* KERNEL 6AFE */
rkclose(dev)
dev_t dev;
{
	register i;
#ifdef PLUSCFG
	if (major(dev) == 4 && rkmnt[minor(dev) & 7] != 0)
		rkmnt[minor(dev) & 7]--;
#endif
#ifdef EM1024
#ifndef KREGV_MW
	kcgone(minor(dev));
#endif
#endif
}

/*
 * mutos-plus (plan 54a 2.2), only with -DPLUSCFG (kernel/plus/mk1): block limit
 * per unit from the table that M8KBOOT leaves at EB80.  Without PLUSCFG the code
 * of this file is the original one (round trip tools/herkunft/rundlauf.sh).
 */
#ifdef PLUSCFG
#include "m8kc.h"

/* The marker of the loader is the identification string at 023EH in low.s (plan 54c K9.3, kernel/h/m8kc.h M8KID). */

/* block limit of a unit from the table; without a valid entry: 0x260 for the floppy units 0..3, 0 for 4..7 */
unsigned
rkblks(unit)
int unit;
{
	register struct m8kc *p;

	p = M8KC;
	if (p->mc_mag[0] == 'M' && p->mc_mag[1] == '8' && p->mc_mag[2] == 'K' && p->mc_mag[3] == 'C'
	    && p->mc_ver == 1 && unit >= 0 && unit < p->mc_n && unit < 8
	    && p->mc_u[unit].mu_blks != 0 && p->mc_u[unit].mu_blks <= 0x3FFF)
		return (p->mc_u[unit].mu_blks);
	return (unit < 4 ? 0x260 : 0);
}

/*
 * Plans 54a 7 and 54c K9.2: the swap area lies on the root disk behind the file system, at a fixed place per disk type
 * (disk type m8kc.h mu_fmt: 1 = 26x128, 2 = 8x512 single sided, 3 = WEGA 9x512):
 * type 1 250/244 (conf.c), type 2 (608 blocks) 352/256, type 3 (1440 blocks) 1026/414.
 * Plan 51 P5: a root on the hard disk.  The loader puts the root unit (4..7, patch block byte 60) into the high byte of mc_res;
 * with a valid table entry of type 4 (16000 blocks) rootdev, swapdev and pipedev become that unit and the swap area is
 * blocks 13952..15999.  All three are first used after startup() (iinit, sched, pipe).
 * Called by startup() BEFORE swapmap and swplo are used.  rkblks() returns 1440 only for a valid table, and 608 is its
 * default, so the type is taken from the table only when it is valid (magic and version); otherwise swplo/nswap of
 * conf.c stay (UDOS boot).
 */
swapcfg()
{
	register int unit;
	register struct m8kc *p;

	p = M8KC;
	if (p->mc_mag[0] != 'M' || p->mc_ver != 1)
		return;
	unit = (p->mc_res >> 8) & 0377;		/* root unit of the loader, 0 = as compiled */
	if (unit >= 4 && unit < p->mc_n && p->mc_u[unit].mu_fmt == 4 && rkblks(unit) == 16000) {
		rootdev = swapdev = pipedev = makedev(major(rootdev), unit);
		swplo = 13952L;
		nswap = 2048;
		return;
	}
	unit = minor(rootdev);
	if (swapdev != rootdev || unit >= p->mc_n || unit >= 4)
		return;
	if (p->mc_u[unit].mu_fmt == 3 && rkblks(unit) == 1440) {
		swplo = 1026L;
		nswap = 414;
	} else if (p->mc_u[unit].mu_fmt == 2 && rkblks(unit) == 608) {
		swplo = 352L;
		nswap = 256;
	}
}
/*
 * Plan 57 F4: format a track.  ioctl(fd, RKFMTIOC, buf) on /dev/rrkN (buf = a 512 byte buffer of the data segment, buf[0] = the track number trk, 0..255) becomes a raw write of 512 bytes at block
 * RKFMT + trk.  rkstrategy lets such a write pass the media limit (rkfmt) only for a unit that is neither mounted nor the root
 * (rkmnt counts the opens of the block device: mount, iinit); rkstart passes it on with direction 2 and the track number as block number,
 * and the U880 side (mutoscpa) formats track trk of the unit's disk type.  Nothing is transferred (the 512 bytes only satisfy physio).
 */
rkfmt(bp)
register struct buf *bp;
{
	if (bp->b_blkno < RKFMT || bp->b_blkno >= RKFMT + 256 || (bp->b_flags & B_READ)
	    || minor(bp->b_dev) >= 4 || rkmnt[minor(bp->b_dev) & 7] != 0)	/* no formatting of a hard disk */
		return (0);
	return (1);
}

rkioctl(dev, cmd, addr, flag)
dev_t dev;
caddr_t addr;
{
	register t;

	if (cmd != RKFMTIOC || (t = fuword(addr)) < 0) {
		u.u_error = ENXIO;
		return;
	}
	u.u_offset = ((long)RKFMT + t) << 9;
	u.u_base = addr;
	u.u_count = 512;		/* physio takes whole blocks only */
	u.u_segflg = 0;
	rkwrite(dev);
}
#define RKLIMIT(dev)	((long)rkblks(minor(dev)))
#else
#define RKLIMIT(dev)	0x260L
#endif

#ifdef EM1024
/*
 * Plan 71 C5/C7: a second cache below the V7 buffer cache, in pages of the extended memory (write through).  Only the
 * buffers of the pool go through it; swap and raw I/O do not.
 *
 * The region (C7) is what the processes do not need, but not less than KCMIN pages once it has them (C7b): one
 * piece at the top of memory, kc_low .. kc_top, only its lower end moves, so coremap stays whole (processes are
 * placed first fit from below)..  It grows by a page at a time, on demand, when the memory below it is free, and
 * gives pages back at once when malloc()/mallocat() of coremap would fail without them (kcroom(), kcat()); write
 * through, so nothing has to be written then..  They never take it below KCMIN pages (C7b): measured on 1 MB with 12
 * cc, an empty cache costs more (reads) than the processes swapped out for those pages..  The floor holds only while
 * processes can go to swap instead (kcfloor()).
 * Layout: groups from the top downwards, one directory page and 64 data pages behind it (below it); one data page is one
 * set of 8 blocks, the directory has 64 B per set: 8 words block number, 8 words key (0 = empty, else 8000h | unit << 12 |
 * generation of the unit), 1 word round robin.
 * The set of a block is chosen by linear hashing (kc_half = largest power of two <= kc_nset): a new set takes its blocks
 * from one set only (they are moved, the old entry is removed - else it would be found again after shrinking), a removed
 * set loses only its own.
 * A set of the sample (every 8th) is always filled; when its hit rate over a window is below the threshold of the kind of
 * disk (kc_thr: bad when hits << thr < lookups, 0 = never), only the sample sets take new blocks.
 *
 * All access runs at spl5 or in rkintr.  Growing and shrinking only at process level; kcdone() computes the set anew, so a
 * request on the way while the region changed never writes into pages given back.  A floppy change cannot be detected:
 * every open and close of a unit (block and raw device, mount and umount come this way) starts a new generation, except
 * for the root unit; raw writes drop their blocks.  Switched off (kc_on = 0) nothing is found or stored, and the region goes
 * back to coremap with the next request of a disk.
 */
extern int maxmem;

#define	KCWAY	8
#define	KCGEN	0x0FFF
#define	KCKEY(u)	(0x8000 | ((u) << 12) | kccf.kc_gen[u])
#define	KCSAMPLE	7		/* sets with (number & KCSAMPLE) == 0 are the sample */
#define	KCWIN	32		/* lookups in sample sets per judgement */
#define	KCHOLD	2		/* seconds without growth after pages were given back */

struct kcst {
	int	kc_on;
	int	kc_npage;	/* pages of the region */
	int	kc_nset;	/* sets = data pages */
	unsigned kc_low;	/* click of the lowest page of the region */
	unsigned kc_top;	/* click behind it */
	int	kc_gen[8];
	int	kc_half;	/* largest power of two <= kc_nset */
	int	kc_bad;		/* bit 0 floppy, bit 1 hard disk: only the sample sets take new blocks */
	int	kc_thr[2];	/* threshold of floppy and hard disk */
};
struct kcst kccf = { 0 };
char	kcalias[8] = { 0, 1, 2, 3, 4, 5, 6, 7 };	/* units on the same CP/A drive share the number */
int	kcsgen = 0;		/* generation of the unit of the request on the way */
unsigned kcdc = 0, kcdo = 0, kcdp = 0, kcsno = 0;	/* kcset(): directory click and offset, data page, set number */
int	kcndir = 0;		/* directory pages */
int	kchd = 0;		/* units that are hard disks */
int	kcwant = 0;		/* a set was full: grow */
char	kclifted = 0;		/* sched() is stuck: no floor until every process is in core again (C7b) */
long	kctime = 0;		/* when pages were given back */
int	kclook[2] = { 0, 0 }, kchits[2] = { 0, 0 };	/* sample of floppy and hard disk */

/* startup(): the region is empty and lies below click `top`, the end of the memory */
kcinit(top)
unsigned top;
{
	register i;
	int j;
	register struct m8kc *p;

	kccf.kc_top = kccf.kc_low = top;
	kccf.kc_thr[0] = KCTHRF;
	kccf.kc_thr[1] = KCTHRH;
	p = M8KC;
	if (p->mc_mag[0] == 'M' && p->mc_ver == 1) {
		for (i = 0; i < 8 && i < p->mc_n; i++)
			if (p->mc_u[i].mu_fmt == 4)
				kchd |= 1 << i;
		for (i = 5; i < 8 && i < p->mc_n; i++)
			for (j = 4; j < i; j++)
				if (p->mc_u[i].mu_fmt == 4 && p->mc_u[j].mu_fmt == 4 && p->mc_u[i].mu_drv == p->mc_u[j].mu_drv) {
#ifndef KREGV_AL
					kcalias[i] = j;
#endif
					break;
				}
	}
	kccf.kc_on = 1;
}

/* the set of block bn of unit u; kc_nset > 0 */
kcnum(u, bn)
register u;
register unsigned bn;
{
	register unsigned s;

	/* the free list of a file system hands out blocks with a fixed distance (interleave of mkfs): the upper bits go in */
	s = (bn + (bn >> 4) + (bn >> 9) + u * 61) & ((kccf.kc_half << 1) - 1);
	if (s >= kccf.kc_nset)
		s -= kccf.kc_half;
	return (s);
}

/* kcdc, kcdo, kcdp of set s */
kcloc(s)
register unsigned s;
{
	register unsigned g;

	g = s >> 6;
	g = kccf.kc_top - ((g << 6) + g + 1) * PGCL;	/* the directory page of the group */
	s &= 63;
	kcdp = g - (s + 1) * PGCL;
	kcdc = g + (s >> 2);
	kcdo = (s & 3) << 6;
}

kcset(u, bn)
int u;
unsigned bn;
{
	kcsno = kcnum(u, bn);
	kcloc(kcsno);
}

/* -> way of the block in the set of kcset(), -1: not there */
kcway(u, bn)
int u;
unsigned bn;
{
	return (mfind(kcdc, kcdo, bn, KCKEY(u), 16));
}

/* is block bn of unit u in the swap area?  It is never stored. */
kcswap(u, bn)
int u;
daddr_t bn;
{
	return (u == kcalias[minor(swapdev) & 7] && bn > swplo && bn <= swplo + nswap);
}

/* a request the cache takes: one block of the buffer pool */
kcable(bp)
register struct buf *bp;
{
	return ((bp->b_flags & B_PHYS) == 0 && bp->b_bcount == BSIZE && bp->b_xmem == 0
	    && ((int)bp->b_un.b_addr & 0377) == 0
	    && kcswap(kcalias[minor(bp->b_dev) & 7], bp->b_blkno) == 0);
}

/* drop block bn of unit u (canonical) */
kcdrop(u, bn)
int u;
unsigned bn;
{
	register w;

	kcset(u, bn);
	if ((w = kcway(u, bn)) >= 0) {
		mpoke(kcdc, kcdo + 16 + (w << 1), 0);
		kcnt[KC_CINV] += 1;
	}
}

/* a new generation of the unit: none of its blocks is found any more.  The root cannot be changed. */
kcgone(u)
register u;
{
	register i, g;
	int s;
	unsigned c;

	u = kcalias[u & 7];
	if (u == kcalias[minor(rootdev) & 7])
		return;
	s = spl5();
	if ((kccf.kc_gen[u] = (kccf.kc_gen[u] + 1) & KCGEN) == 0)
		for (g = 0; g < kcndir; g++) {
			c = kccf.kc_top - ((g << 6) + g + 1) * PGCL;
			for (i = 0; i < PGCL; i++)
				clearseg(c + i);
		}
	kcnt[KC_CINV] += 1;
	splx(s);
}

/* a write request (buffer, raw, swap or format): what it covers is not valid any more */
kcout(bp)
register struct buf *bp;
{
	register u, n;
	register unsigned bn;

	u = kcalias[minor(bp->b_dev) & 7];
	if (bp->b_blkno >= RKFMT) {
		kcgone(u);
		return;
	}
	if (kccf.kc_nset == 0)
		return;
	bn = bp->b_blkno;
	for (n = (bp->b_bcount + BMASK) >> BSHIFT; n; n--, bn++)
#ifndef KREGV_RW
		if (kcswap(u, (daddr_t)bn) == 0)
#else
		if ((bp->b_flags & B_PHYS) == 0 && kcswap(u, (daddr_t)bn) == 0)
#endif
			kcdrop(u, bn);
}

/* a lookup in a sample set of unit u: judge the hit rate of its kind of disk */
kcrate(u, hit)
int u, hit;
{
	register c, t;

	c = (kchd >> u) & 1;
	kchits[c] += hit;
	if (++kclook[c] < KCWIN)
		return;
	t = kccf.kc_thr[c];
#ifndef KREGV_NB
	if (t && (kchits[c] << t) < KCWIN)
		kccf.kc_bad |= 1 << c;
	else
#endif		/* control kcrule: every set is always filled */
		kccf.kc_bad &= ~(1 << c);
	kclook[c] = kchits[c] = 0;
}

/* a read request: 1 = the buffer is filled from the cache */
kcread(bp)
register struct buf *bp;
{
	register w, u;
	register unsigned c;

	if (kccf.kc_on == 0 || kccf.kc_nset == 0 || kcable(bp) == 0)
		return (0);
	u = kcalias[minor(bp->b_dev) & 7];
	kcnt[KC_CREAD] += 1;
	kcset(u, (unsigned)bp->b_blkno);
	w = kcway(u, (unsigned)bp->b_blkno);
	if ((kcsno & KCSAMPLE) == 0)
		kcrate(u, w >= 0);
	if (w < 0)
		return (0);
	kcnt[KC_CHIT] += 1;
	c = (unsigned)bp->b_un.b_addr >> 8;
	w <<= 1;
	mcopyseg(kcdp + w, c);
	mcopyseg(kcdp + w + 1, c + 1);
	bp->b_resid = 0;
	return (1);
}

/* store the block of a buffer that was just read or written */
kcput(bp)
register struct buf *bp;
{
	register w, u, k;
	unsigned bn, c;

	u = kcalias[minor(bp->b_dev) & 7];
	bn = bp->b_blkno;
	kcset(u, bn);
	if ((w = kcway(u, bn)) < 0) {
		if ((kccf.kc_bad & (1 << ((kchd >> u) & 1))) && (kcsno & KCSAMPLE))
			return;
		if ((w = mfind(kcdc, kcdo + 16, 0, 0, 0)) < 0) {	/* no empty way */
			w = mpeek(kcdc, kcdo + 32) & (KCWAY - 1);
			k = mpeek(kcdc, kcdo + 16 + (w << 1));
			if ((k & KCGEN) == kccf.kc_gen[(k >> 12) & 7])
				kcwant = 1;	/* a valid block has to go: more sets would help */
		} else if (w >= KCWAY - 3)	/* the set fills up (ways are taken in order) */
			kcwant = 1;
		mpoke(kcdc, kcdo + 32, w + 1);	/* the next one to go is the oldest, also behind a way that was empty */
		mpoke(kcdc, kcdo + (w << 1), bn);
		mpoke(kcdc, kcdo + 16 + (w << 1), KCKEY(u));
	}
	c = (unsigned)bp->b_un.b_addr >> 8;
	w <<= 1;
	mcopyseg(c, kcdp + w);
	mcopyseg(c + 1, kcdp + w + 1);
}

/* the request at the head of the queue is finished (rkintr), B_ERROR tells how */
kcdone(bp)
register struct buf *bp;
{
	if (kccf.kc_nset == 0)
		return;
#ifndef KREGV_WE
	if ((bp->b_flags & B_READ) == 0)
		kcout(bp);
	if (bp->b_flags & B_ERROR)
		return;
#endif		/* control kcwerr: the outcome of a request is not looked at */
	if (kcsgen != kccf.kc_gen[kcalias[minor(bp->b_dev) & 7]])
		return;
	if (kccf.kc_on && kccf.kc_nset && kcable(bp))
		kcput(bp);
}

/* set n is new: it takes its blocks from set n - kc_half (kc_half still of n sets); kc_nset is n + 1 with its half */
kcsplit(n, old)
unsigned n, old;
{
	register w, k;
	unsigned bn, from, dc, d0;

	for (w = 0; w < KCWAY; w++) {
		kcloc(old);
		if ((k = mpeek(kcdc, kcdo + 16 + (w << 1))) == 0)
			continue;
		bn = mpeek(kcdc, kcdo + (w << 1));
		if (kcnum((k >> 12) & 7, bn) != n)
			continue;
		dc = kcdc;
		d0 = kcdo;
		from = kcdp + (w << 1);
#ifndef KREGV_SP
		mpoke(dc, d0 + 16 + (w << 1), 0);	/* else it is found again when set n is gone */
#endif
		kcloc(n);
		mcopyseg(from, kcdp + (w << 1));
		mcopyseg(from + 1, kcdp + (w << 1) + 1);
		mpoke(kcdc, kcdo + (w << 1), bn);
		mpoke(kcdc, kcdo + 16 + (w << 1), k);
	}
}

/* a page more (two with a new directory page) when the memory below the region is free; process level only */
kcgrow()
{
	register n, i;
	register unsigned c;
	int s, half;
	long t;

	t = time - kctime;
	if (t >= 0 && t < KCHOLD)
		return;
	n = 1;
	if (kccf.kc_npage == (kcndir << 6) + kcndir)
		n = 2;
	c = kccf.kc_low - n * PGCL;
	if (mallocat(coremap, n * PGCL, c) == 0)
		return;
	if (n == 2)
		for (i = 0; i < PGCL; i++)
			clearseg(c + PGCL + i);
	s = spl5();
	kccf.kc_low = c;
	kccf.kc_npage += n;
	kcndir += n - 1;
	n = kccf.kc_nset;
#ifndef KREGV_CL
	kcloc(n);		/* left there before the region shrank */
	for (i = 0; i < KCWAY; i++)
		mpoke(kcdc, kcdo + 16 + (i << 1), 0);
#endif
	half = kccf.kc_half;
	kccf.kc_nset = n + 1;
	if (half == 0)
		kccf.kc_half = 1;
	else {
		if (n + 1 >= half << 1)
			kccf.kc_half = half << 1;
		kcsplit(n, n - half);
	}
	splx(s);
}

/* give the lowest n pages of the region back to coremap (n <= kc_npage); process level only */
kcshrink(n)
int n;
{
	register s;
	register unsigned c;

	s = spl5();
	c = kccf.kc_low;
	kccf.kc_npage -= n;
	kcndir = (kccf.kc_npage + 64) / 65;
	if (kcndir && kccf.kc_npage == (kcndir << 6) + kcndir - 64) {	/* a directory page alone */
		kccf.kc_npage--;
		kcndir--;
	}
	kccf.kc_nset = kccf.kc_npage - kcndir;
	while (kccf.kc_half > kccf.kc_nset)
		kccf.kc_half >>= 1;
	kccf.kc_low = kccf.kc_top - kccf.kc_npage * PGCL;
	kcwant = 0;
	kctime = time;
	splx(s);
	s = runin;
	runin = 0;		/* no memory became free for processes: the scheduler is not to be woken (it would swap) */
	mfree(coremap, kccf.kc_low - c, c);
	runin = s;
}

/* clicks of the free memory that ends at the region */
kchole()
{
	register struct map *bp;

	for (bp = coremap; bp->m_size; bp++)
		if (bp->m_addr + bp->m_size == kccf.kc_low)
			return (bp->m_size);
	return (0);
}

/*
 * -> pages the processes do not take away.  The cache must never be the reason that a process cannot run, grow, fork or
 * be started, so the floor KCMIN holds only while processes can go to swap instead.  None
 * - after sched() was stuck (kclift()), until every process is in core again;
 * - when no free piece of swap takes the largest loaded image with its text copy (expand, exec, fork would then wait and
 *   fail, or a victim could not leave);
 * - while the texts in use take more than half of memory: such a text often cannot go to swap (measured: 192 and 210 of
 *   227 pages on 1 MB).
 */
kcfloor()
{
	register struct text *xp;
	register struct proc *p;
	register struct map *bp;
	register unsigned n, sum;

	if (kclifted) {
		for (p = &proc[1]; p <= MAX_PROC; p++)
			if (p->p_stat && p->p_stat != SZOMB && (p->p_flag & SLOAD) == 0)
				return (0);
		kclifted = 0;
	}
#ifndef KREGV_SW
	sum = 0;		/* blocks of the largest image */
	for (p = &proc[1]; p <= MAX_PROC; p++) {
		if (p->p_stat == 0 || p->p_stat == SZOMB || (p->p_flag & (SLOAD|SSYS)) != SLOAD)
			continue;
		n = ctod(p->p_size);
		if ((xp = p->p_textp) && xp->x_daddr == 0)
			n += ctod(xp->x_size);
		if (n > sum)
			sum = n;
	}
	if (sum) {
		for (bp = swapmap; bp->m_size; bp++)
			if ((unsigned)bp->m_size >= sum)
				break;
		if (bp->m_size == 0)
			return (0);
	}
#endif		/* control kcswfr: the floor holds also when swap is full */
	sum = 0;
#ifndef KREGV_FL
	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (xp->x_count)
			if ((sum += xp->x_size) > (unsigned)maxmem >> 1)
				return (0);
#endif		/* control kcfirm: the floor never gives way to a large text */
	return (KCMIN);
}

/*
 * sched() finds no core for a process that is out, and no victim or no swap for it: the floor goes before swfull() kills.
 * -> 1: it was still up, try again
 */
kclift()
{
#ifndef KREGV_LF
	if (kclifted == 0 && kccf.kc_npage) {
		kclifted = 1;
		return (1);
	}
#endif		/* control kcnolift: sched() never lifts the floor */
	return (0);
}

/* malloc(coremap, size) found nothing: with the region there is room -> pages given back, 1: try again */
kcroom(size)
unsigned size;
{
	register unsigned f;
	register n;

#ifndef KREGV_NS
	if (kccf.kc_npage == 0 || (n = kccf.kc_npage - kcfloor()) <= 0)
		return (0);
	f = kchole();
	if (size <= f || size > f + n * PGCL)
		return (0);
	kcshrink((int)((size - f + PGCL - 1) / PGCL));
	return (1);
#else		/* control kcshrk: the region keeps its pages */
	return (0);
#endif
}

/* mallocat(coremap, size, a): give back what of the region lies in the piece, when all below it is free */
kcat(a, size)
unsigned a, size;
{
	register unsigned e;
	register n;

	e = a + size;
	if (e <= kccf.kc_low || a > kccf.kc_low || e > kccf.kc_top)
		return;
	if (a < kccf.kc_low && kccf.kc_low - a > kchole())
		return;
	n = (e - kccf.kc_low + PGCL - 1) / PGCL;
#ifndef KREGV_NS
	if (n <= kccf.kc_npage - kcfloor())
		kcshrink(n);
#endif
}

/* rkstrategy(), before the request: the only place where the region grows or is given up (switched off) */
kctune(bp)
register struct buf *bp;
{
	if (kccf.kc_on == 0) {
		if (kccf.kc_npage)
			kcshrink(kccf.kc_npage);
		return;
	}
	if ((kcwant || kccf.kc_npage == 0) && kcable(bp)) {
		kcwant = 0;
		kcgrow();
	}
}
#endif

/*
 * V7 rkstrategy: map the buffer if B_PHYS (mapalloc), reject blocks
 * >= NRKBLK (4872) with B_ERROR, append to the queue (b_actf / b_actl) with
 * spl5, start the device if it is idle.  MUTOS: limit 0x260 blocks (608),
 * additionally b_error = ENXIO; the idle flag is rk_busy; no mapalloc here
 * (rkstart does it).
 */
/* KERNEL 6B06 */
rkstrategy(bp)
register struct buf *bp;
{
#ifdef PLUSCFG
	if (bp->b_blkno >= RKLIMIT(bp->b_dev) && !rkfmt(bp)) {
#else
	if (bp->b_blkno >= RKLIMIT(bp->b_dev)) {
#endif
		bp->b_flags |= B_ERROR;
		bp->b_error = ENXIO;
		iodone(bp);
		return;
	}
#ifdef EM1024
	kctune(bp);
	spl5();
	if (bp->b_flags & B_READ) {
		if (kcread(bp)) {
			spl0();
			iodone(bp);
			return;
		}
	} else
		kcout(bp);
#endif
	bp->av_forw = NULL;
	spl5();
	if (rktab.rk_actf == NULL)
		rktab.rk_actf = bp;
	else
		rktab.rk_actl->av_forw = bp;
	rktab.rk_actl = bp;
	if (rktab.rk_busy == 0)
		rkstart();
	spl0();
}

/*
 * V7 rkstart computes cylinder and sector and programs the RK11 registers
 * (rkda, rkba, rkwc, rkcs).  MUTOS: fills the mailbox and hands it to the U880
 * side through mapalloc(mp, 0).  Own code.
 */
/* KERNEL 6B60 */
rkstart()
{
	register struct rkmbx *mp;
	register struct buf *bp;
	int pad[5];

	if ((bp = rktab.rk_actf) == NULL)
		return;
	mp = MBX;
	rktab.rk_busy++;
#ifdef EM1024
	kcsgen = kccf.kc_gen[kcalias[minor(bp->b_dev) & 7]];
#endif
	mp->mb_cmd = 0;
	mp->mb_unit = minor(bp->b_dev);
	mp->mb_stat = 0;
	mp->mb_seg = bp->b_xmem;
	mp->mb_addr = bp->b_un.b_addr;
	mp->mb_cnt = bp->b_bcount;
	mp->mb_blk = bp->b_blkno;
	if (bp->b_flags & B_READ)
		mp->mb_dir = 0;
	else
		mp->mb_dir = 1;
#ifdef PLUSCFG
	if (bp->b_blkno >= RKFMT) {
		mp->mb_dir = 2;
		mp->mb_blk = bp->b_blkno - RKFMT;
	}
#endif
	mapalloc(mp, 0);
}

/*
 * V7 rkintr: on an error bit call deverror, reset the controller, retry up
 * to 10 times, then set B_ERROR; on success advance the queue, b_resid = 0,
 * iodone, start the next one.  MUTOS: same sequence with the mailbox status
 * (1 = ok, 0xC8 = unit missing -> ENXIO) and at most 3 retries.
 */
/* KERNEL 6BCA */
rkintr()
{
	register c1, c2;
	register struct buf *bp;
	register struct rkmbx *mp;

	if (rktab.rk_busy == 0)
		return;
	mp = MBX;
	bp = rktab.rk_actf;
	rktab.rk_busy = 0;
	if (mp->mb_stat != 1) {
		if (mp->mb_stat == 0xC8) {
			bp->b_error = ENXIO;
		fail:
			bp->b_flags |= B_ERROR;
		} else {
			c1 = mp->mb_dir;
			c2 = mp->mb_stat;
			deverror(bp, c1 & 0377, c2 & 0377);
			if (++rktab.rk_errs > 3) {
				goto fail;
			}
			rkstart();
			return;
		}
	}
	rktab.rk_errs = 0;
	rktab.rk_actf = bp->av_forw;
	bp->b_resid = 0;
#ifdef EM1024
	kcdone(bp);	/* before iodone: the buffer still belongs to the request */
#endif
	iodone(bp);
	rkstart();
}

/* KERNEL 6C52 */
rkread(dev)
dev_t dev;
{
	physio(rkstrategy, &rrkbuf, dev, B_READ);
}

/* KERNEL 6C70 */
rkwrite(dev)
dev_t dev;
{
	physio(rkstrategy, &rrkbuf, dev, B_WRITE);
}

/*
 *	indirect driver for controlling tty.
 */
/* KERNEL 6C8E */
syopen(dev, flag)
{

	if(u.u_ttyp == NULL) {
		u.u_error = ENXIO;
		return;
	}
	(*cdevsw[major(u.u_ttyd)].d_open)(u.u_ttyd, flag);
}

/* KERNEL 6CC6 */
syread(dev)
{

	(*cdevsw[major(u.u_ttyd)].d_read)(u.u_ttyd);
}

/* KERNEL 6CEC */
sywrite(dev)
{

	(*cdevsw[major(u.u_ttyd)].d_write)(u.u_ttyd);
}

/* V7 name: sysioctl */
/* KERNEL 6D12 */
syioctl(dev, cmd, addr, flag)
caddr_t addr;
{

	(*cdevsw[major(u.u_ttyd)].d_ioctl)(u.u_ttyd, cmd, addr, flag);
}
