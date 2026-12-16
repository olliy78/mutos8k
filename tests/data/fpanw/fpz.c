/* Plan 64 U4: several floating point programs at once, fork and exec.
   `fpz run K`  computes s = sum over i=1..NIT of i * y / (i + K) (y = 1.0 + K/8, built from ints), prints the 4 words of s.
   `fpz main`   forks NK children, each exec()s `fpz run K`; all run at the same time (time sliced by the kernel); the parent also computes its own sum
                while it waits; output: one line per child, in completion order sorted by K at the end of the line, and the parent's sum. */
#include <stdio.h>
#define NIT 1500
#define NK 3

union dw {
	double d;
	int w[4];
};

double sum(k)
{
	double s, y;
	int i;

	y = 1 + k / 8;
	y = y + (k % 8) / 8.0;
	s = 0;
	for (i = 1; i <= NIT; i++)
		s = s + i * y / (i + k);
	return s;
}

main(argc, argv)
char **argv;
{
	union dw u;
	int k, p, st, pid[NK];

	if (argc > 2 && argv[1][0] == 'r') {
		u.d = sum(atoi(argv[2]));
		printf("run %d %04x %04x %04x %04x\n", atoi(argv[2]), u.w[0], u.w[1], u.w[2], u.w[3]);
		exit(0);
	}
	for (k = 1; k <= NK; k++) {
		fflush(stdout);
		if ((pid[k-1] = fork()) == 0) {
			execl("/mnt/fpz", "fpz", "run", k == 1 ? "1" : k == 2 ? "2" : "3", 0);
			exit(9);
		}
	}
	u.d = sum(0);
	printf("parent 0 %04x %04x %04x %04x\n", u.w[0], u.w[1], u.w[2], u.w[3]);
	fflush(stdout);
	while ((p = wait(&st)) != -1)
		if (st)
			printf("child %d status %x\n", p, st);
	exit(0);
}
