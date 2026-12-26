/* text.c -- shared text management (kernel mutos_1216, 562C..57D4): xswap, xfree and eight empty functions.
 *
 * Origin:   partial
 * Source:   UNIX V7 usr/sys/sys/text.c: xswap (V7 text with Z8001 changes), xfree (V7 text, byte-identical).  The other V7 functions (xalloc, xexpand,
 *           xlock, xunlock, xccdec, xumount, xrele, xuntext) exist in the kernel only as empty stubs (csv/cret): MUTOS has no
 *           shared text table (K6a), the V7 originals are kept below as comments.  System III PDP-11 uts/os/text.c has the
 *           same function set as V7 (xalloc with XLOAD/XWRIT logic); no System III feature is present.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): xswap 67% and xfree 80% against V7 (System III 67% / 80%);
 *           file similarity 45%.  The stubs have no text (the comparison tool finds 100% on any empty function: noise).
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/text.md.
 * Deviations: xswap swaps the whole Z8001 image in the form swap(a, addr, 0x104, 0, up) with the swap size computed from the
 *           user area (V7: ctod(p_size) and a plain swap); the stubs; see doc/herkunft/text.md.
 *
 * Data: swapmap = A0DC, coremap = A09C, runout = 8DD8, text 8C64 "out of swap space".
 * saccess (55AE) is before xswap in the kernel but belongs to sys2.c.
 * Names: 562C is V7 xswap (K6b called it xalloc); 579C and 57CC (xstub1, xstub2) lie where V7 xexpand and xuntext would be
 * (assumed from the function order, the names stay for the address list of the full build). */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "proc.h"
#include "text.h"
#include "map.h"
#include "inode.h"
#include "buf.h"

#define ctodu(x)	(((unsigned)(x)+1)>>1)	/* MUTOS: unsigned ctod (the clicks are 256 bytes) */

/*
 * Swap out process p.
 * The ff flag causes its core to be freed--
 * it may be off when called to create an image for a
 * child process in newproc.
 * Os is the old size of the data area of the process,
 * and is supplied during core expansion swaps.
 *
 * panic: out of swap space
 *
 * MUTOS: the swap area needed is computed from the user area (data size and the used part of the stack segment),
 * the image is written with the five-argument swap() (see bio.c).
 */
#ifdef EM1024
extern struct user *uwin();

/*
 * plan 68 M2: only the used parts go out (swimage in bio.c), ff frees the three pieces with the sizes they have now.
 * os: swap block that expand() has already taken for the image (swblks() of it), 0: take one here.
 */
xswap(p, ff, os)
register struct proc *p;
{
	register a, t;

	t = swblks(uwin(p->p_addr >> 4));	/* u area of p through the window; no sleep before this value is used */
	a = os;
	if(a == 0 && (a = malloc(swapmap, t)) == NULL)
		panic("out of swap space");
	p->p_flag |= SLOCK;
	kcnt[KC_SWOUT] += 1;
	xccdec(p->p_textp);	/* plan 68 M3: the text goes with its last loaded user (may sleep; t was taken before) */
	swimage(p, a, p->p_addr, B_WRITE);
	if(ff) {
		mfree(coremap, PGCL, p->p_addr);
		if (p->p_dsize)
			mfree(coremap, p->p_dsize, p->p_daddr);
		if (p->p_ssize)
			mfree(coremap, p->p_ssize, p->p_saddr);
	}
	p->p_addr = a;
	p->p_flag &= ~(SLOAD|SLOCK);
	p->p_time = 0;
	if(runout) {
		runout = 0;
		wakeup((caddr_t)&runout);
	}
}
#else
/* KERNEL 562C */
xswap(p, ff, os)
register struct proc *p;
register os;
{
	register a, t;
	register struct user *up;

	if(os == 0)
		os = p->p_size;
	t = p->p_addr << 2;
	up = (struct user *)(t + USLBAS);	/* user area of p: segment base USLBAS + 1 KB per user area */
	t = up->u_dsize;
	t = ctodu(t) + 2;
	a = (int)up->u_ar0;
	a += 0x400;
	a += (int)up;
	a = *(int *)(a + 0x10);	/* saved stack pointer of the process */
	t += ctodu(0x100 - ((unsigned)a >> 8));
	a = malloc(swapmap, t);	/* V7: malloc(swapmap, ctod(p->p_size)) */
	if(a == NULL)
		panic("out of swap space");
	p->p_flag |= SLOCK;
#ifndef PLUSCFG
	xccdec(p->p_textp);	/* mutos-plus: empty stub, no shared text (plan 62 O2) */
#endif
	swap(a, p->p_addr, 0x104, B_WRITE, up);	/* V7: swap(a, p->p_addr, os, B_WRITE) */
	if(ff)
		mfree(coremap, os, p->p_addr);
	p->p_addr = a;
	p->p_flag &= ~(SLOAD|SLOCK);
	p->p_time = 0;
	if(runout) {
		runout = 0;
		wakeup((caddr_t)&runout);
	}
}
#endif

