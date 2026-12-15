/* %f without a double (the guest c1 cannot compile doubles): the 8 bytes of the argument are two longs.
   Real fltpr: "a1|0.000000|2" (all-zero bits are 0.0); stub: "a1|?|2" (8 bytes consumed, '?' output, the following %d is right) */
#include <stdio.h>

main()
{
	printf("a%d|%f|%d\n", 1, 0L, 0L, 2);
	exit(0);
}
