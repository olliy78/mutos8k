/* plan 72: break, sbrk, stack growth and the memory limits.  "p_mem w" writes into the text segment. */
#include <stdio.h>
extern int errno;
char *sbrk();
extern end;

deep(n)
{
	char pad[512];
	int i;

	pad[0] = n;
	pad[511] = n;
	if (n == 0)
		return(0);
	i = deep(n - 1);
	return(i + (pad[0] == (char)n) + (pad[511] == (char)n) - 1);
}

status()
{
	int s;

	wait(&s);
	printf(" st %o\n", s);
	fflush(stdout);
}

main(argc, argv)
char **argv;
{
	char *a, *p;
	unsigned i, n;
	int r;

	if (argc > 1) {
		p = (char *)main;
		*p = 0;
		printf("written\n");
		exit(0);
	}
	printf("zero %d\n", end == 0);
	a = sbrk(0);
	p = sbrk(1000);
	printf("sbrk %d", p == a);
	p = sbrk(0);
	printf(" %u\n", p - a);
	for (i = 0; i < 1000; i++)
		if (a[i])
			break;
		else
			a[i] = 1;
	printf("cleared %u\n", i);
	sbrk(-1000);
	sbrk(1000);
	printf("again %d %d\n", a[0], a[999]);
	n = 0;
	while (sbrk(256) != (char *)-1)
		n++;
	printf("pages %u e%d\n", n, errno);
	sbrk(-(int)(n * 256));
	r = brk(0xfff0);
	printf("brk %d e%d\n", r, errno);
	printf("deep %d\n", deep(20));
	printf("deeper %d\n", deep(60));
	fflush(stdout);
	if (fork() == 0) {
		printf("%d", deep(200));
		exit(0);
	}
	status();
	if (fork() == 0) {
		p = (char *)0x5000;
		r = *p;
		exit(4);
	}
	status();
	if (fork() == 0) {
		execl("selfn", "selfn", "w", 0);
		exit(8);
	}
	status();
	unlink("core");
	exit(0);
}
