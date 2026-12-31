/* ovj0.c -- plan 69 J1: job control signals in an overlay program (E831).  Root; ovj1.c is overlay 1, ovj2.c 2. */
#include <stdio.h>
int	ntstp, ncont;

main()
{
	setbuf(stdout, (char *)0);
	ov1();
	printf("ende\n");
	exit(0);
}
