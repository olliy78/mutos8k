/* Plan 64 U4: floating point registers across a real swap.  n children (12 KB of data each, so that the memory does not hold them all) load f0..f7 with a
   pattern of their own (ldf, fsw1.s), block in read() on a pipe, and are released one by one after the parent has listed them with ps/pstat (processes
   that are swapped out have no `*` behind the state).  Each child then stores f0..f7 (stf) and compares them with its pattern.
   Output: "children N good G bad B".  Between ldf and stf only csv/cret and the read stub run: none of them touches a floating point register, so a
   difference can only come from the kernel (swap out/in, process switch, u area). */
#ifdef NOFP
#define ldf(x) 0
#define stf(x) 0
#endif
char feld[12288];
int kind[16];
int n, gut, schlecht;
int fd[2];
int src[32], dst[32];

zaehle(p, st)
{
	int i;

	for (i = 0; i < n; i++)
		if (kind[i] == p)
			if (st == 0)
				gut++;
			else
				schlecht++;
}

rufe(prog, arg, aus)
char *prog, *arg, *aus;
{
	int p, q, st;

	if ((p = fork()) == 0) {
		close(1);
		creat(aus, 0644);
		execl(prog, prog, arg, 0);
		exit(9);
	}
	while ((q = wait(&st)) != p && q != -1)
		zaehle(q, st);
}

main(argc, argv)
char **argv;
{
	int i, j, p, st;
	char c;

	n = atoi(argv[1]);
	pipe(fd);
	for (i = 0; i < n; i++) {
		if ((kind[i] = fork()) == 0) {
			for (j = 0; j < sizeof feld; j++)
				feld[j] = i * 7 + j + (j >> 8);
			for (j = 0; j < 32; j++)
				src[j] = (i + 1) * 0x0101 + j * 0x1111;
			for (j = 0; j < 8; j++)
				src[4*j] = 0x3FF0 + j + i;		/* sane exponents; the rest of the words is the pattern */
			ldf(src);
			close(fd[1]);
			read(fd[0], &c, 1);
			stf(dst);
			for (j = 0; j < 32; j++)
				if (dst[j] != src[j])
					exit(1);
			for (j = 0; j < sizeof feld; j++)
				if (feld[j] != (char)(i * 7 + j + (j >> 8)))
					exit(2);
			exit(0);
		}
		if (kind[i] < 0)
			printf("fork %d failed\n", i);
	}
	rufe("/mnt/ps", 0, "/tmp/psl");
	rufe("/mnt/pstat", "-p", "/tmp/pstl");
	for (i = 0; i < n; i++)
		write(fd[1], "x", 1);
	while ((p = wait(&st)) != -1)
		zaehle(p, st);
	printf("children %d good %d bad %d\n", n, gut, schlecht);
}
