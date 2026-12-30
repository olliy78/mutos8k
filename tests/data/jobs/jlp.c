/* jlp.c -- plan 69 (tests/test_plus_d_jobs.py): close of the line printer while signals that are ignored arrive.
 * jlp opens /dev/lp (5,0), prints ZEILEN lines and closes it; a child sends SIGINT all the time. */

#include <stdio.h>

extern int errno;
int	(*signal())();

#define	SIGINT	2
#define	SIGKILL	9
#define	ZEILEN	20

main()
{
	int fd, pid, i, me, n;
	char z[64];

	signal(SIGINT, 1);
	me = getpid();
	/* the child sends from the start: fork() takes longer than the last pieces need on the line */
	if ((pid = fork()) == 0) {
		for (;;) {
			kill(me, SIGINT);
			for (i = 0; i < 1000; i++)
				;
		}
	}
	if ((fd = open("/dev/lp", 1)) < 0) {
		printf("open %d\n", errno);
		exit(1);
	}
	for (i = 0; i < ZEILEN; i++) {
		sprintf(z, "zeile %d abcdefghijklmnopqrstuvwxyz\n", i);
		n = strlen(z);
		if (write(fd, z, n) != n)
			printf("write %d\n", errno);
	}
	close(fd);
	kill(pid, SIGKILL);
	printf("LPZU\n");
	exit(0);
}