/*
 * mutos-plus (plan 62 O2), only with -DPLUSCFG: everything below is left out.  MUTOS has no shared text table (p_textp stays NULL for
 * ever, xalloc is empty and never sets it, ITEXT is never set), so xfree returns at its first test and the eight stubs do nothing;
 * their calls are removed in sys1.c, slp.c, fio.c, sys4.c, sys3.c.
 */
#ifndef PLUSCFG
/*
 * relinquish use of the shared text segment
 * of a process.
 */
/* KERNEL 5702 */
xfree()
{
	register struct text *xp;
	register struct inode *ip;

	if((xp=u.u_procp->p_textp) == NULL)
		return;
	xlock(xp);
	xp->x_flag &= ~XLOCK;
	u.u_procp->p_textp = NULL;
	ip = xp->x_iptr;
	if(--xp->x_count==0 && (ip->i_mode&ISVTX)==0) {
		xp->x_iptr = NULL;
		mfree(swapmap, ctod(xp->x_size), xp->x_daddr);	/* signed ctod as in V7 (the unsigned ctodu of xswap gives 1 word more here, measured) */
		mfree(coremap, xp->x_size, xp->x_caddr);
		ip->i_flag &= ~ITEXT;
		if (ip->i_flag&ILOCK)
			ip->i_count--;
		else
			iput(ip);
	} else
		xccdec(xp);
}

/*
 * V7 original of xalloc (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * Attach to a shared text segment.
 *  * If there is no shared text, just return.
 *  * If there is, hook up to it:
 *  * if it is not currently being used, it has to be read
 *  * in from the inode (ip); the written bit is set to force it
 *  * to be written out as appropriate.
 *  * If it is being used, but is not currently in core,
 *  * a swap has to be done to get it back.
 *
 * xalloc(ip)
 * register struct inode *ip;
 * {
 * 	register struct text *xp;
 * 	register unsigned ts;
 * 	register struct text *xp1;
 *
 * 	if(u.u_exdata.ux_tsize == 0)
 * 		return;
 * 	xp1 = NULL;
 * 	for (xp = &text[0]; xp < &text[NTEXT]; xp++) {
 * 		if(xp->x_iptr == NULL) {
 * 			if(xp1 == NULL)
 * 				xp1 = xp;
 * 			continue;
 * 		}
 * 		if(xp->x_iptr == ip) {
 * 			xlock(xp);
 * 			xp->x_count++;
 * 			u.u_procp->p_textp = xp;
 * 			if (xp->x_ccount == 0)
 * 				xexpand(xp);
 * 			else
 * 				xp->x_ccount++;
 * 			xunlock(xp);
 * 			return;
 * 		}
 * 	}
 * 	if((xp=xp1) == NULL) {
 * 		printf("out of text");
 * 		psignal(u.u_procp, SIGKIL);
 * 		return;
 * 	}
 * 	xp->x_flag = XLOAD|XLOCK;
 * 	xp->x_count = 1;
 * 	xp->x_ccount = 0;
 * 	xp->x_iptr = ip;
 * 	ip->i_flag |= ITEXT;
 * 	ip->i_count++;
 * 	ts = btoc(u.u_exdata.ux_tsize);
 * 	xp->x_size = ts;
 * 	if((xp->x_daddr = malloc(swapmap, (int)ctod(ts))) == NULL)
 * 		panic("out of swap space");
 * 	u.u_procp->p_textp = xp;
 * 	xexpand(xp);
 * 	estabur(ts, (unsigned)0, (unsigned)0, 0, RW);
 * 	u.u_count = u.u_exdata.ux_tsize;
 * 	u.u_offset = sizeof(u.u_exdata);
 * 	u.u_base = 0;
 * 	u.u_segflg = 2;
 * 	u.u_procp->p_flag |= SLOCK;
 * 	readi(ip);
 * 	u.u_procp->p_flag &= ~SLOCK;
 * 	u.u_segflg = 0;
 * 	xp->x_flag = XWRIT;
 * }
 */
