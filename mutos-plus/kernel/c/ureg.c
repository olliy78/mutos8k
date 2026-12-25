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
 * While exec reads the text (u_xload) the data table shows the text pages writable and nothing else.
 */
sureg(p)
register struct proc *p;
{
	register unsigned *up;
	register i, v;
	int pd, ps, pt, db, x;
	struct text *xp;

	up = (unsigned *)0xF000;
	if (p != u.u_procp)
		up = (unsigned *)((char *)uwin(p->p_addr >> 4) - 0xC00);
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
			v = (((xp->x_caddr >> 4) + i) << 8) | 1;
		else if (i < db + pd)
			v = (((p->p_daddr >> 4) + i - db) << 8) | 3;
		else if (i >= 16 - ps)
			v = (((p->p_saddr >> 4) + i - (16 - ps)) << 8) | 3;
		up[i + 16] = v;
		if (x)
			up[i + 16] = i < pt ? (((xp->x_caddr >> 4) + i) << 8) | 1 : 0;
		if (ps && i == 16 - ps && db + pd + ps < 15)
			v |= 4;
		up[i] = v;
		if (p == u.u_procp && u.u_xload)
			up[i] = i < pt ? (((xp->x_caddr >> 4) + i) << 8) | 3 : 0;
	}
	if (p == u.u_procp)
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
