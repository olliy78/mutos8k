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

/* KERNEL 623C */
tcioctl(dev, cmd, addr, flag)
dev_t dev;
{
	if (ttioccomm(cmd, &ttyt[minor(dev)], addr, dev) == 0)
		u.u_error = ENOTTY;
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
			*cp++ = c & 0x7F;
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

/* KERNEL 6384 */
putchar(c)
register c;
{
	register s, t;
	register struct rkmbx *hp;
	register char *bp;

	if (c) {
		*conptr++ = c;
		if (conptr >= conend)
			conptr = conlog;
	}
	hp = &ttyhw[0];
	bp = ttyobuf[0];
	t = 10000;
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
