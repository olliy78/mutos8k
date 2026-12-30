/* ureg.c -- cinit (character lists), sureg, estabur (kernel mutos_1216, 3D04..3D6A; lies between pipe.c and sys3.c).
 *
 * Origin:   partial
 * Source:   UNIX V7 usr/sys/sys/prim.c: cinit (V7 text, byte-identical).  sureg and estabur are MUTOS/Z8001 own: V7 usr/sys/sys/ureg.c
 *           (sureg, estabur) loads and sets up the PDP-11 memory management registers (UISA/UISD); the Z8001 kernel has no such hardware
 *           in this form, so sureg is an empty stub and estabur only checks the size.  The V7 originals are kept below as comments.
 *           System III PDP-11 uts/pdp11/os/ureg.c has the same two functions (plus checkur); no System III feature is present.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): cinit 85% against V7 prim.c (after the restoration 100% with the
 *           MUTOS constants); sureg 100% and estabur 55% are noise (empty / tiny function matched against any other); file similarity 34%
 *           (V7 prim.c), 8% (System III ureg.c).
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/ureg.md.
 * Deviations: MUTOS cblock is 16 bytes (c_info[14], V7 8 bytes with c_info[6]) and NCLIST is 49 (V7 100; plan 47 P1.3, room for ttyinput +2 and nested +2 below D266): CROUND is 017.
 *           sureg and estabur: see above.
 *
 * Data: cfree = CF46 in the original (50 blocks of 16 bytes, BSS), cfreelist = D266, nchrdev = 8DD2, cdevsw = 8796. */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "conf.h"
#ifdef EM1024
#include "proc.h"
#include "text.h"
#endif

#define NCLIST	49		/* MUTOS original: 50, V7 param.h: 100 (plan 47 P1.3) */
#define CBSIZE	14		/* MUTOS: V7 has 6 (8-byte cblock) */
#define CROUND	017		/* MUTOS: V7 has 07 */
struct cblock {
	struct cblock	*c_next;
	char		c_info[CBSIZE];
};
struct cblock cfree[NCLIST];
struct cblock *cfreelist;

/*
 * Initialize clist by freeing all character blocks, then count
 * number of character devices. (Once-only routine)
 */
/* KERNEL 3D04 */
cinit()
{
	register int ccp;
	register struct cblock *cp;
	register struct cdevsw *cdp;

	ccp = (int)cfree;
	ccp = (ccp+CROUND) & ~CROUND;
	for(cp=(struct cblock *)ccp; cp <= &cfree[NCLIST-1]; cp++) {
		cp->c_next = cfreelist;
		cfreelist = cp;
	}
	ccp = 0;
	for(cdp = cdevsw; cdp->d_open; cdp++)
		ccp++;
	nchrdev = ccp;
}

/*
 * MUTOS: no segmentation registers to load; empty stub.
 * V7 text (PDP-11 UISA/UISD):
 *
 * Load the user hardware segmentation
 * registers from the software prototype.
 * The software registers must have
 * been setup prior by estabur.
 *
 * sureg()
 * {
 *	register *udp, *uap, *rdp;
 *	int *rap, *limudp;
 *	int taddr, daddr;
 *	struct text *tp;
 *
 *	taddr = daddr = u.u_procp->p_addr;
 *	if ((tp=u.u_procp->p_textp) != NULL)
 *		taddr = tp->x_caddr;
 *	limudp = &u.u_uisd[16];
 *	if (cputype==40)
 *		limudp = &u.u_uisd[8];
 *	rap = (int *)UISA;
 *	rdp = (int *)UISD;
 *	uap = &u.u_uisa[0];
 *	for (udp = &u.u_uisd[0]; udp < limudp;) {
 *		*rap++ = *uap++ + (*udp&TX? taddr: (*udp&ABS? 0: daddr));
 *		*rdp++ = *udp++;
 *	}
 * }
 */
/* mutos-plus (plan 62 O2): left out, its two calls in slp.c are gone */
#ifndef PLUSCFG
/* KERNEL 3D40 */
sureg()
{
}
#endif

#ifdef EM1024
extern struct user *uwin();

/*
 * plan 68 M2 (V7 sureg): the mapper words of segment 1 of process p from its pieces: 16 words for data accesses at F000
 * in its u page, 16 for instruction fetches behind them.  Word: page << 8 | protection (1 valid, 2 write, 4 warning).
 * The lowest page of the stack carries the warning as long as the stack can still grow (an invalid page stays between
 * data and stack).  The current process gets its words into the mapper at once.
 * Plan 68 M3, shared text (p_textp): read only pages.  E810: at the bottom of the one address space, the data behind them,
 * both tables alike.  E811 (XSEP): the instruction table holds the text only, the data table data and stack.
 * While exec reads the text (u_xload = 1 + first page) the data table shows 8 text pages writable and nothing else.
 * Plan 68 M4, overlays (ovfill): the instruction table holds the root and behind it the pages of the mapped overlay.
 */
