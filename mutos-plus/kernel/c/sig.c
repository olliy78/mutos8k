/* sig.c -- signals and process tracing (kernel mutos_1216, 0B3A..1122): signal, psignal, issig, stop, psig, fsig,
 * core, grow, ptrace, procxmt.
 *
 * Origin:   complete
 * Source:   UNIX V7 usr/sys/sys/sig.c (all 10 functions; grow() is an empty stub here, core() and procxmt() are
 *           adapted to the Z8001 memory model).  System III pdp11 uts/os/sig.c is less similar.
 *           Closest known relative: TUHS collection Research/Torsten_Hippe_v7 (assembled 1995 from unknown sources; not the
 *           author) - matches MAX_PROC (PROC_MAX) in signal / stop / ptrace (fremd.md 4.1 no. 9).
 * Evidence: measured with tools/herkunft/herkunft.py (level abs).  H2, before the restoration: module 82% against V7 (10 of 10
 *           functions >= 50%), 73% against System III PDP-11 (issig, fsig, psignal 100% against V7).  After it:
 *           file 82% V7 / 70% System III.  Same string ("core").
 * Roundtrip: cc -O in the guest, per function against mutos_1216: 10 of 10 byte-identical.  Details: doc/herkunft/sig.md
 * Deviations: MAX_PROC instead of &proc[NPROC]; ip_addr is an int (16-bit user addresses); arguments of ptrace in
 *           another order; core() writes the u area and the data+stack segment of the Z8001 layout; procxmt without
 *           the separate I/D requests and with the Z8001 register map; grow() empty; see doc/herkunft/sig.md.
 *
 * NSIG 17: signal n in 1..16 (bit n-1 in the word p_sig), u_signal[17] at u+D2.  core() is at 0D56 in the kernel (behind
 * fsig).  Data: ipc (V7 struct ipc) = A620: ip_lock A620, ip_req A622, ip_addr A624, ip_data A626; text 8A10 "core".
 * Earlier notes (K6b) called 0F12 `core` -- it is procxmt (counterpart of ptrace); core itself is 0D56.
 * Assembler: savfp (03F8) / restfp (03FE) are in mch.s. */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "proc.h"
#include "text.h"
#include "inode.h"
#include "reg.h"
#ifdef EM1024
#include "buf.h"
#include "tty.h"
#endif

/*
 * Priority for tracing
 */
#define	IPCPRI	PZERO

extern char regloc[];

/*
 * Tracing variables.
 * Used to pass trace command from
 * parent to child being traced.
 * This data base cannot be
 * shared and is locked
 * per user.
 */
struct ipc {
	int	ip_lock;
	int	ip_req;
	int	ip_addr;	/* MUTOS: int (V7: int *), user addresses are 16 bit */
	int	ip_data;
} ipc;

#ifdef EM1024
/* plan 69: the job control entry of p */
struct pjob *
pjof(p)
struct proc *p;
{
	return(&pjob[p - proc]);
}

/* -> the process pid, 0: none */
struct proc *
jfind(pid)
register pid;
{
	register struct proc *p;

	for (p = &proc[0]; p <= MAX_PROC; p++)
		if (p->p_stat && p->p_pid == pid)
			return(p);
	return(0);
}

/* -> 1: process group pg is led by a process of another user that is not a child */
jalien(pg)
{
	register struct proc *p;

	if (u.u_uid == 0 || (p = jfind(pg)) == 0 || p->p_pgrp != pg)
		return(0);
	return(p->p_uid != u.u_uid && p->p_ppid != u.u_procp->p_pid);
}

/* J2: the stop character: SIGTSTP to the job control processes of the terminal group (called at interrupt level) */
jsusp(pg)
register pg;
{
	register struct proc *p;

	if (pg == 0)
		return;
	for (p = &proc[0]; p <= MAX_PROC; p++)
		if (p->p_pgrp == pg && (pjof(p)->pj_flag & PJJOB))
			psignal(p, SIGTSTP);
}

/* J2: -> 1: the current process is in a background job of its controlling terminal tp */
jbg(tp)
register struct tty *tp;
{
	register struct proc *p;

	p = u.u_procp;
	return(tp == u.u_ttyp && p->p_pgrp != tp->t_pgrp && (pjof(p)->pj_flag & PJJOB));
}

