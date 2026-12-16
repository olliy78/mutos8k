/* Plan 64 U4: signals around floating point.  Every case runs in a forked child with alarm(60) (a looping case ends with SIGALRM, status 0x0E).
   0  division by zero, no handler: the child is killed by SIGFPT (8), status 0x88 (with core)
   1  handler installed, handler calls exit(7)
   2  handler installed, handler RETURNS: the faulting instruction is executed again (the emulator changes nothing on a fault), the handler is called again;
      after 4 calls it exits with 6
   3  handler longjmps out of the handler into main code (setjmp/longjmp), 3 times, then exits with 5
   4  ordinary C program: setjmp, a function longjmps back, 3 times (no floating point, no signal): exits with 4
   5  ordinary signal (SIGINT sent with kill) handler longjmps out, 3 times: exits with 3
   6  floating point result after returning from a signal handler (a kill(SIGINT) with a handler that returns, while f registers are live in the program's expression) */
#include <signal.h>
#include <stdio.h>

int env[8];			/* jmp_buf: the libc setjmp stores 3 words */
int calls;
double a, b, z;

h1()
{
	printf("h1 signal\n");
	exit(7);
}

h2()
{
	calls++;
	if (calls >= 4) {
		printf("h2 calls %d\n", calls);
		exit(6);
	}
	signal(8, h2);
}

h3()
{
	calls++;
	signal(8, h3);
	longjmp(env, 1);
}

h5()
{
	calls++;
	signal(2, h5);
	longjmp(env, 1);
}

h6()
{
	calls++;
	signal(2, h6);
}

fn4(i)
{
	longjmp(env, i + 1);
}

docase(c)
{
	int i, j;
	double x;

	alarm(60);
	z = 0;
	a = 1;
	switch (c) {
	case 0:
		b = a / z;
		printf("not reached\n");
		exit(1);
	case 1:
		signal(8, h1);
		b = a / z;
		exit(1);
	case 2:
		signal(8, h2);
		b = a / z;
		exit(1);
	case 3:
		signal(8, h3);
		i = 0;
		j = setjmp(env);
		if (j == 0 || i < 3) {
			i++;
			printf("try %d (setjmp %d)\n", i, j);
			fflush(stdout);
			b = a / z;
		}
		printf("after, calls %d\n", calls);
		exit(5);
	case 4:
		for (i = 0; i < 3; i++) {
			j = setjmp(env);
			if (j == 0)
				fn4(i);
			printf("back %d %d\n", i, j);
		}
		exit(4);
	case 5:
		signal(2, h5);
		for (i = 0; i < 3; i++) {
			j = setjmp(env);
			if (j == 0) {
				kill(getpid(), 2);
				pause();
			}
			printf("back5 %d %d calls %d\n", i, j, calls);
		}
		exit(3);
	case 6:
		signal(2, h6);
		x = 3;
		for (i = 0; i < 50; i++) {
			x = x * 2 / 2 + a - a;
			if (i == 20)
				kill(getpid(), 2);
		}
		printf("x %d calls %d\n", (int)x, calls);
		exit(x == 3 && calls == 1 ? 0 : 1);
	}
}

main()
{
	int c, pid, st;

	for (c = 0; c <= 6; c++) {
		fflush(stdout);
		if ((pid = fork()) == 0) {
			docase(c);
			exit(99);
		}
		wait(&st);
		printf("case %d status %x\n", c, st);
		fflush(stdout);
	}
	exit(0);
}
