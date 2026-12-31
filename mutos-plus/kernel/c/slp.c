/* slp.c -- sleep/wakeup/scheduler (kernel mutos_1216, 18D4..2100): sleep, wakeup, setrq, setrun, setpri, sched,
 * swapin, qswtch, swtch, newproc, expand.
 *
 * Origin:   complete
 * Source:   UNIX V7 usr/sys/sys/slp.c in the form of the TUHS collection Research/Torsten_Hippe_v7 (the closest known relative, assembled 1995 from unknown sources; "Hippe" names the
 *           collection, not the author), standard configuration of usr/sys/conf/m.h (PROC_MAX, EXIT, LRUI on;
 *           SYSACCT, SYSPHYS, SYSLOCK, DISKMON, INSTRM, MX, SGTTY, SEPID, UNIBMAP, XBUF off; tools/herkunft/ifdef_resolve.py).
 *           All 11 functions follow the collection (MAX_PROC loops, newproc with if ((rpp = p)==NULL), setpri returns p, the commented-out
 *           "Sleeping on wchan 0" check); expand() is an empty stub here.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs).  H2, before the restoration: module 88% against V7 (11 of
 *           11 functions >= 50%), 58% against System III PDP-11 (sleep 96%, setrq/qswtch 100% against V7).  After it:
 *           file 88% V7 / 61% System III.  Same strings ("zero wchan", "proc on q\n", "Running a dead proc", "no procs").
 * Roundtrip: cc -O in the guest, per function against mutos_1216: 11 of 11 byte-identical.
 *           Details: doc/herkunft/slp.md
 * Deviations: Z8001 memory model (u area copy by segment units in newproc, swapin/xswap with fixed u size 0x104), update() request in sched
 *           (sflag1), savu instead of save, savfp(u.u_fparea); "register" instead of "int" for s (wakeup), maxsize (sched) and x (swapin):
 *           with int these three are not byte-identical (59/185/86 words differ).  See doc/herkunft/slp.md.
 *
 * Data: slpque = CEC6 (64 pointers, BSS); texts 8A8E "zero wchan", 8A99 "proc on q\n", 8AA4 "Running a dead proc",
 * 8AB8 "no procs"; runq 8DC8, runrun 8DC4, runin 8DD6, runout 8DD8, curpri 8DDA, mpid 8DD4, MAX_PROC 8A8C,
 * coremap A09C. */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "proc.h"
#include "text.h"
#include "map.h"
#include "inode.h"
#include "file.h"
#include "buf.h"

#define SQSIZE 0100	/* Must be power of 2 */
#define HASH(x)	(( (int) x >> 5) & (SQSIZE-1))
struct proc *slpque[SQSIZE];

int mpid;
int sflag1;		/* 8DE2: request for update() in the scheduler (name guessed; MUTOS only) */
int sflag0;		/* 8DE0 (MUTOS only) */

/*
 * Give up the processor till a wakeup occurs
 * on chan, at which time the process
 * enters the scheduling queue at priority pri.
 * The most important effect of pri is that when
 * pri<=PZERO a signal cannot disturb the sleep;
 * if pri>PZERO signals will be processed.
 * Callers of this routine must be prepared for
 * premature return, and check that the reason for
 * sleeping has gone away.
 */
/* KERNEL 18D4 */
sleep(chan, pri)
caddr_t chan;
{
	register struct proc *rp;
	register s, h;

	rp = u.u_procp;
	s = spl6();
	if (chan==0)
		panic("zero wchan");
	rp->p_stat = SSLEEP;
	rp->p_wchan = chan;
	/*
	if (chan==0)
		panic("Sleeping on wchan 0");
	 */
	rp->p_pri = pri;
	h = HASH(chan);
	rp->p_link = slpque[h];
	slpque[h] = rp;
	if(pri > PZERO) {
#ifdef EM1024
		/*
		 * plan 69: issig() may stop the process, so it leaves the sleep queue first; without a signal to act on
		 * it returns early (callers check the reason for sleeping)
		 */
		if(jpend(rp)) {
			rp->p_wchan = 0;
			rp->p_stat = SRUN;
			slpque[h] = rp->p_link;
			spl0();
			if(issig())
				goto psig;
			splx(s);
			return;
		}
#else
		if(issig()) {
			rp->p_wchan = 0;
			rp->p_stat = SRUN;
			slpque[h] = rp->p_link;
			spl0();
			goto psig;
		}
#endif
		spl0();
		if(runin != 0) {
			runin = 0;
			wakeup((caddr_t)&runin);
		}
		swtch();
		if(issig())
			goto psig;
	} else {
		spl0();
		swtch();
	}
	splx(s);
	return;

	/*
	 * If priority was low (>PZERO) and
	 * there has been a signal,
	 * execute non-local goto to
	 * the qsav location.
	 * (see trap1/trap.c)
	 */
psig:
	resume(u.u_procp->p_addr, u.u_qsav);
}

