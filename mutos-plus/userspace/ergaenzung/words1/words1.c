/*
 * words1 letters [minimum length] -- write the sed program of /usr/games/words: it deletes the words that use a
 * letter more often than `letters` has it, removes the hyphens and prints what is long enough.
 *
 * Differs from V7: the V7 distribution has /usr/games/words1 only as a PDP-11 binary, no source.  This is new code,
 * written from the strings of that binary ("#n", "/\([%s]\)", ".*\1", "/d", "s/-//g", "/p"); the behaviour is
 * inferred from them and from the script games/words, not from running the original.
 */
#include <stdio.h>

int	count[128];
char	class[130];

main(argc, argv)
char **argv;
{
	register char *p;
	register c, i;
	int k, n, max, min;

	if(argc < 2) {
		fprintf(stderr, "usage: words1 letters\n");
		exit(1);
	}
	max = 0;
	for(p = argv[1]; c = *p++; ) {
		c &= 0177;
		if(c != '-' && ++count[c] > max)
			max = count[c];
	}
	printf("#n\n");
	for(k = 1; k <= max; k++) {
		n = 0;
		for(c = 1; c < 128; c++)
			if(count[c] == k)
				class[n++] = c;
		if(n == 0)
			continue;
		class[n] = '\0';
		printf("/\\([%s]\\)", class);
		for(i = 0; i < k; i++)
			printf(".*\\1");
		printf("/d\n");
	}
	printf("s/-//g\n");
	min = argc > 2? atoi(argv[2]): 1;
	putchar('/');
	while(min-- > 0)
		putchar('.');
	printf("/p\n");
	exit(0);
}
