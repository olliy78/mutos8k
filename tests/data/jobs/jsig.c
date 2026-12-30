/* jsig.c -- plan 69 J2/J3 (tests/test_plus_d_jobs.py): process groups and signal masks of the EM1024 kernel.  jsig X
 * runs case X in a child under a time limit and prints one line per check.  Link with the objects of userspace/libjobs. */

#include <stdio.h>

extern int errno;
int	(*signal())();
long	sigblock(), sigsetmask(), sigstay();

#define	SIGINT	2
#define	SIGQUIT	3
#define	SIGKILL	9
#define	SIGSEG	11
#define	SIGALRM	14
#define	SIGTERM	15
#define	SIGSTOP	17
#define	SIGTSTP	18
#define	SIGCONT	19
#define	SIGCHLD	20
#define	WNOHANG	1
#define	WUNTR	2
#define	sigmask(s)	(1L << ((s) - 1))

#define	SIGIGN	((int (*)())1)
#define	SIGDFL	((int (*)())0)

struct sigvec {
	int	(*sv_handler)();
	long	sv_mask;
	int	sv_onstack;
};

int	worker;
int	nint, nquit, tiefe, maxtief, imhand;
long	drin;
int	gotint, gotquit;

/* wait3 for a report of pid -> status, -1: another pid or error */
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

/* result of a system call: value and errno */
erg(n, r)
char *n;
{
	printf("%s %d %d\n", n, r, r < 0 ? errno : 0);
}

/* at least n seconds: the alarm clock counts whole ticks, sleep(1) may return at once */
nap(n)
{
	sleep(n + 1);
}

forever()
{
	for (;;)
		sleep(10);
}

/* a child that sleeps for ever, in group pg if pg > 0, its own with pg 0 */
kind(pg)
{
	int pid;

	if ((pid = fork()) == 0) {
		setpgrp(0, pg ? pg : getpid());
		forever();
	}
	setpgrp(pid, pg ? pg : pid);
	return(pid);
}

/* ---- l: setpgrp, getpgrp, killpg ---- */
gruppen()
{
	int a, b, s, x;

	printf("selbst %d\n", getpgrp(0) == getpgrp(getpid()));
	a = kind(0);
	nap(1);
	printf("eigen %d\n", getpgrp(a) == a);
	erg("get", getpgrp(30000));
	erg("set", setpgrp(30000, 1));
	erg("killpg", killpg(a, 30));
	b = kind(a);
	nap(1);
	printf("dazu %d\n", getpgrp(b) == a);
	erg("killpg", killpg(a, SIGKILL));
	wait(&s);
	wait(&x);
	printf("tot %d %d\n", s, x);
	erg("killpg", killpg(a, SIGKILL));
	/* the group is inherited */
	if ((a = fork()) == 0) {
		setpgrp(0, getpid());
		x = getpid();
		if ((b = fork()) == 0)
			exit(getpgrp(0) == x ? 0 : 1);
		wait(&s);
		exit(s != 0);
	}
	wait(&s);
	printf("erbt %d\n", s);
	/* signal 0 and the own group */
	setpgrp(0, getpid());
	erg("eigene", killpg(0, 0));
}

/* ---- m: SIGCONT to an own child of another user; setpgrp and kill of others ---- */
fremd()
{
	int a, s, p;

	a = kind(0);		/* a stays root */
	if ((p = fork()) == 0) {
		int c;

		if ((c = fork()) == 0) {
			setpgrp(0, getpid());
			setuid(5);
			nap(8);
			exit(3);
		}
		setpgrp(c, c);
		nap(2);
		kill(c, SIGSTOP);
		printf("stop %d\n", st(c, WUNTR));
		setuid(7);
		erg("term", kill(c, SIGTERM));
		erg("gterm", killpg(c, SIGTERM));
		erg("cont", kill(c, SIGCONT));
		printf("ende %d\n", st(c, 0));
		erg("setfremd", setpgrp(a, getpid()));
		erg("contfremd", kill(a, SIGCONT));
		erg("gcontfremd", killpg(a, SIGCONT));
		if ((c = fork()) == 0) {
			setpgrp(0, getpid());
			setuid(5);	/* stays 7: not root */
			nap(8);
			exit(4);
		}
		setpgrp(c, c);
		nap(2);
		kill(c, SIGSTOP);
		printf("stop %d\n", st(c, WUNTR));
		erg("gcont", killpg(c, SIGCONT));
		printf("ende %d\n", st(c, 0));
		exit(0);
	}
	wait(&s);
	kill(a, SIGKILL);
	wait(&s);
}

