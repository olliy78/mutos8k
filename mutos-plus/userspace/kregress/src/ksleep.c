/* ksleep.c -- plan 68 safety net: processes that sleep deep in the kernel (read, pipe full write, wait, pause, read
 * interrupted by a signal) are swapped out while they sleep and go on with the right result, data and stack.
 * Helpers ("hogs") occupy the memory segments while the sleepers sleep.  One line per sleeper kind: "name: ok" |
 * "name: FAIL n=<exit status>".
 */
#include <signal.h>

#define KINDS	5
#define HOGS	3
#define NHEAP	1100		/* plan 68 M2: was 1500; the program grew, and on an EM256 kernel its images fill the swap space */

extern int errno;
extern char *sbrk();
long lseek();

char *was[] = { "read", "pipefull", "waitchld", "pause", "eintr" };
char buf[1024];
char *heap;
int me, sigs, kfd;
int pp[KINDS][2], kid[KINDS], stat_[KINDS];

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

kread(a, b, n)
unsigned a;
char *b;
int n;
{
	lseek(kfd, (long)a, 0);
	read(kfd, b, n);
}

/* plan 68 M2: the kernel of export version 3 hands out memory as it is used: hogs are started until two of them are swapped out
 * (the swap space holds only 244 blocks) */
#define MAXHOG	40

int ballast;			/* export version 3: each hog takes this much more */
int psize = 28;			/* size of struct proc */
int hid[MAXHOG];

nslot()
{
	unsigned w, p;
	int t[10];

	kfd = open("/dev/kmem", 0);
	kread(0x23C, (char *)&w, 2);
	kread(w + 2 + 22 * 2, (char *)&p, 2);
	t[0] = 0;
	if (p != 0)
		kread(p, (char *)t, sizeof t);
	close(kfd);
	if (t[0] >= 3) {		/* t[2] pages are managed, t[9] the size of struct proc */
		ballast = 4096;
		psize = t[9];
		return (MAXHOG - HOGS + 4);
	}
	if (t[0] == 1 || t[0] == 2)
		return (t[2]);
	if (t[0] != 0) {
		write(1, "export?\n", 8);
		exit(1);
	}
	return (4);
}

hsig(s)
int s;
{
	sigs++;
}

fillh(k)
int k;
{
	register int j;

	for (j = 0; j < NHEAP; j++)
		heap[j] = k * 29 + j;
}

chkh(k)
int k;
{
	register int j;

	for (j = 0; j < NHEAP; j++)
		if (heap[j] != (char)(k * 29 + j))
			return 0;
	return 1;
}

/* the sleeping call of kind k; p: the pipe of this sleeper.  -> 0 = right */
block(k, p)
int k, *p;
{
	register int a, b;
	int n, st, pid, i;
	char c;

	a = k * 101 + 7;
	b = a ^ 0x1234;
	st = 0;
	if (k == 0) {
		close(p[1]);
		n = read(p[0], buf, 100);
		if (n != 100 || buf[0] != 'A' || buf[99] != 'A' + 99 % 26)
			st = 2;
	} else if (k == 1) {
		for (i = 0; i < 700; i++)
			buf[i] = i + 3;
		if (write(p[1], buf, 700) != 700)	/* the pipe is full: sleeps */
			st = 2;
	} else if (k == 2) {
		close(p[1]);
		if ((pid = fork()) == 0) {
			read(p[0], &c, 1);
			exit(chkh(2) ? 7 : 8);
		}
		n = wait(&i);
		if (n != pid || i != (7 << 8))
			st = 2;
	} else if (k == 3) {
		signal(SIGTERM, hsig);
		pause();
		if (sigs != 1)
			st = 2;
	} else {
		signal(SIGTERM, hsig);
		n = read(p[0], buf, 10);
		if (n != -1 || errno != 4 || sigs != 1)		/* EINTR */
			st = 2;
	}
	if (a != k * 101 + 7 || b != (a ^ 0x1234))
		st |= 4;
	return st;
}

deep(n, k, p)
int n, k, *p;
{
	int f[20];
	register int j;
	int r;

	for (j = 0; j < 20; j++)
		f[j] = k * 313 + n * 17 + j;
	r = n > 0 ? deep(n - 1, k, p) : block(k, p);
	for (j = 0; j < 20; j++)
		if (f[j] != k * 313 + n * 17 + j)
			r |= 8;
	return r;
}

