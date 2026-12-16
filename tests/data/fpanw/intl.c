/* Plan 64 U4: an integer loop (no floating point at all), for the cost of the emulator hook */
main(argc, argv)
char **argv;
{
	long s;
	int i, n;

	n = atoi(argv[1]);
	s = 0;
	for (i = 0; i < n; i++)
		s += i * 3 + (i >> 2);
	exit(s == 0);
}
