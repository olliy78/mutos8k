/* jt.c -- plan 69 J1 (tests/test_plus_d_jobs.py): job control of the EM1024 kernel.  jt X [file] runs case X in a
 * child under a time limit and prints one line per check.  Link with jsignal.o and wait3.o (userspace/libjobs). */

#include <stdio.h>

extern int errno;
int	(*signal())();

#define	SIGHUP	1
#define	SIGINT	2
#define	SIGKILL	9
#define	SIGALRM	14
#define	SIGTERM	15
#define	SIGSTOP	17
#define	SIGTSTP	18
#define	SIGCONT	19
#define	SIGCHLD	20
#define	SIGTTIN	21
#define	SIGTTOU	22
#define	WNOHANG	1
#define	WUNTR	2

#define	SIGIGN	((int (*)())1)
#define	SIGDFL	((int (*)())0)

int	nchld, ncont, ntstp;
int	worker;

/* wait3 for a report of pid, retried after a signal -> status, -1: another pid or error */
st(pid, opt)
{
	int s, r;

	do {
		errno = 0;
		r = wait3(&s, opt);
	} while (r < 0 && errno == 4);
	if (r != pid) {
		printf("st: r %d pid %d errno %d\n", r, pid, errno);
		return(-1);
	}
	return(s);
}

/* non blocking wait3 -> pid or 0 */
poll(opt)
{
	int s;

	return(wait3(&s, opt | WNOHANG));
}

/* at least n seconds: the alarm clock counts whole ticks, sleep(1) may return at once */
nap(n)
{
	sleep(n + 1);
}

long
cnt(f)
char *f;
{
	long n;
	int fd;

	n = -1;
	if ((fd = open(f, 0)) >= 0) {
		read(fd, (char *)&n, 4);
		close(fd);
	}
	return(n);
}

/* does the counter of f move within 3 seconds */
runs(f)
char *f;
{
	long a, b;

	a = cnt(f);
	nap(3);
	b = cnt(f);
	return(b != a);
}

/* a child that computes and counts in f; ign: signal it ignores, 0 none */
spinner(f, ign)
char *f;
{
	long n;
	int fd, pid;
	register i;

	unlink(f);
	fd = creat(f, 0644);
	n = 0;
	write(fd, (char *)&n, 4);
	if ((pid = fork()) == 0) {
		if (ign)
			signal(ign, SIGIGN);
		for (;;) {
			for (i = 0; i < 2000; i++)
				;
			n++;
			lseek(fd, 0L, 0);
			write(fd, (char *)&n, 4);
		}
	}
	close(fd);
	nap(2);
	return(pid);
}

hchld()
{
	signal(SIGCHLD, hchld);
	nchld++;
}

hcont()
{
	signal(SIGCONT, hcont);
	ncont++;
}

htstp()
{
	signal(SIGTSTP, htstp);
	ntstp++;
}

nothing()
{
}

/* result file of a child: what read() returned */
mark(f, a, b, c)
char *f;
{
	int fd;
	int w[3];

	w[0] = a;
	w[1] = b;
	w[2] = c;
	fd = creat(f, 0644);
	write(fd, (char *)w, 6);
	close(fd);
}

shmark(f)
char *f;
{
	int fd;
	int w[3];

	if ((fd = open(f, 0)) < 0) {
		printf(" keine\n");
		return;
	}
	w[0] = w[1] = w[2] = -9;
	read(fd, (char *)w, 6);
	close(fd);
	printf(" %d %d %d\n", w[0], w[1], w[2]);
}

/* a child in read() on p: marks the result */
reader(p, f)
int *p;
char *f;
{
	int pid, r;
	char c;

	unlink(f);
	if ((pid = fork()) == 0) {
		errno = 0;
		c = '?';
		r = read(p[0], &c, 1);
		mark(f, r, c, errno);
		exit(0);
	}
	nap(2);
	return(pid);
}

