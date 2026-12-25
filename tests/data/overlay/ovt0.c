/* root: shared data, output, main */
#include "ovt.h"

int jmain[3], jin[3], jh[3];
int nsig, sigbad;

out(s, v)
char *s;
long v;
{
	char b[80];

	sprintf(b, "%s %ld\n", s, v);
	write(1, b, strlen(b));
}

/* a root function that overlay code calls, and that calls another overlay */
r_rec(n)
{
	if (n <= 0)
		return(0);
	return(n + a_rec(n - 1));
}

r_jump()
{
	longjmp(jin, 7);
}

main(argc, argv)
char **argv;
{
	register int i, s;
	union du u;
	int st, pid;

	out("call", (long)a_add(3, 4));
	out("many", (long)a_many(1, 2, 3, 4, 5));
	out("cross", (long)b_cross(10));
	out("rec", (long)a_rec(20));
	out("mutual", (long)a_mut(60));
	out("root-rec", (long)r_rec(9));
	for (i = 0, s = 0; i < 4; i++)
		s =+ a_fcall(i, 5 + i);
	out("ftab", (long)s);
	out("fptr", (long)b_apply(a_ptr(), 12));
	out("same", (long)(a_ptr() == a_ptr2()));
	out("long", a_long(3));
	out("long2", c_long(100000L));
	u.d = b_dbl();
	out("dbl0", u.l[0]);
	out("dbl1", u.l[1]);
	for (i = 0, s = 0; i < 9; i++)
		s = s * 3 + a_sw(i);
	out("switch", (long)s);

	out("catch", (long)a_catch(5));
	out("catch2", (long)b_catch(3));
	out("after", (long)b_cross(4));
	if ((s = setjmp(jmain)) == 0) {
		c_deep(6);
		out("noreach", 0L);
	} else
		out("main-jmp", (long)s);
	out("after2", (long)a_add(b_cross(2), c_add(1, 2)));
	out("catch3", (long)a_cat3(4));

	out("sig", (long)a_sig(SIGINT));
	out("sighj", (long)c_sighj());
	out("sigout", (long)a_sigout());
	out("after3", (long)a_rec(10));

	pid = fork();
	if (pid == 0) {
		out("child", (long)(a_rec(8) + b_cross(3) + a_catch(1)));
		exit(3);
	}
	while (wait(&st) != pid)
		;
	out("parent", (long)(st >> 8));
	out("after4", (long)(a_rec(7) + c_add(4, 5)));
	out("regs", (long)regtest(5));
	out("nsig", (long)nsig);
	out("bad", (long)sigbad);
	exit(0);
}

/* register variables and arguments across overlay calls */
regtest(n)
{
	register int a, b, c;
	int l;

	a = 100 + n;
	b = 200 + n;
	c = 300 + n;
	l = 400 + n;
	a =+ a_add(n, n);
	b =+ b_cross(n);
	c =+ c_add(n, n);
	return(a + b + c + l);
}
