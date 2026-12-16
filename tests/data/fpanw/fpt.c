/* Plan 64 U4: time per floating point instruction, measured as cycles of the emulated machine between the markers of two guest commands (the debugger log).
   `fpt KIND N` runs N iterations of one loop body; the difference of two kinds is the cost of one instruction:
     base  i = i + 1                       (loop overhead, integer only)
     move  s = y                           fldd f0,y ; fldd s,f0                (2 EPA instructions)
     add   s = s + y                       fldd, faddd, fldd                    (3)
     mul   s = s * y                       fldd, fmuld, fldd                    (3)
     div   s = s / y                       fldd, fdivd, fldd                    (3)
     conv  s = i                           ld, exts, fldil, fldd                (2 EPA instructions)
     pf    printf("%f\n", y)               N times, output to the standard output
   y is 1+2^-10 (words 3FF0 0400 0000 0000), s starts at 1. */
union dw {
	double d;
	int w[4];
};

double s, y;
int i;

main(argc, argv)
char **argv;
{
	union dw u;
	int n, k;
	char *kind;

	kind = argv[1];
	n = atoi(argv[2]);
	u.w[0] = 0x3FF0;
	u.w[1] = 0x0400;
	u.w[2] = u.w[3] = 0;
	y = u.d;
	s = 1;
	i = 0;
	k = kind[0] + kind[1];
	for (i = 0; i < n; i++) {
		switch (k) {
		case 'b' + 'a':
			break;
		case 'm' + 'o':
			s = y;
			break;
		case 'a' + 'd':
			s = s + y;
			break;
		case 'm' + 'u':
			s = s * y;
			break;
		case 'd' + 'i':
			s = s / y;
			break;
		case 'c' + 'o':
			s = i;
			break;
		case 'p' + 'f':
			printf("%f\n", y);
			break;
		}
	}
	exit(0);
}