/* ---- a: stop and continue a computing process ---- */
rechnen()
{
	int pid, s;
	long a;

	pid = spinner("cnta", 0);
	kill(pid, SIGSTOP);
	s = st(pid, WUNTR);
	printf("stop %d\n", s);
	printf("steht %d\n", !runs("cnta"));
	printf("nochmal %d\n", poll(WUNTR));
	kill(pid, SIGCONT);
	nap(1);
	printf("laeuft %d\n", runs("cnta"));
	kill(pid, SIGTSTP);
	s = st(pid, WUNTR);
	printf("tstp %d steht %d\n", s, !runs("cnta"));
	kill(pid, SIGCONT);
	nap(1);
	printf("laeuft %d\n", runs("cnta"));
	kill(pid, SIGKILL);
	printf("ende %d\n", st(pid, 0));
}

/* ---- b: a sleeping process ---- */
schlaf()
{
	int p[2], pid, s;

	pipe(p);
	pid = reader(p, "mkb");
	kill(pid, SIGSTOP);
	s = st(pid, WUNTR);
	printf("stop %d\n", s);
	write(p[1], "x", 1);	/* the sleeper is woken while it is stopped */
	nap(3);
	printf("angehalten");
	shmark("mkb");
	kill(pid, SIGCONT);
	printf("ende %d\n", st(pid, 0));
	printf("gelesen");
	shmark("mkb");
	/* stopped and continued without an event: read() goes on, no EINTR */
	pid = reader(p, "mkb");
	kill(pid, SIGTSTP);
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGCONT);
	nap(2);
	printf("wartet %d", poll(0));
	shmark("mkb");
	write(p[1], "y", 1);
	printf("ende %d\n", st(pid, 0));
	printf("gelesen");
	shmark("mkb");
	/* pause(), the alarm clock runs out while the process is stopped */
	unlink("mkb");
	if ((pid = fork()) == 0) {
		signal(SIGALRM, nothing);
		alarm(3);
		pause();
		mark("mkb", 1, 2, 3);
		exit(0);
	}
	nap(1);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	nap(4);
	printf("angehalten %d", poll(0));
	shmark("mkb");
	kill(pid, SIGCONT);
	printf("ende %d\n", st(pid, 0));
	printf("wecker");
	shmark("mkb");
}

/* ---- c: swapped out processes (kernel table through /dev/kmem) ---- */
int	km;
unsigned prtab;
int	nproc, psize;

rdmem(a, p, n)
unsigned a;
char *p;
{
	lseek(km, (long)a, 0);
	read(km, p, n);
}

unsigned
rdw(a)
unsigned a;
{
	unsigned w;

	rdmem(a, (char *)&w, 2);
	return(w);
}

kopen()
{
	unsigned w, x;

	km = open("/dev/kmem", 0);
	w = rdw(0x23c);
	prtab = rdw(w + 2);	/* as ps: the table begins behind the word at w */
	x = rdw(w + 2 + 2 * 22);
	nproc = rdw(x + 6);
	psize = rdw(x + 18);
}

/* stat of pid in b[0] -> 0, negated when the process is swapped out; 0 not found */
pstate(pid)
{
	char b[14];
	register i;

	for (i = 0; i < nproc; i++) {
		rdmem(prtab + i * psize, b, 14);
		if (b[0] && *(int *)&b[12] == pid)
			return((b[1] & 1) ? b[0] : -b[0]);
	}
	return(0);
}

#define	NHOG	30
int	hog[NHOG];

/* grow by n * 4096 bytes and fill it */
char *
grab(n)
{
	char *a, *sbrk();
	register char *q;
	register i;

	a = sbrk(0);
	for (i = 0; i < n; i++)
		if ((int)sbrk(4096) == -1)
			return(0);
	for (q = a; q < a + n * 4096; q += 64)
		*q = (int)q >> 6;
	return(a);
}

good(a, n)
char *a;
{
	register char *q;

	/* no "register char" for the pattern: cc does not cut it back to a byte */
	for (q = a; q < a + n * 4096; q += 64)
		if (*q != (char)((int)q >> 6))
			return(0);
	return(1);
}

/* what the process list shows for a stopped or sleeping process, without the sign of "swapped out" */
zustand(pid)
{
	register s;

	s = pstate(pid);
	return(s < 0 ? -s : s);
}

/*
 * Fill the memory until the process v is swapped out, then kill the fillers again (v stays out: nothing brings in a
 * stopped or sleeping process).  A sleeping filler is never swapped out itself: the swapper only makes room for a
 * runnable process, and takes the oldest sleepers for it.  -> pstate(v)
 */