/* KERNEL 5790 */
xalloc(ip)
register struct inode *ip;
{
}

/*
 * V7 original of xexpand (assumed) (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * Assure core for text segment
 *  * Text must be locked to keep someone else from
 *  * freeing it in the meantime.
 *  * x_ccount must be 0.
 *
 * xexpand(xp)
 * register struct text *xp;
 * {
 * 	if ((xp->x_caddr = malloc(coremap, xp->x_size)) != NULL) {
 * 		if ((xp->x_flag&XLOAD)==0)
 * 			swap(xp->x_daddr, xp->x_caddr, xp->x_size, B_READ);
 * 		xp->x_ccount++;
 * 		xunlock(xp);
 * 		return;
 * 	}
 * 	if (save(u.u_ssav)) {
 * 		sureg();
 * 		return;
 * 	}
 * 	xswap(u.u_procp, 1, 0);
 * 	xunlock(xp);
 * 	u.u_procp->p_flag |= SSWAP;
 * 	qswtch();
 * 	 no return 
 * }
 */
/* KERNEL 579C */
xstub1()
{
	register i;
}

/*
 * V7 original of xlock (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * Lock and unlock a text segment from swapping
 *
 * xlock(xp)
 * register struct text *xp;
 * {
 *
 * 	while(xp->x_flag&XLOCK) {
 * 		xp->x_flag |= XWANT;
 * 		sleep((caddr_t)xp, PSWP);
 * 	}
 * 	xp->x_flag |= XLOCK;
 * }
 */
/* KERNEL 57A4 */
xlock()
{
	register i;
}

/*
 * V7 original of xunlock (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 * xunlock(xp)
 * register struct text *xp;
 * {
 *
 * 	if (xp->x_flag&XWANT)
 * 		wakeup((caddr_t)xp);
 * 	xp->x_flag &= ~(XLOCK|XWANT);
 * }
 */
/* KERNEL 57AC */
xunlock()
{
	register i;
}

/*
 * V7 original of xccdec (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * Decrement the in-core usage count of a shared text segment.
 *  * When it drops to zero, free the core space.
 *
 * xccdec(xp)
 * register struct text *xp;
 * {
 *
 * 	if (xp==NULL || xp->x_ccount==0)
 * 		return;
 * 	xlock(xp);
 * 	if (--xp->x_ccount==0) {
 * 		if (xp->x_flag&XWRIT) {
 * 			xp->x_flag &= ~XWRIT;
 * 			swap(xp->x_daddr,xp->x_caddr,xp->x_size,B_WRITE);
 * 		}
 * 		mfree(coremap, xp->x_size, xp->x_caddr);
 * 	}
 * 	xunlock(xp);
 * }
 */
/* KERNEL 57B4 */
xccdec()
{
	register i;
}

/*
 * V7 original of xumount (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * free the swap image of all unused saved-text text segments
 *  * which are from device dev (used by umount system call).
 *
 * xumount(dev)
 * register dev;
 * {
 * 	register struct text *xp;
 *
 * 	for (xp = &text[0]; xp < &text[NTEXT]; xp++) 
 * 		if (xp->x_iptr!=NULL && dev==xp->x_iptr->i_dev)
 * 			xuntext(xp);
 * }
 */
/* KERNEL 57BC */
xumount()
{
	register i;
}

/*
 * V7 original of xrele (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * remove a shared text segment from the text table, if possible.
 *
 * xrele(ip)
 * register struct inode *ip;
 * {
 * 	register struct text *xp;
 *
 * 	if (ip->i_flag&ITEXT==0)
 * 		return;
 * 	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
 * 		if (ip==xp->x_iptr)
 * 			xuntext(xp);
 * }
 */
