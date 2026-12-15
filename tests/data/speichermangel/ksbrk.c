/* ksbrk.c -- plan 53 B2a step 2: libc sbrk against the 16-bit wrap-around of break + increment.
 *
 * Linked together with userspace/libc/sbrk.s (that object comes first, so the libc member is not pulled).
 * Every case runs in its own child (the unfixed sbrk lets the kernel see a small break and may wreck the child);
 * a child that prints nothing shows up as a missing line.  One line per case, "name: result".
 * Run as /mnt/ksbrk.
 */
#include <stdio.h>
#include <signal.h>

extern int errno;
extern char *sbrk();

/* run f in a child; the child prints its own line */
run(f)
int (*f)();
{
	int pid, st;

	fflush(stdout);
	pid = fork();
	if (pid == 0) {
		alarm(20);
		(*f)();
		fflush(stdout);
		_exit(0);
	}
	if (pid == -1)
		return;
	wait(&st);
}

/* ordinary growing and shrinking keep working: the old break comes back, the new one is old + incr */
plain()
{
	char *a, *b, *c;

	a = sbrk(0);
	b = sbrk(4096);
	c = sbrk(0);
	if (b != a || c != a + 4096) {
		printf("plain: FAIL grow\n");
		return;
	}
	b = sbrk(-4096);
	if (b != c || sbrk(0) != a) {
		printf("plain: FAIL shrink\n");
		return;
	}
	printf("plain: ok\n");
}

/* move the break above 8000H, then ask for more than is left below 10000H */
wrapup()
{
	char *p, *q, *b;
	unsigned room;

	p = sbrk(0);
	room = 0x9000 - (unsigned)p;
	if (sbrk(room) == (char *)-1) {
		printf("wrap_up: FAIL set-up\n");
		return;
	}
	b = sbrk(0);
	q = sbrk(0x7800);		/* 9000H + 7800H = 10800H: wraps to 0800H */
	if (q == (char *)-1)
		printf("wrap_up: -1 errno=%d break_%s\n", errno, sbrk(0) == b ? "unchanged" : "CHANGED");
	else
		printf("wrap_up: returned %u, break now %u (was %u)\n", (unsigned)q, (unsigned)sbrk(0), (unsigned)b);
}

/* a negative increment that would take the break below 0 */
wrapdown()
{
	char *b, *q;

	b = sbrk(0);
	q = sbrk(-0x7000);		/* the break is below 7000H here: 0 > break - 7000H wraps up to a high address */
	if (q == (char *)-1)
		printf("wrap_down: -1 errno=%d break_%s\n", errno, sbrk(0) == b ? "unchanged" : "CHANGED");
	else
		printf("wrap_down: returned %u, break now %u (was %u)\n", (unsigned)q, (unsigned)sbrk(0), (unsigned)b);
}

main()
{
	run(plain);
	run(wrapup);
	run(wrapdown);
	printf("done\n");
	return 0;
}
