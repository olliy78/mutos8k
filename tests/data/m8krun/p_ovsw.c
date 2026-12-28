/* plan 72: the overlay system call in a program without overlays (EM1024: SIGSEG) */
#include <stdio.h>

main()
{
	int s;

	if (fork() == 0) {
		ovsw(5);
		exit(3);
	}
	wait(&s);
	printf("st %o\n", s);
	unlink("core");
	exit(0);
}