/* KERNEL 57C4 */
xrele()
{
	register i;
}

/*
 * V7 original of xuntext (assumed) (usr/sys/sys/text.c), not in the kernel (the function body is empty here):
 *
 *
 *  * remove text image from the text table.
 *  * the use count must be zero.
 *
 * xuntext(xp)
 * register struct text *xp;
 * {
 * 	register struct inode *ip;
 *
 * 	xlock(xp);
 * 	if (xp->x_count) {
 * 		xunlock(xp);
 * 		return;
 * 	}
 * 	ip = xp->x_iptr;
 * 	xp->x_flag &= ~XLOCK;
 * 	xp->x_iptr = NULL;
 * 	mfree(swapmap, ctod(xp->x_size), xp->x_daddr);
 * 	ip->i_flag &= ~ITEXT;
 * 	if (ip->i_flag&ILOCK)
 * 		ip->i_count--;
 * 	else
 * 		iput(ip);
 * }
 */
/* KERNEL 57CC */
xstub2()
{
	register i;
}
#endif

#ifdef EM1024
/*
 * plan 68 M3: shared, write protected text of E810 and E811 programs (V7 text.c).  The text is its own piece of core
 * (x_caddr, x_size clicks = whole pages).  x_count = processes using it, x_ccount = those of them in core.
 * Differs from V7: swap space is allocated only when the text really leaves the core (x_daddr 0 until then); a text of a
 * traced or patched program (XTRC) is never joined by a later exec but keeps ITEXT; the lock of xexpand() is released by
 * xexpand() itself; a waiter for the lock looks again whether the entry still is the one it wanted.
 */

/* first click of the data of p: E810 shares the address space with the text, the data lie behind it */
xdbase(p)
struct proc *p;
{
	register struct text *xp;

	xp = p->p_textp;
	if (xp == NULL || (xp->x_flag & XSEP))
		return(0);
	return(xp->x_size);
}

xlock(xp)
register struct text *xp;
{

	while (xp->x_flag & XLOCK) {
		xp->x_flag |= XWANT;
		sleep((caddr_t)xp, PSWP);
	}
	xp->x_flag |= XLOCK;
}

xunlock(xp)
register struct text *xp;
{

	if (xp->x_flag & XWANT)
		wakeup((caddr_t)xp);
	xp->x_flag &= ~(XLOCK|XWANT);
}

/* the entry of ip that may be joined, or NULL */
struct text *
xfind(ip)
struct inode *ip;
{
	register struct text *xp;

	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (xp->x_iptr == ip && (xp->x_flag & XTRC) == 0)
			return(xp);
	return(NULL);
}

/* exec, before the old image is given up: will xalloc(ip) find an entry?  (an unused sticky one can be given up) */
xroom(ip)
struct inode *ip;
{
	register struct text *xp;

	if ((u.u_procp->p_flag & STRC) == 0 && xfind(ip))
		return(1);
	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (xp->x_iptr == NULL || xp->x_count == 0)
			return(1);
	return(0);
}

/*
 * Attach the current process to the text of ip (ts clicks, sep: separate instruction space, u.u_ex[1] bytes behind the
 * header of 16 bytes), reading it if nobody uses it yet.  The process has no data and no stack piece here.
 * The inode is locked (exec): nobody else can attach to a text while it is being read.
 * A failure leaves p_textp NULL or sets u_error; the caller ends the process then.
 */
