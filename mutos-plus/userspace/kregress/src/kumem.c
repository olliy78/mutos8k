/* kumem.c -- plan 68 safety net: memory, registers and u area of many processes survive process switches and swapping.
 *
 * n children (6, on a kernel that exports more than 4 memory segments as many more: it then uses the segments 4.. and still
 * swaps).  Every child keeps patterns in initialised data, bss, a growing heap, a deep stack and register variables, and an
 * own uid, gid, working directory, umask, signal table, open file (position) and CPU times.  In ROUNDS rounds all children
 * sleep at the bottom of their recursion until the parent lets them go on, then check everything and write new patterns.
 * Plan 68 M2 (export version 3): memory is handed out as it is used, so the number of children is not known before; the
 * parent starts one after the other until two of them are swapped out (the swap space holds only 244 blocks).
 * One line per property: "name: ok" | "name: FAIL n=<bad checks>".  No stdio: a small image keeps the swap load low.
 */
#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>

#define ROUNDS	4
#define BASIS	6
#define MAXN	40
#define NDAT	300
#define NBSS	500
#define NWHAT	11

extern int errno;
extern char *sbrk();
long lseek(), time();

char *was[] = { "data", "bss", "heap", "stack", "regs", "ids", "cwd", "umask", "signal", "file", "times" };
int dat[NDAT] = { 1 };
int bs[NBSS];
int rep[2], go[ROUNDS][2];
int bad[NWHAT];			/* in a child: one bit per property is sent to the parent */
int me, caught, hup, kfd;
char *heap;
int nheap;
unsigned utim;
int fd, fpos;
char *dirs[] = { "/", "/tmp", "/dev", "/etc", "/usr", "/bin" };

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

int psize = 28;		/* size of struct proc */
int paged;			/* export version 3 */

/* number of memory segments the kernel exports, 4 without export table */
nslot()
{
	unsigned w, p;
	int t[10];

	kread(0x23C, (char *)&w, 2);
	kread(w + 2 + 22 * 2, (char *)&p, 2);
	t[0] = 0;
	if (p != 0)
		kread(p, (char *)t, sizeof t);
	if (t[0] >= 3) {		/* t[9] = size of struct proc; n is found in main() */
		psize = t[9];
		paged = 1;
		return (MAXN - BASIS + 4);
	}
	if (t[0] == 1 || t[0] == 2)
		return (t[2]);
	if (t[0] != 0) {
		write(1, "nslot: unknown export table\n", 28);
		exit(1);
	}
	return (4);
}

hsig(s)
int s;
{
	if (s == SIGTERM)
		caught++;
	else
		hup++;
}

fnam(p, i)
char *p;
int i;
{
	strcpy(p, "/tmp/um0");
	p[7] = 'A' + i;
}

fill(r)
int r;
{
	register int j;

	for (j = 0; j < NDAT; j++)
		dat[j] = me * 1009 + r * 31 + j;
	for (j = 0; j < NBSS; j++)
		bs[j] = me * 2003 + r * 57 + j * 3;
	for (j = 0; j < nheap; j++)
		heap[j] = me + r * 5 + j;
}

check(r)
int r;
{
	register int j;

	for (j = 0; j < NDAT; j++)
		if (dat[j] != me * 1009 + r * 31 + j) {
			bad[0] = 1;
			break;
		}
	for (j = 0; j < NBSS; j++)
		if (bs[j] != me * 2003 + r * 57 + j * 3) {
			bad[1] = 1;
			break;
		}
	for (j = 0; j < nheap; j++)
		if (heap[j] != (char)(me + r * 5 + j)) {
			bad[2] = 1;
			break;
		}
}

/* report, sleep until the parent closes the round's pipe; five register variables live across the sleep */
naps(r)
int r;
{
	register int a, b, c, d, e;
	char x;
	int w, i;

	a = me * 7 + r;
	b = a + 1001;
	c = b ^ 0x5A5A;
	d = c + me;
	e = d - r * 3;
	w = 0;
	for (i = 0; i < NWHAT; i++)
		if (bad[i])
			w |= 1 << i;
	write(rep[1], (char *)&w, 2);
	read(go[r][0], &x, 1);
	if (a != me * 7 + r || b != a + 1001 || c != (b ^ 0x5A5A) || d != c + me || e != d - r * 3)
		bad[4] = 1;
}

/* recursion with a checked frame; the round sleeps at the bottom */
deep(n, r)
int n, r;
{
	int f[20];
	register int j;

	for (j = 0; j < 20; j++)
		f[j] = me * 313 + n * 17 + j + r;
	if (n > 0)
		deep(n - 1, r);
	else
		naps(r);
	for (j = 0; j < 20; j++)
		if (f[j] != me * 313 + n * 17 + j + r)
			bad[3] = 1;
}

