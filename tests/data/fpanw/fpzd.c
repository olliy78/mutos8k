/* Plan 64 U4 diagnosis: the statements of fpz.c sum() one by one */
#include <stdio.h>

union dw {
	double d;
	int w[4];
};

pr(tag, x)
char *tag;
double x;
{
	union dw u;

	u.d = x;
	printf("%s %04x %04x %04x %04x\n", tag, u.w[0], u.w[1], u.w[2], u.w[3]);
	fflush(stdout);
}

main()
{
	double s, y, t;
	int k, i;

	k = 0;
	y = 1 + k / 8;
	pr("y1", y);
	t = (k % 8) / 8.0;
	pr("t ", t);
	y = y + t;
	pr("y2", y);
	s = 0;
	pr("s0", s);
	i = 1;
	t = i * y;
	pr("iy", t);
	t = t / (i + k);
	pr("q ", t);
	s = s + t;
	pr("s1", s);
	exit(0);
}
