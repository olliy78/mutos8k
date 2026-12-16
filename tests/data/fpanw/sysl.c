/* Plan 64 U4: a workload without floating point (system calls + integer loop), for the cost of the emulator hook on programs that never use it */
main(argc, argv)
char **argv;
{
	int i, n, s;

	n = atoi(argv[1]);
	s = 0;
	for (i = 0; i < n; i++)
		s += getpid() + (i & 7);
	exit(s == 0);
}
