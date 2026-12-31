#include <stdio.h>
/* kfair.c -- plan 71 S1: processes of equal priority that only compute all get their share of the processor.
 * V7 puts a runnable process at the front of runq, and swtch() took the first one of the best priority: a process that
 * has computed for one second is back at the best priority about six seconds later and then stands in front of those that
 * wait since the start, so with more computing processes than that the ones at the back never ran.
 * The children compute until the same moment and report how many rounds they made; one with less than a quarter of the
 * average starved (all of them get a first moment when they wake up from the pipe, so "ran at all" shows nothing).
 * One line per check: "name: ok" | "name: FAIL n=<number of children>".
 */
#define KIDS	8		/* an EM256 kernel cannot hold ten */
#define SECS	45

long time();

say(s, n)
char *s;
int n;
{
	if (n == 0)
		printf("%s: ok\n", s);
	else
		printf("%s: FAIL n=%d\n", s, n);
}

main()
{
	int go[2], res[2], st, i, pid, kids, starved, bad;
	register int n;
	long end, ends[KIDS], r, sum, all[KIDS];

	pipe(go);
	pipe(res);
	for (i = 0; i < KIDS; i++) {
		if ((pid = fork()) == 0) {
			close(go[1]);
			close(res[0]);
			if (read(go[0], (char *)&end, sizeof end) != sizeof end)
				exit(3);
			for (r = 0; time((long *)0) < end; r++)
				for (n = 0; n < 5000; n++)
					;
			write(res[1], (char *)&r, sizeof r);
			exit(0);
		}
		if (pid == -1)
			break;
	}
	kids = i;
	close(go[0]);
	close(res[1]);
	/* all start together, when the last one is there: with little memory the forks alone take longer than SECS */
	time(&end);
	end += SECS;
	for (i = 0; i < KIDS; i++)
		ends[i] = end;
	write(go[1], (char *)ends, sizeof ends);
	close(go[1]);
	bad = 0;
	sum = 0;
	for (n = 0; n < KIDS && read(res[0], (char *)&all[n], sizeof r) == sizeof r; n++)
		sum += all[n];
	while (wait(&st) != -1)
		if (st != 0)
			bad++;
	starved = 0;
	for (i = 0; i < n; i++) {
		fprintf(stderr, "%ld\n", all[i]);
		if (all[i] * 4 * n < sum)
			starved++;
	}
	say("kids", KIDS - kids);
	say("reports", kids - n);
	say("fair", starved);
	say("status", bad);
	say("end", 0);
	exit(0);
}
