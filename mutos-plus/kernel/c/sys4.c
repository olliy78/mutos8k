/* sys4.c -- small system calls (kernel mutos_1216, 4C14..51B2): gtime, ftime, stime, setuid, getuid, setgid, getgid,
 * getpid, sync, nice, unlink, chdir, chroot, chdirec, chmod, chown, ssig, kill, times, profil, alarm, pause, umask, utime.
 * (The K6b names were shifted by one: 5100 is alarm, not nice; nice is at 4D76.  There is no getswit here.)
 *
 * Origin:   complete
 * Source:   UNIX V7 usr/sys/sys/sys4.c in the form of the TUHS collection Research/Torsten_Hippe_v7 (the closest known relative, assembled 1995 from unknown sources; "Hippe" names the
 *           collection, not the author), standard configuration of usr/sys/conf/m.h (PROC_MAX, EXIT, LRUI on;
 *           SYSACCT, SYSPHYS, SYSLOCK, DISKMON, INSTRM, MX, SGTTY, SEPID, UNIBMAP, XBUF off; tools/herkunft/ifdef_resolve.py).
 *           All 24 functions carry the text of the collection (stime clears i_lrt of all inodes, kill scans up to MAX_PROC).
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): file 83% V7 / 58% System III PDP-11 (before the
 *           restoration), 21 of 24 functions above 50% against V7.
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/sys4.md.
 * Deviations: ftime: (1000*(int)ms)/HZ (the kernel divides signed).  TIMEZONE (0) and DSTFLAG 0 now come from param.h as in the collection.
 *           Otherwise the text is the collection's (diff -w).  ssig is not byte-identical (c2 pattern, see doc/herkunft/sys4.md).
 *
 * Data: time = 8DCC (long), lbolt = 8DCA (tick counter). */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "proc.h"
#include "inode.h"
#include "file.h"
#include "reg.h"
#include "timeb.h"


/*
 * Everything in this file is a routine implementing a system call.
 */

/*
 * return the current time (old-style entry)
 */
/* KERNEL 4C14 */
gtime()
{
	u.u_r.r_time = time;
}

/*
 * New time entry-- return TOD with milliseconds, timezone,
 * DST flag
 */
/* KERNEL 4C24 */
ftime()
{
	register struct a {
		struct	timeb	*tp;
	} *uap;
	struct timeb t;
	register unsigned ms;

	uap = (struct a *)u.u_ap;
	spl7();
	t.time = time;
	ms = lbolt;
	spl0();
	if (ms > HZ) {
		ms -= HZ;
		t.time++;
	}
	/* MUTOS: ms is converted to int, the kernel divides signed (V7: (1000*ms)/HZ) */
	t.millitm = (1000*(int)ms)/HZ;
	t.timezone = TIMEZONE;
	t.dstflag = DSTFLAG;
	if (copyout((caddr_t)&t, (caddr_t)uap->tp, sizeof(t)) < 0)
		u.u_error = EFAULT;
}

/*
 * Set the time
 */
/* KERNEL 4C94 */
stime()
{
	register struct a {
		time_t	time;
	} *uap;
	register struct inode *ip;

	uap = (struct a *)u.u_ap;
	if(suser()) {
		/*
		 * On altering the time, clear the
		 * last-referenced-time in the inode
		 * table.
		 */
		for(ip = &inode[0]; ip < &inode[NINODE]; ip++)
			ip->i_lrt = 0;
		time = uap->time;
#ifdef PLUSCFG
		rtcstime(uap->time);	/* mutos-plus (plan 50 R3, main.c): the clock gets the new time, too */
#endif
	}
}

/* KERNEL 4CC6 */
setuid()
{
	register uid;
	register struct a {
		int	uid;
	} *uap;

	uap = (struct a *)u.u_ap;
	uid = uap->uid;
	if(u.u_ruid == uid || suser()) {
		u.u_uid = uid;
		u.u_procp->p_uid = uid;
		u.u_ruid = uid;
	}
}