druck(v)
{
	int r[2], n, i, s;
	char c;

	pipe(r);
	for (n = 0; n < NHOG && pstate(v) >= 0;) {
		if ((hog[n] = fork()) == 0) {
			write(r[1], grab(10) ? "r" : "f", 1);
			pause();
			exit(0);
		}
		if (hog[n] < 0)
			break;
		n++;
		read(r[0], &c, 1);
	}
	for (i = 0; i < n; i++)
		kill(hog[i], SIGKILL);
	for (i = 0; i < n; i++)
		while (wait(&s) < 0 && errno == 4)
			;
	close(r[0]);
	close(r[1]);
	return(pstate(v));
}

/*
 * The swap area of the floppy system has 244 blocks, so only one large process is kept out at a time.  Nothing here
 * writes to the console: it stops after a page until a key is typed.
 */
lager()
{
	int p[2], r[2], v, i;
	char c, *a;

	kopen();
	pipe(p);
	pipe(r);
	if ((v = fork()) == 0) {
		a = grab(12);
		write(r[1], a ? "r" : "f", 1);
		read(p[0], &c, 1);
		exit(good(a, 12) ? 0 : 1);
	}
	read(r[0], &c, 1);
	printf("opfer %c\n", c);
	nap(1);
	/* swapped out while it is stopped; continued it sleeps on */
	kill(v, SIGSTOP);
	printf("stop %d\n", st(v, WUNTR));
	printf("aus %d\n", druck(v));
	kill(v, SIGCONT);
	/* it comes back by itself; from the swap floppy that takes a while */
	for (i = 0; i < 200 && pstate(v) < 0; i++)
		nap(1);
	nap(2);
	printf("zustand %d\n", zustand(v));
	/* swapped out while it sleeps; it comes in to stop */
	printf("aus %d\n", druck(v));
	kill(v, SIGSTOP);
	printf("stop %d\n", st(v, WUNTR));
	printf("zustand %d\n", zustand(v));
	kill(v, SIGCONT);
	write(p[1], "x", 1);
	printf("opfer ende %d\n", st(v, 0));
}

/* ---- d: what can be caught or ignored ---- */
fest()
{
	int pid, s, i, a, e;

	errno = 0;
	a = (int)signal(SIGSTOP, htstp);
	e = errno;
	printf("fangen %d %d\n", a, e);
	errno = 0;
	a = (int)signal(SIGSTOP, SIGIGN);
	e = errno;
	printf("ignorieren %d %d\n", a, e);
	errno = 0;
	a = (int)signal(SIGKILL, SIGIGN);
	printf("kill %d %d\n", a, errno);
	errno = 0;
	a = (int)signal(23, SIGIGN);
	printf("zuhoch %d\n", a);
	printf("alt %d\n", (int)signal(SIGTSTP, SIGIGN));
	printf("alt %d\n", (int)signal(SIGTSTP, SIGDFL));
	unlink("mkd");
	if ((pid = fork()) == 0) {
		for (i = 1; i < 23; i++)
			signal(i, SIGIGN);
		for (;;)
			;
	}
	nap(1);
	kill(pid, SIGTSTP);
	kill(pid, SIGTTIN);
	kill(pid, SIGTTOU);
	nap(2);
	printf("ignoriert %d\n", poll(WUNTR));
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGKILL);
	st(pid, 0);
	for (i = SIGTTIN; i <= SIGTTOU; i++) {
		pid = spinner("cntd", 0);
		kill(pid, i);
		printf("stop %d\n", st(pid, WUNTR));
		kill(pid, SIGKILL);
		st(pid, 0);
	}
	/* a caught SIGTSTP does not stop */
	unlink("mkd");
	if ((pid = fork()) == 0) {
		signal(SIGTSTP, htstp);
		while (ntstp == 0)
			pause();
		mark("mkd", ntstp, 0, 0);
		exit(0);
	}
	nap(1);
	kill(pid, SIGTSTP);
	printf("ende %d\n", st(pid, WUNTR));
	printf("gefangen");
	shmark("mkd");
}