/*
 * Wake up all processes sleeping on chan.
 */
/* KERNEL 19A8 */
wakeup(chan)
register caddr_t chan;
{
	register struct proc *p, *q;
	register i;
	register s;	/* Hippe: int s; "register" is needed for the kernel object code (int s: 59 of 70 words differ) */

	s = spl6();
	i = HASH(chan);
	p = slpque[i];
	q = NULL;
	while(p != NULL) {
		if(p->p_wchan==chan && p->p_stat!=SZOMB) {
			struct proc *sp;

			if (q == NULL)
				sp = slpque[i] = p->p_link;
			else
				sp = q->p_link = p->p_link;
			p->p_wchan = 0;
			setrun(p);
#ifdef PLUSCFG
#ifndef KREGV_F8
#define WAKEFIX
#endif
#endif
#ifdef WAKEFIX
			/*
			 * mutos-plus (plan 54d): setrun() calls wakeup(&runout) when p is
			 * swapped out.  If runout hashes to this chain, that inner wakeup
			 * unlinks the swapper, which may be q, and puts it on runq; the
			 * next "q->p_link = ..." would then cut runq behind the swapper and
			 * lose every process queued after it.  So scan again from the head
			 * (4BSD does the same, "goto restart").
			 *
			 * -DKREGV_F8 (plan 60 R7, spoiled kernel f8) brings back the
			 * original "p = sp" in an otherwise unchanged plus kernel.
			 */
			p = slpque[i];
			q = NULL;
#else
			p = sp;
#endif
			continue;
		}
		q = p;
		p = p->p_link;
	}
	splx(s);
}

/*
 * when you are sure that it
 * is impossible to get the
 * 'proc on q' diagnostic, the
 * diagnostic loop can be removed.
 */
/* KERNEL 1A30 */
setrq(p)
struct proc *p;
{
	register struct proc *q;
	register s;

	s = spl6();
	for(q=runq; q!=NULL; q=q->p_link)
		if(q == p) {
			printf("proc on q\n");
			goto out;
		}
	p->p_link = runq;
	runq = p;
out:
	splx(s);
}

/*
 * Set the process running;
 * arrange for it to be swapped in if necessary.
 */
/* KERNEL 1A7C */
setrun(p)
register struct proc *p;
{
	register caddr_t w;

	if (p->p_stat==0 || p->p_stat==SZOMB)
		panic("Running a dead proc");
	/*
	 * The assignment to w is necessary because of
	 * race conditions. (Interrupt between test and use)
	 */
	if (w = p->p_wchan) {
		wakeup(w);
		return;
	}
	p->p_stat = SRUN;
	setrq(p);
	if(p->p_pri < curpri)
		runrun++;
	if(runout != 0 && (p->p_flag&SLOAD) == 0) {
		runout = 0;
		wakeup((caddr_t)&runout);
	}
}

/*
 * Set user priority.
 * The rescheduling flag (runrun)
 * is set if the priority is better
 * than the currently running process.
 */
/* KERNEL 1AE8 */
setpri(pp)
register struct proc *pp;
{
	register p;

	p = (pp->p_cpu & 0377)/16;
	p += PUSER + pp->p_nice - NZERO;
	if(p > 127)
		p = 127;
	if(p < curpri)
		runrun++;
	pp->p_pri = p;
	return(p);
}

/*
 * The main loop of the scheduling (swapping)
 * process.
 * The basic idea is:
 *  see if anyone wants to be swapped in;
 *  swap out processes until there is room;
 *  swap him in;
 *  repeat.
 * The runout flag is set whenever someone is swapped out.
 * Sched sleeps on it awaiting work.
 *
 * Sched sleeps on runin whenever it cannot find enough
 * core (by swapping out or otherwise) to fit the
 * selected swapped process.  It is awakened when the
 * core situation changes and in any case once per second.
 */
#ifdef EM1024
extern struct user *uwin();

#define	STILL	30

char	swstill = 0;	/* seconds without any progress in sched, see swfull (initialised: in data, bss.s stays) */
int	swlast = 0;	/* second of the last count */