hint()
{
	nint++;
}

/* ---- n: the mask ---- */
maske()
{
	int hq();
	int pid, s;
	long m;

	printf("leer %d\n", sigblock(sigmask(SIGINT)) == 0L);
	printf("alt %d\n", sigblock(sigmask(SIGQUIT)) == sigmask(SIGINT));
	printf("setzen %d\n", sigsetmask(-1L) == (sigmask(SIGINT) | sigmask(SIGQUIT)));
	m = sigsetmask(0L);
	printf("unsperrbar %d\n", (m & (sigmask(SIGKILL) | sigmask(SIGSTOP))) == 0L && (m & sigmask(SIGTSTP)) != 0L
	    && (m & sigmask(SIGINT)) != 0L);
	/* pending while blocked, delivered when unblocked */
	signal(SIGINT, hint);
	sigblock(sigmask(SIGINT));
	kill(getpid(), SIGINT);
	printf("gesperrt %d\n", nint);
	sigsetmask(0L);
	printf("frei %d\n", nint);
	/* a blocked pending signal is not taken together with a later one that is let in */
	nint = gotquit = 0;
	signal(SIGINT, hint);
	signal(SIGQUIT, hq);
	sigblock(sigmask(SIGINT));
	kill(getpid(), SIGINT);
	kill(getpid(), SIGQUIT);
	printf("getrennt %d %d\n", nint, gotquit);
	sigsetmask(0L);
	printf("danach %d %d\n", nint, gotquit);
	nint = 1;
	/* ignored after it arrived: dropped */
	signal(SIGINT, hint);
	sigblock(sigmask(SIGINT));
	kill(getpid(), SIGINT);
	signal(SIGINT, SIGIGN);
	signal(SIGINT, hint);
	sigsetmask(0L);
	printf("verworfen %d\n", nint);
	/* SIGKILL and SIGSTOP cannot be blocked */
	if ((pid = fork()) == 0) {
		sigsetmask(-1L);
		forever();
	}
	nap(1);
	kill(pid, SIGSTOP);
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGCONT);
	/* a blocked SIGTERM stays pending */
	kill(pid, SIGTERM);
	nap(1);
	printf("lebt %d\n", wait3(&s, WNOHANG));
	kill(pid, SIGKILL);
	printf("ende %d\n", st(pid, 0));
	/* a blocked SIGTSTP stops when it is unblocked */
	if ((pid = fork()) == 0) {
		sigblock(sigmask(SIGTSTP));
		nap(3);
		sigsetmask(0L);
		exit(6);
	}
	nap(1);
	kill(pid, SIGTSTP);
	printf("noch %d\n", wait3(&s, WNOHANG | WUNTR));
	printf("tstp %d\n", st(pid, WUNTR));
	kill(pid, SIGCONT);
	printf("ende %d\n", st(pid, 0));
	/* a blocked SIGCONT still continues */
	if ((pid = fork()) == 0) {
		sigblock(sigmask(SIGCONT));
		kill(getpid(), SIGSTOP);
		exit(5);
	}
	printf("stop %d\n", st(pid, WUNTR));
	kill(pid, SIGCONT);
	printf("ende %d\n", st(pid, 0));
}

nix()
{
}

/* ---- o: a blocked pending signal does not end a sleep ---- */
schlafen()
{
	int p[2], pid, s, r;
	char c;

	pipe(p);
	if ((pid = fork()) == 0) {
		signal(SIGINT, hint);
		signal(SIGCHLD, nix);
		sigblock(sigmask(SIGINT) | sigmask(SIGCHLD) | sigmask(SIGTERM));
		kill(getpid(), SIGINT);
		c = '?';
		errno = 0;
		r = read(p[0], &c, 1);
		printf("read %d %c %d\n", r, c, nint);
		signal(SIGALRM, nix);
		alarm(2);
		pause();
		printf("pause %d\n", nint);
		if ((pid = fork()) == 0) {
			nap(2);
			exit(2);
		}
		errno = 0;
		r = wait(&s);
		printf("wait %d %d\n", r == pid, s);
		sigsetmask(0L);
		printf("frei %d\n", nint);
		exit(0);
	}
	nap(3);
	write(p[1], "x", 1);
	printf("ende %d\n", st(pid, 0));
}

