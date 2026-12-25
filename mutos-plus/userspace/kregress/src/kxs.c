/* kxs.c -- the small program of kargs.c: checks that its own memory is fresh, then execs kargs with the next hop.
 * Exit 0 = fresh and last hop. */
char bs[400];
int dat[4] = { 1234 };

main(argc, argv)
int argc;
char **argv;
{
	register int i;
	char n[2];

	for (i = 0; i < sizeof bs; i++)
		if (bs[i])
			exit(7);
	if (dat[0] != 1234 || dat[1] != 0)
		exit(7);
	if (argc < 2 || argv[1][0] == '0')
		exit(0);
	for (i = 0; i < sizeof bs; i++)
		bs[i] = 3;
	dat[1] = 5;
	n[0] = argv[1][0] - 1;
	n[1] = 0;
	execl("/mnt/kargs", "kargs", "c", n, (char *)0);
	exit(8);
}
