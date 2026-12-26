/*
 * mutos-plus (plan 68 M5), changed against 2.11BSD usr/games/hack/hack.ioctl.c:
 *   no ltchars and no job control; getioctls/setioctls only switch paging and line folding of the tty driver off and on
 */
/* Copyright (c) Stichting Mathematisch Centrum, Amsterdam, 1985. */


#include <sgtty.h>

/*
 * The MUTOS tty driver stops the output after a full screen or a form feed until a key is typed
 * (paging, sg_length != 0; ^P toggles it), and it starts a new line after sg_width printing characters without a
 * CR or LF; cursor addressing does not count as one.  A full screen program sets both to 0 while it runs.
 */
#define	PGWIDTH	10		/* sg_width in struct ttiocb (TIOCGETA) */
#define	PGLEN	11		/* sg_length in struct ttiocb (TIOCGETA) */
static	char	pgbuf[64];
static	char	pglen, pgwidth;

getioctls()
{
	if (ioctl(1, TIOCGETA, pgbuf) >= 0 && (pgbuf[PGLEN] || pgbuf[PGWIDTH])) {
		pglen = pgbuf[PGLEN];
		pgwidth = pgbuf[PGWIDTH];
		pgbuf[PGLEN] = pgbuf[PGWIDTH] = 0;
		ioctl(1, TIOCSETA, pgbuf);
	}
}

setioctls()
{
	if ((pglen || pgwidth) && ioctl(1, TIOCGETA, pgbuf) >= 0) {
		pgbuf[PGLEN] = pglen;
		pgbuf[PGWIDTH] = pgwidth;
		ioctl(1, TIOCSETA, pgbuf);
	}
}
