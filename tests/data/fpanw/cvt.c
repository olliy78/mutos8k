/* Plan 64 U4 diagnosis: double -> int and the arithmetic of fpsig case 6 */
#include <stdio.h>

union dw {
	double d;
	int w[4];
};

double a, x;
int i;

main()
{
	union dw u;

	a = 1;
	x = 3;
	printf("x=3: %d\n", (int)x);
	x = x * 2;
	printf("x*2: %d\n", (int)x);
	x = x / 2;
	printf("/2: %d\n", (int)x);
	x = x + a - a;
	printf("+a-a: %d\n", (int)x);
	x = 3;
	for (i = 0; i < 5; i++)
		x = x * 2 / 2 + a - a;
	printf("loop: %d\n", (int)x);
	i = x;
	printf("i=x: %d\n", i);
	u.d = x;
	printf("%04x %04x\n", u.w[0], u.w[1]);
	exit(0);
}