/*
 * plan 68 M2: core and swap area are full.  A process that could run is out and finds no core, and there is no swap area
 * for the image of a victim (V7: panic "out of swap space").  As long as a loaded process runs or waits for a device it
 * may still give something back.  A process waiting for an inode lock does not count (plan 68 M2b): exec swaps itself out
 * while it holds the lock of the program file, and all others may sleep on it.  If none does for STILL seconds and nothing
 * was swapped in or out, all wait for each other for ever: the largest sleeper at bad priority is killed, it frees its
 * core in exit().  Stopped and locked processes and init are left alone.
 */
swfull()
{
	register struct proc *rp, *p;
	register max;

	p = NULL;
	max = 0;
	for (rp = &proc[1]; rp <= MAX_PROC; rp++) {
		if ((rp->p_flag & SLOAD) == 0)
			continue;
		if (rp->p_stat == SRUN || rp->p_stat == SSLEEP && rp->p_pri < PZERO && rp->p_pri != PINOD) {
			swstill = 0;
			return;
		}
		if (rp->p_stat == SSLEEP && rp->p_pri > PZERO && (rp->p_flag & (SSYS|SLOCK|SULOCK)) == 0
		 && rp->p_pid != 1 && rp->p_size > max) {
			p = rp;
			max = rp->p_size;
		}
	}
	if (swlast == (int)time)
		return;
	swlast = (int)time;
	if (++swstill < STILL)
		return;
	swstill = 0;
	if (p) {
		printf("out of swap space: pid %d killed\n", p->p_pid);
		psignal(p, SIGKIL);
	}
}
#endif

/* KERNEL 1B34 */
sched()
{
	register struct proc *rp, *p;
	register outage, inage;
	register maxsize;	/* Hippe: int maxsize; register needed (int: sched 185 of 212 words differ) */

#ifdef EM1024
	int fest;
#endif

	/*
	 * find user to swap in;
	 * of users ready, select one out longest
	 */

loop:
	/* MUTOS only (not in V7): update() is requested from the scheduler process */
	if (sflag1) {
		sflag1 = 0;
		spl0();
		update();
		sflag0 = 0;
		sflag1 = 0;
	}
	spl6();
	outage = -20000;
	for (rp = &proc[0]; rp <= MAX_PROC; rp++)
	if (rp->p_stat==SRUN && (rp->p_flag&SLOAD)==0 &&
	    rp->p_time - (rp->p_nice-NZERO)*8 > outage) {
		p = rp;
		outage = rp->p_time - (rp->p_nice-NZERO)*8;
	}
	/*
	 * If there is no one there, wait.
	 */
	if (outage == -20000) {
		runout++;
		sleep((caddr_t)&runout, PSWP);
		goto loop;
	}
	spl0();

	/*
	 * See if there is core for that process;
	 * if so, swap it in.
	 */

	if (swapin(p)) {
#ifdef EM1024
		swstill = 0;
#endif
		goto loop;
	}

	/*
	 * none found.
	 * look around for core.
	 * Select the largest of those sleeping
	 * at bad priority; if none, select the oldest.
	 */

	spl6();
	p = NULL;
	maxsize = -1;
	inage = -1;
#ifdef EM1024
	fest = 0;
#endif
	for (rp = &proc[0]; rp <= MAX_PROC; rp++) {
		if (rp->p_stat==SZOMB
		 || (rp->p_flag&(SSYS|SLOCK|SULOCK|SLOAD))!=SLOAD)
			continue;
#ifdef SHTEXT
		if (rp->p_textp && rp->p_textp->x_flag&XLOCK)	/* mutos-plus: p_textp is always NULL (plan 62 O2) */
			continue;
#endif
#ifdef EM1024
		/* M4c: a victim that cannot leave must not hide the smaller ones */
		if (xsfest(rp)) {
			fest = 1;
			continue;
		}
#endif
		if (rp->p_stat==SSLEEP&&rp->p_pri>=PZERO || rp->p_stat==SSTOP) {
			if (maxsize < rp->p_size) {
				p = rp;
				maxsize = rp->p_size;
			}
		} else if (maxsize<0 && (rp->p_stat==SRUN||rp->p_stat==SSLEEP)) {
			if (rp->p_time+rp->p_nice-NZERO > inage) {
				p = rp;
				inage = rp->p_time+rp->p_nice-NZERO;
			}
		}
	}
	spl0();
	/*
	 * Swap found user out if sleeping at bad pri,
	 * or if he has spent at least 2 seconds in core and
	 * the swapped-out process has spent at least 3 seconds out.
	 * Otherwise wait a bit and try again.
	 */
	if (maxsize>=0 || (outage>=3 && inage>=2)) {
#ifdef EM1024
		/*
		 * plan 68 M2: take the swap area first.  Without one the victim stays; try again when something changes
		 * (clock wakes runin each second, mfree of core at once).
		 */
		register a;

		if (xswroom(p) && (a = malloc(swapmap, swblks(uwin(p->p_addr >> 4))))) {
			swstill = 0;
			p->p_flag &= ~SLOAD;
			xswap(p, 1, a);
			goto loop;
		}
		if (kclift())		/* plan 71 C7b: the disk cache gives up its floor first (rk.c) */
			goto loop;
		if (maxsize >= 0)
			swfull();
#else
		p->p_flag &= ~SLOAD;
		xswap(p, 1, 0);
		goto loop;
#endif
	}
#ifdef EM1024
	if ((fest && maxsize < 0 || p == NULL) && kclift())	/* plan 71 C7b: no victim at all */
		goto loop;
	if (fest && maxsize < 0)	/* M4c: no sleeper fits */
		swfull();
#endif
	spl6();
	runin++;
	sleep((caddr_t)&runin, PSWP);
	goto loop;
}

