/* a floating-point EXPRESSION without a decimal constant (the guest c1 cannot compile those): c1 must refer to fltused, so that fltpr is linked.
   dbl() is never called; the program only has to link and print. */
#include <stdio.h>

double dbl(x)
double x;
{
	return x * 2;
}

main()
{
	printf("%d\n", 1);
	exit(0);
}