/* J2: -> 1: signal n of the current process would have no effect (ignored or blocked) */
jdeaf(n)
{
	return((sigfun(n) & 1) || jmasked(u.u_procp, n));
}

/*
 * J2 (2.11BSD ttread): a background job that reads its terminal gets SIGTTIN, EIO if it would not stop (ignored, or
 * orphaned: a child of init).  Waits on lbolt, sleep() stops the process.  -> 1: the read fails.
 */
jttin(tp)
register struct tty *tp;
{
	while (jbg(tp)) {
		if (jdeaf(SIGTTIN) || u.u_procp->p_ppid == 1) {
			u.u_error = EIO;
			return(1);
		}
		signal(u.u_procp->p_pgrp, SIGTTIN);
		sleep((caddr_t)&lbolt, TTIPRI);
	}
	return(0);
}

/*
 * J2 (2.11BSD): SIGTTOU before a background job changes or (LTOSTOP) writes the terminal; deaf or orphaned: go on.
 * -> 1: it was sent, the caller asks again (LTOSTOP may be off by then).
 */
jttou(tp)
register struct tty *tp;
{
	if (jbg(tp) == 0 || jdeaf(SIGTTOU) || u.u_procp->p_ppid == 1)
		return(0);
	signal(u.u_procp->p_pgrp, SIGTTOU);
	sleep((caddr_t)&lbolt, TTOPRI);
	return(1);
}

/*
 * plan 69 J3, signal masks: pj_mask holds the signals 1..16 (bit n-1), pj_mask2 the signals NSIG.. (SBIT).  A blocked
 * signal stays pending: it does not wake a sleeper, sleep() does not return early for it, issig() does not see it.
 */
jmasked(p, n)
register struct proc *p;
register n;
{
	if (n < NSIG)
		return(pjof(p)->pj_mask & (1<<(n-1)));
	return(pjof(p)->pj_mask2 & SBIT(n));
}

/* -> nonzero: a pending signal of p is not blocked */
jpend(p)
register struct proc *p;
{
	register struct pjob *q;

	q = pjof(p);
	return((p->p_sig & ~q->pj_mask) | (q->pj_sig & ~q->pj_mask2));
}

/* set the mask of the current process (hi: signals NSIG.., lo: 1..16); SIGKILL and SIGSTOP cannot be blocked */
jsetmk(hi, lo)
{
	register struct pjob *q;

	q = pjof(u.u_procp);
	q->pj_mask2 = hi & ~SBIT(SIGSTOP);
	q->pj_mask = lo & ~(1<<(SIGKIL-1));
}

/* leave sigpause(): its old mask again */
jrest()
{
	if (u.u_jres[0] & JPAUSE) {
		u.u_jres[0] &= ~JPAUSE;
		jsetmk(u.u_jres[2], u.u_jres[3]);
	}
}

/* a blocked signal of a fault (trap) would fault for ever: unblock it and take the default action */
jfault(n)
register n;
{
	register struct pjob *q;

	if (n == 0 || n >= NSIG || jmasked(u.u_procp, n) == 0)
		return;
	q = pjof(u.u_procp);
	q->pj_mask &= ~(1<<(n-1));
	u.u_signal[n] = 0;
	u.u_jres[1] &= ~(1<<(n-1));
}

/*
 * plan 69: psig() of the EM1024 kernel.  Calls the handler of the pending signal and returns 0, else the signal whose
 * default action psig() takes.  A handler set by sigstay() (sigvec of the libc) stays and its signal is blocked while it
 * runs; then, and after sigpause(), the signal frame carries the mask that sigret restores.
 */