/* the properties held in the u area */
uarea(r)
int r;
{
	struct stat a, b;
	struct { long u, s, cu, cs; } tb;
	char z[8];
	register int j;
	int m;

	if (getuid() != 100 + me || getgid() != 50 + me)
		bad[5] = 1;
	if (stat(".", &a) || stat(dirs[me % 6], &b) || a.st_ino != b.st_ino || a.st_dev != b.st_dev)
		bad[6] = 1;
	m = 0100 + me * 3;
	if (umask(m) != m)
		bad[7] = 1;
	j = caught;
	kill(getpid(), SIGTERM);
	if (caught != j + 1 || (int)signal(SIGTERM, hsig) != (int)hsig)	/* V7: the delivery reset it: arm again */
		bad[8] = 1;
	j = hup;
	kill(getpid(), SIGHUP);
	if (me & 1) {
		if (hup != j || (int)signal(SIGHUP, SIG_IGN) != 1)
			bad[8] = 1;
	} else if (hup != j + 1 || (int)signal(SIGHUP, hsig) != (int)hsig)
		bad[8] = 1;
	if ((int)signal(SIGINT, me % 3 ? SIG_DFL : SIG_IGN) != (me % 3 ? 0 : 1))
		bad[8] = 1;
	if (lseek(fd, 0L, 1) != (long)fpos || read(fd, z, 8) != 8)
		bad[9] = 1;
	for (j = 0; j < 8; j++)
		if (z[j] != (char)(me * 11 + fpos + j))
			bad[9] = 1;
	fpos += 8;
	times(&tb);
	if ((unsigned)tb.u < utim)
		bad[10] = 1;
	utim = tb.u;
}

child(i)
int i;
{
	char name[12];
	register int r, j;
	int w;

	me = i;
	for (r = 0; r < ROUNDS; r++)
		close(go[r][1]);
	close(rep[0]);
	close(kfd);
	fnam(name, i);
	fd = open(name, 0);
	chdir(dirs[i % 6]);
	umask(0100 + i * 3);
	signal(SIGTERM, hsig);
	signal(SIGHUP, i & 1 ? SIG_IGN : hsig);
	signal(SIGINT, i % 3 ? SIG_DFL : SIG_IGN);
	setgid(50 + i);
	setuid(100 + i);
	if (paged)
		sbrk(4096);		/* ballast: fewer children fill the memory */
	nheap = 256 * (1 + i % 4);
	heap = sbrk(nheap);
	fill(0);
	for (r = 0; r < ROUNDS; r++) {
		deep(5 + (i + r) % 6, r);
		check(r);
		uarea(r);
		sbrk(128);		/* the heap grows with every round */
		nheap += 128;
		fill(r + 1);
	}
	w = 0;
	for (j = 0; j < NWHAT; j++)
		if (bad[j])
			w |= 1 << j;
	write(rep[1], (char *)&w, 2);
	exit(w != 0);
}

/* proc[] at a time when all children sleep: is one of them swapped out, one in a segment >= 4 ? */
look(kid, n, hi, out)
int *kid, n, *hi, *out;
{
	unsigned w, tab;
	char pr[28];
	register int i, k;
	int np, pid, t[4];
	unsigned p;

	kread(0x23C, (char *)&w, 2);
	kread(w + 2, (char *)&tab, 2);
	kread(w + 2 + 22 * 2, (char *)&p, 2);
	np = 30;
	if (p != 0) {
		kread(p, (char *)t, sizeof t);
		np = t[3];
	}
	for (i = 0; i < np; i++) {
		kread(tab + i * psize, pr, 28);
		if (pr[0] == 0)
			continue;
		pid = (pr[12] & 0377) << 8 | pr[13] & 0377;
		for (k = 0; k < n; k++)
			if (kid[k] == pid) {
				if ((pr[1] & 1) == 0)
					(*out)++;
				else if ((pr[16] & 0377) >= 4)
					(*hi)++;
			}
	}
}

int kid[MAXN], sum[NWHAT];

main()
{
	char name[12], z[64];
	int n, i, j, r, w, st, good, pid, high, out, seg, x;

	kfd = open("/dev/kmem", 0);
	seg = nslot();
	n = BASIS + seg - 4;
	if (n > MAXN)
		n = MAXN;
	for (i = 0; i < n; i++) {
		fnam(name, i);
		w = creat(name, 0644);
		for (j = 0; j < 64; j++)
			z[j] = i * 11 + j;
		write(w, z, 64);
		close(w);
		chmod(name, 0644);
	}
	pipe(rep);
	for (r = 0; r < ROUNDS; r++)
		pipe(go[r]);
	high = out = 0;
	for (i = 0; i < n; i++) {
		if ((pid = fork()) == 0)
			child(i);
		if (pid == -1) {
			say("fork", errno);
			exit(1);
		}
		kid[i] = pid;
		if (paged) {	/* first report here: the child sleeps now */
			w = -1;
			read(rep[0], (char *)&w, 2);
			for (j = 0; j < NWHAT; j++)
				if (w & (1 << j))
					sum[j]++;
			x = 0;
			look(kid, i + 1, &high, &x);
			if (x >= 2)
				n = i + 1;
		}
	}
	close(rep[1]);
	for (r = 0; r <= ROUNDS; r++) {
		for (i = 0; i < n; i++) {
			if (paged && r == 0)
				break;
			w = -1;
			read(rep[0], (char *)&w, 2);
			for (j = 0; j < NWHAT; j++)
				if (w & (1 << j))
					sum[j]++;
		}
		if (r < ROUNDS) {
			sleep(1);
			look(kid, n, &high, &out);
			close(go[r][1]);
		}
	}
	good = 0;
	while (wait(&st) != -1)
		if (st == 0)
			good++;
	for (j = 0; j < NWHAT; j++)
		say(was[j], sum[j]);
	say("exits", n - good);
	say("swapped", out == 0);
	say("highseg", seg > 4 && high == 0);
	for (i = 0; i < n; i++) {
		fnam(name, i);
		unlink(name);
	}
	say("end", 0);
	exit(0);
}