sleeper(k)
int k;
{
	register int i;
	int r;

	me = k;
	for (i = 0; i < KINDS; i++)
		if (i != k) {
			close(pp[i][0]);
			close(pp[i][1]);
		}
	heap = sbrk(NHEAP + ballast + ballast);	/* larger than a hog: sched() takes it first */
	fillh(k);
	r = deep(8, k, pp[k]);
	if (!chkh(k))
		r |= 16;
	exit(r);
}

/* number of the n processes l[] that are swapped out */
nout(l, n)
int *l;
{
	unsigned w, tab, p;
	char pr[28];
	register int i, k;
	int np, pid, t[4], r;

	kfd = open("/dev/kmem", 0);
	kread(0x23C, (char *)&w, 2);
	kread(w + 2, (char *)&tab, 2);
	kread(w + 2 + 22 * 2, (char *)&p, 2);
	np = 30;
	if (p != 0) {
		kread(p, (char *)t, sizeof t);
		np = t[3];
	}
	r = 0;
	for (i = 0; i < np; i++) {
		kread(tab + i * psize, pr, 28);
		pid = (pr[12] & 0377) << 8 | pr[13] & 0377;
		for (k = 0; k < n; k++)
			if (pr[0] && l[k] == pid && (pr[1] & 1) == 0)
				r++;
	}
	close(kfd);
	return r;
}

/* occupy the segments: more processes than the kernel can hold, each writes its own pattern over its memory */
hog(go)
int *go;
{
	register int j;
	char c;

	close(go[1]);
	heap = sbrk(NHEAP + ballast);
	for (j = 0; j < 8; j++) {
		fillh(100 + j);
		sleep(1);
		if (!chkh(100 + j))
			exit(1);
	}
	read(go[0], &c, 1);
	exit(0);
}

main()
{
	char fuell[512];
	int k, i, pid, st, nh, go[2], hb, p;

	nh = HOGS + nslot() - 4;
	for (k = 0; k < KINDS; k++)
		pipe(pp[k]);
	/* fill the pipe of the writer: 8 * 512 = PIPSIZ */
	for (i = 0; i < 512; i++)
		fuell[i] = 'f';
	for (i = 0; i < 8; i++)
		write(pp[1][1], fuell, 512);
	for (k = 0; k < KINDS; k++) {
		if ((pid = fork()) == 0)
			sleeper(k);
		kid[k] = pid;
	}
	sleep(3);
	pipe(go);
	for (i = 0; i < nh; i++) {
		if ((pid = fork()) == 0)
			hog(go);
		if (ballast) {
			hid[i] = pid;
			sleep(1);
			if (nout(hid, i + 1) >= 2)
				break;
		}
	}
	close(go[0]);
	sleep(10);
	say("swapped", nout(kid, KINDS) == 0);
	/* wake them, the last one first */
	kill(kid[4], SIGTERM);
	kill(kid[3], SIGTERM);
	write(pp[2][1], "x", 1);
	for (i = 0; i < 8; i++)
		read(pp[1][0], buf, 512);
	p = 0;
	while (p < 700) {
		i = read(pp[1][0], buf + p, 700 - p);
		if (i <= 0)
			break;
		p += i;
	}
	hb = p != 700;
	for (i = 0; i < p; i++)
		if (buf[i] != (char)(i + 3))
			hb = 1;
	say("pipedata", hb);
	for (i = 0; i < 100; i++)
		buf[i] = 'A' + i % 26;
	write(pp[0][1], buf, 100);
	close(go[1]);
	hb = 0;
	for (k = 0; k < KINDS; k++)
		stat_[k] = 99;
	while ((pid = wait(&st)) != -1) {
		for (k = 0; k < KINDS; k++)
			if (kid[k] == pid)
				break;
		if (k < KINDS)
			stat_[k] = (st & 0377) ? (st & 0377) : st >> 8;
		else if (st != 0)
			hb++;
	}
	for (k = 0; k < KINDS; k++)
		say(was[k], stat_[k]);
	say("hogs", hb);
	say("end", 0);
	exit(0);
}
