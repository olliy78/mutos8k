/* kpt.c -- plan 68 safety net: ptrace.  The parent reads and writes text, data, stack and u area of its stopped child,
 * also after the child has been swapped out, lets it go on (the Z8001 has no single step); the child checks what was
 * written.
 * One line per check.
 */
#include <signal.h>

#define SIGTRC	5
#define SETTRC	0
#define RITEXT	1
#define RDATA	2
#define RUAREA	3
#define WTEXT	4
#define WDATA	5
#define WUAREA	6
#define CONT	7
#define KILL_	8
#define HOGS	4

extern int errno;
extern char *sbrk();
long lseek();

int dval = 0x1357, tval[2] = { 0x2468, 0 };
int bval[200];
int *hval, *sval;

pstr(s)
char *s;
{
	write(1, s, strlen(s));
}

say(n, b)
char *n;
int b;
{
	char z[8];
	register int i;

	pstr(n);
	if (b == 0) {
		pstr(": ok\n");
		return;
	}
	pstr(": FAIL n=");
	i = 7;
	z[i] = 0;
	do {
		z[--i] = '0' + b % 10;
		b /= 10;
	} while (b && i);
	pstr(z + i);
	pstr("\n");
}

/* plan 68 M2: the kernel of export version 3 hands out memory as it is used: hogs are started until the traced child is out */
int ballast;			/* each hog takes this much more */
int psize = 28;			/* size of struct proc */