jpsig(n)
register n;
{
	register struct proc *rp;
	register struct pjob *q;
	int p, stay, ext, hi, lo;

	rp = u.u_procp;
	q = pjof(rp);
	if (n == 0) {
		jrest();
		return(0);
	}
	stay = n < NSIG ? u.u_jres[1] & (1<<(n-1)) : u.u_jres[0] & SBIT(n);
	p = sigfun(n);
	if (n >= NSIG && p == 0) {
		/* no core, no exit.  Traced: dropped; else it stays for issig() (it arrived just now) */
		if (rp->p_flag&STRC)
			clrsig(rp, n);
		jrest();
		return(0);
	}
	clrsig(rp, n);
	if (p == 0) {
		jrest();
		return(n);
	}
	if (n >= NSIG && (p & 1)) {
		jrest();
		return(0);
	}
	u.u_error = 0;
	if (stay == 0) {
		if (n >= NSIG) {
			u.u_sig2[n-NSIG] = 0;
			if (n == SIGCHLD)
				q->pj_flag &= ~PJCHLD;
		} else if (n != SIGINS && n != SIGTRC)
			u.u_signal[n] = 0;
	}
	ext = stay;
	hi = q->pj_mask2;
	lo = q->pj_mask;
	if (u.u_jres[0] & JPAUSE) {
		u.u_jres[0] &= ~JPAUSE;
		ext = 1;
		hi = u.u_jres[2];
		lo = u.u_jres[3];
	}
	if (stay) {
		if (n < NSIG)
			q->pj_mask |= 1<<(n-1);
		else
			q->pj_mask2 |= SBIT(n);
	}
	sendsig((caddr_t)p, n, ext, hi, lo);
	return(0);
}

/* take signal n off the pending ones of p */
clrsig(p, n)
register struct proc *p;
register n;
{
	if (n < NSIG)
		p->p_sig &= ~(1<<(n-1));
	else
		pjof(p)->pj_sig &= ~SBIT(n);
}

/* disposition of signal n of the current process */
sigfun(n)
register n;
{
	return(n < NSIG ? u.u_signal[n] : u.u_sig2[n-NSIG]);
}

/*
 * plan 69: stop the current process (job control, no trace).  The parent is woken (wait3) and gets SIGCHLD if it
 * catches it.  SIGCONT and SIGKIL set it running again (psignal).  Callers must not be on a sleep queue: p_link would
 * be used twice and a wakeup would run the stopped process.
 */
jstop(n)
{
	register struct proc *p, *pp;
	register struct pjob *q;

	p = u.u_procp;
	q = pjof(p);
	q->pj_stop = n;
	q->pj_flag &= ~PJWTD;
	p->p_stat = SSTOP;
	for (pp = &proc[0]; pp <= MAX_PROC; pp++)
		if (pp->p_pid == p->p_ppid) {
			wakeup((caddr_t)pp);
			jchild(pp);
			break;
		}
	swtch();
}

/* tell the parent pp about a change of a child */
jchild(pp)
register struct proc *pp;
{
	if (pjof(pp)->pj_flag & PJCHLD)
		psignal(pp, SIGCHLD);
}
#endif

/*
 * Send the specified signal to
 * all processes with 'pgrp' as
 * process group.
 * Called by tty.c for quits and
 * interrupts.
 */
/* KERNEL 0B3A */
signal(pgrp, sig)
register pgrp;
{
	register struct proc *p;

	if(pgrp == 0)
		return;
	for(p = &proc[0]; p <= MAX_PROC; p++)	/* MUTOS: MAX_PROC (V7: p < &proc[NPROC]) */
		if(p->p_pgrp == pgrp)
			psignal(p, sig);
}

/*
 * Send the specified signal to
 * the specified process.
 */
/* KERNEL 0B6E */
psignal(p, sig)
register struct proc *p;
register sig;
{

#ifdef EM1024
	register struct pjob *q;

	if((unsigned)sig >= NSIGX)
		return;
	if(sig >= NSIG) {
		/* plan 69: a continue cancels pending stops, a stop a pending continue */
		q = pjof(p);
		if (sig == SIGCONT)
			q->pj_sig &= ~STOPSET;
		else if (SBIT(sig) & STOPSET)
			q->pj_sig &= ~SBIT(SIGCONT);
		q->pj_sig |= SBIT(sig);
	} else if(sig)
		p->p_sig |= 1<<(sig-1);
	/* plan 69: only these two run a process stopped by job control (a traced one is run by ptrace) */
	if (p->p_stat == SSTOP && (p->p_flag&STRC) == 0 && (sig == SIGCONT || sig == SIGKIL))
		setrun(p);
	if (sig && jmasked(p, sig))	/* J3: it stays pending, the sleeper is not woken */
		return;
#else
	if((unsigned)sig >= NSIG)
		return;
	if(sig)
		p->p_sig |= 1<<(sig-1);
#endif
	if(p->p_pri > PUSER)
		p->p_pri = PUSER;
	if(p->p_stat == SSLEEP && p->p_pri > PZERO)
		setrun(p);
}