/* KERNEL 4CF4 */
getuid()
{

	u.u_r.r_val1 = u.u_ruid;
	u.u_r.r_val2 = u.u_uid;
}

/* KERNEL 4D0C */
setgid()
{
	register gid;
	register struct a {
		int	gid;
	} *uap;

	uap = (struct a *)u.u_ap;
	gid = uap->gid;
	if(u.u_rgid == gid || suser()) {
		u.u_gid = gid;
		u.u_rgid = gid;
	}
}

/* KERNEL 4D32 */
getgid()
{

	u.u_r.r_val1 = u.u_rgid;
	u.u_r.r_val2 = u.u_gid;
}

/* KERNEL 4D4A */
getpid()
{
	u.u_r.r_val1 = u.u_procp->p_pid;
	u.u_r.r_val2 = u.u_procp->p_ppid;
}

/* KERNEL 4D6A */
sync()
{

	update();
}

/* KERNEL 4D76 */
nice()
{
	register n;
	register struct a {
		int	niceness;
	} *uap;

	uap = (struct a *)u.u_ap;
	n = uap->niceness;
	if(n < 0 && !suser())
		n = 0;
	n += u.u_procp->p_nice;
	if(n >= 2*NZERO)
		n = 2*NZERO -1;
	if(n < 0)
		n = 0;
	u.u_procp->p_nice = n;
}

/*
 * Unlink system call.
 * Hard to avoid races here, especially
 * in unlinking directories.
 */
/* KERNEL 4DBC */
unlink()
{
	register struct inode *ip, *pp;
	struct a {
		char	*fname;
	};

	pp = namei(uchar, 2);
	if(pp == NULL)
		return;
	/*
	 * Check for unlink(".")
	 * to avoid hanging on the iget
	 */
	if (pp->i_number == u.u_dent.d_ino) {
		ip = pp;
		ip->i_count++;
	} else
		ip = iget(pp->i_dev, u.u_dent.d_ino);
	if(ip == NULL)
		goto out1;
	if((ip->i_mode&IFMT)==IFDIR && !suser())
		goto out;
	/*
	 * Don't unlink a mounted file.
	 */
	if (ip->i_dev != pp->i_dev) {
		u.u_error = EBUSY;
		goto out;
	}
/* mutos-plus (plan 62 O2): ITEXT is never set (xalloc is empty), xrele is an empty stub */
#ifdef SHTEXT
	if (ip->i_flag&ITEXT)
		xrele(ip);	/* try once to free text */
	if (ip->i_flag&ITEXT && ip->i_nlink==1) {
		u.u_error = ETXTBSY;
		goto out;
	}
#endif
	u.u_offset -= sizeof(struct direct);
	u.u_base = (caddr_t)&u.u_dent;
	u.u_count = sizeof(struct direct);
	u.u_dent.d_ino = 0;
	writei(pp);
	ip->i_nlink--;
	ip->i_flag |= ICHG;

out:
	iput(ip);
out1:
	iput(pp);
}
/* KERNEL 4E84 */
chdir()
{
	chdirec(&u.u_cdir);
}

/* KERNEL 4E96 */
chroot()
{
	if (suser())
		chdirec(&u.u_rdir);
}

/* KERNEL 4EB0 */
chdirec(ipp)
register struct inode **ipp;
{
	register struct inode *ip;
	struct a {
		char	*fname;
	};

	ip = namei(uchar, 0);
	if(ip == NULL)
		return;
	if((ip->i_mode&IFMT) != IFDIR) {
		u.u_error = ENOTDIR;
		goto bad;
	}
	if(access(ip, IEXEC))
		goto bad;
	prele(ip);
	if (*ipp) {
		plock(*ipp);
		iput(*ipp);
	}
	*ipp = ip;
	return;

bad:
	iput(ip);
}

