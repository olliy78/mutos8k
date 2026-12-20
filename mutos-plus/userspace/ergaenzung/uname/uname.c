/*
 * uname -- print the identification string of the running mutos-plus kernel (plan 54c K9.5).
 *
 *	uname		name and version, e.g. "MUTOS-PLUS 1.0"
 *	uname -a	the whole string including the capability digit, e.g. "MUTOS-PLUS 1.0 2"
 *
 * Own design for mutos-plus (V7 has no uname; no kernel interface was added): the kernel carries the string at the
 * fixed address 023EH of its text (kernel/h/m8kc.h M8KID, kernel/plus/low.s), the program reads it through /dev/kmem
 * (cdevsw 2, minor 1 = kernel space), so it needs the permission to open /dev/kmem (root).
 * K&R C for the MUTOS cc, 7-bit ASCII, names unique in 8 characters.
 */
#define KENNADR	0x023EL		/* M8KID */
#define KENNLEN	24		/* size of the string field including the NUL padding */

char	kenn[KENNLEN + 1];

main(argc, argv)
int argc;
char **argv;
{
	int fd, n, all;
	char *p, *q;

	all = 0;
	if (argc == 2 && argv[1][0] == '-' && argv[1][1] == 'a' && argv[1][2] == 0)
		all = 1;
	else if (argc != 1) {
		write(2, "usage: uname [-a]\n", 18);
		exit(2);
	}
	fd = open("/dev/kmem", 0);
	if (fd < 0) {
		write(2, "uname: cannot open /dev/kmem\n", 29);
		exit(1);
	}
	lseek(fd, KENNADR, 0);
	n = read(fd, kenn, KENNLEN);
	close(fd);
	if (n != KENNLEN || strncmp(kenn, "MUTOS-PLUS ", 11) != 0) {
		write(2, "uname: not a mutos-plus kernel\n", 31);
		exit(1);
	}
	kenn[KENNLEN] = 0;			/* the field ends with a NUL anyway */
	p = kenn;
	while (*p)
		p++;
	if (!all) {
		/* cut the capability: the last word of the string */
		while (p > kenn && p[-1] != ' ')
			p--;
		if (p > kenn)
			p--;
		*p = 0;
	}
	for (q = kenn; *q; q++)
		;
	*q++ = '\n';
	write(1, kenn, q - kenn);
	exit(0);
}
