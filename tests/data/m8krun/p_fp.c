/* plan 72: floating point through the EPA instructions of the compiler; the doubles are printed as their 8 bytes, so the
   two emulations have to agree bit by bit */
#include <stdio.h>

double a, b, c, s;
float f;

raw(t, d)
char *t;
double d;
{
	union { double d; int i[4]; } u;

	u.d = d;
	printf("%s %04x%04x%04x%04x\n", t, u.i[0], u.i[1], u.i[2], u.i[3]);
}

main()
{
	int i, n;
	long l;

	a = 1;
	b = 3;
	raw("third", a / b);
	c = a / b;
	raw("back", c * b - a);
	s = 0;
	for (i = 1; i < 200; i++) {
		a = i;
		b = i + 1;
		s = s + a / b - b / (a * a + 1);
		if (i % 20 == 0) {
			raw("s", s);
			f = s;
			raw("f", (double)f);
			l = s * 1000;
			printf("l %ld cmp %d %d %d\n", l, s < 0, s > a, a == b);
		}
	}
	l = 123456789L;
	a = l;
	raw("long", a * a * a);
	l = a / 1000;
	n = a / 100000;
	printf("conv %ld %d\n", l, n);
	a = 1;
	for (i = 0; i < 1100; i++)
		a = a / 2;
	raw("tiny", a);
	a = 1;
	for (i = 0; i < 1023; i++)
		a = a * 2;
	raw("huge", a);
	a = -a;
	raw("neg", a);
	exit(0);
}
