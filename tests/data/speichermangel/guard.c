/* guard.c -- test helper (plan 53 B2a step 3, adb setup.c): replaces libc exit().  Before leaving it compares the first 16 bytes of the
 * running image (addresses 0..15, the program text) with the file named in the environment variable GUARDEXE (offset 16 = after the a.out
 * header) and prints "text corrupted" on stderr if they differ: a store through a wrong pointer into the low addresses becomes visible.
 * Linked BEFORE -lc, so the libc member exit.o is not pulled (it defines the same symbol; _cleanup and _exit still come from libc). */
extern char **environ;

static char *envget(name)
char *name;
{
	register char **e;
	register char *p, *q;

	for (e = environ; e && (p = *e); e++) {
		for (q = name; *q && *p == *q; p++, q++)
			;
		if (*q == 0 && *p == '=')
			return(p + 1);
	}
	return(0);
}

exit(code)
int code;
{
	char b[16];
	register char *m, *f;
	register i, fd;

	_cleanup();
	f = envget("GUARDEXE");
	if (f && (fd = open(f, 0)) >= 0) {
		lseek(fd, 16L, 0);
		if (read(fd, b, 16) == 16)
			for (i = 0, m = (char *)0; i < 16; i++, m++)
				if (b[i] != *m) {
					write(2, "text corrupted\n", 15);
					break;
				}
		close(fd);
	}
	_exit(code);
}