/* KERNEL 4F1C */
chmod()
{
	register struct inode *ip;
	register struct a {
		char	*fname;
		int	fmode;
	} *uap;

	uap = (struct a *)u.u_ap;
	if ((ip = owner()) == NULL)
		return;
	ip->i_mode &= ~07777;
	if (u.u_uid)
		uap->fmode &= ~ISVTX;
	ip->i_mode |= uap->fmode&07777;
	ip->i_flag |= ICHG;
/* mutos-plus (plan 62 O2): ITEXT is never set */
#ifdef SHTEXT
	if (ip->i_flag&ITEXT && (ip->i_mode&ISVTX)==0)
		xrele(ip);
#endif
	iput(ip);
}

/* KERNEL 4F78 */
chown()
{
	register struct inode *ip;
	register struct a {
		char	*fname;
		int	uid;
		int	gid;
	} *uap;

	uap = (struct a *)u.u_ap;
	if (!suser() || (ip = owner()) == NULL)
		return;
	ip->i_uid = uap->uid;
	ip->i_gid = uap->gid;
	ip->i_flag |= ICHG;
	iput(ip);
}

/* KERNEL 4FB0 */
ssig()
{
	register a;
	struct a {
		int	signo;
		int	fun;
	} *uap = (struct a *)u.u_ap;	/* initializer: the kernel reloads uap from its stack slot (a separate assignment does not) */

	a = uap->signo;
#ifdef EM1024
	if (a >= NSIG && a < NSIGX && a != SIGSTOP) {	/* plan 69 */
		u.u_r.r_val1 = u.u_sig2[a-NSIG];
		u.u_sig2[a-NSIG] = uap->fun;
		/* plan 69 J3: signal() is V7, the handler does not stay; a blocked pending signal is only dropped when ignored */
		u.u_jres[0] &= ~SBIT(a);
		if (jmasked(u.u_procp, a) == 0 || (uap->fun & 1))
			clrsig(u.u_procp, a);
		if (a == SIGCHLD) {
			if (uap->fun && (uap->fun & 1) == 0)
				pjof(u.u_procp)->pj_flag |= PJCHLD;
			else
				pjof(u.u_procp)->pj_flag &= ~PJCHLD;
		}
		return;
	}
#endif
#ifdef KREGV_SS
	if(a<=0 || a>=NSIG) {
#else
	if(a<=0 || a>=NSIG || a==SIGKIL) {
#endif
		u.u_error = EINVAL;
		return;
	}
	u.u_r.r_val1 = u.u_signal[a];
	u.u_signal[a] = uap->fun;
#ifdef EM1024
	u.u_jres[1] &= ~(1<<(a-1));
	if (jmasked(u.u_procp, a) == 0 || (uap->fun & 1))
#endif
	u.u_procp->p_sig &= ~(1<<(a-1));
}

/* KERNEL 501C */
kill()
{
	register struct proc *p, *q;
	register a;
	register struct a {
		int	pid;
		int	signo;
	} *uap;
	int f, priv;

	uap = (struct a *)u.u_ap;
	f = 0;
	a = uap->pid;
	priv = 0;
	if (a==-1 && u.u_uid==0) {
		priv++;
		a = 0;
	}
	q = u.u_procp;
	for(p = &proc[0]; p <= MAX_PROC; p++) {
		if(p->p_stat == NULL)
			continue;
		if(a != 0 && p->p_pid != a)
			continue;
		if(a==0 && ((p->p_pgrp!=q->p_pgrp&&priv==0) || p<=&proc[1]))
			continue;
#ifdef EM1024
		/* plan 69 J2: SIGCONT to an own child, whatever its user (2.11BSD) */
		if(u.u_uid != 0 && u.u_uid != p->p_uid && (uap->signo != SIGCONT || p->p_ppid != q->p_pid))
#else
		if(u.u_uid != 0 && u.u_uid != p->p_uid)
#endif
			continue;
		f++;
		psignal(p, uap->signo);
	}
#ifndef KREGV_SK
	if(f == 0)
		u.u_error = ESRCH;
#endif
}

#ifdef EM1024
extern struct proc *jfind();

/*
 * plan 69 J2: setpgrp(pid, pgrp), pid 0 = self (2.11BSD).  The process (itself, a child, one of the same user, any for
 * the super user) joins group pgrp; from then on it is under job control (PJJOB, inherited by fork).
 */
setpgrp()
{
	register struct proc *p;
	register struct a {
		int	pid;
		int	pgrp;
	} *uap;

	uap = (struct a *)u.u_ap;
	if ((p = uap->pid ? jfind(uap->pid) : u.u_procp) == 0) {
		u.u_error = ESRCH;
		return;
	}
	if (p != u.u_procp && u.u_uid && p->p_uid != u.u_uid && p->p_ppid != u.u_procp->p_pid) {
		u.u_error = EPERM;
		return;
	}
	p->p_pgrp = uap->pgrp;
	/* group 0 leaves job control: the next open of a terminal makes a group as ever (tty2.c) */
	if (uap->pgrp)
		pjof(p)->pj_flag |= PJJOB;
	else
		pjof(p)->pj_flag &= ~PJJOB;
}

getpgrp()
{
	register struct proc *p;
	register struct a {
		int	pid;
	} *uap;

	uap = (struct a *)u.u_ap;
	if ((p = uap->pid ? jfind(uap->pid) : u.u_procp) == 0)
		u.u_error = ESRCH;
	else
		u.u_r.r_val1 = p->p_pgrp;
}

/*
 * plan 69 J3: signal masks.  A mask is the long of the program, high word first: hi = signals NSIG.. (bit 0 = SIGSTOP),
 * lo = signals 1..16.  sigblock(), sigsetmask() and sigstay() return the old mask.
 */
jretmk()
{
	register struct pjob *q;

	q = pjof(u.u_procp);
	u.u_r.r_val1 = q->pj_mask2;
	u.u_r.r_val2 = q->pj_mask;
}

sigblock()
{
	register struct pjob *q;
	register struct a {
		int	hi;
		int	lo;
	} *uap;

	uap = (struct a *)u.u_ap;
	q = pjof(u.u_procp);
	jretmk();
	jsetmk(q->pj_mask2 | uap->hi, q->pj_mask | uap->lo);
}

sigsetmask()
{
	register struct a {
		int	hi;
		int	lo;
	} *uap;

	uap = (struct a *)u.u_ap;
	jretmk();
	jsetmk(uap->hi, uap->lo);
}

/*
 * sigpause(mask): set the mask and sleep in one step, until a signal is caught; the old mask comes back behind the
 * handler (frame, jpsig) or here without one.  -> -1, EINTR.
 */
sigpause()
{
	register struct pjob *q;
	register struct a {
		int	hi;
		int	lo;
	} *uap;

	uap = (struct a *)u.u_ap;
	q = pjof(u.u_procp);
	u.u_jres[2] = q->pj_mask2;
	u.u_jres[3] = q->pj_mask;
	u.u_jres[0] |= JPAUSE;
	jsetmk(uap->hi, uap->lo);
	for(;;)
		sleep((caddr_t)&u, PSLEP);
}

/*
 * sigstay(mask, on): the handlers of the signals of mask stay (on 1) or are V7 one shot handlers again (on 0); the
 * signal of a staying handler is blocked while it runs.  on 2: mask is a signal number, -> its disposition (low word).
 */
sigstay()
{
	register struct a {
		int	hi;
		int	lo;
		int	on;
	} *uap;
	register n;

	uap = (struct a *)u.u_ap;
	if (uap->on == 2) {
		n = uap->lo;
		if (uap->hi || n <= 0 || n >= NSIGX) {
			u.u_error = EINVAL;
			return;
		}
		u.u_r.r_val1 = 0;
		u.u_r.r_val2 = sigfun(n);
		return;
	}
	u.u_r.r_val1 = u.u_jres[0] & ~JPAUSE;
	u.u_r.r_val2 = u.u_jres[1];
	if (uap->on) {
		u.u_jres[0] |= uap->hi & ~(JPAUSE | SBIT(SIGSTOP));
		u.u_jres[1] |= uap->lo & ~(1<<(SIGKIL-1));
	} else {
		u.u_jres[0] &= ~(uap->hi & ~JPAUSE);
		u.u_jres[1] &= ~uap->lo;
	}
}

/* plan 69 J2: signal all processes of group pgrp (0 = own group), permission as kill(); never init or the swapper */
killpg()
{
	register struct proc *p, *q;
	register f;
	register struct a {
		int	pgrp;
		int	signo;
	} *uap;
	int pg;

	uap = (struct a *)u.u_ap;
	if ((unsigned)uap->signo >= NSIGX) {
		u.u_error = EINVAL;
		return;
	}
	q = u.u_procp;
	f = 0;
	if ((pg = uap->pgrp) == 0)
		pg = q->p_pgrp;
	if (pg)
		for (p = &proc[2]; p <= MAX_PROC; p++) {
			if (p->p_stat == NULL || p->p_pgrp != pg)
				continue;
			if (u.u_uid != 0 && u.u_uid != p->p_uid && (uap->signo != SIGCONT || p->p_ppid != q->p_pid))
				continue;
			f++;
			psignal(p, uap->signo);
		}
	if (f == 0)
		u.u_error = ESRCH;
}
#endif

/* KERNEL 50B0 */
times()
{
	register struct a {
		time_t	(*times)[4];
	} *uap;

	uap = (struct a *)u.u_ap;
	if (copyout((caddr_t)&u.u_utime, (caddr_t)uap->times, sizeof(*uap->times)) < 0)
		u.u_error = EFAULT;
}

/* KERNEL 50D6 */
profil()
{
	register struct a {
		short	*bufbase;
		unsigned bufsize;
		unsigned pcoffset;
		unsigned pcscale;
	} *uap;

	uap = (struct a *)u.u_ap;
	u.u_prof.pr_base = uap->bufbase;
	u.u_prof.pr_size = uap->bufsize;
	u.u_prof.pr_off = uap->pcoffset;
	u.u_prof.pr_scale = uap->pcscale;
}

/*
 * alarm clock signal
 */
/* KERNEL 5100 */
alarm()
{
	register struct proc *p;
	register c;
	register struct a {
		int	deltat;
	} *uap;

	uap = (struct a *)u.u_ap;
	p = u.u_procp;
	c = p->p_clktim;
	p->p_clktim = uap->deltat;
	u.u_r.r_val1 = c;
}

/*
 * indefinite wait.
 * no one should wakeup(&u)
 */
/* KERNEL 511E */
pause()
{

	for(;;)
		sleep((caddr_t)&u, PSLEP);
}

/*
 * mode mask for creation of files
 */
/* KERNEL 5132 */
umask()
{
	register struct a {
		int	mask;
	} *uap;
	register t;

	uap = (struct a *)u.u_ap;
	t = u.u_cmask;
	u.u_cmask = uap->mask & 0777;
	u.u_r.r_val1 = t;
}

/*
 * Set IUPD and IACC times on file.
 * Can't set ICHG.
 */
/* KERNEL 5150 */
utime()
{
	register struct a {
		char	*fname;
		time_t	*tptr;
	} *uap;
	register struct inode *ip;
	time_t tv[2];

	uap = (struct a *)u.u_ap;
	if ((ip = owner()) == NULL)
		return;
	if (copyin((caddr_t)uap->tptr, (caddr_t)tv, sizeof(tv))) {
		u.u_error = EFAULT;
		return;
	}
	ip->i_flag |= IACC|IUPD|ICHG;
	iupdat(ip, &tv[0], &tv[1]);
	iput(ip);
}