hi()
{
	gotint++;
}

hq()
{
	gotquit++;
}

#define	RUNDEN	150

haengt()
{
	printf("haengt %d %d\n", gotint, gotquit);
	kill(0, SIGKILL);
}

/* ---- p: no signal is lost between the test and the wait (sigblock / sigpause), with load beside ---- */
verloren()
{
	int pid, s, i, last[2];
	struct sigvec v;

	setpgrp(0, getpid());
	v.sv_handler = hi;
	v.sv_mask = 0L;
	v.sv_onstack = 0;
	sigvec(SIGINT, &v, (struct sigvec *)0);
	v.sv_handler = hq;
	sigvec(SIGQUIT, &v, (struct sigvec *)0);
	sigblock(sigmask(SIGINT) | sigmask(SIGQUIT));
	for (i = 0; i < 2; i++)
		if ((last[i] = fork()) == 0)
			for (;;)
				;
	if ((pid = fork()) == 0) {
		for (i = 0; i < RUNDEN; i++) {
			while (gotint <= i)
				sigpause(0L);
			kill(getppid2(), SIGQUIT);
		}
		exit(gotint & 0377);
	}
	signal(SIGALRM, haengt);
	alarm(600);
	for (i = 0; i < RUNDEN; i++) {
		kill(pid, SIGINT);
		while (gotquit <= i)
			sigpause(0L);
	}
	alarm(0);
	s = 0;
	while (wait(&s) != pid)
		;
	printf("runden %d %d\n", gotquit, (s >> 8) & 0377);
	for (i = 0; i < 2; i++)
		kill(last[i], SIGKILL);
}

/* the parent of the child of verloren(): the group it made */
getppid2()
{
	return(getpgrp(0));
}

hschach()
{
	nint++;
	if (++tiefe > maxtief)
		maxtief = tiefe;
	drin = sigblock(0L);
	if (nint == 1) {
		kill(getpid(), SIGINT);		/* blocked: delivered after the return */
		kill(getpid(), SIGQUIT);	/* sv_mask: too */
		imhand = nquit;
	}
	tiefe--;
}

hqz()
{
	nquit++;
}

/* ---- q: sigvec: the handler stays, its signal and sv_mask are blocked while it runs; sigpause ---- */
vektor()
{
	int pid, s, r, me;
	struct sigvec v, o;

	me = getpid();
	signal(SIGQUIT, hqz);
	v.sv_handler = hschach;
	v.sv_mask = sigmask(SIGQUIT);
	v.sv_onstack = 0;
	sigvec(SIGINT, &v, (struct sigvec *)0);
	kill(getpid(), SIGINT);
	printf("mal %d tief %d\n", nint, maxtief);
	printf("sperre %d %d %d\n", (drin & sigmask(SIGINT)) != 0L, (drin & sigmask(SIGQUIT)) != 0L, sigblock(0L) == 0L);
	printf("quit %d %d\n", imhand, nquit);
	kill(getpid(), SIGINT);
	printf("bleibt %d\n", nint);
	sigvec(SIGINT, (struct sigvec *)0, &o);
	printf("frage %d %d\n", o.sv_handler == hschach, o.sv_mask == sigmask(SIGQUIT));
	/* a pending blocked signal is kept when the handler is set */
	sigblock(sigmask(SIGINT));
	kill(getpid(), SIGINT);
	v.sv_handler = hint;
	v.sv_mask = 0L;
	sigvec(SIGINT, &v, (struct sigvec *)0);
	r = nint;
	sigsetmask(0L);
	printf("behalten %d\n", nint - r);
	/* sigpause: a pending signal at once, -1 EINTR, the old mask afterwards */
	sigblock(sigmask(SIGINT));
	kill(getpid(), SIGINT);
	r = nint;
	errno = 0;
	s = sigpause(0L);
	printf("pause %d %d %d maske %d\n", s, errno, nint - r, sigblock(0L) == sigmask(SIGINT));
	/* ... and waits through a signal that does nothing; V7 handler */
	signal(SIGINT, hint);
	if ((pid = fork()) == 0) {
		nap(2);
		kill(me, SIGCHLD);
		nap(2);
		kill(me, SIGINT);
		exit(0);
	}
	r = nint;
	s = sigpause(0L);
	printf("warten %d %d maske %d\n", s, nint - r, sigblock(0L) == sigmask(SIGINT));
	sigsetmask(0L);
	wait(&s);
	/* signal() is V7 again: one shot */
	if ((pid = fork()) == 0) {
		v.sv_handler = hint;
		sigvec(SIGINT, &v, (struct sigvec *)0);
		signal(SIGINT, hint);
		kill(getpid(), SIGINT);
		kill(getpid(), SIGINT);
		exit(0);
	}
	wait(&s);
	printf("einmal %d\n", s);
	/* a staying SIGCHLD handler */
	nint = 0;
	v.sv_handler = hint;
	sigvec(SIGCHLD, &v, (struct sigvec *)0);
	for (r = 0; r < 2; r++) {
		if ((pid = fork()) == 0)
			exit(0);
		do {
			errno = 0;
		} while (wait(&s) < 0 && errno == 4);
		nap(1);
	}
	printf("chld %d\n", nint);
}