/* ---- e: SIGCONT to a process that is not stopped ---- */
weiter()
{
	int p[2], pid, s;

	pipe(p);
	pid = reader(p, "mke");
	kill(pid, SIGCONT);
	nap(2);
	printf("wartet %d", poll(0));
	shmark("mke");
	write(p[1], "z", 1);
	printf("ende %d\n", st(pid, 0));
	printf("gelesen");
	shmark("mke");
	pid = spinner("cnte", 0);
	kill(pid, SIGCONT);
	nap(1);
	printf("laeuft %d\n", runs("cnte"));
	/* a continue right behind a stop wins */
	kill(pid, SIGSTOP);
	kill(pid, SIGCONT);
	nap(2);
	printf("laeuft %d\n", runs("cnte"));
	kill(pid, SIGKILL);
	st(pid, 0);
	unlink("mke");
	if ((pid = fork()) == 0) {
		signal(SIGCONT, hcont);
		while (ncont < 2)
			pause();
		mark("mke", ncont, 0, 0);
		exit(0);
	}
	nap(1);
	kill(pid, SIGCONT);		/* running: the handler */
	nap(2);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGCONT);		/* stopped: continue, then the handler */
	printf("ende %d\n", st(pid, 0));
	printf("handler");
	shmark("mke");
}

/* ---- f: wait3 ---- */
drei()
{
	int pid, s, r, e;

	errno = 0;
	r = wait3(&s, 0);
	printf("ohne %d %d\n", r, errno);
	errno = 0;
	r = wait3(&s, WNOHANG);
	printf("ohne %d %d\n", r, errno);
	errno = 0;
	r = wait3(&s, 4);
	printf("option %d %d\n", r, errno);
	pid = spinner("cntf", 0);
	s = 1234;
	r = wait3(&s, WNOHANG | WUNTR);
	printf("laeuft %d %d\n", r, s);
	kill(pid, SIGSTOP);
	nap(2);
	printf("still %d\n", poll(0));
	printf("melden %d\n", wait3(&s, WNOHANG | WUNTR) == pid);
	printf("status %d\n", s);
	printf("einmal %d\n", poll(WUNTR));
	kill(pid, SIGCONT);
	nap(1);
	printf("weiter %d\n", poll(WUNTR));
	kill(pid, SIGSTOP);
	printf("wieder %d\n", st(pid, WUNTR));
	kill(pid, SIGKILL);
	printf("tot %d\n", st(pid, 0));
	if ((pid = fork()) == 0)
		exit(3);
	nap(2);
	printf("zombie %d\n", st(pid, WNOHANG));
}

/* ---- g: the old wait() ---- */
alt()
{
	int a, b, r, s;

	a = spinner("cntg", 0);
	kill(a, SIGSTOP);
	nap(1);
	if ((b = fork()) == 0) {
		sleep(3);
		exit(5);
	}
	s = -1;
	r = wait(&s);
	printf("wait %d %d\n", r == b, s);
	signal(SIGALRM, nothing);
	alarm(4);
	errno = 0;
	r = wait(&s);
	printf("wait %d %d\n", r, errno);
	printf("melden %d\n", st(a, WUNTR));
	kill(a, SIGKILL);
	st(a, 0);
}

/* ---- h: SIGCHLD ---- */
kind()
{
	int pid, b, p[2], r;
	char c;

	signal(SIGCHLD, hchld);
	pid = spinner("cnth", 0);
	printf("chld %d\n", nchld);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	printf("chld %d\n", nchld);
	kill(pid, SIGCONT);
	nap(1);
	printf("chld %d\n", nchld);
	kill(pid, SIGKILL);
	printf("tot %d\n", st(pid, 0));
	printf("chld %d\n", nchld);
	/* not caught: a child that ends does not interrupt read() */
	signal(SIGCHLD, SIGDFL);
	pipe(p);
	if ((b = fork()) == 0) {
		sleep(4);
		write(p[1], "q", 1);
		exit(0);
	}
	if ((pid = fork()) == 0) {
		sleep(2);
		exit(0);
	}
	errno = 0;
	r = read(p[0], &c, 1);
	printf("read %d %d\n", r, errno);
	printf("chld %d\n", nchld);
}

/* ---- i: ptrace ---- */
int	spur = 4711;