xalloc(ip, ts, sep)
register struct inode *ip;
{
	register struct text *xp;
	register struct proc *p;
	register n;
	long len, off, cnt;

	p = u.u_procp;
loop:
	if ((p->p_flag & STRC) == 0 && (xp = xfind(ip))) {
		xlock(xp);
		if (xp->x_iptr != ip || (xp->x_flag & XTRC)) {
			xunlock(xp);
			goto loop;
		}
		xp->x_count++;
		p->p_textp = xp;
		if (xp->x_ccount == 0) {
			if (xexpand(xp) == 0) {
				xp->x_count--;	/* the swap copy and the entry stay as they were */
				p->p_textp = NULL;
				xunlock(xp);
				u.u_error = ENOMEM;
				return;
			}
		} else {
			xp->x_ccount++;
			xunlock(xp);
		}
		sureg(p);
		return;
	}
	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (xp->x_iptr == NULL)
			goto found;
	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (xp->x_count == 0) {
			xuntext(xp);
			goto loop;
		}
	printf("out of text\n");
	u.u_error = ENOMEM;
	return;

found:
	xp->x_flag = XLOAD|XLOCK;
	if (sep)
		xp->x_flag |= XSEP;
	if (p->p_flag & STRC)
		xp->x_flag |= XTRC;
	xp->x_count = 1;
	xp->x_ccount = 0;
	xp->x_daddr = 0;
	xp->x_size = ts;
	xp->x_iptr = ip;
	ip->i_flag |= ITEXT;
	ip->i_count++;
	p->p_textp = xp;
	if (xexpand(xp) == 0) {
		p->p_textp = NULL;
		xp->x_count = 0;
		xdrop(xp);
		u.u_error = ENOMEM;
		return;
	}
	p->p_flag |= SLOCK;
	for (n = 0; n < ts; n++)
		clearseg(xp->x_caddr + n);
	/* plan 68 M4: up to 32 KB at a time through a window at 0 of the data space; an overlay text is longer than 64 KB */
	if (u.u_ex[0] == (int)0xE831) {
		off = 48;
		len = (long)ts << 8;
	} else {
		off = 16;
		len = (unsigned)u.u_ex[1];
	}
	for (n = 0; len > 0; n += 8) {
		cnt = 32768L;
		if (len < cnt)
			cnt = len;
		u.u_xload = n + 1;
		sureg(p);
		u.u_base = 0;
		u.u_count = cnt;
		u.u_offset = off;
		u.u_segflg = 0;
		readi(ip);
		if (u.u_count || u.u_error)
			break;
		off += cnt;
		len -= cnt;
	}
	u.u_xload = 0;
	sureg(p);
	p->p_flag &= ~SLOCK;
	if (u.u_count && u.u_error == 0)
		u.u_error = EIO;
	if (u.u_error)
		xp->x_flag |= XTRC;	/* incomplete: nobody else gets it */
	xp->x_flag &= ~XLOAD;
	xp->x_flag |= XWRIT;
}

/*
 * Assure core for the text of the current process (V7 xexpand).  Entered with the text locked and x_ccount 0, returns
 * with it unlocked and counted -> 1.  Without core the process swaps itself out; swapin() brings the text back.
 * Without swap space either it is tried again each second, XTRIES times -> 0, still locked and not counted.
 */
#define	XTRIES	30

xexpand(xp)
register struct text *xp;
{
	register struct proc *p;
	register a;
	int n;

	p = u.u_procp;
	n = XTRIES;
	while ((xp->x_caddr = malloc(coremap, xp->x_size)) == NULL) {
		/* x_ccount is 0: xswap() does not touch the text, only the image needs swap space */
		if (a = malloc(swapmap, swblks(uwin(p->p_addr >> 4))))
			goto out;
		if (--n < 0)
			return(0);
		sleep((caddr_t)&lbolt, PSWP+1);
	}
	if ((xp->x_flag & XLOAD) == 0)
		swap(xp->x_daddr, xp->x_caddr, xp->x_size, B_READ);
	xp->x_ccount++;
	xunlock(xp);
	return(1);
out:
	if (savu(u.u_ssav)) {
		sureg(u.u_procp);
		return(1);
	}
	p = u.u_procp;
	xswap(p, 1, a);
	xunlock(xp);
	p->p_flag |= SSWAP;
	qswtch();
	/* no return */
}

/* swapin(), process 0: one more loaded user of xp, its core read from the swap device if it has none -> 0: no core */
xjoin(xp)
register struct text *xp;
{
	register x;

	xlock(xp);
	if (xp->x_ccount == 0) {
		if ((x = malloc(coremap, xp->x_size)) == NULL) {
			xunlock(xp);
			return(0);
		}
		xp->x_caddr = x;
		if ((xp->x_flag & XLOAD) == 0)
			swap(xp->x_daddr, x, xp->x_size, B_READ);
	}
	xp->x_ccount++;
	xunlock(xp);
	return(1);
}