sureg(p)
register struct proc *p;
{
	register unsigned *up;
	register i, v;
	int pd, ps, pt, db, x, w;
	struct text *xp;
	struct user *q;

	up = (unsigned *)0xF000;
	q = &u;
	if (p != u.u_procp) {
		q = uwin(p->p_addr >> 4);
		up = (unsigned *)((char *)q - 0xC00);
	}
	pd = p->p_dsize >> 4;
	ps = p->p_ssize >> 4;
	pt = 0;
	db = 0;
	x = 0;
	if (xp = p->p_textp) {
		pt = xp->x_size >> 4;
		if (xp->x_flag & XSEP)
			x = 1;
		else
			db = pt;
	}
	for (i = 0; i < 16; i++) {
		v = 0;
		if (i < db)
			v = MAPW((xp->x_caddr >> 4) + i, 1);
		else if (i < db + pd)
			v = MAPW((p->p_daddr >> 4) + i - db, 3);
		else if (i >= 16 - ps)
			v = MAPW((p->p_saddr >> 4) + i - (16 - ps), 3);
		up[i + 16] = v;
		if (ps && i == 16 - ps && db + pd + ps < 15)
			v |= 4;
		up[i] = v;
		if (p == u.u_procp && u.u_xload) {
			w = u.u_xload - 1 + i;
			up[i] = i < 8 && w < pt ? MAPW((xp->x_caddr >> 4) + w, 3) : 0;
		}
	}
	if (x) {
		ovtab(q, xp, up);
		ovfill(q, xp, up);
	} else
		up[49] = 0;		/* no sc #80H fast path */
	if (p == u.u_procp)
		mload();
}

/*
 * plan 68 M4e: the table of the fast path of sc #80H (_ovfast, mapinit.s), behind the 32 mapper words of the u page (up):
 *   up[32..47] (F040H)  overlay k: first click of its first physical page (page << 4) | pages; 0: the program has no overlay k
 *                       (up[32] = 0: none)
 *   up[48]     (F060H)  address of the instruction word of the first page behind the root (F020H + 2 * root pages)
 *   up[49]     (F062H)  mapper window offset of that entry (root pages << 12 | 800H); 0: the program has no overlays
 * It lives as long as the instruction words: sureg() writes both after every change of the pieces, the text or u_ovn.
 * The u page is not swapped as a whole, sureg() of the swap-in builds it again.
 */
ovtab(q, xp, up)
struct user *q;
struct text *xp;
register unsigned *up;
{
	register k, n, pg;
	int rp;

	n = ovsum(q, 16);
	rp = (xp->x_size >> 4) - n;
	up[48] = 0xF020 + (rp << 1);
	up[49] = n ? (rp << 12) | 0x800 : 0;
	up[32] = 0;
	pg = (xp->x_caddr >> 4) + rp;
	for (k = 1; k < 16; k++) {
		n = ovpg(q, k);
		up[k + 32] = n ? (pg << 4) | n : 0;
		pg += n;
	}
}

/* the 16 instruction words of a text with separate space: root, then the pages of the mapped overlay q->u_curov */
ovfill(q, xp, up)
struct user *q;
struct text *xp;
register unsigned *up;
{
	register i, pg;
	int k, rp, n;
	unsigned w;

	pg = xp->x_caddr >> 4;
	rp = (up[48] - 0xF020) >> 1;
	k = q->u_curov;
	w = up[k + 32];			/* entry 0 is empty */
	n = w & 15;
	w = (w >> 4) - rp;		/* text page of instruction page i >= rp: w + i */
	for (i = 0; i < 16; i++)
		if (i < rp)
			up[i + 16] = MAPW(pg + i, 1);
		else if (i < rp + n)
			up[i + 16] = MAPW(w + i, 1);
		else
			up[i + 16] = 0;
}

/* the overlay of the current process changed: its instruction words and the mapper */
ovmap()
{

	ovfill(&u, u.u_procp->p_textp, (unsigned *)0xF000);
	mload();
}
#endif

/*
 * MUTOS: without memory management hardware estabur is only a size check
 * (text + data + stack at most 256 segments of 256 bytes).  V7 sets up the
 * PDP-11 prototype segmentation registers u_uisa/u_uisd here (for the
 * 3 pseudo text, data, stack segment sizes, separate I/D flag sep,
 * text read-write flag xrw) and calls sureg(); the V7 text is
 * in usr/sys/sys/ureg.c (not repeated here: ~90 lines of PDP-11 register set-up).
 * The error exit of V7 is the same as here:
 *
 * err:
 *	u.u_error = ENOMEM;
 *	return(-1);
 */
/* KERNEL 3D42 */
estabur(nt, nd, ns, sep, xrw)
unsigned nt, nd, ns;
{
#ifdef EM1024
	if (sep)		/* plan 68 M3: the text has its own 64 KB (nt <= 256 by the header word) */
		nt = 0;
#endif
	if (nt + nd + ns <= 256)
		return(0);
	/* The doubled assignment is deliberate: only a used assignment value makes the MUTOS cc load the constant into r2
	 * first ("ldk r2,#12 ; ldb u_error,rl2") as the kernel does; a plain "u.u_error = ENOMEM" is "ldb u_error,#12". */
	u.u_error = u.u_error = ENOMEM;
	return(-1);
}
