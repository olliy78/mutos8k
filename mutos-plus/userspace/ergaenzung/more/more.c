/*
 * more [-n] [file ...]	show text one screen at a time.
 *
 * Differs from V7: V7 has no pager; this is a new small program for man(1).
 * Runs of empty lines are shown as one (nroff fills each page to 66 lines).
 * Only when the standard output is a terminal it stops after n lines (22)
 * and waits for a line from /dev/tty: Return = next screen, q = quit.
 * 22, not 23: the console (CP/A side) itself stops after 23 lines without a
 * keystroke and would swallow the first Return.
 */
#include <stdio.h>

int	lines = 22;
int	count;
int	paged;
int	blank;
FILE	*tty;

main(argc, argv)
int argc;
char *argv[];
{
	register FILE *f;
	int rc;

	rc = 0;
	if (argc > 1 && argv[1][0] == '-' && argv[1][1]) {
		lines = atoi(argv[1] + 1);
		if (lines <= 0)
			lines = 22;
		argc--;
		argv++;
	}
	if (isatty(1) && (tty = fopen("/dev/tty", "r")) != NULL) {
		paged++;
		setbuf(tty, (char *)NULL);
	}
	if (argc <= 1)
		show(stdin);
	else
		while (--argc > 0) {
			if ((f = fopen(*++argv, "r")) == NULL) {
				fprintf(stderr, "more: cannot open %s\n", *argv);
				rc = 1;
				continue;
			}
			show(f);
			fclose(f);
		}
	exit(rc);
}

show(f)
register FILE *f;
{
	register c, start;
	int empty;

	start = 1;
	while ((c = getc(f)) != EOF) {
		if (start) {
			empty = c == '\n';
			if (empty && blank)
				continue;
			blank = empty;
			if (paged && count >= lines)
				pause1();
			start = 0;
		}
		putchar(c);
		if (c == '\n') {
			count++;
			start = 1;
		}
	}
}

/* wait for the reader */
pause1()
{
	register c, first;

	printf("--More--");
	fflush(stdout);
	first = c = getc(tty);
	while (c != '\n' && c != EOF)
		c = getc(tty);
	if (first == 'q' || first == EOF)
		exit(0);
	count = 0;
}
