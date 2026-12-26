/*
 * Copyright (c) 1980 Regents of the University of California.
 * All rights reserved.  The Berkeley Software License Agreement
 * specifies the terms and conditions for redistribution.
 *
 * mutos-plus (plan 68 M5), changed against 2.11BSD usr/bin/csh/sh.time.c:
 *   times() and time() of V7 instead of getrusage()/gettimeofday(): user and system seconds in 1/60 s, elapsed
 *   time in whole seconds, no memory and i/o figures; nice() instead of setpriority().
 */

#ifdef JOBCTL
#include "sh.h"

/*
 * C Shell - routines handling process timing and niceing
 */

settimes()
{
	struct rusage ruch;

	(void) gettimeofday(&time0, (struct timezone *)0);
	(void) getrusage(RUSAGE_SELF, &ru0);
	(void) getrusage(RUSAGE_CHILDREN, &ruch);
	ruadd(&ru0, &ruch);
}

/*
 * dotime is only called if it is truly a builtin function and not a
 * prefix to another command
 */
dotime()
{
	struct timeval timedol;
	struct rusage ru1, ruch;

	(void) getrusage(RUSAGE_SELF, &ru1);
	(void) getrusage(RUSAGE_CHILDREN, &ruch);
	ruadd(&ru1, &ruch);
	(void) gettimeofday(&timedol, (struct timezone *)0);
	prusage(&ru0, &ru1, &timedol, &time0);
}

/*
 * donice is only called when it on the line by itself or with a +- value
 */
donice(v)
	register char **v;
{
	register char *cp;
	int nval;

	v++, cp = *v++;
	if (cp == 0)
		nval = 4;
	else if (*v == 0 && any(cp[0], "+-"))
		nval = getn(cp);
	(void) setpriority(PRIO_PROCESS, 0, nval);
}

ruadd(ru, ru2)
	register struct rusage *ru, *ru2;
{
	register long *lp, *lp2;
	register int cnt;

	tvadd(&ru->ru_utime, &ru2->ru_utime);
	tvadd(&ru->ru_stime, &ru2->ru_stime);
	if (ru2->ru_maxrss > ru->ru_maxrss)
		ru->ru_maxrss = ru2->ru_maxrss;
	cnt = &ru->ru_last - &ru->ru_first + 1;
	lp = &ru->ru_first; lp2 = &ru2->ru_first;
	do
		*lp++ += *lp2++;
	while (--cnt > 0);
}

prusage(r0, r1, e, b)
	register struct rusage *r0, *r1;
	struct timeval *e, *b;
{
	register time_t t =
	    (r1->ru_utime.tv_sec-r0->ru_utime.tv_sec)*100+
	    (r1->ru_utime.tv_usec-r0->ru_utime.tv_usec)/10000+
	    (r1->ru_stime.tv_sec-r0->ru_stime.tv_sec)*100+
	    (r1->ru_stime.tv_usec-r0->ru_stime.tv_usec)/10000;
	register char *cp;
	register long i;
	register struct varent *vp = adrof("time");
	long ms =
	    (e->tv_sec-b->tv_sec)*100 + (e->tv_usec-b->tv_usec)/10000;

#ifdef pdp11
	cp = "%Uu %Ss %E %P %I+%Oio %Vov %Wsw";
#else
	cp = "%Uu %Ss %E %P %X+%Dk %I+%Oio %Fpf+%Ww";
#endif
	if (vp && vp->vec[0] && vp->vec[1])
		cp = vp->vec[1];
	for (; *cp; cp++)
	if (*cp != '%')
		putchar(*cp);
	else if (cp[1]) switch(*++cp) {

	case 'U':
		pdeltat(&r1->ru_utime, &r0->ru_utime);
		break;

	case 'S':
		pdeltat(&r1->ru_stime, &r0->ru_stime);
		break;

	case 'E':
		psecs(ms / 100);
		break;

	case 'P':
		printf("%d%%", (int) (t*100 / ((ms ? ms : 1))));
		break;

#ifdef pdp11
	case 'V':
		printf("%ld", r1->ru_ovly - r0->ru_ovly);
		break;
#endif

	case 'W':
		i = r1->ru_nswap - r0->ru_nswap;
		printf("%ld", i);
		break;

	case 'X':
		printf("%ld", t == 0 ? 0L : (r1->ru_ixrss-r0->ru_ixrss)/t);
		break;

	case 'D':
		printf("%ld", t == 0 ? 0L :
		    (r1->ru_idrss+r1->ru_isrss-(r0->ru_idrss+r0->ru_isrss))/t);
		break;

	case 'K':
		printf("%ld", t == 0 ? 0L :
		    ((r1->ru_ixrss+r1->ru_isrss+r1->ru_idrss) -
		    (r0->ru_ixrss+r0->ru_idrss+r0->ru_isrss))/t);
		break;

	case 'M':
		printf("%ld", r1->ru_maxrss/2);
		break;

	case 'F':
		printf("%ld", r1->ru_majflt-r0->ru_majflt);
		break;

	case 'R':
		printf("%ld", r1->ru_minflt-r0->ru_minflt);
		break;

	case 'I':
		printf("%ld", r1->ru_inblock-r0->ru_inblock);
		break;

	case 'O':
		printf("%ld", r1->ru_oublock-r0->ru_oublock);
		break;
	}
	putchar('\n');
}