/*
 * Returns true if the current
 * process has a signal to process.
 * This is asked at least once
 * each time a process enters the
 * system.
 * A signal does not do anything
 * directly to a process; it sets
 * a flag that asks the process to
 * do something to itself.
 */
/* KERNEL 0BC8 */
issig()
{
	register n;
	register struct proc *p;
#ifdef EM1024
	register struct pjob *q;
	register d;

	p = u.u_procp;
	q = pjof(p);
	while(jpend(p)) {
		n = fsig(p);
		if (p->p_flag&STRC)
			return(n);
		d = sigfun(n);
		if ((d&1) == 0 && (n < NSIG || d))
			return(n);
		clrsig(p, n);
		/*
		 * plan 69: default action of the job control signals: stop, or nothing (SIGCONT, SIGCHLD).  A child
		 * of init is not stopped from the terminal (nobody would continue it), init and the swapper never.
		 */
		if (d == 0 && n >= NSIG && (SBIT(n) & STOPSET) && p->p_pid > 1 && (n == SIGSTOP || p->p_ppid != 1))
			jstop(n);
	}
#else

	p = u.u_procp;
	while(p->p_sig) {
		n = fsig(p);
		if((u.u_signal[n]&1) == 0 || (p->p_flag&STRC))
			return(n);
		p->p_sig &= ~(1<<(n-1));
	}
#endif
	return(0);
}

/*
 * Enter the tracing STOP state.
 * In this state, the parent is
 * informed and the process is able to
 * receive commands from the parent.
 */
/* KERNEL 0C18 */
stop()
{
	register struct proc *pp, *cp;

loop:
	cp = u.u_procp;
	if(cp->p_ppid != 1)
	for (pp = &proc[0]; pp <= MAX_PROC; pp++)	/* MUTOS: MAX_PROC */
		if (pp->p_pid == cp->p_ppid) {
			wakeup((caddr_t)pp);
			cp->p_stat = SSTOP;
			swtch();
			if ((cp->p_flag&STRC)==0 || procxmt())
				return;
			goto loop;
		}
	exit(fsig(u.u_procp));
}

/*
 * Perform the action specified by
 * the current signal.
 * The usual sequence is:
 *	if(issig())
 *		psig();
 */
/* KERNEL 0C7C */
psig()
{
	register n, p;
	register struct proc *rp;

	rp = u.u_procp;
	if (u.u_fpsaved==0) {
		savfp(u.u_fparea);	/* MUTOS: V7 savfp(&u.u_fps) */
		u.u_fpsaved = 1;
	}
	if (rp->p_flag&STRC)
		stop();
	n = fsig(rp);
#ifdef EM1024
	if ((n = jpsig(n)) == 0)	/* plan 69: handlers, the mask; 0: nothing left to do */
		return;
#else
	if (n==0)
		return;
	rp->p_sig &= ~(1<<(n-1));
	if((p=u.u_signal[n]) != 0) {
		u.u_error = 0;
		if(n != SIGINS && n != SIGTRC)
			u.u_signal[n] = 0;
		sendsig((caddr_t)p, n);
		return;
	}
#endif
	switch(n) {

	case SIGQUIT:
	case SIGINS:
	case SIGTRC:
	case SIGIOT:
	case SIGEMT:
	case SIGFPT:
	case SIGBUS:
	case SIGSEG:
	case SIGSYS:
		if(core())
			n += 0200;
	}
	exit(n);
}

/*
 * find the signal in bit-position
 * representation in p_sig.
 */
/* KERNEL 0D2C */
fsig(p)
struct proc *p;
{
	register n, i;

	n = p->p_sig;
#ifdef EM1024
	n &= ~pjof(p)->pj_mask;
#endif
	for(i=1; i<NSIG; i++) {
		if(n & 1)
			return(i);
		n >>= 1;
	}
#ifdef EM1024
	n = pjof(p)->pj_sig;
	n &= ~pjof(p)->pj_mask2;
	for(i=NSIG; i<NSIGX; i++) {
		if(n & 1)
			return(i);
		n >>= 1;
	}
#endif
	return(0);
}

