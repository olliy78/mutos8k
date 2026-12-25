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
 * (paging, sg_length != 0; ^P toggles it).  A full screen program sets the length to 0 while it runs.
 */
#define	PGLEN	11		/* sg_length in struct ttiocb (TIOCGETA) */
static	char	pgbuf[64];
static	char	pglen;

pageoff()
{
	if (ioctl(1, TIOCGETA, pgbuf) >= 0 && pgbuf[PGLEN]) {
		pglen = pgbuf[PGLEN];
		pgbuf[PGLEN] = 0;
		ioctl(1, TIOCSETA, pgbuf);
	}
}

pageon()
{
	if (pglen && ioctl(1, TIOCGETA, pgbuf) >= 0) {
		pgbuf[PGLEN] = pglen;
		ioctl(1, TIOCSETA, pgbuf);
	}
}