/*
 * Swap a process in.
 * Allocate data and possible text separately.
 * It would be better to do largest first.
 */
#ifdef EM1024
/* plan 68 M2: u page, data and stack piece are allocated separately; the image is read piece by piece (swimage) */
swapin(p)
register struct proc *p;
{
	register a, d, s;

	d = 0;
	s = 0;
	if ((a = malloc(coremap, PGCL)) == NULL)
		return(0);
	if (p->p_dsize && (d = malloc(coremap, p->p_dsize)) == NULL) {
		mfree(coremap, PGCL, a);
		return(0);
	}
	if (p->p_ssize && (s = malloc(coremap, p->p_ssize)) == NULL) {
		if (d)
			mfree(coremap, p->p_dsize, d);
		mfree(coremap, PGCL, a);
		return(0);
	}
	if (p->p_textp && xjoin(p->p_textp) == 0) {	/* plan 68 M3: the text first */
		if (s)
			mfree(coremap, p->p_ssize, s);
		if (d)
			mfree(coremap, p->p_dsize, d);
		mfree(coremap, PGCL, a);
		return(0);
	}
	pclear(d, p->p_dsize);		/* the image holds only the used parts */
	pclear(s, p->p_ssize);
	p->p_daddr = d;
	p->p_saddr = s;
	swimage(p, p->p_addr, a, B_READ);	/* also frees the swap area */
	kcnt[KC_SWIN] += 1;
	p->p_addr = a;
	p->p_flag |= SLOAD;
	p->p_time = 0;
	sureg(p);			/* the mapper words in its u page */
	return(1);
}
#else
/* KERNEL 1CCA */
swapin(p)
register struct proc *p;
{
#ifndef PLUSCFG
	register struct text *xp;
#endif
	register int a;
	register t;	/* MUTOS only */
#ifndef PLUSCFG
	register x;	/* Hippe: int x; register needed (int: swapin 86 of 103 words differ) */
#endif

	if ((a = malloc(coremap, p->p_size)) == NULL)
		return(0);
/* mutos-plus (plan 62 O2): p_textp is always NULL, no shared text */
#ifndef PLUSCFG
	if (xp = p->p_textp) {
		xlock(xp);
		if (xp->x_ccount==0) {
			if ((x = malloc(coremap, xp->x_size)) == NULL) {
				xunlock(xp);
				mfree(coremap, p->p_size, a);
				return(0);
			}
			xp->x_caddr = x;
			if ((xp->x_flag&XLOAD)==0)
				swap(xp->x_daddr,x,xp->x_size,B_READ);
		}
		xp->x_ccount++;
		xunlock(xp);
	}
#endif
	/* MUTOS (Z8001): the process image is read into the segment with the u area at USLBAS + 4*a; the image size is
	 * the fixed u size 0x104.  V7: "swap(p->p_addr, a, p->p_size, B_READ);
	 * mfree(swapmap, ctod(p->p_size), p->p_addr);" */
	t = a;
	t <<= 2;
#ifdef KREGV_UX
	t += 0xEC00;	/* spoiled kernel (control of the moved slots): this access ignores USLBAS */
#else
	t += USLBAS;
#endif
	swap(p->p_addr, a, 0x104, B_READ, t);
	p->p_addr = a;
	p->p_flag |= SLOAD;
	p->p_time = 0;
	return(1);
}
#endif

/*
 * put the current process on
 * the Q of running processes and
 * call the scheduler.
 */