/* give up the text of the current process (exec, exit) */
xfree()
{
	register struct text *xp;
	register struct inode *ip;

	if ((xp = u.u_procp->p_textp) == NULL)
		return;
	xlock(xp);
	u.u_procp->p_textp = NULL;
	ip = xp->x_iptr;
	/* not kept: not sticky, incomplete or patched (never joined again), or no swap space for a sticky one */
	if (--xp->x_count == 0 && ((ip->i_mode & ISVTX) == 0 || (xp->x_flag & XTRC) ||
	    (xp->x_ccount && xp->x_daddr == 0 && (xp->x_daddr = malloc(swapmap, ctod(xp->x_size))) == 0))) {
		if (xp->x_ccount) {
			xp->x_ccount = 0;
			mfree(coremap, xp->x_size, xp->x_caddr);
		}
		xdrop(xp);
	} else {
		xunlock(xp);
		xccdec(xp);	/* a sticky text goes to the swap device here */
	}
}

/*
 * Before the image of p goes out: make sure xccdec() will find swap space for its text.  Call it when the swap space
 * of the image is taken, without sleeping until xswap().  -> 0: no room, nothing changed.
 * Nothing to do when others stay loaded, unless the text is locked (xccdec() would sleep and they might leave).
 * A reserved copy is not yet written (XWRIT is still set); xdrop() frees it with the entry.
 */
xswroom(p)
struct proc *p;
{
	register struct text *xp;

	xp = p->p_textp;
	if (xp == NULL || xp->x_ccount == 0 || xp->x_daddr || (xp->x_ccount > 1 && (xp->x_flag & XLOCK) == 0))
		return(1);
	return((xp->x_daddr = malloc(swapmap, ctod(xp->x_size))) != 0);
}

/*
 * plan 68 M4c, for the choice of a victim in sched(): would the swap area refuse p now -- the copy of its text (as
 * xswroom() takes it) or its image?  Both are tried together and given back: nothing changes.
 */
xsfest(p)
register struct proc *p;
{
	register struct text *xp;
	register a, t;
	int i, n;

	t = 0;
	xp = p->p_textp;
	if (xp && xp->x_ccount && xp->x_daddr == 0 && (xp->x_ccount == 1 || (xp->x_flag & XLOCK)))
		t = ctod(xp->x_size);
	if (t && (a = malloc(swapmap, t)) == 0)
		return(1);
	n = swblks(uwin(p->p_addr >> 4));
	if (i = malloc(swapmap, n))
		mfree(swapmap, n, i);
	if (t)
		mfree(swapmap, t, a);
	return(i == 0);
}

/* one loaded user less; the last one writes the text out (if the swap copy is not good) and frees the core */
xccdec(xp)
register struct text *xp;
{
	extern char swstill;

	if (xp == NULL || xp->x_ccount == 0)
		return;
	xlock(xp);
	if (--xp->x_ccount == 0) {
		if ((xp->x_flag & XLOAD) == 0 && ((xp->x_flag & XWRIT) || xp->x_daddr == 0)) {
			xp->x_flag &= ~XWRIT;
			if (xp->x_daddr == 0 && (xp->x_daddr = malloc(swapmap, ctod(xp->x_size))) == 0)
				panic("out of swap space");
			swap(xp->x_daddr, xp->x_caddr, xp->x_size, B_WRITE);
			swstill = 0;	/* plan 68 M2: progress, see swfull */
		}
		mfree(coremap, xp->x_size, xp->x_caddr);
	}
	xunlock(xp);
}

/* release the entry of a text nobody uses and that is not in core; entered with it locked */
xdrop(xp)
register struct text *xp;
{
	register struct inode *ip;
	register struct text *q;

	ip = xp->x_iptr;
	if (xp->x_daddr)
		mfree(swapmap, ctod(xp->x_size), xp->x_daddr);
	xp->x_iptr = NULL;
	xunlock(xp);
	for (q = &text[0]; q < &text[NTEXT]; q++)
		if (q->x_iptr == ip)
			break;
	if (q == &text[NTEXT])
		ip->i_flag &= ~ITEXT;
	if (ip->i_flag & ILOCK)
		ip->i_count--;
	else
		iput(ip);
}