/*
 * Create a core image on the file "core"
 * If you are looking for protection glitches,
 * there are probably a wealth of them here
 * when this occurs to a suid command.
 *
 * It writes USIZE block of the
 * user.h area followed by the entire
 * data+stack segments.
 */
/* KERNEL 0D56 */
core()
{
	register struct inode *ip;
	register s;	/* MUTOS: int (V7: unsigned) */
#ifdef EM1024
	struct buf *bp;
#endif
	extern schar();

	u.u_error = 0;
	u.u_dirp = "core";
	ip = namei(schar, 1);
	if(ip == NULL) {
		if(u.u_error)
			return(0);
		ip = maknode(0666);
		if (ip==NULL)
			return(0);
	}
	if(!access(ip, IWRITE) &&
	   (ip->i_mode&IFMT) == IFREG &&
	   u.u_uid == u.u_ruid) {
		itrunc(ip);
		u.u_offset = 0;
		u.u_base = (caddr_t)&u;
		u.u_count = 0x400;	/* MUTOS: ctob(USIZE) of V7 = the 0x400 byte u area */
		u.u_segflg = 1;
		writei(ip);
		/* MUTOS (Z8001): data size from u_dsize, stack segment from the saved SP (u_ar0[8]); V7 computes
		 * s = u.u_procp->p_size - USIZE and calls estabur((unsigned)0, s, (unsigned)0, 0, RO) */
		u.u_base = 0;
#ifdef EM1024
		u.u_base = (caddr_t)(xdbase(u.u_procp) << 8);	/* plan 68 M3: without the shared text (V7) */
#endif
		u.u_count = u.u_dsize << 8;
		u.u_segflg = 0;
		writei(ip);
		s = u.u_ar0[8] & 0xFF00;
#ifdef EM1024
		/* plan 68 M2: a stack pointer below the stack piece (overflow): zeros up to the piece, the format stays */
		if (u.u_ssize)
			while ((unsigned)s && (unsigned)s < (u.u_stkb << 8) && u.u_error == 0) {
				bp = geteblk();
				clrbuf(bp);
				u.u_segflg = 1;
				u.u_base = (caddr_t)bp->b_un.b_addr;
				u.u_count = (u.u_stkb << 8) - (unsigned)s;
				if (u.u_count > 256)
					u.u_count = 256;
				s += u.u_count;
				writei(ip);
				u.u_segflg = 0;
				brelse(bp);
			}
#endif
		u.u_base = (caddr_t)s;
		u.u_count = 0 - s;
		writei(ip);
	}
	iput(ip);
	return(u.u_error==0);
}

/*
 * grow the stack to include the SP
 * true return if successful.
 */
/* mutos-plus (plan 62 O2): left out, its two calls (machdep.c sendsig, trap.c) are gone */
#ifndef PLUSCFG
/* KERNEL 0E38 */
grow()
{
	register i;
	/* MUTOS: the Z8001 kernel does not grow the stack segment; V7 body (grow(sp), estabur, expand, copyseg,
	 * clearseg) is absent, the function only returns 0 */

	return(0);
}
#endif

#ifdef EM1024
/*
 * plan 68 M2 (V7 grow): page pg of the address space was touched in the warning page of the stack (or a signal frame is
 * going there): give the stack piece one page below the lowest page needed.  It never comes closer to the data than one
 * invalid page; then the warning goes and the next step down is a violation (SIGSEG).  -> 1: grown.
 */
grow(pg)
register pg;
{
	register struct proc *p;
	register n;
	int sp, pd, db;

	p = u.u_procp;
	if (p->p_ssize == 0)		/* flat image */
		return(0);
	db = xdbase(p);			/* plan 68 M3 */
	pd = (db + p->p_dsize) >> 4;
	sp = (unsigned)u.u_ar0[8] >> 12;
	if (sp >= pd && sp < pg)
		pg = sp;
	if (pg < pd)
		return(0);
	n = (17 - pg) << 4;
	if (n > 240 - db - p->p_dsize)
		n = 240 - db - p->p_dsize;
	if (n <= p->p_ssize)
		return(0);
	if (expand(p->p_dsize, n) == 0)
		return(0);
	u.u_ssize = n;
	u.u_stkb = 256 - n;
	return(1);
}
#endif

