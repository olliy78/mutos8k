/* kbrk.c -- Plan 53 B1b (fault F5): does the kernel stop the heap before it runs into the stack?
 *
 * MUTOS has no memory management hardware: a process is one 64 KB segment, the stack grows down from the top, the
 * break grows up.  The original sbreak() accepts every break and clears the added clicks -- also those holding the
 * live stack.  mutos-plus refuses a break above (user SP - 512) with ENOMEM.
 *
 * One output line per case, "name: <outcome>":
 *   accepted   the kernel accepted the break, the process stayed intact
 *   ENOMEM     the kernel refused it (errno 12); break, data and stack are unchanged
 *   destroyed  the child did not come back (crash, or hang ended by the alarm): the stack was overwritten
 * The outcomes differ between the original and the mutos-plus kernel, so the expected output is per reference.
 * Every dangerous case runs in a child; "into" and "full" destroy that child on the original kernel.
 * Run as /mnt/kbrk.
 */
#include <stdio.h>
#include <signal.h>

extern int errno;
extern char *sbrk();
extern char *malloc();

int ran;	/* a child that restarts at address 0 (cleared stack) must not run the tests again */

/* exit codes of the children: unusual values, a child running wild on a cleared stack must not produce one by chance */
#define ACC	0x61
#define NOMEM	0x62
#define BADERR	0x63
#define BADDATA	0x64

onalrm()
{
}

/* run f in a child; -> its exit code, or 0 when it died or had to be killed */
run(f)
int (*f)();
{
	int pid, st, w;

	fflush(stdout);
	pid = fork();
	if (pid == 0) {
		ran = 1;
		chdir("/tmp");		/* a core of a destroyed child goes here */
		_exit((*f)());
	}
	if (pid == -1)
		return 0;
	signal(SIGALRM, onalrm);
	alarm(20);
	w = wait(&st);
	alarm(0);
	if (w != pid) {
		kill(pid, SIGKILL);
		wait(&st);
		return 0;
	}
	unlink("/tmp/core");
	if ((st & 0377) != 0)
		return 0;
	return st >> 8;
}

out(n, c)
char *n;
int c;
{
	char *w;

	if (c == ACC)
		w = "accepted";
	else if (c == NOMEM)
		w = "ENOMEM";
	else if (c == BADERR)
		w = "FAIL wrong errno";
	else if (c == BADDATA)
		w = "FAIL data";
	else
		w = "destroyed";
	printf("%s: %s\n", n, w);
	fflush(stdout);
}

fill(p, n)
char *p;
int n;
{
	int i;

	for (i = 0; i < n; i++)
		p[i] = i + 3;
}

bad(p, n)
char *p;
int n;
{
	int i, k;

	k = 0;
	for (i = 0; i < n; i++)
		if ((p[i] & 0377) != ((i + 3) & 0377))
			k++;
	return k;
}

/* legitimate, close to the limit: the break ends 768 bytes below a local variable (more than 512 below SP) */
near()
{
	char c;
	char *old, *new;

	old = sbrk(0);
	new = &c - 768;
	if (brk(new) == -1)
		return errno == 12 ? NOMEM : BADERR;
	fill(old, new - old);
	if (bad(old, new - old) || sbrk(0) != new)
		return BADDATA;
	return ACC;
}

/* the break ends inside the guard zone: below the live stack, but less than 512 bytes below SP (the original kernel
   clears up to the next click, at most 255 bytes above the break, so the stack in use stays untouched there) */
zone()
{
	char c;
	char *old, *p;

	old = sbrk(0);
	if (brk(&c - 384) == -1) {
		if (errno != 12)
			return BADERR;
		/* after ENOMEM the process is intact: same break, the heap still works */
		if (sbrk(0) != old)
			return BADDATA;
		p = malloc(200);
		if (p == 0)
			return BADDATA;
		fill(p, 200);
		if (bad(p, 200) || sbrk(512) == (char *)-1)
			return BADDATA;
		return NOMEM;
	}
	return ACC;
}

into2(mark)
char *mark;
{
	if (brk(mark + 1024) == -1) {
		if (errno != 12)
			return BADERR;
		return bad(mark, 2048) ? BADDATA : NOMEM;
	}
	return bad(mark, 2048) ? BADDATA : ACC;
}

/* the break ends inside a live stack frame: the original kernel clears the stack */
into()
{
	char mark[2048];

	fill(mark, sizeof mark);
	return into2(mark);
}

/* address above 0xFF00: the click count of the original wraps to 0 and sets the data size to 0 */
wrap()
{
	if (brk((char *)0xFF80) == -1)
		return errno == 12 ? NOMEM : BADERR;
	return ACC;
}

deep(old)
char *old;
{
	char big[2048];

	big[0] = 1;	/* SP is now below the break */
	if (sbrk(-1024) == (char *)-1 || brk(old) == -1)
		return BADERR;
	return big[0] == 1 ? ACC : BADDATA;
}

/* shrinking is accepted even when the stack has meanwhile grown below the break */
shrink()
{
	char c;
	char *old;

	old = sbrk(0);
	if (brk(&c - 1536) == -1)
		return BADERR;
	return deep(old);
}

/* take heap in 1 KB steps (as c1 and c2 do) until the kernel says no, with 4 KB of stack in use */
full()
{
	char pad[4096];
	int r;

	fill(pad, sizeof pad);
	r = full2();
	if (r == NOMEM && bad(pad, sizeof pad))
		return BADDATA;
	return r;
}

full2()
{
	char *p, *first;
	int n;

	first = sbrk(0);
	for (n = 0; n < 64; n++) {
		p = sbrk(1024);
		if (p == (char *)-1) {
			if (errno != 12)
				return BADERR;
			return n == 0 || bad(first, 1024) ? BADDATA : NOMEM;
		}
		fill(p, 1024);
	}
	return ACC;
}

/* another process after all that */
other()
{
	char *p;

	p = sbrk(4096);
	if (p == (char *)-1)
		return BADERR;
	fill(p, 4096);
	return bad(p, 4096) ? BADDATA : ACC;
}

main()
{
	if (ran)
		_exit(9);
	out("near", run(near));
	out("zone", run(zone));
	out("into", run(into));
	out("wrap", run(wrap));
	out("shrink", run(shrink));
	out("full", run(full));
	out("other", run(other));
	printf("end: ok\n");
	exit(0);
}