xuntext(xp)
register struct text *xp;
{

	xlock(xp);
	if (xp->x_iptr == NULL || xp->x_count) {
		xunlock(xp);
		return;
	}
	xdrop(xp);
}

/* umount: give up the unused (sticky) texts of device dev */
xumount(dev)
register dev;
{
	register struct text *xp;

	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (xp->x_iptr != NULL && dev == xp->x_iptr->i_dev)
			xuntext(xp);
}

/* the file ip is going to be written, removed or loses its sticky bit: give up its text if unused */
xrele(ip)
register struct inode *ip;
{
	register struct text *xp;

	if ((ip->i_flag & ITEXT) == 0)
		return;
	for (xp = &text[0]; xp < &text[NTEXT]; xp++)
		if (ip == xp->x_iptr)
			xuntext(xp);
}

/*
 * plan 68 M4: overlay programs E831.  The text of a process is one shared piece: the root (mapped from address 0) and
 * behind it the overlays 1..15 one after the other, all whole pages.  One overlay at a time is mapped behind the root.
 * The pages of each overlay are in u.u_ovn (a process without overlays has none), the mapped one is u.u_curov.
 */

/* pages of overlay k (1..15) of the u area q */
ovpg(q, k)
struct user *q;
{
	register n;

	n = q->u_ovn[k >> 1];
	if (k & 1)
		return(n & 15);
	return((n >> 4) & 15);
}

/* pages of the overlays 1..k-1 */
ovsum(q, k)
struct user *q;
register k;
{
	register i, n;

	n = 0;
	for (i = 1; i < k; i++)
		n += ovpg(q, i);
	return(n);
}

/* may the current process map overlay n?  (0 = none) */
ovok(n)
register unsigned n;
{

	if (n == 0)
		return(1);
	return(n <= 15 && ovpg(&u, n) != 0);
}

/*
 * sc #80H (trap.c): r0 = overlay 0..15 to map, the old number is returned in r0, nothing else changes.  A number of an
 * overlay the program does not have, or a program without overlays, is SIGSEG; nothing is switched then.
 * The valid switches are done by _ovfast (mapinit.s).
 */
ovsw()
{
	register unsigned n;

	n = u.u_ar0[0];
	if (((unsigned *)0xF000)[49] == 0 || ovok(n) == 0) {
		psignal(u.u_procp, SIGSEG);
		return;
	}
	u.u_ar0[0] = u.u_curov;
	u.u_curov = n;
	ovmap();
}

/* click c (256 bytes) of the instruction space of the current process -> click of its text, -1 when nothing is there */
txclick(c)
register c;
{
	register struct text *xp;
	register k;
	int all, rc, n;

	xp = u.u_procp->p_textp;
	all = 0;
	if (xp->x_flag & XSEP)
		all = ovsum(&u, 16);
	rc = xp->x_size - (all << 4);		/* clicks of the root */
	if (c < rc)
		return(c);
	k = u.u_curov;
	if (all == 0 || k == 0)
		return(-1);
	n = ovpg(&u, k);
	c -= rc;
	if (c >= (n << 4))
		return(-1);
	n = ovsum(&u, k);
	return(rc + (n << 4) + c);
}

/*
 * n bytes (even) at the even address from of the INSTRUCTION space of the current process into the kernel -> 0, -1.
 * With one address space this is copyin.  Behind the root the mapped overlay is read (plan 68 M4).
 */
copyiin(from, to, n)
register unsigned from;
register int *to;
register n;
{
	register struct text *xp;
	register c;

	xp = u.u_procp->p_textp;
	if (xp == NULL || (xp->x_flag & XSEP) == 0)
		return(copyin((caddr_t)from, (caddr_t)to, n));
	c = txclick(from >> 8);
	if (c < 0)
		return(-1);
	/* words behind the end of the text read as 0 (fpemu fetches 4 words, an instruction may be the last one) */
	for (; n > 0; n -= 2, from += 2) {
		c = txclick(from >> 8);
		*to++ = c < 0 ? 0 : mpeek(xp->x_caddr + c, from & 0xFE);
	}
	return(0);
}

/* a word of the instruction space, -1 when there is none (as fuword) */
fuiword(a)
unsigned a;
{
	int w;

	if (copyiin(a, &w, 2))
		return(-1);
	return(w);
}
#endif
