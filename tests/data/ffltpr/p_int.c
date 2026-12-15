/* printf without floating point: output must be the same with and without the ffltpr stub */
#include <stdio.h>

char buf[40];

main()
{
	printf("int %d %s %c %x %o %ld|%5d|%-4d|%u\n", 42, "str", 'c', 255, 8, 123456L, 7, 9, 65535);
	sprintf(buf, "%d-%s", 5, "x");
	printf("%s\n", buf);
	fprintf(stdout, "%o %x\n", 64, 4096);
	exit(0);
}
