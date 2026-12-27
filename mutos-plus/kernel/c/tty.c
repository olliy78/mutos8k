/* tty.c -- terminal lines through the mailbox (kernel mutos_1216, 60CC..6432 and 6D44..7E16 as far as rebuilt).
 *
 * Origin:   partial
 * Source:   The wrappers tcopen..tcioctl call the generic tty routines (ttyopen, ttyclose, ttread, ttwrite, ttyinput, ttioccomm, ttychars,
 *           ttstart: those are in tty2.c) and have the shape of the line driver wrappers of V7 / the TUHS collection
 *           Research/Torsten_Hippe_v7 (usr/sys/dev/kl.c klopen / klclose / klread / klrint / klxint / klioctl; V7 dc.c dcread / dcxint):
 *           measured 33..67% on these short functions (tcopen 44% against the Hippe klopen).  tcstart, ttxfer, putchar, ttyinit
 *           (mailbox output, console log) are MUTOS own; System III kl.c has a putchar of another form (31%).  The terminal hardware
 *           coupling (one mailbox entry per line, ttyhw, D26A, 14 bytes, to the U880 side) is MUTOS own; WEGA dev/ttydev.c / siok.c: 13% / 11%.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): tcopen 51% (noise: against mpxchan), tcclose 62%, tcioctl 67%,
 *           tcxint 53%, tcrint 39%, tcread / tcwrite 33%; tcstart 22%, ttxfer 8%, putchar 10%, ttyinit 9%; file similarity V7 kl.c 25%,
 *           System III 15%.
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/tty.md.
 * Deviations: tc* bodies adapted to the mailbox; tcstart / ttxfer / putchar / ttyinit have no counterpart.
 *           tcstart was called ttstart before: that name now belongs to the generic start routine of tty2.c (collection name, formerly ttkick).
 *
 * Handassembler: nothing here (getc/putc are in pipe.c).  Screen log of the console: conptr 8C96 (ring 8DE8..8E68).
 * Structure of the tty: h/tty.h.  Names of the wrappers (60CC..623C) assigned freely (tc...), the V7 names carry the core functions. */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "inode.h"
#include "proc.h"
#include "file.h"
#include "tty.h"

extern struct rkmbx ttyhw[4];		/* D26A */
extern char ttyobuf[4][80];		/* D2A2 */
#ifdef PLUSCFG
/* plan 65 L4 (capability 3): block delivery of the received characters.  One posted receive request per open line (class 2 unit 4 + line,
   direction 0), answered by mutoscpa with up to 64 characters in ttyibuf and the count in mb_cnt; the vector is the old receive vector of the line. */
extern struct rkmbx ttyrx[2];		/* bss.s: tty1 and tty2, index d - 1 */
extern char ttyibuf[2][64];		/* bss.s: 2 x 64 B */
#endif
extern char *conptr;			/* 8C96 */
extern char conlog[];			/* 8DE8 */
extern char conend[];			/* 8E68 */
int tcstart(), ttrstrt();

/* KERNEL 60CC */
tcopen(dev, flag)
dev_t dev;
{
	register struct tty *tp;
	register struct rkmbx *hp;
	register d;

	d = minor(dev);
	if (d >= NTTY) {
		u.u_error = ENXIO;
		return;
	}
	tp = &ttyt[d];
	tp->t_addr = ttyobuf[d];
	hp = &ttyhw[d];
	tp->t_hwp = hp;
	tp->t_hwf = 0;
	tp->t_oproc = tcstart;
	if ((tp->t_state & ISOPEN) == 0) {
		tp->t_state = 0x14;
		tp->t_flags = 0x518;
		if (d)
			hp->mb_stat = 1;
		ttychars(tp);
#ifdef PLUSCFG
		if (d >= 1 && d <= 2 && ttyrx[d - 1].mb_cmd == 0)
			tcrxreq(d);
#endif
	} else if ((tp->t_state & XCLUDE) && u.u_uid) {
		u.u_error = EBUSY;
		return;
	}
	ttyopen(dev, tp);
}

/* KERNEL 616C */
tcclose(dev)
dev_t dev;
{
	register struct tty *tp;

	tp = &ttyt[minor(dev)];
	ttyclose(tp);
}

/* KERNEL 618E */
tcread(dev)
dev_t dev;
{
	ttread(&ttyt[minor(dev)]);
#ifdef PLUSCFG
	tcrxkick(&ttyt[minor(dev)]);
#endif
}

/* KERNEL 61B0 */
tcwrite(dev)
dev_t dev;
{
	ttwrite(&ttyt[minor(dev)]);
}

/* KERNEL 61D2 */
tcxint(dev)
dev_t dev;
{
	register struct tty *tp;

	tp = &ttyt[minor(dev)];
	ttstart(tp);
	if (tp->t_outq.c_cc == 0 || tp->t_outq.c_cc <= 50)
		wakeup(&tp->t_outq);
}

#ifdef PLUSCFG
/* post the receive request of line d = 1 or 2 (mb_unit 4 + d, read, ttyibuf[d - 1], capacity 64) */
tcrxreq(d)
register d;
{
	register struct rkmbx *hp;

	hp = &ttyrx[d - 1];
	hp->mb_cmd = 4;
	hp->mb_unit = 4 + d;
	hp->mb_dir = 0;
	hp->mb_stat = 0;
	hp->mb_seg = 0;
	hp->mb_addr = ttyibuf[d - 1];
	hp->mb_cnt = 64;
	mapalloc(hp, 4);
}

