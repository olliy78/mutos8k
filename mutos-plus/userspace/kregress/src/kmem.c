/* kmem.c -- Plan 60 R2, group MEM: bss and heap (sbrk / brk / malloc) with pattern checks, stack depth, fresh memory is zero.
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/kmem.  The MUTOS kernel gives every process a fixed segment (exec clears 0x100 clicks, sbreak() only sets
 * the data size and clears new clicks; there is no limit check, grow() for the stack is a stub).  This program therefore
 * stays far below the segment size.  F5 (heap running into the stack) is deliberately NOT tested here (no crash test
 * in the basic scope, plan 60 section 3).
 */
#include <stdio.h>

extern int errno;
extern char end;
char tab[20000];	/* bss: must arrive zeroed (exec clears the segment) */

ok(n)
char *n;
{
	printf("%s: ok\n", n);
	fflush(stdout);
}

chk(n, got, want)
char *n;
int got, want;
{
	if (got == want)
		ok(n);
	else {
		printf("%s: FAIL got=%d want=%d\n", n, got, want);
		fflush(stdout);
	}
}

/* fill / verify a region with the pattern (i + seed) & 0377; verify returns the number of wrong bytes */
fill(p, n, seed)
char *p;
int n, seed;
{
	int i;

	for (i = 0; i < n; i++)
		p[i] = i + seed;
}

verify(p, n, seed)
char *p;
int n, seed;
{
	int i, bad;

	bad = 0;
	for (i = 0; i < n; i++)
		if ((p[i] & 0377) != ((i + seed) & 0377))
			bad++;
	return bad;
}

zeros(p, n)
char *p;
int n;
{
	int i, bad;

	bad = 0;
	for (i = 0; i < n; i++)
		if (p[i])
			bad++;
	return bad;
}

/* recursion with a 64 byte frame that is checked on the way back: depth levels use about depth * 70 bytes of stack */
deep(d)
int d;
{
	char f[64];
	int r, i;

	for (i = 0; i < 64; i++)
		f[i] = d + i;
	r = d > 0 ? deep(d - 1) : 0;
	for (i = 0; i < 64; i++)
		if (f[i] != (char)(d + i))
			r++;
	return r;
}

main(argc, argv)
int argc;
char **argv;
{
	char *a, *b, *c, *blk[20];
	int rc, i, pid, st, k;

	/* bss of 20000 bytes arrives zeroed, can be written and read back */
	chk("bss_zero", zeros(tab, sizeof tab), 0);
	fill(tab, sizeof tab, 5);
	chk("bss_pattern", verify(tab, sizeof tab, 5), 0);

	/* the break starts at or above the end of bss */
	a = sbrk(0);
	chk("sbrk_start", a >= &end, 1);

	/* grow by 4096 twice: sbrk returns the old break, the new memory is writable; both blocks keep their patterns */
	a = sbrk(4096);
	b = sbrk(4096);
	chk("sbrk_contiguous", b == a + 4096, 1);
	chk("sbrk_new_zero", zeros(a, 8192), 0);
	fill(a, 4096, 17);
	fill(b, 4096, 91);
	chk("sbrk_pattern", verify(a, 4096, 17) + verify(b, 4096, 91), 0);
	chk("sbrk_break", sbrk(0) == a + 8192, 1);

	/* shrink by 4096: sbrk returns the old break, the first block is untouched */
	c = sbrk(-4096);
	chk("sbrk_shrink_ret", c == a + 8192, 1);
	chk("sbrk_shrink_break", sbrk(0) == a + 4096, 1);
	chk("sbrk_shrink_keep", verify(a, 4096, 17), 0);

	/* grow again: the kernel clears the new clicks (sys1.c sbreak: clearseg per click, click = 256 bytes, 0x100 clicks
	   make the 64 KB segment), so everything from the next click boundary on is zero, not the old pattern.  The bytes
	   between the old break and that boundary are not cleared (measured: 14 stale bytes on the original kernel). */
	b = sbrk(4096);
	c = (char *)(((unsigned)b + 255) & ~255);
	chk("sbrk_regrow_zero", zeros(c, b + 4096 - c), 0);

	/* brk(): absolute break; brk(a + 100) then sbrk(0) says a + 100 */
	rc = brk(a + 100);
	chk("brk_rc", rc, 0);
	chk("brk_break", sbrk(0) == a + 100, 1);
	brk(a + 4096);

	/* malloc: 20 blocks of 200 bytes with own patterns; free every second one, allocate 10 more, all verify;
	   calloc returns zeroed memory */
	for (i = 0; i < 20; i++) {
		blk[i] = malloc(200);
		if (blk[i] == 0)
			break;
		fill(blk[i], 200, i * 11);
	}
	chk("malloc_20", i, 20);
	k = 0;
	for (i = 0; i < 20; i += 2)
		free(blk[i]);
	for (i = 0; i < 20; i += 2) {
		blk[i] = malloc(150);
		if (blk[i] == 0)
			break;
		fill(blk[i], 150, i * 11 + 3);
	}
	chk("malloc_reuse", i, 20);
	for (i = 0; i < 20; i++)
		k += verify(blk[i], i % 2 ? 200 : 150, i * 11 + (i % 2 ? 0 : 3));
	chk("malloc_pattern", k, 0);
	c = calloc(50, 4);
	chk("calloc_zero", c != 0 && zeros(c, 200) == 0, 1);

	/* stack: 200 levels of a 64 byte frame (about 14 KB of stack) in a child (a fault would show as a signal status
	   instead of stopping this program); the frames are verified on the way back */
	pid = fork();
	if (pid == 0)
		exit(deep(200) == 0 ? 0 : 1);
	wait(&st);
	chk("stack_deep", st, 0);

	/* the child of a fork has its own memory: a change after fork is not seen by the other side */
	tab[0] = 1;
	pid = fork();
	if (pid == 0) {
		tab[0] = 2;
		exit(0);
	}
	wait(&st);
	chk("fork_copy", tab[0], 1);

	/* last line: shows that the program ran to its end (a crash or hang leaves it out) */
	ok("end");
	exit(0);
}