/*
 * sys-trace system call.
 */
/* KERNEL 0E42 */
ptrace()
{
	register struct proc *p;
	register struct a {
		int	req;	/* MUTOS: order req,pid,addr,data (V7: data,pid,addr,req) */
		int	pid;
		int	addr;	/* MUTOS: int (V7: int *) */
		int	data;
	} *uap;

	uap = (struct a *)u.u_ap;
	if (uap->req <= 0) {
		u.u_procp->p_flag |= STRC;
		return;
	}
	for (p=proc; p <= MAX_PROC; p++)	/* MUTOS: MAX_PROC (V7: p < &proc[NPROC]) */
		if (p->p_stat==SSTOP
#ifdef EM1024
		 && (p->p_flag&STRC)	/* plan 69: not a process stopped by job control */
#endif
		 && p->p_pid==uap->pid
		 && p->p_ppid==u.u_procp->p_pid)
			goto found;
	u.u_error = ESRCH;
	return;

    found:
	while (ipc.ip_lock)
		sleep((caddr_t)&ipc, IPCPRI);
	ipc.ip_lock = p->p_pid;
	ipc.ip_data = uap->data;
	ipc.ip_addr = uap->addr;
	ipc.ip_req = uap->req;
	p->p_flag &= ~SWTED;
	setrun(p);
	while (ipc.ip_req > 0)
		sleep((caddr_t)&ipc, IPCPRI);
	u.u_r.r_val1 = ipc.ip_data;
	if (ipc.ip_req < 0)
		u.u_error = EIO;
	ipc.ip_lock = 0;
	wakeup((caddr_t)&ipc);
}

/*
 * Code that the child process
 * executes to implement the command
 * of the parent process in tracing.
 */
