/* plan 72: signals: handlers and return, reset to default, interrupted calls, alarm, pause, kill */
#include <stdio.h>
extern int errno;
int env[40];		/* jmp_buf */
int hits, last, depth;

catch(n)
{
	hits++;
	last = n;
}

deep(n)
{
	hits++;
	last = n;
	signal(n, deep);
	if (++depth < 3)
		kill(getpid(), n);
}

jump(n)
{
	longjmp(env, n);
}

status()
{
	int s;

	if (wait(&s) < 0)
		printf(" wait e%d\n", errno);
	else
		printf(" st %o\n", s);
	fflush(stdout);
}

main()
{
	int i, p[2], pid, r;
	register int a, b;
	long v;
	char c;

	signal(2, catch);
	a = 1234;
	b = 4321;
	v = 100000L;
	r = kill(getpid(), 2);
	printf("self %d hits %d last %d regs %d %d %ld\n", r, hits, last, a, b, v * 3);
	r = (int)signal(2, catch);
	printf("after: %d\n", r);
	signal(15, deep);
	kill(getpid(), 15);
	printf("nested hits %d depth %d\n", hits, depth);
	fflush(stdout);
	if (fork() == 0) {
		signal(2, catch);
		kill(getpid(), 2);
		kill(getpid(), 2);
		exit(9);
	}
	status();
	if (fork() == 0) {
		signal(1, 1);
		kill(getpid(), 1);
		exit(5);
	}
	status();
	if (fork() == 0) {
		kill(getpid(), 9);
		exit(5);
	}
	status();
	if (fork() == 0) {
		signal(9, catch);
		printf("sig9 e%d;", errno);
		fflush(stdout);
		kill(getpid(), 3);
		exit(5);
	}
	status();
	unlink("core");
	printf("bad signal %d", signal(25, catch) == -1);
	printf(" e%d\n", errno);
	r = kill(30000, 2);
	printf("nobody %d e%d\n", r, errno);

	signal(14, catch);
	hits = 0;
	alarm(1);
	r = pause();
	printf("pause %d e%d hits %d last %d\n", r, errno, hits, last);
	printf("alarm %d", alarm(100));
	printf(" %d\n", alarm(0) > 90);
	pipe(p);
	signal(14, catch);
	alarm(1);
	errno = 0;
	r = read(p[0], &c, 1);
	printf("read %d e%d hits %d\n", r, errno, hits);
	signal(14, jump);
	if ((r = setjmp(env)) == 0) {
		alarm(1);
		for (;;)
			;
	}
	printf("jumped %d\n", r);
	fflush(stdout);

	/* parent and child */
	signal(16, catch);
	hits = 0;
	if ((pid = fork()) == 0) {
		while (!hits)
			sleep(1);
		exit(33);
	}
	kill(pid, 16);
	status();
	/* wait is interrupted */
	if ((pid = fork()) == 0) {
		sleep(2);
		exit(3);
	}
	signal(14, catch);
	alarm(1);
	r = wait(&i);
	printf("wait int %d e%d;", r, errno);
	status();
	exit(0);
}
