/* kargs.c -- plan 68 safety net: exec at the argument limit (NCARGS: 5119 bytes of argument and environment strings),
 * many empty strings, a sequence big -> small -> big programs with fresh memory each time, exec calls that fail and
 * leave the caller intact.  Needs /mnt/kxs (the small program).  One line per check.
 */
extern int errno;
extern char *sbrk();

#define TOTAL	5119
#define NMANY	400

char big[30000];		/* a large image: exec of it follows exec of the small one */
int dat[100] = { 4711 };
char *many[NMANY + 8];
char *env[] = { "E=1", 0 };
char *me = "/mnt/kargs";

pstr(s)
char *s;
{
	write(1, s, strlen(s));
}

say(n, b)
char *n;
int b;
{
	char z[8];
	register int i;

	pstr(n);
	if (b == 0) {
		pstr(": ok\n");
		return;
	}
	pstr(": FAIL n=");
	i = 7;
	z[i] = 0;
	do {
		z[--i] = '0' + b % 10;
		b /= 10;
	} while (b && i);
	pstr(z + i);
	pstr("\n");
}

status()
{
	int st;

	if (wait(&st) == -1)
		return 99;
	return (st & 0377) ? (st & 0377) : st >> 8;
}

fresh()
{
	register int i;

	for (i = 0; i < sizeof big; i++)
		if (big[i])
			return 0;
	if (dat[0] != 4711 || dat[1] != 0)
		return 0;
	return 1;
}

dirty()
{
	register int i;
	register char *p;

	for (i = 0; i < sizeof big; i++)
		big[i] = i + 1;
	dat[0] = dat[1] = -1;
	p = sbrk(8000);
	for (i = 0; i < 8000; i++)
		p[i] = 0125;
}

/* mode b: the big argument must arrive complete */
chkbig(s, len)
char *s;
int len;
{
	register int i;

	if (strlen(s) != len)
		return 2;
	for (i = 0; i < len; i++)
		if (s[i] != 'a' + i % 23)
			return 3;
	if (strcmp(getenv("E"), "1") != 0)
		return 4;
	return 0;
}

child(argc, argv)
int argc;
char **argv;
{
	register int i;
	char n[2];

	if (argv[1][0] == 'b')
		exit(chkbig(argv[2], TOTAL - 9));
	if (argv[1][0] == 'm') {
		if (argc != NMANY + 2)
			exit(2);
		for (i = 2; i < argc; i++)
			if (argv[i][0] != 0)
				exit(3);
		exit(0);
	}
	/* mode c <hops>: fresh memory, then the small program, which comes back here */
	if (!fresh())
		exit(5);
	if (argv[2][0] == '0')
		exit(0);
	dirty();
	n[0] = argv[2][0] - 1;
	n[1] = 0;
	execl("/mnt/kxs", "kxs", n, (char *)0);
	exit(6);
}

/* one big argument so that all strings together have `len + 9` bytes: "a" "b" big "E=1" */
tryx(len)
int len;
{
	char *av[4];
	register char *p;
	register int i;
	int pid;

	p = sbrk(len + 2);
	for (i = 0; i < len; i++)
		p[i] = 'a' + i % 23;
	p[len] = 0;
	av[0] = "a";
	av[1] = "b";
	av[2] = p;
	av[3] = 0;
	if ((pid = fork()) == 0) {
		execve(me, av, env);
		for (i = 0; i < len; i++)
			if (p[i] != 'a' + i % 23)
				exit(9);
		exit(60 + errno);
	}
	i = status();
	brk(p);
	return i;
}

/* write a file with the header words h[0..n-1], mode 755; exec it -> errno of the exec, 0 if the caller was damaged */
badhdr(h, n)
int *h, n;
{
	int fd, i;

	fd = creat("/tmp/kbadx", 0755);
	write(fd, (char *)h, n);
	close(fd);
	for (i = 0; i < sizeof big; i += 97)
		big[i] = i;
	i = execl("/tmp/kbadx", "kbadx", (char *)0);
	fd = errno;
	if (i != -1)
		return 0;
	for (i = 0; i < sizeof big; i += 97)
		if (big[i] != (char)i)
			return 0;
	return fd;
}

int hshort[] = { 0xE807, 16, 0 };
int hjunk[] = { 0x1234, 16, 16, 0, 0, 0, 0, 0 };
int htd[] = { 0xE807, 0xF000, 0x2000, 0, 0, 0, 0, 1 };
int hbss[] = { 0xE807, 0x8000, 0x4000, 0x8000, 0, 0, 0, 1 };

fails()
{
	char *av[3];
	int i, b0, b1, b2, b3, b4;

	b0 = b1 = b2 = b3 = b4 = 0;
	for (i = 0; i < 6; i++) {
		b0 += badhdr(hshort, sizeof hshort) != 8;	/* ENOEXEC */
		b1 += badhdr(hjunk, sizeof hjunk) != 8;
		b2 += badhdr(htd, sizeof htd) != 12;		/* ENOMEM */
		b3 += badhdr(hbss, sizeof hbss) != 12;
		av[0] = "kargs";
		av[1] = (char *)-1;
		av[2] = 0;
		b4 += execv(me, av) != -1 || errno != 14;	/* EFAULT */
	}
	unlink("/tmp/kbadx");
	say("exec_short", b0);
	say("exec_magic", b1);
	say("exec_textdata", b2);
	say("exec_bss", b3);
	say("exec_efault", b4);
}

main(argc, argv)
int argc;
char **argv;
{
	int i, pid;

	if (argc > 1)
		child(argc, argv);
	say("args_max", tryx(TOTAL - 9));
	i = tryx(TOTAL - 8);
	say("args_over", i == 67 ? 0 : i);		/* 60 + E2BIG */
	many[0] = "kargs";
	many[1] = "m";
	for (i = 0; i < NMANY; i++)
		many[i + 2] = "";
	if ((pid = fork()) == 0) {
		execv(me, many);
		exit(98);
	}
	say("args_many", status());
	if ((pid = fork()) == 0) {
		execl(me, "kargs", "c", "4", (char *)0);
		exit(98);
	}
	say("exec_chain", status());
	fails();
	if ((pid = fork()) == 0) {
		execl("/mnt/kxs", "kxs", "0", (char *)0);
		exit(98);
	}
	say("exec_after", status());
	say("end", 0);
	exit(0);
}
