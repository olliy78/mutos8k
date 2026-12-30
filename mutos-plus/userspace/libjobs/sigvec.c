/*
 * MUTOS-plus (plan 69 J3): sigvec() of 4.2BSD on signal(), sigblock() and the sigvec switch of the EM1024 kernel
 * (system call 58).  The handler stays installed and its signal is blocked while it runs.  signal() stays the V7 one.
 * sv_mask is blocked by a small handler in front of the one of the program (a signal of sv_mask that arrives before
 * its sigblock() still gets through); the kernel restores the old mask behind the handler.  Own text.
 */
#include <signal.h>

#define	EINVAL	22	/* no <errno.h> on the MUTOS disks */

extern int errno;
long	sigblock(), sigsetmask(), sigstay();

static	int	(*svh[NSIGX])();	/* handlers set here */
static	long	svm[NSIGX];		/* their sv_mask */

static
svwrap(n)
{
	sigblock(svm[n]);
	(*svh[n])(n);
}

sigvec(n, vec, ovec)
struct sigvec *vec, *ovec;
{
	long om;
	int d, (*h)(), (*a)();

	if (n <= 0 || n >= NSIGX) {
		errno = EINVAL;
		return(-1);
	}
	om = sigblock(sigmask(n));
	if (ovec) {
		d = (int)sigstay((long)n, 2);
		if (d == 0 || d == 1)
			ovec->sv_handler = (int (*)())d;
		else
			ovec->sv_handler = svh[n] ? svh[n] : (int (*)())d;
		ovec->sv_mask = svm[n];
		ovec->sv_onstack = 0;
	}
	if (vec) {
		h = vec->sv_handler;
		if (h == SIG_DFL || h == SIG_IGN) {
			svh[n] = 0;
			svm[n] = 0;
			if (signal(n, h) == (int (*)())-1)
				goto bad;
		} else {
			svh[n] = h;
			svm[n] = vec->sv_mask;
			a = vec->sv_mask ? svwrap : h;
			if (signal(n, a) == (int (*)())-1)
				goto bad;
			sigstay(sigmask(n), 1);
		}
	}
	sigsetmask(om);
	return(0);
bad:
	sigsetmask(om);
	return(-1);
}