nslot()
{
	unsigned w, p;
	int t[10], f;

	f = open("/dev/kmem", 0);
	lseek(f, (long)0x23C, 0);
	read(f, (char *)&w, 2);
	lseek(f, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(f, (char *)&p, 2);
	t[0] = 0;
	if (p != 0) {
		lseek(f, (long)p, 0);
		read(f, (char *)t, sizeof t);
	}
	close(f);
	if (t[0] == 3) {		/* t[2] pages are managed, t[9] the size of struct proc */
		ballast = 4096;
		psize = t[9];
		return (40 - HOGS + 4);
	}
	if (t[0] == 1 || t[0] == 2)
		return (t[2]);
	if (t[0] != 0) {
		write(1, "export?\n", 8);
		exit(1);
	}
	return (4);
}

/* wait for the stop of the traced child -> the signal, -1 if it did something else */
stopped(pid)
int pid;
{
	int st, w;

	w = wait(&st);
	if (w != pid || (st & 0377) != 0177)
		return -1;
	return st >> 8;
}

/* push the stopped child out of memory: more busy processes than segments */
press(out)
int out;
{
	register int i, j;
	int n, st, go[2], pid[40], w;
	char c, *p;

	n = HOGS + nslot() - 4;
	pipe(go);
	for (i = 0; i < n; i++) {
		if ((pid[i] = fork()) == 0) {
			close(go[1]);
			p = sbrk(2000 + ballast);
			for (j = 0; j < 2000; j++)
				p[j] = 0125;
			read(go[0], &c, 1);
			exit(0);
		}
		if (pid[i] == -1)	/* neither core nor swap area for one more */
			n = i;
		else if (ballast) {
			sleep(1);
			if (isout(out))
				n = i + 1;
		}
	}
	sleep(4);
	if (ballast && !isout(out))	/* no line when the child is out */
		say("pressed", 1);
	close(go[1]);
	close(go[0]);
	/* the traced child is stopped again after each request: wait() reports it too, count the hogs only */
	for (j = n; j > 0 && (w = wait(&st)) != -1;)
		for (i = 0; i < n; i++)
			if (pid[i] == w)
				j--;
}

/* is the process swapped out ? */
isout(pid)
int pid;
{
	unsigned w, tab, p;
	char pr[28];
	int f, i, np, t[4], r;

	f = open("/dev/kmem", 0);
	lseek(f, (long)0x23C, 0);
	read(f, (char *)&w, 2);
	lseek(f, (long)(unsigned)(w + 2), 0);
	read(f, (char *)&tab, 2);
	lseek(f, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(f, (char *)&p, 2);
	np = 30;
	if (p != 0) {
		lseek(f, (long)p, 0);
		read(f, (char *)t, sizeof t);
		np = t[3];
	}
	r = 0;
	for (i = 0; i < np; i++) {
		lseek(f, (long)(unsigned)(tab + i * psize), 0);
		read(f, pr, 28);
		if (pr[0] && ((pr[12] & 0377) << 8 | pr[13] & 0377) == pid)
			r = (pr[1] & 1) == 0;
	}
	close(f);
	return r;
}

child()
{
	int s;
	register int i;
	register char *p;

	sbrk(8192);		/* the largest process: sched() takes it first */
	for (i = 0; i < 200; i++)
		bval[i] = i * 3;
	*hval = 0x4321;
	*sval = 0x7A7A;
	ptrace(SETTRC, 0, 0, 0);
	kill(getpid(), SIGTRC);
	/* stop 1: the parent writes */
	s = 0;
	if (dval != 0x1111)
		s |= 1;
	if (tval[0] != 0x2222)
		s |= 2;
	if (*hval != 0x3333)
		s |= 4;
	if (*sval != 0x4444)
		s |= 8;
	for (i = 0; i < 200; i++)
		if (bval[i] != (i == 100 ? 0x5555 : i * 3))
			s |= 16;
	exit(40 + s);
}

kid()
{
	int pid, i, n, bad, uw;
	char ub[1024];

	if ((pid = fork()) == 0)
		child();
	say("stop", stopped(pid) != SIGTRC);
	say("peek_data", ptrace(RDATA, pid, &dval, 0) != 0x1357);
	say("peek_text", ptrace(RITEXT, pid, (int *)child, 0) != *(int *)child);
	press(pid);
	say("swapped", !isout(pid));
	/* the child is out: every access has to bring it in again */
	say("peek_swapped", ptrace(RDATA, pid, &bval[199], 0) != 199 * 3);
	bad = ptrace(RDATA, pid, hval, 0) != 0x4321;
	bad += ptrace(RDATA, pid, sval, 0) != 0x7A7A;
	say("peek_heap", bad);
	bad = 0;
	for (i = 0; i < 1024; i += 2) {
		uw = ptrace(RUAREA, pid, i, 0);
		*(int *)(ub + i) = uw;
		if (errno)
			bad++;
	}
	say("peek_u", bad);
	n = 0;
	for (i = 0; i < 1024 - 4; i++)
		if (strncmp(ub + i, "kpt", 4) == 0)
			n = 1;
	say("u_name", !n);
	say("u_beyond", ptrace(RUAREA, pid, 1024, 0) != -1 || errno != 5);
	say("u_protect", ptrace(WUAREA, pid, 0, 1) != -1 || errno != 5);
	say("bad_req", ptrace(77, pid, 0, 0) != -1 || errno != 5);
	say("no_child", ptrace(RDATA, 1, 0, 0) != -1 || errno != 3);
	press(pid);
	ptrace(WDATA, pid, &dval, 0x1111);
	say("poke_data", errno != 0 || ptrace(RDATA, pid, &dval, 0) != 0x1111);
	ptrace(WTEXT, pid, tval, 0x2222);
	say("poke_text", errno != 0 || ptrace(RITEXT, pid, tval, 0) != 0x2222);
	ptrace(WDATA, pid, hval, 0x3333);
	ptrace(WDATA, pid, sval, 0x4444);
	ptrace(WDATA, pid, &bval[100], 0x5555);
	say("parent_own", dval != 0x1357 || tval[0] != 0x2468);
	press(pid);
	ptrace(CONT, pid, 1, 0);
	wait(&i);
	say("cont", i >> 8 == 40 ? 0 : i);
}

killed()
{
	int pid, st;

	if ((pid = fork()) == 0) {
		sbrk(8192);
		ptrace(SETTRC, 0, 0, 0);
		kill(getpid(), SIGINT);
		exit(0);
	}
	say("stop_int", stopped(pid) != SIGINT);
	press(pid);
	ptrace(KILL_, pid, 0, 0);
	say("kill", wait(&st) != pid || (st & 0177) != SIGINT);
}

main()
{
	int s;

	s = 0;
	sval = &s;		/* on the stack of main, the same address in the child */
	hval = (int *)sbrk(2);
	kid();
	killed();
	say("end", 0);
	exit(0);
}