/* the request withheld by tcrint is posted when the reader (tcread) has emptied the raw queue far enough (or tcioctl flushed it) */
tcrxkick(tp)
register struct tty *tp;
{
	register s;

	s = spl5();
	if ((tp->t_hwf & 1) && tp->t_rawq.c_cc < TTYHOG / 5) {
		tp->t_hwf &= ~1;
		tcrxreq(minor(tp->t_dev));
	}
	splx(s);
}

/* KERNEL 620E (plus: the answer of the posted request is a block, else one character in the high byte of ch as before) */
tcrint(dev, ch)
dev_t dev;
register unsigned ch;
{
	register c;
	register struct tty *tp;
	register struct rkmbx *hp;
	register char *cp;

	tp = &ttyt[minor(dev)];
	c = minor(dev);
	hp = &ttyrx[c - 1];
	if (c >= 1 && c <= 2 && hp->mb_cmd != 0 && hp->mb_stat != 0) {
		cp = ttyibuf[c - 1];
		c = hp->mb_cnt;
		if (c > 64)
			c = 64;
		while (c-- > 0)
			ttyinput(*cp++ & 0377, tp);
		/* backpressure (plan 65 L4): while the reader leaves much in the raw queue the request is withheld; the ring of mutoscpa fills up, RTS (tty1) drops */
		if (tp->t_rawq.c_cc >= TTYHOG / 2)
			tp->t_hwf |= 1;
		else
			tcrxreq(minor(dev));
		return;
	}
	c = ch >> 8;
	ttyinput(c, tp);
}
#else
/* KERNEL 620E */
tcrint(dev, ch)
dev_t dev;
register unsigned ch;
{
	register c;
	register struct tty *tp;

	tp = &ttyt[minor(dev)];
	c = ch >> 8;
	ttyinput(c, tp);
}
#endif

/* KERNEL 623C */
tcioctl(dev, cmd, addr, flag)
dev_t dev;
{
	if (ttioccomm(cmd, &ttyt[minor(dev)], addr, dev) == 0)
		u.u_error = ENOTTY;
#ifdef PLUSCFG
	tcrxkick(&ttyt[minor(dev)]);		/* TIOCFLUSH may have emptied the raw queue */
#endif
}

/* KERNEL 6274 */
tcstart(tp)
register struct tty *tp;
{
	register c, n;
	register char *cp;
	register struct rkmbx *hp;

	hp = tp->t_hwp;
	cp = tp->t_addr;
	if (hp->mb_stat == 0 || (tp->t_state & TTSTOP) || (tp->t_xstate & XPAGE1))
		return;
	n = 0;
	while (n < 0x50) {
		if ((c = getc(&tp->t_outq)) < 0)
			break;
		if (tp->t_flags & 0x20)
#ifdef PLUSCFG
			*cp++ = c;		/* plan 65 L4: raw output keeps all 8 bits */
#else
			*cp++ = c & 0x7F;
#endif
		else if (c <= 0x7F)
			*cp++ = c;
		else if (c == 0x80) {
			tp->t_xstate |= XPAGE1;
			break;
		} else {
			timeout(ttrstrt, tp, (c & 0x7F) + 4);
			tp->t_state |= TIMEOUT;
			break;
		}
		if (n++ > 40 && c == '\n')
			break;
	}
	if ((tp->t_ocnt = n) > 0)
		ttxfer(tp);
	if (c < 0 && (tp->t_state & ASLEEP)) {
		tp->t_state &= ~ASLEEP;
		wakeup(&tp->t_outq);
	}
}

/* KERNEL 633A */
ttxfer(tp)
register struct tty *tp;
{
	register struct rkmbx *hp;

	hp = tp->t_hwp;
	hp->mb_cmd = 4;
	hp->mb_unit = minor(tp->t_dev);
	hp->mb_stat = 0;
	hp->mb_seg = 0;
	hp->mb_addr = tp->t_addr;
	hp->mb_cnt = tp->t_ocnt;
	hp->mb_dir = 1;
	mapalloc(hp, 4);
}

#ifdef PLUSCFG
/*
 * plan 70 P1: polls for the previous character before it is given up.  The 10000 rounds of the original (86 ms at 4 MHz,
 * 43 ms at 8 MHz) are shorter than a scroll or a floppy job of the U880 (measured: up to 0.8 s): characters were lost and
 * a tty output on the busy mailbox stops mutoscpa (fatal error B).  1000000 rounds (long counter) take more than 5 s at 8 MHz.
 */
#define PUTWAIT	1000000L
#endif

/* KERNEL 6384 */
putchar(c)
register c;
{
#ifdef PLUSCFG
	register s;
	long t;
#else
	register s, t;
#endif
	register struct rkmbx *hp;
	register char *bp;

	if (c) {
		*conptr++ = c;
		if (conptr >= conend)
			conptr = conlog;
	}
	hp = &ttyhw[0];
	bp = ttyobuf[0];
#ifdef PLUSCFG
	t = PUTWAIT;
#else
	t = 10000;
#endif
	/* one condition instead of do { if () break; } while (--t): only this form gets the DJNZ of the kernel */
	while (hp->mb_stat == 0 && --t != 0)
		;
	if (c == 0)
		return;
	s = splx(7);
	hp->mb_cmd = 4;
	hp->mb_unit = 0;
	hp->mb_stat = 0;
	hp->mb_seg = 0;
	hp->mb_addr = bp;
	hp->mb_cnt = 1;
	hp->mb_dir = 0x81;
	*bp = c;
	if (c == '\n') {
		*++bp = '\r';
		hp->mb_cnt = 2;
	}
	mapalloc(hp, 4);
	putchar(0);
	hp->mb_stat = 1;
	splx(s);
}

/* KERNEL 6432 */
ttyinit()
{
	register struct rkmbx *hp;

	hp = &ttyhw[0];
	hp->mb_stat = 1;
}
