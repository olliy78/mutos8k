/*
 * mutos-plus (plan 68 M5), changed against 2.11BSD usr/games/hack/hack.ioctl.c:
 *   no ltchars and no job control; getioctls/setioctls only switch the paging of the tty driver off and on
 */
/* Copyright (c) Stichting Mathematisch Centrum, Amsterdam, 1985. */


#include <sgtty.h>

/*
 * The MUTOS tty driver stops the output after a full screen or a form feed until a key is typed
 * (paging, sg_length != 0; ^P toggles it).  A full screen program sets the length to 0 while it runs.
 */
#define	PGLEN	11		/* sg_length in struct ttiocb (TIOCGETA) */
static	char	pgbuf[64];
static	char	pglen;

getioctls()
{
	if (ioctl(1, TIOCGETA, pgbuf) >= 0 && pgbuf[PGLEN]) {
		pglen = pgbuf[PGLEN];
		pgbuf[PGLEN] = 0;
		ioctl(1, TIOCSETA, pgbuf);
	}
}

setioctls()
{
	if (pglen && ioctl(1, TIOCGETA, pgbuf) >= 0) {
		pgbuf[PGLEN] = pglen;
		ioctl(1, TIOCSETA, pgbuf);
	}
}
