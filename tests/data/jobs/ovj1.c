/* ovj1.c -- overlay 1: the code that is interrupted; it must be mapped again after every handler of overlay 2 */
extern int errno;
extern int ntstp, ncont;
int	(*signal())();
int	htstp(), hcont();
long	sigblock();

o1wert(x)
{
	return(x + 1000);
}

ov1()
{
	int pid, s, r;

	if ((pid = fork()) == 0) {
		signal(19, hcont);
		kill(getpid(), 17);		/* stop, later continued with a handler */
		printf("kind weiter %d cont %d\n", o1wert(1), ncont);
		signal(18, htstp);
		kill(getpid(), 18);		/* caught: no stop */
		printf("kind tstp %d %d\n", o1wert(2), ntstp);
		exit(0);
	}
	do {
		errno = 0;
		r = wait3(&s, 2);
	} while (r < 0 && errno == 4);
	printf("stop %d %d wert %d\n", r == pid, s, o1wert(3));
	kill(pid, 19);
	do {
		errno = 0;
		r = wait3(&s, 0);
	} while (r < 0 && errno == 4);
	printf("ende %d %d wert %d\n", r == pid, s, o1wert(4));
	/* J3: the frame of sigpause() carries the mask, the overlay comes back all the same */
	if ((pid = fork()) == 0) {
		signal(19, hcont);
		sigblock(1L << 18);
		kill(getpid(), 19);
		r = sigpause(0L);
		printf("pause %d %d %d\n", r, o1wert(5), ncont);
		exit(0);
	}
	while (wait(&s) != pid)
		;
}
