/* plan 72: times, ftime, chroot, ptrace, profil, environment of the process calls */
#include <stdio.h>
extern int errno;

struct { long u, s, cu, cs; } tm;
struct { long time; unsigned millitm; int timezone, dstflag; } tb;
int cell = 1111;
int prof[256];

busy()
{
	long i;

	for (i = 0; i < 300000L; i++)
		;
}

main()
{
	int i, n, s, pid, r;
	long t;

	ftime(&tb);
	time(&t);
	printf("ftime %d\n", tb.time > 400000000L && t - tb.time < 3 && tb.millitm < 1000);
	busy();
	times(&tm);
	printf("times %d %d\n", tm.u > 0, tm.cu == 0);
	fflush(stdout);
	if (fork() == 0) {
		busy();
		exit(0);
	}
	wait(&s);
	times(&tm);
	printf("child times %d\n", tm.cu > 0);
	for (i = 0; i < 256; i++)
		prof[i] = 0;
	profil(prof, sizeof prof, 0, 0177777);
	busy();
	busy();
	profil(prof, 0, 0, 0);
	for (i = n = 0; i < 256; i++)
		n |= prof[i];
	printf("profil %d\n", n != 0);
	fflush(stdout);

	signal(2, 0);
	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		kill(getpid(), 2);
		printf("child sees %d\n", cell);
		exit(5);
	}
	r = wait(&s);
	printf("stopped %d %o\n", r == pid, s);
	printf("peek %d\n", ptrace(2, pid, &cell, 0));
	ptrace(5, pid, &cell, 2222);
	printf("peek %d\n", ptrace(2, pid, &cell, 0));
	fflush(stdout);
	ptrace(7, pid, 1, 0);
	r = wait(&s);
	printf("end %d %o cell %d\n", r == pid, s, cell);
	printf("ptrace bad %d", ptrace(2, 30000, &cell, 0));
	printf(" e%d\n", errno);
	fflush(stdout);

	mknod("cr", 040755, 0);
	link("cr", "cr/.");
	link(".", "cr/..");
	close(creat("cr/inside", 0644));
	if (fork() == 0) {
		r = chroot("cr");
		printf("chroot %d %d %d %d\n", r, open("/inside", 0) >= 0, open("/p/misc", 0), open("/../inside", 0) >= 0);
		exit(0);
	}
	wait(&s);
	unlink("cr/inside");
	unlink("cr/.");
	unlink("cr/..");
	unlink("cr");
	exit(0);
}
