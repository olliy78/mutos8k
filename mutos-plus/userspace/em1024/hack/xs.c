/*
 * mutos-plus (plan 68 M5), own file: the messages of hack live in the file "strings" of the playground directory
 * (the build replaces the literals by xs(offset), tools/userspace/xstr.py).  The last NXS strings stay valid.
 * XSLEN is set by the build to the longest message.
 */
#ifndef XSLEN
#define XSLEN	256
#endif
#define NXS	6

static char xsbuf[NXS][XSLEN];
static int xsnext;
static int xsfile = -1;
long lseek();

char *
xs(off)
int off;
{
	register char *b;
	register int n;

	if (++xsnext >= NXS)
		xsnext = 0;
	b = xsbuf[xsnext];
	if (xsfile < 0)
		xsfile = open("strings", 0);	/* the current directory is the playground */
	n = 0;
	if (xsfile >= 0 && lseek(xsfile, (long) off, 0) >= 0)
		n = read(xsfile, b, XSLEN - 1);
	b[n > 0 ? n : 0] = 0;
	return (b);
}
