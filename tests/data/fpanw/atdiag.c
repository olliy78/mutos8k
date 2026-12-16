/* Plan 64 U4 diagnosis: the digit loop of atof("123456789012345678") step by step, and the same through atof() */
#include <stdio.h>

union dw {
	double d;
	int w[4];
};

double atof();

pr(tag, x)
char *tag;
double x;
{
	union dw u;

	u.d = x;
	printf("%s %04x %04x %04x %04x\n", tag, u.w[0], u.w[1], u.w[2], u.w[3]);
}

main()
{
	char *s;
	double fl, t;
	int c;

	s = "123456789012345678";
	fl = 0;
	while ((c = *s++) != 0) {
		t = 10 * fl;
		pr("mul", t);
		fl = t + (c - '0');
		pr("fl ", fl);
	}
	pr("atof", atof("123456789012345678"));
	exit(0);
}
