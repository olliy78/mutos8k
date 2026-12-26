/* mutos-plus: library functions of 4.3BSD that the MUTOS libc does not have (plan 68 M5) */

extern	char *sys_errlist[];
extern	int sys_nerr;

/* no fsync system call; sync() writes all buffers */
fsync(fd)
{
	sync();
	return (0);
}

char *
strerror(e)
{
	if (e >= 0 && e < sys_nerr)
		return (sys_errlist[e]);
	return ("Unknown error");
}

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

pageoff()
{
	if (ioctl(1, TIOCGETA, pgbuf) >= 0 && (pgbuf[PGLEN] || pgbuf[PGWIDTH])) {
		pglen = pgbuf[PGLEN];
		pgwidth = pgbuf[PGWIDTH];
		pgbuf[PGLEN] = pgbuf[PGWIDTH] = 0;
		ioctl(1, TIOCSETA, pgbuf);
	}
}

pageon()
{
	if ((pglen || pgwidth) && ioctl(1, TIOCGETA, pgbuf) >= 0) {
		pgbuf[PGLEN] = pglen;
		pgbuf[PGWIDTH] = pgwidth;
		ioctl(1, TIOCSETA, pgbuf);
	}
}
