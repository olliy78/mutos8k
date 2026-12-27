#include "ovi.h"

int jmain[3], jin[3];
int sigbad, once, mode;

int c_h(), c_hj();

out(s, v)
char *s;
{
	char b[80];

	sprintf(b, "%s %d\n", s, v);
	write(1, b, strlen(b));
}

/* handler in the root: every call out of it goes through a thunk */
r_h(n)
{
	signal(SIGINT, r_h);
	check();
}

/* jb is local: a second signal may run check() inside check() */
check()
{
	register int v;
	int jb[3];

	if (a_leaf(1) != 2 || b_leaf(2) != 4 || c_leaf(3) != 6)
		sigbad++;
	if ((v = setjmp(jb)) == 0) {
		a_hjump(2, jb);
		sigbad++;
	}
	if (v != 21 || b_leaf(v) != 42)
		sigbad++;
}

work()
{
	register int i, s;

	for (i = 0, s = 0; i < 2; i++)
		s = s * 7 + a_run(i) + b_run(i) + c_run(i);
	return(s);
}

main(argc, argv)
char **argv;
{
	mode = argv[1][0];
	if (mode == 'r')
		signal(SIGINT, r_h);
	else if (mode != 'j')
		signal(SIGINT, c_h);
	/* c_hj() longjmps to jmain: it must not be installed before setjmp() has filled it */
	if (setjmp(jmain))
		out("recovered", a_leaf(5));
	else if (mode == 'j')
		signal(SIGINT, c_hj);
	out("work", work());
	out("again", work());
	out("bad", sigbad);
	exit(0);
}