/* KERNEL 0F12 */
procxmt()
{
	register int i;
	register *p;
	register struct text *xp;

	if (ipc.ip_lock != u.u_procp->p_pid)
		return(0);
	i = ipc.ip_req;
	ipc.ip_req = 0;
	wakeup((caddr_t)&ipc);
	switch (i) {

	/* read user I */
	/* MUTOS: no separate I and D space; requests 1 and 2 are the same (V7: fuibyte/fuiword for 1) */
	case 1:
#ifdef EM1024
		/* plan 68 M3: separate instruction space (E811) */
		if ((xp = u.u_procp->p_textp) && (xp->x_flag & XSEP)) {
			if (copyiin((unsigned)ipc.ip_addr, &ipc.ip_data, 2))
				goto error;
			break;
		}
#endif
	/* read user D */
	case 2:
		if (fubyte((caddr_t)ipc.ip_addr) == -1)
			goto error;
		ipc.ip_data = fuword((caddr_t)ipc.ip_addr);
		break;

	/* read u */
	case 3:
		i = (int)ipc.ip_addr;
		if (i<0 || i >= 0x400)	/* MUTOS: ctob(USIZE) = 0x400 */
			goto error;
		ipc.ip_data = ((int *)&u)[i>>1];	/* MUTOS: V7 ((physadr)&u)->r[i>>1] */
		break;

	/* write user I */
	/* Must set up to allow writing */
	case 4:
#ifdef EM1024
		/*
		 * plan 68 M3: a word of the shared text is written through a physical window, the user mapping stays read
		 * only.  Exclusive use as V7 (or a text that is private already); the text becomes private and keeps ITEXT.
		 */
		if (xp = u.u_procp->p_textp) {
			i = txclick((unsigned)ipc.ip_addr >> 8);	/* plan 68 M4: the mapped overlay */
			if (i >= 0) {
				if ((xp->x_count != 1 && (xp->x_flag & XTRC) == 0) || (xp->x_iptr->i_mode & ISVTX))
					goto error;
				xp->x_flag |= XTRC|XWRIT;
				mpoke(xp->x_caddr + i, ipc.ip_addr & 0xFE, ipc.ip_data);
				break;
			}
			if (xp->x_flag & XSEP)
				goto error;
		}
		xp = NULL;
#else
		/*
		 * If text, must assure exclusive use
		 */
		if (xp = u.u_procp->p_textp) {
			if (xp->x_count!=1 || xp->x_iptr->i_mode&ISVTX)
				goto error;
			xp->x_iptr->i_flag &= ~ITEXT;
		}
#endif
		estabur(u.u_tsize, u.u_dsize, u.u_ssize, u.u_sep, 6);	/* MUTOS: V7 RW; suword (V7 suiword) */
		i = suword((caddr_t)ipc.ip_addr, 0);
		suword((caddr_t)ipc.ip_addr, ipc.ip_data);
		estabur(u.u_tsize, u.u_dsize, u.u_ssize, u.u_sep, 2);	/* MUTOS: V7 RO */
		if (i<0)
			goto error;
		if (xp)
			xp->x_flag |= XWRIT;
		break;

	/* write user D */
	case 5:
		if (suword((caddr_t)ipc.ip_addr, 0) < 0)
			goto error;
		suword((caddr_t)ipc.ip_addr, ipc.ip_data);
		break;

	/* write u */
	case 6:
		i = (int)ipc.ip_addr;
		p = (int *)&((int *)&u)[i>>1];	/* MUTOS: V7 &((physadr)&u)->r[i>>1] */
		/* the floating point save area (V7: u_fps .. u_fpregs[6]); MUTOS: u_fparea, 0x90 bytes */
		if (p >= (int *)u.u_fparea && p < (int *)&u.u_fparea[0x90])
			goto ok;
#ifdef PLUSCFG
		/*
		 * plan 68 M4a (EM256: plan 71 B): the registers of the user by name: r0..r7 and SP (ar0[0..8]), r8..r14 (saved by csv of
		 * trap(), ar0[-10..-4]), PC (ar0[12]) and the FCW (ar0[10], flags only).  Not the segment word, the mapper context or
		 * anything else.  (The loop over regloc[] below reads 8 bytes beyond its 8 entries, max_proc and the start of
		 * icode: it gave access to kernel addresses, and to other frame words depending on the value of max_proc.)
		 */
		if (p >= &u.u_ar0[-10] && p <= &u.u_ar0[-4] || p >= &u.u_ar0[0] && p <= &u.u_ar0[8] || p == &u.u_ar0[12])
			goto ok;
		if (p == &u.u_ar0[10]) {
			ipc.ip_data = USERFCW | (u.u_ar0[10] & STEPBIT) | (ipc.ip_data & FCWFLAG);
			goto ok;
		}
#else
		/* MUTOS (Z8001): 16 registers via regloc[], status word at u_ar0[10] (V7: 8 registers, RPS) */
		for (i=0; i<16; i++)
			if (p == &u.u_ar0[regloc[i]])
				goto ok;
		if (p == &u.u_ar0[10]) {
			ipc.ip_data &= ~0x4800;	/* MUTOS: Z8001 FCW bits (V7: |= 0170000 "assure user space", &= ~0340 "priority 0") */
			ipc.ip_data |= 0x1000;
			goto ok;
		}
#endif
		goto error;

	ok:
		*p = ipc.ip_data;
		break;

	/* set signal and continue */
	/*  one version causes a trace-trap */
	case 9:
		u.u_ar0[10] |= 0x800;	/* MUTOS: V7 u_ar0[RPS] |= TBIT */
	case 7:
		if ((int)ipc.ip_addr != 1)
			u.u_ar0[12] = ipc.ip_addr;	/* MUTOS: V7 u_ar0[PC] */
#ifdef EM1024
		/* plan 69 J3: blocked signals stay pending */
		u.u_procp->p_sig &= pjof(u.u_procp)->pj_mask;
		pjof(u.u_procp)->pj_sig &= pjof(u.u_procp)->pj_mask2;
#else
		u.u_procp->p_sig = 0;
#endif
		if (ipc.ip_data)
			psignal(u.u_procp, ipc.ip_data);
		return(1);

	/* force exit */
	case 8:
		exit(fsig(u.u_procp));

	default:
	error:
		ipc.ip_req = -1;
	}
	return(0);
}
