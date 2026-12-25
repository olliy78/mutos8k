/* kcore.c -- plan 68 safety net: the core file.  A child fills data, bss, heap and a deep stack frame and dies with
 * SIGQUIT; the parent checks the file: u area (1024 bytes) with the program name, then the data segment from address 0
 * up to the break (rounded to 256), then the stack up to address FFFFH.
 */
#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>

extern char *sbrk();
long lseek();

int dat[64] = { 5 };
int bs[64];
int pp[2];
struct addr { unsigned d, b, h, s, top; } a;

pstr(s)
char *s;
{
	write(1, s, strlen(s));
}

say(n, b)
char *n;
int b;
{
	pstr(n);
	pstr(b ? ": FAIL\n" : ": ok\n");
}

deep(n)
int n;
{
	int f[64];
	register int i;

	for (i = 0; i < 64; i++)
		f[i] = 0x6000 + n * 64 + i;
	if (n > 0)
		deep(n - 1);
	else {
		a.s = (unsigned)f;
		a.top = (unsigned)sbrk(0);
		write(pp[1], (char *)&a, sizeof a);
		kill(getpid(), SIGQUIT);
	}
	return f[n];
}

child()
{
	register int i;
	int *h;

	chdir("/tmp");
	h = (int *)sbrk(3000);
	for (i = 0; i < 64; i++) {
		dat[i] = 0x1000 + i;
		bs[i] = 0x2000 + i;
		h[i] = 0x3000 + i;
	}
	a.d = (unsigned)dat;
	a.b = (unsigned)bs;
	a.h = (unsigned)h;
	deep(10);
	exit(0);
}

/* 64 words at file offset off are base, base+1, ... */
words(fd, off, base)
int fd, base;
long off;
{
	int w[64];
	register int i;

	lseek(fd, off, 0);
	if (read(fd, (char *)w, sizeof w) != sizeof w)
		return 1;
	for (i = 0; i < 64; i++)
		if (w[i] != base + i)
			return 1;
	return 0;
}

main()
{
	struct stat sb;
	char u[1024];
	int fd, st, i, found, pid;
	long dsize, stk;

	unlink("/tmp/core");
	pipe(pp);
	if ((pid = fork()) == 0)
		child();
	read(pp[0], (char *)&a, sizeof a);
	wait(&st);
	say("status", st != (SIGQUIT | 0200));
	fd = open("/tmp/core", 0);
	say("exists", fd < 0 || stat("/tmp/core", &sb));
	dsize = (long)((a.top + 255) & ~255);
	stk = sb.st_size - 1024L - dsize;
	say("size", stk <= 0 || (stk & 255) != 0 || stk >= 8192L);
	say("u_read", read(fd, u, 1024) != 1024);
	found = 0;
	for (i = 0; i < 1024 - 6; i++)
		if (strncmp(u + i, "kcore", 6) == 0)
			found = 1;
	say("u_name", !found);
	say("data", words(fd, 1024L + a.d, 0x1000));
	say("bss", words(fd, 1024L + a.b, 0x2000));
	say("heap", words(fd, 1024L + a.h, 0x3000));
	say("stack", words(fd, sb.st_size - (65536L - (long)a.s), 0x6000));
	close(fd);
	unlink("/tmp/core");
	say("end", 0);
	exit(0);
}
