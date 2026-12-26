/* smoke test of the termlib port: tltest TERM; prints the capabilities and a positioned screen */
#include <stdio.h>
char	*tgetstr(), *tgoto(), *getenv();
extern char	PC, *BC, *UP;
char	bp[1024], area[512];

outc(c)
{
	char ch;

	ch = c;
	write(1, &ch, 1);
}

show(name, s)
char *name, *s;
{
	printf("%s=", name);
	if (s == 0)
		printf("none");
	else
		while (*s) {
			if (*s < 040 || *s == 0177)
				printf("\\%o", *s & 0377);
			else
				printf("%c", *s);
			s++;
		}
	printf("\n");
}

main(argc, argv)
char **argv;
{
	char *ap, *cm, *cl;
	char *term;
	int i;

	term = argc > 1 ? argv[1] : getenv("TERM");
	i = tgetent(bp, term);
	printf("tgetent %s %d\n", term, i);
	if (i != 1)
		exit(1);
	ap = area;
	printf("co %d li %d am %d xx %d\n", tgetnum("co"), tgetnum("li"), tgetflag("am"), tgetflag("zz"));
	cl = tgetstr("cl", &ap);
	cm = tgetstr("cm", &ap);
	UP = tgetstr("up", &ap);
	BC = tgetstr("bc", &ap);
	show("cl", cl);
	show("cm", cm);
	show("g 5 10", tgoto(cm, 10, 5));
	show("g 0 0", tgoto(cm, 0, 0));
	show("g 10 4", tgoto(cm, 4, 10));
	fflush(stdout);
	if (argc > 2) {
		tputs(cl, 1, outc);
		tputs(tgoto(cm, 10, 5), 1, outc);
		write(1, "A5", 2);
		tputs(tgoto(cm, 0, 2), 1, outc);
		write(1, "B2", 2);
		tputs(tgoto(cm, 70, 20), 1, outc);
		write(1, "C20", 3);
		tputs(tgoto(cm, 0, 0), 1, outc);
		write(1, "H0", 2);
		tputs(tgoto(cm, 0, 22), 1, outc);
	}
	exit(0);
}
