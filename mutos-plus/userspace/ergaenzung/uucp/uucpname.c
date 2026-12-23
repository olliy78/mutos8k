/*
 * uucpname -- the local uucp system name (mutos-plus; the idea is uucpname() of System III,
 * original/sys3/cmd/uucp/uucpname.c, which asks uname(2); MUTOS has no uname call, so the
 * name is the first word of the file MYNFILE, at most 7 characters).  Without the file the
 * built-in MYNAME stays.
 */
#include "uucp.h"

uucpname(name)
char *name;
{
	char buf[8];
	int f, n, i;

	if ((f = open(MYNFILE, 0)) < 0)
		return;
	n = read(f, buf, 7);
	close(f);
	for (i = 0; i < n && buf[i] > ' '; i++)
		name[i] = buf[i];
	if (i > 0)
		name[i] = '\0';
}
