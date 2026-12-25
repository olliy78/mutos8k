/* kbad.c -- plan 68 safety net: system calls with pointers that lie outside the used memory, and buffers across 4 KB
 * boundaries.
 *
 * Outcome lines "name: r=<value>" | "name: errno=<n>" | "name: killed <status>": what a kernel does with a pointer into
 * the gap between break and stack depends on the kernel (without memory protection the call succeeds); the expected
 * output of a reference holds it.  In every case the caller's data must be intact ("name_data: FAIL" otherwise).
 */
#include <sys/types.h>
#include <sys/stat.h>
#include <sgtty.h>

extern int errno;
extern char *sbrk();
long lseek();

char big[13000];
int guard[64];
int fd;

pstr(s)
char *s;
{
	write(1, s, strlen(s));
}

pnum(v)
int v;
{
	char z[8];
	register int i;
	register unsigned u;

	u = v;
	if (v < 0) {
		pstr("-");
		u = -v;
	}
	i = 7;
	z[i] = 0;
	do {
		z[--i] = '0' + u % 10;
		u /= 10;
	} while (u);
	pstr(z + i);
}

say(n, b)
char *n;
int b;
{
	pstr(n);
	if (b == 0) {
		pstr(": ok\n");
		return;
	}
	pstr(": FAIL n=");
	pnum(b);
	pstr("\n");
}

gap()
{
	return (int)((char *)(((unsigned)sbrk(0) + 4095) & ~4095) + 4096);
}

doit(k)
int k;
{
	char *g, *av[3];
	struct stat sb;

	g = (char *)gap();
	lseek(fd, 0L, 0);
	switch (k) {
	case 0:
		return read(fd, g, 64);
	case 1:
		return write(fd, g, 64);
	case 2:
		return stat("/etc/passwd", g);
	case 3:
		return fstat(fd, g);
	case 4:
		return read(fd, (char *)0xFFFC, 16);
	case 5:
		return read(fd, (char *)0, 16);
	case 6:
		return ioctl(0, TIOCGETP, g);
	case 7:
		return times(g);
	case 8:
		return chdir(g);
	default:
		av[0] = "x";
		av[1] = (char *)-1;
		av[2] = 0;
		return execv("/mnt/kbad", av);
	}
}

char *was[] = { "read_gap", "write_gap", "stat_gap", "fstat_gap", "read_wrap", "read_low", "ioctl_gap", "times_gap", "chdir_gap",
	"exec_argm1" };

one(k)
int k;
{
	int pid, st, r, e;
	register int i;

	if ((pid = fork()) == 0) {
		for (i = 0; i < 64; i++)
			guard[i] = i * 13 + k;
		errno = 0;
		r = doit(k);
		e = errno;
		pstr(was[k]);
		if (r == -1) {
			pstr(": errno=");
			pnum(e);
		} else {
			pstr(": r=");
			pnum(k == 7 ? 0 : r);
		}
		pstr("\n");
		for (i = 0; i < 64; i++)
			if (guard[i] != i * 13 + k) {
				pstr(was[k]);
				pstr("_data: FAIL\n");
				break;
			}
		_exit(0);
	}
	wait(&st);
	if (st != 0) {
		pstr(was[k]);
		pstr(": killed ");
		pnum(st);
		pstr("\n");
	}
}

/* write `len` bytes from address p to a file or pipe and read them back to q; -> 0 = equal and nothing around q touched */
trip(p, q, len, pp)
char *p, *q;
int len, *pp;
{
	register int i;
	int w, r, got;

	for (i = 0; i < len; i++) {
		p[i] = i * 7 + len;
		q[i] = 0;
	}
	q[-1] = q[len] = 0x55;
	if (pp) {
		w = write(pp[1], p, len);
		for (got = 0; got < len; got += r)
			if ((r = read(pp[0], q + got, len - got)) <= 0)
				break;
	} else {
		lseek(fd, 0L, 0);
		w = write(fd, p, len);
		lseek(fd, 0L, 0);
		got = read(fd, q, len);
	}
	if (w != len || got != len || q[-1] != 0x55 || q[len] != 0x55)
		return 1;
	for (i = 0; i < len; i++)
		if (q[i] != (char)(i * 7 + len))
			return 1;
	return 0;
}

int lens[] = { 1, 2, 511, 512, 513, 1024, 2000, 4096 };
int offs[] = { -512, -2, -1, 0, 1 };

cross()
{
	char *edge, *hp, *q;
	int i, j, bf, bp, bh, pp[2];

	/* the first 4 KB boundary inside big[] with room on both sides */
	edge = (char *)(((unsigned)big + 1024 + 4095) & ~4095);
	q = sbrk(8192);
	hp = sbrk(0);
	pipe(pp);
	bf = bp = bh = 0;
	for (i = 0; i < 8; i++)
		for (j = 0; j < 5; j++) {
			bf += trip(edge + offs[j], q + 1 + (j & 1), lens[i], 0);
			if (lens[i] <= 2000)
				bp += trip(edge + offs[j], q + 2 - (j & 1), lens[i], pp);
		}
	/* the other way round: read into the buffer across the boundary */
	for (i = 0; i < 8; i++)
		for (j = 0; j < 5; j++)
			bh += trip(q + 1, edge + offs[j], lens[i], 0);
	say("cross_file", bf);
	say("cross_pipe", bp);
	say("cross_read", bh);
}

main()
{
	char z[64];
	register int k;

	fd = creat("/tmp/kbadf", 0644);
	close(fd);
	fd = open("/tmp/kbadf", 2);
	for (k = 0; k < 64; k++)
		z[k] = k;
	write(fd, z, 64);
	for (k = 0; k < 10; k++)
		one(k);
	cross();
	unlink("/tmp/kbadf");
	say("end", 0);
	exit(0);
}