trace()
{
	int pid, s, r, e;

	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		kill(getpid(), SIGINT);
		kill(getpid(), SIGSTOP);
		kill(getpid(), SIGTSTP);
		exit(7);
	}
	s = -1;
	r = wait(&s);
	printf("halt %d %d\n", r == pid, s);
	printf("lesen %d\n", ptrace(2, pid, (int)&spur, 0));
	ptrace(7, pid, 1, 0);
	r = wait(&s);
	printf("halt %d %d\n", r == pid, s);
	/* SIGCONT does not run a traced process, only the tracer does */
	kill(pid, SIGCONT);
	nap(2);
	printf("bleibt %d\n", poll(WUNTR));
	printf("lesen %d\n", ptrace(2, pid, (int)&spur, 0));
	ptrace(7, pid, 1, SIGSTOP);	/* handed on: dropped, not stopped by job control; next halt: TSTP */
	r = wait(&s);
	printf("halt %d %d\n", r == pid, s);
	ptrace(7, pid, 1, 0);
	r = wait(&s);
	printf("ende %d %d\n", r == pid, s);
	/* a process stopped by job control is not a traced one */
	pid = spinner("cnti", 0);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	errno = 0;
	r = ptrace(2, pid, (int)&spur, 0);
	printf("fremd %d %d\n", r, errno);
	kill(pid, SIGKILL);
	printf("tot %d\n", st(pid, 0));
}

/* ---- j: the parent of a stopped child ends ---- */
/* a middle process makes a computing child, stops it (stop != 0) and ends -> pid of the grandchild */
waise(f, ign, stop)
char *f;
{
	int p[2], m, g, s;

	pipe(p);
	if ((m = fork()) == 0) {
		g = spinner(f, ign);
		if (stop) {
			kill(g, SIGSTOP);
			st(g, WUNTR);
		}
		write(p[1], (char *)&g, 2);
		exit(0);
	}
	read(p[0], (char *)&g, 2);
	close(p[0]);
	close(p[1]);
	while (wait(&s) != m)
		;
	nap(2);
	return(g);
}

eltern()
{
	int g, r, e;

	g = waise("cntj", 0, 1);
	errno = 0;
	r = kill(g, 0);
	printf("weg %d %d\n", r, errno);
	if (r == 0)
		kill(g, SIGKILL);
	g = waise("cntj", SIGHUP, 1);
	printf("da %d laeuft %d\n", kill(g, 0), runs("cntj"));
	kill(g, SIGKILL);
	/* an orphan is not stopped from the terminal */
	g = waise("cntj", 0, 0);
	kill(g, SIGTSTP);
	nap(2);
	printf("tstp laeuft %d\n", runs("cntj"));
	kill(g, SIGTTIN);
	nap(2);
	printf("ttin laeuft %d\n", runs("cntj"));
	kill(g, SIGKILL);
}

/* ---- k: SIGKILL and SIGTERM to a stopped process ---- */
toeten()
{
	int pid;

	pid = spinner("cntk", 0);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGTERM);
	nap(2);
	printf("bleibt %d laeuft %d\n", poll(0), runs("cntk"));
	kill(pid, SIGCONT);
	printf("tot %d\n", st(pid, 0));
	pid = spinner("cntk", 0);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGKILL);
	printf("tot %d\n", st(pid, 0));
}

timeout()
{
	printf("ZEIT\n");
	kill(worker, SIGKILL);
}

main(argc, argv)
char **argv;
{
	int s, c;

	c = argv[1][0];
	setbuf(stdout, (char *)0);
	if ((worker = fork()) == 0) {
		switch (c) {
		case 'a': rechnen(); break;
		case 'b': schlaf(); break;
		case 'c': lager(); break;
		case 'd': fest(); break;
		case 'e': weiter(); break;
		case 'f': drei(); break;
		case 'g': alt(); break;
		case 'h': kind(); break;
		case 'i': trace(); break;
		case 'j': eltern(); break;
		case 'k': toeten(); break;
		}
		printf("fertig\n");
		exit(0);
	}
	signal(SIGALRM, timeout);
	alarm(c == 'c' ? 1800 : 150);
	while (wait(&s) != worker)
		;
	exit(0);
}
