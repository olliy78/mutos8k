/* mfail.c -- test replacement of the libc malloc/free/realloc (plan 53 B2a step 3; tools/plus/speichertest.py).
 *
 * Linked BEFORE -lc, so the libc member malloc.o (which defines the same three symbols) is not pulled; calloc.o of libc calls this malloc.
 * The allocator itself is a copy of userspace/libc/malloc.c (put next to this file as libmalloc.h by the test tool, names libmalloc,
 * libfree, librealloc); malloc and realloc only add the failure points.  malloc fails (returns 0) when
 *   - the environment variable MFAILAT=N is set and this is call number N or later (counted over malloc and realloc), or
 *   - MFAILSZ=S is set and the request is exactly S bytes.
 * One program binary can therefore be run with many failure points.
 */
#define malloc libmalloc
#define free libfree
#define realloc librealloc
#include "libmalloc.h"
#undef malloc
#undef free
#undef realloc

extern char **environ;

static int calls, failat, failsz, started;

static int num(name)
char *name;
{
	register char **e;
	register char *p, *q;
	register n;

	for (e = environ; e && (p = *e); e++) {
		for (q = name; *q && *p == *q; p++, q++)
			;
		if (*q == 0 && *p == '=') {
			for (n = 0, p++; *p >= '0' && *p <= '9'; p++)
				n = n * 10 + *p - '0';
			return(n);
		}
	}
	return(0);
}

static int refuse(n)
unsigned n;
{
	if (!started) {
		started = 1;
		failat = num("MFAILAT");
		failsz = num("MFAILSZ");
	}
	calls++;
	return((failat && calls >= failat) || (failsz && n == failsz));
}

char *malloc(n)
unsigned n;
{
	if (refuse(n))
		return(0);
	return(libmalloc(n));
}

free(p)
char *p;
{
	libfree(p);
}

char *realloc(p, n)
char *p;
unsigned n;
{
	if (refuse(n))
		return(0);
	return(librealloc(p, n));
}
