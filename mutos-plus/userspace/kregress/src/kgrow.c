/* kgrow.c -- plan 68 safety net: heap grow/shrink/grow and deep recursion, each together with fork: sizes, contents and
 * zeroed new memory are the same in parent and child and stay separate.  A chain of CHAIN processes with a large stack
 * makes the EM256 kernel swap.  One line per check: "name: ok" | "name: FAIL n=<...>".
 */
#define STEPS	6
#define CHAIN	3
#define DEPTH	200

extern char *sbrk();

int size[STEPS] = { 3000, 20000, -15000, 9001, -8000, 24000 };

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

/* the byte at offset i of the heap */
pat(i)
unsigned i;
{
	return (char)(i * 5 + (i >> 8) + 1);
}

wrong(p, n)
char *p;
unsigned n;
{
	register unsigned i;

	for (i = 0; i < n; i++)
		if (p[i] != (char)pat(i))
			return 1;
	return 0;
}

/* wait for one child -> 0 when it exited with 0 */
ok1()
{
	int st;

	if (wait(&st) == -1)
		return 1;
	return st != 0;
}

heap()
{
	char *base, *top;
	register unsigned i, n;
	int k, bgrow, bzero, bkeep, bfork, bpar, pid;

	base = sbrk(0);
	n = 0;
	bgrow = bzero = bkeep = bfork = bpar = 0;
	for (k = 0; k < STEPS; k++) {
		top = sbrk(size[k]);
		if (top != base + n || sbrk(0) != base + n + size[k]) {
			bgrow++;
			break;
		}
		if (size[k] > 0) {
			/* new memory is zero from the next click on (the rest of the old last click keeps its bytes) */
			for (i = (char *)(((unsigned)top + 255) & ~255) - base; i < n + size[k]; i++)
				if (base[i]) {
					bzero++;
					break;
				}
		}
		i = n;
		n += size[k];
		if (size[k] > 0)
			for (; i < n; i++)
				base[i] = pat(i);
		bkeep += wrong(base, n);
		if ((pid = fork()) == 0) {
			if (sbrk(0) != base + n || wrong(base, n))
				exit(1);
			for (i = 0; i < n; i++)
				base[i] = 0;
			sbrk(1000);
			exit(0);
		}
		bfork += pid == -1 || ok1();
		bpar += sbrk(0) != base + n || wrong(base, n);
	}
	say("brk_size", bgrow);
	say("brk_zero", bzero);
	say("brk_keep", bkeep);
	say("brk_child", bfork);
	say("brk_parent", bpar);
	brk(base);		/* small again: the swap space of a floppy is 244 blocks */
}

/* 0 = all frames right; at the bottom: fork the next link of the chain */
down(d, gen)
int d, gen;
{
	int f[24];
	register int j;
	int r, pid;

	for (j = 0; j < 24; j++)
		f[j] = gen * 4001 + d * 37 + j;
	if (d > 0)
		r = down(d - 1, gen);
	else if (gen < CHAIN) {
		if ((pid = fork()) == 0) {
			/* the child has the parent's frames: it unwinds them too, then goes down again from here */
			return 100;
		}
		sleep(1);
		r = pid == -1 || ok1();
	} else {
		sleep(3);
		r = 0;
	}
	for (j = 0; j < 24; j++)
		if (f[j] != gen * 4001 + d * 37 + j)
			return r == 100 ? 101 : 1;
	return r;
}

chain()
{
	int gen, r;

	for (gen = 0;; gen++) {
		r = down(DEPTH, gen);
		if (r != 100)
			break;
		/* a child, unwound: it checked the inherited frames; now its own recursion with its own pattern */
	}
	if (gen > 0)
		exit(r != 0);
	say("stack_fork", r);
}

main()
{
	heap();
	chain();
	say("end", 0);
	exit(0);
}