/* KERNEL 1D8E */
qswtch()
{

	setrq(u.u_procp);
	swtch();
}

/*
 * This routine is called to reschedule the CPU.
 * if the calling process is not in RUN state,
 * arrangements for it to restart must have
 * been made elsewhere, usually by calling via sleep.
 * There is a race here. A process may become
 * ready after it has been examined.
 * In this case, idle() will be called and
 * will return in at most 1HZ time.
 * i.e. its not worth putting an spl() in.
 */
/* KERNEL 1DA4 */
swtch()
{
	register n;
	register struct proc *p, *q, *pp, *pq;

	/*
	 * If not the idle process, resume the idle process.
	 */
	if (u.u_procp != &proc[0]) {
		if (savu(u.u_rsav)) {	/* MUTOS: savu (V7: save) */
#ifndef PLUSCFG
			sureg();	/* empty stub, left out with -DPLUSCFG (plan 62 O2) */
#endif
			return;
		}
		if (u.u_fpsaved==0) {
			savfp(u.u_fparea);	/* MUTOS: V7 savfp(&u.u_fps) */
			u.u_fpsaved = 1;
		}
		resume(proc[0].p_addr, u.u_qsav);
	}
	/*
	 * The first save returns nonzero when proc 0 is resumed
	 * by another process (above); then the second is not done
	 * and the process-search loop is entered.
	 *
	 * The first save returns 0 when swtch is called in proc 0
	 * from sched().  The second save returns 0 immediately, so
	 * in this case too the process-search loop is entered.
	 * Thus when proc 0 is awakened by being made runnable, it will
	 * find itself and resume itself at rsav, and return to sched().
	 */
	if (savu(u.u_qsav)==0 && savu(u.u_rsav))
		return;
loop:
	spl6();
	runrun = 0;
	pp = NULL;
	q = NULL;
	n = 128;
	/*
	 * Search for highest-priority runnable process
	 */
	for(p=runq; p!=NULL; p=p->p_link) {
		if((p->p_stat==SRUN) && (p->p_flag&SLOAD)) {
#ifdef PLUSCFG
			/* plan 71 S1: of equal ones the last, i.e. the one that waits longest (setrq() puts a process at the
			 * front); V7 took the first, and under load the ones at the back never ran */
			if(p->p_pri <= n) {
#else
			if(p->p_pri < n) {
#endif
				pp = p;
				pq = q;
				n = p->p_pri;
			}
		}
		q = p;
	}
	/*
	 * If no process is runnable, idle.
	 */
	p = pp;
	if(p == NULL) {
		idle();
		goto loop;
	}
	q = pq;
	if(q == NULL)
		runq = p->p_link;
	else
		q->p_link = p->p_link;
	curpri = n;
	spl0();
	/*
	 * The rsav (ssav) contents are interpreted in the new address space
	 */
	n = p->p_flag&SSWAP;
	p->p_flag &= ~SSWAP;
	resume(p->p_addr, n? u.u_ssav: u.u_rsav);
}

/*
 * Create a new process-- the internal version of
 * sys fork.
 * It returns 1 in the new process, 0 in the old.
 */
/* KERNEL 1EA2 */
newproc()
{
	struct proc *p, *up;
	int a1;			/* MUTOS: no a2 (V7: int a1, a2) */
	register struct proc *rpp, *rip;
	register n, a;		/* MUTOS: register a replaces V7 a2 */

	p = NULL;
	/*
	 * First, just locate a slot for a process
	 * and copy the useful info from this process into it.
	 * The panic "cannot happen" because fork has already
	 * checked for the existence of a slot.
	 */
retry:
	mpid++;
	if(mpid >= 30000) {
		mpid = 0;
		goto retry;
	}
	for(rpp = &proc[0]; rpp <= MAX_PROC; rpp++) {
		if(rpp->p_stat == NULL && p==NULL)
			p = rpp;
		if (rpp->p_pid==mpid || rpp->p_pgrp==mpid)
			goto retry;
	}
	if ((rpp = p)==NULL)
		panic("no procs");

	/*
	 * make proc entry for new proc
	 */

	rip = u.u_procp;
	up = rip;
	rpp->p_stat = SRUN;
	rpp->p_clktim = 0;
	rpp->p_flag = SLOAD;
	rpp->p_uid = rip->p_uid;
	rpp->p_pgrp = rip->p_pgrp;
	rpp->p_nice = rip->p_nice;
#ifdef SHTEXT
	rpp->p_textp = rip->p_textp;
#endif
	rpp->p_pid = mpid;
	rpp->p_ppid = rip->p_pid;
	rpp->p_time = 0;
	rpp->p_cpu = 0;
#ifdef EM1024
	{	/* plan 69: nothing pending; catching SIGCHLD and the mask are inherited */
		register struct pjob *q;

		q = pjof(rpp);
		q->pj_sig = 0;
		q->pj_stop = 0;
		q->pj_flag = pjof(rip)->pj_flag & (PJCHLD|PJJOB);
		q->pj_mask = pjof(rip)->pj_mask;
		q->pj_mask2 = pjof(rip)->pj_mask2;
	}
#endif

	/*
	 * make duplicate entries
	 * where needed
	 */

	for(n=0; n<NOFILE; n++)
		if(u.u_ofile[n] != NULL)
			u.u_ofile[n]->f_count++;
#ifdef SHTEXT
	if(up->p_textp != NULL) {	/* mutos-plus: p_textp is always NULL (plan 62 O2) */
		up->p_textp->x_count++;
		up->p_textp->x_ccount++;
	}
#endif
	u.u_cdir->i_count++;
	if (u.u_rdir)
		u.u_rdir->i_count++;
	/*
	 * Partially simulate the environment
	 * of the new process so that when it is actually
	 * created (by copying) it will look right.
	 */
	rpp = p;
	u.u_procp = rpp;
	rip = up;
#ifdef EM1024
	/* plan 68 M2: the child gets pieces of the sizes of the parent */
	rpp->p_dsize = rip->p_dsize;
	rpp->p_ssize = rip->p_ssize;
	rpp->p_size = PGCL + rip->p_dsize + rip->p_ssize;
	/*
	 * When the resume is executed for the new process,
	 * here's where it will resume.
	 */
	if (savu(u.u_ssav))
		return(1);
	if (u.u_fpsaved==0) {	/* MUTOS only: save the floating point state */
		savfp(u.u_fparea);
		u.u_fpsaved = 1;
	}
	if (palloc(rpp) == 0) {
		/*
		 * No core: the child is swapped out from the pieces of the parent (the u area is the current one).
		 */
		rip->p_stat = SIDL;
		rpp->p_addr = rip->p_addr;
		rpp->p_daddr = rip->p_daddr;
		rpp->p_saddr = rip->p_saddr;
		xswap(rpp, 0, 0);
		rip->p_stat = SRUN;
	} else {
		pcopy(rip->p_daddr, rpp->p_daddr, rpp->p_dsize);
		pcopy(rip->p_saddr, rpp->p_saddr, rpp->p_ssize);
		pcopy(rip->p_addr + UCLOFF, rpp->p_addr + UCLOFF, PGCL - UCLOFF);
		u.u_procp = rip;	/* sureg() of the child must write into the child's u page, not at F000 */
		sureg(rpp);
	}
#else
	n = 256;		/* MUTOS: fixed image size in 256-byte units (V7: rip->p_size) */
	a1 = rip->p_addr;
	rpp->p_size = n;
	/*
	 * When the resume is executed for the new process,
	 * here's where it will resume.
	 */
	if (savu(u.u_ssav)) {	/* MUTOS: savu (V7: save) */
#ifndef PLUSCFG
		sureg();	/* empty stub, left out with -DPLUSCFG (plan 62 O2) */
#endif
		return(1);
	}
	if (u.u_fpsaved==0) {	/* MUTOS only: save the floating point state */
		savfp(u.u_fparea);
		u.u_fpsaved = 1;
	}
	a = malloc(coremap, n);
	/*
	 * If there is not enough core for the
	 * new process, swap out the current process to generate the
	 * copy.
	 */
#ifdef PLUSCFG
	/* mutos-plus (plan 62 O2): the u area is copied once, behind the if/else (it was written out twice); the else branch keeps its order
	 * (image first, then u), the swap branch still copies u before xswap.  rip->p_stat == SIDL tells the swap branch apart. */
	if(a == NULL) {
		rip->p_stat = SIDL;
		rpp->p_addr = a1;
	} else {
		/*
		 * There is core, so just copy.
		 */
		rpp->p_addr = a;
		while(n--)
			copyseg(a1++, a++);
	}
	/* MUTOS (Z8001): the u area (4 segment units from the page above &u) is copied into the image of the new process */
	n = 4;
	a1 = ((unsigned)&u + 0xFF) >> 8;
	a = (rpp->p_addr >> 8) * 0x400;
	a += USLBAS + 0xFF;
	a = (unsigned)a >> 8;
	while(n--)
		copyseg(a1++, a++);
	if(rip->p_stat == SIDL) {
		xswap(rpp, 0, 0);
		rip->p_stat = SRUN;
	}
#else
	if(a == NULL) {
		rip->p_stat = SIDL;
		rpp->p_addr = a1;
		/* MUTOS (Z8001): the u area (4 segment units from the page above &u) is copied into the swap image first */
		n = 4;
		a1 = ((unsigned)&u + 0xFF) >> 8;
		a = (rpp->p_addr >> 8) * 0x400;
		a += USLBAS + 0xFF;
		a = (unsigned)a >> 8;
		while(n--)
			copyseg(a1++, a++);
		xswap(rpp, 0, 0);
		rip->p_stat = SRUN;
	} else {
		/*
		 * There is core, so just copy.
		 */
		rpp->p_addr = a;
		while(n--)
			copyseg(a1++, a++);
		/* MUTOS (Z8001): then the u area, as above */
		n = 4;
		a1 = ((unsigned)&u + 0xFF) >> 8;
		a = (rpp->p_addr >> 8) * 0x400;
		a += USLBAS + 0xFF;
		a = (unsigned)a >> 8;
		while(n--)
			copyseg(a1++, a++);
	}
#endif
#endif
	u.u_procp = rip;
	setrq(rpp);
	rpp->p_flag |= SSWAP;
	return(0);
}

#ifdef EM1024
/* plan 68 M2: the pieces of a process.  Sizes are in clicks, always whole pages (PGCL) */
pclear(a, n)
register unsigned a, n;
{
	while (n--)
		clearseg(a++);
}

pcopy(from, to, n)
register unsigned from, to, n;
{
	while (n--)
		copyseg(from++, to++);
}

/* allocate u page, data and stack piece for p (sizes set) -> 0: no core, nothing allocated */
palloc(p)
register struct proc *p;
{
	register a, d, s;

	d = 0;
	s = 0;
	if ((a = malloc(coremap, PGCL)) == NULL)
		return(0);
	if (p->p_dsize && (d = malloc(coremap, p->p_dsize)) == NULL) {
		mfree(coremap, PGCL, a);
		return(0);
	}
	if (p->p_ssize && (s = malloc(coremap, p->p_ssize)) == NULL) {
		if (d)
			mfree(coremap, p->p_dsize, d);
		mfree(coremap, PGCL, a);
		return(0);
	}
	p->p_addr = a;
	p->p_daddr = d;
	p->p_saddr = s;
	return(1);
}

/* data piece of p to n clicks: in place when the core behind it is free, else moved.  -> 0: no core */
dresize(p, n)
register struct proc *p;
register n;
{
	register o;
	unsigned a;

	o = p->p_dsize;
	if (n < o) {
		mfree(coremap, o - n, p->p_daddr + n);
		if (n == 0)
			p->p_daddr = 0;
	} else if (n > o) {
		if (o && mallocat(coremap, n - o, p->p_daddr + o))
			pclear(p->p_daddr + o, n - o);
		else {
			if ((a = malloc(coremap, n)) == NULL)
				return(0);
			pcopy(p->p_daddr, a, o);
			pclear(a + o, n - o);
			if (o)
				mfree(coremap, o, p->p_daddr);
			p->p_daddr = a;
		}
	}
	p->p_dsize = n;
	return(1);
}

/* stack piece of p to n clicks; it ends at the top of the address space, so it grows at its front.  -> 0: no core */
sresize(p, n)
register struct proc *p;
register n;
{
	register o;
	unsigned a;

	o = p->p_ssize;
	if (n < o) {
		mfree(coremap, o - n, p->p_saddr);
		p->p_saddr += o - n;
		if (n == 0)
			p->p_saddr = 0;
	} else if (n > o) {
		if (o && mallocat(coremap, n - o, p->p_saddr - (n - o))) {
			p->p_saddr -= n - o;
			pclear(p->p_saddr, n - o);
		} else {
			if ((a = malloc(coremap, n)) == NULL)
				return(0);
			pclear(a, n - o);
			pcopy(p->p_saddr, a + (n - o), o);
			if (o)
				mfree(coremap, o, p->p_saddr);
			p->p_saddr = a;
		}
	}
	p->p_ssize = n;
	return(1);
}

/* data and stack of p into one flat piece of n clicks (the space up to 64 KB, behind a shared text).  -> 0: no core */
flatten(p, n)
register struct proc *p;
register n;
{
	register o;
	unsigned a;

	if ((a = malloc(coremap, n)) == NULL)
		return(0);
	o = p->p_dsize;
	pcopy(p->p_daddr, a, o);
	pclear(a + o, n - o);
	if (o)
		mfree(coremap, o, p->p_daddr);
	o = p->p_ssize;
	pcopy(p->p_saddr, a + (n - o), o);
	mfree(coremap, o, p->p_saddr);
	p->p_daddr = a;
	p->p_dsize = n;
	p->p_saddr = 0;
	p->p_ssize = 0;
	return(1);
}

/*
 * plan 68 M2, V7 expand: give the current process a data piece of nd and a stack piece of ns clicks (nd = 256 - data
 * base with ns 0 and a stack piece before: one flat image).  Without core the process swaps itself out with the pieces it has
 * and comes back with the new ones.  u.u_dsize and u.u_stkb must still describe the used parts of the old pieces.
 * Only one process at a time grows over the swap area (xgrow), so that the images do not add up there.  Without a
 * swap area, or while another one grows, it is tried again each second, XTRIES times (a bounded wait: the grower may
 * need the core that the waiting processes hold; plan 68 M7c: while another one grows, only seconds without a swap in
 * count, under load the turn can take longer than XTRIES); nothing is kept in between.  -> 1 done, 0 no memory
 * (the sizes are unchanged).
 */
#define	XTRIES	30

/*
 * plan 68 M2c: the swap blocks for the arguments of exece (V7 and MUTOS: panic "Out of swap" without them).  It is tried
 * again each second, XTRIES times.  -> first block, 0: none
 */
execmap()
{
	register a, n;

	n = XTRIES;
	while ((a = malloc(swapmap, (NCARGS + BSIZE - 1) / BSIZE)) == 0 && --n >= 0)
		sleep((caddr_t)&lbolt, PSWP+1);
	return(a);
}

char	xgrow = 0;	/* a process grows over the swap area (initialised: in data, bss.s stays) */
char	xwarn = 0;	/* set by trap() for the growth from a warning (plan 68 M2c) */

expand(nd, ns)
{
	register struct proc *p;
	register ok, a;
	int n, o, nw, t, w, in;

	in = 0;
	w = xwarn;	/* taken before any sleep, it is only for this call */
	xwarn = 0;
	p = u.u_procp;
	/* a warning waits once; after that not again until a growth succeeds */
	nw = w && (p->p_flag & SNWAIT);
	n = XTRIES;
loop:
	o = p->p_dsize;
	if (nd == 256 - xdbase(p) && ns == 0 && p->p_ssize)
		ok = flatten(p, nd);
	else if (ok = dresize(p, nd)) {
		if ((ok = sresize(p, ns)) == 0 && nd > o)
			dresize(p, o);		/* shrinking cannot fail */
	}
	if (ok) {
		p->p_size = PGCL + p->p_dsize + p->p_ssize;
		p->p_flag &= ~SNWAIT;
		sureg(p);
		return(1);
	}
	sureg(p);		/* the data piece may have moved */
	/* the swap area is taken before anything is changed; no sleep up to its use in xswap */
	a = 0;
	if ((nw || xgrow == 0) && xsfest(p) == 0 && xswroom(p)) {	/* no text copy without the image */
		t = swblks(uwin(p->p_addr >> 4));
		a = malloc(swapmap, t);
	}
	if (a && xgrow) {		/* there is room: only wait for the turn, also from a warning */
		mfree(swapmap, t, a);
		a = 0;
	} else if (a == 0 && nw)
		return(0);
	if (a == 0) {
		if (xgrow && (t = (int)kcnt[KC_SWIN]) != in) {
			in = t;
			n = XTRIES;
		}
		if (--n < 0) {
			if (w)
				p->p_flag |= SNWAIT;
			return(0);
		}
		sleep((caddr_t)&lbolt, PSWP+1);
		goto loop;
	}
	xgrow = 1;
	if (savu(u.u_ssav)) {
		xgrow = 0;
		sureg(u.u_procp);
		return(1);
	}
	p = u.u_procp;
	xswap(p, 1, a);
	p->p_dsize = nd;
	p->p_ssize = ns;
	p->p_size = PGCL + nd + ns;
	p->p_flag &= ~SNWAIT;
	p->p_flag |= SSWAP;
	qswtch();
}
#endif

/*
 * Change the size of the data+stack regions of the process.
 * (V7 body omitted in MUTOS: the Z8001 kernel has fixed-size
 * images, see newproc/swapin; the original function is an empty
 * stub of 8 bytes.)
 */
/* mutos-plus (plan 62 O2): left out, its call in main() is gone */
#ifndef PLUSCFG
/* KERNEL 20F6 */
expand()
{
	register i;
}
#endif