pdeltat(t1, t0)
	struct timeval *t1, *t0;
{
	struct timeval td;

	tvsub(&td, t1, t0);
	printf("%ld.%01ld", td.tv_sec, td.tv_usec/100000);
}

tvadd(tsum, t0)
	struct timeval *tsum, *t0;
{

	tsum->tv_sec += t0->tv_sec;
	tsum->tv_usec += t0->tv_usec;
	if (tsum->tv_usec > 1000000)
		tsum->tv_sec++, tsum->tv_usec -= 1000000;
}

tvsub(tdiff, t1, t0)
	struct timeval *tdiff, *t1, *t0;
{

	tdiff->tv_sec = t1->tv_sec - t0->tv_sec;
	tdiff->tv_usec = t1->tv_usec - t0->tv_usec;
	if (tdiff->tv_usec < 0)
		tdiff->tv_sec--, tdiff->tv_usec += 1000000;
}
#else
#include "sh.h"

struct	tms {			/* times(2) of V7 */
	long	tms_utime, tms_stime, tms_cutime, tms_cstime;
};
static	long oldcu, oldcs;	/* children times at the last wait */

/*
 * C Shell - routines handling process timing and niceing
 */

settimes()
{
	struct tms t;

	(void) time(&time0);
	times(&t);
	oldcu = t.tms_cutime;
	oldcs = t.tms_cstime;
}

/*
 * The times of the children the last wait() has added: those of one process.
 */
chtimes(u, s)
	long *u, *s;
{
	struct tms t;

	times(&t);
	*u = t.tms_cutime - oldcu;
	*s = t.tms_cstime - oldcs;
	oldcu = t.tms_cutime;
	oldcs = t.tms_cstime;
}

/*
 * dotime is only called if it is truly a builtin function and not a
 * prefix to another command
 */
dotime()
{
	struct tms t;
	time_t now;

	(void) time(&now);
	times(&t);
	prusage(t.tms_utime + t.tms_cutime, t.tms_stime + t.tms_cstime, now - time0);
}

/*
 * donice is only called when it on the line by itself or with a +- value
 */
donice(v)
	register char **v;
{
	register char *cp;
	int nval = 0;

	v++, cp = *v++;
	if (cp == 0)
		nval = 4;
	else if (*v == 0 && any(cp[0], "+-"))
		nval = getn(cp);
	(void) nice(nval);
}

/*
 * u and s in 1/60 s, e in seconds: "1.2u 0.3s 0:05 30%"
 */
prusage(u, s, e)
	long u, s;
	time_t e;
{

	p60(u);
	printf("u ");
	p60(s);
	printf("s ");
	psecs((long) e);
	printf(" %d%%\n", (int) ((u + s) * 100 / (60 * (e ? e : 1))));
}

p60(t)
	long t;
{

	printf("%ld.%ld", t / 60, t % 60 / 6);
}
#endif