/* ---- r: fork and exec ---- */
vererbt()
{
	int pid, s;
	struct sigvec v;

	setpgrp(0, getpid());
	sigblock(sigmask(SIGQUIT));
	v.sv_handler = hint;
	v.sv_mask = 0L;
	v.sv_onstack = 0;
	sigvec(SIGINT, &v, (struct sigvec *)0);
	if ((pid = fork()) == 0) {
		kill(getpid(), SIGINT);
		kill(getpid(), SIGINT);
		printf("kind %d maske %d\n", nint, sigblock(0L) == sigmask(SIGQUIT));
		exit(0);
	}
	wait(&s);
	printf("ende %d\n", s);
	if ((pid = fork()) == 0) {
		execl("jsig", "jsig", "R", 0);
		execl("./jsig", "jsig", "R", 0);
		exit(9);
	}
	wait(&s);
	printf("ende %d\n", s);
}

nachexec()
{
	printf("exec maske %d\n", sigblock(0L) == sigmask(SIGQUIT));
	printf("vec %d\n", (int)sigstay((long)SIGINT, 2));
	kill(getpid(), SIGINT);
	printf("falsch\n");
}

/* ---- s: ptrace and a blocked signal ---- */
spur()
{
	int pid, s;

	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		sigblock(sigmask(SIGINT));
		kill(getpid(), SIGINT);
		kill(getpid(), SIGTERM);
		sigsetmask(0L);
		exit(3);
	}
	wait(&s);
	printf("halt %d %d\n", s & 0377, s >> 8);
	ptrace(7, pid, 1, 0);
	wait(&s);
	printf("halt %d %d\n", s & 0377, s >> 8);
	ptrace(7, pid, 1, 0);
	wait(&s);
	printf("ende %d\n", s);
}

/* ---- t: a fault with its signal blocked takes the default action ---- */
fehler()
{
	int pid, s;
	int *x;

	if ((pid = fork()) == 0) {
		signal(SIGSEG, hint);
		sigsetmask(-1L);
		x = (int *)0x8000;
		*x = 1;
		printf("falsch\n");
		exit(1);
	}
	wait(&s);
	printf("seg %d\n", s & 0177);
	unlink("core");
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
	if (c == 'R') {
		nachexec();
		exit(0);
	}
	if ((worker = fork()) == 0) {
		switch (c) {
		case 'l': gruppen(); break;
		case 'm': fremd(); break;
		case 'n': maske(); break;
		case 'o': schlafen(); break;
		case 'p': verloren(); break;
		case 'q': vektor(); break;
		case 'r': vererbt(); break;
		case 's': spur(); break;
		case 't': fehler(); break;
		}
		printf("fertig\n");
		exit(0);
	}
	signal(SIGALRM, timeout);
	alarm(c == 'p' ? 900 : 150);
	while (wait(&s) != worker)
		;
	exit(0);
}
