/*
 * mutos-plus (plan 68 M5): what csh of 2.11BSD needs and MUTOS (V7) does not have.  Own text, not from 2.11BSD.
 *
 *   SIGINT	V7 signal() resets the catcher and there is no mask: intsig() installs itself again and keeps the
 *		signal back while csh holds it (sigblock/sigsetmask); it calls pintr() when it is released.
 *   getwd()	walks up with "..", as pwd does; there are no symbolic links.
 *   opendir()	a V7 directory is a file of 16 byte entries.
 */
#include "sh.h"
#ifdef JOBCTL
#include <sgtty.h>
#endif

#ifndef JOBCTL
int	inthld, intpnd;

intsig()
{

	(void) signal(SIGINT, intsig);
	if (inthld) {
		intpnd = 1;
		return;
	}
	intpnd = 0;
	pintr();
}

sigblock(m)
	int m;
{
	register int old = inthld;

	inthld |= m & sigmask(SIGINT);
	return (old);
}

sigsetmask(m)
	int m;
{
	register int old = inthld;

	inthld = m & sigmask(SIGINT);
	if (inthld == 0 && intpnd) {
		intpnd = 0;
		pintr();
	}
	return (old);
}
#endif

DIR *
opendir(name)
	char *name;
{
	register DIR *dp;
	register int fd;
	struct stat stb;

	fd = open(name, 0);
	if (fd < 0)
		return (NULL);
	if (fstat(fd, &stb) < 0 || (stb.st_mode & S_IFMT) != S_IFDIR) {
		(void) close(fd);
		errno = ENOTDIR;
		return (NULL);
	}
	dp = (DIR *) malloc(sizeof (DIR));
	if (dp == NULL) {
		(void) close(fd);
		return (NULL);
	}
	dp->dd_fd = fd;
	return (dp);
}

struct direct *
readdir(dp)
	DIR *dp;
{
	static struct direct de;
	struct {
		ino_t	r_ino;
		char	r_name[MAXNAMLEN];
	} raw;
	register int i;

	do
		if (read(dp->dd_fd, (char *) &raw, sizeof raw) != sizeof raw)
			return (NULL);
	while (raw.r_ino == 0);
	de.d_ino = raw.r_ino;
	for (i = 0; i < MAXNAMLEN; i++)
		de.d_name[i] = raw.r_name[i];
	de.d_name[MAXNAMLEN] = 0;
	return (&de);
}

closedir(dp)
	DIR *dp;
{

	(void) close(dp->dd_fd);
	free((char *) dp);
}

/*
 * The path of the current directory, in buf (MAXPATHLEN bytes).  NULL with a message in buf when a directory on
 * the way up cannot be read.
 */
char *
getwd(buf)
	char *buf;
{
	char up[MAXPATHLEN], res[MAXPATHLEN], path[MAXPATHLEN];
	struct stat cur, par, ent;
	register char *rp, *cp;
	register DIR *dp;
	struct direct *de;
	int ulen, n;

	rp = &res[MAXPATHLEN - 1];
	*rp = 0;
	(void) strcpy(up, "..");
	if (stat(".", &cur) < 0)
		goto bad;
	for (;;) {
		if (stat(up, &par) < 0)
			goto bad;
		if (par.st_dev == cur.st_dev && par.st_ino == cur.st_ino)
			break;				/* the root */
		dp = opendir(up);
		if (dp == NULL)
			goto bad;
		ulen = strlen(up);
		for (;;) {
			de = readdir(dp);
			if (de == NULL) {
				closedir(dp);
				goto bad;
			}
			if (eq(de->d_name, ".") || eq(de->d_name, ".."))
				continue;
			(void) strcpy(path, up);
			path[ulen] = '/';
			(void) strcpy(path + ulen + 1, de->d_name);
			if (stat(path, &ent) >= 0 && ent.st_dev == cur.st_dev && ent.st_ino == cur.st_ino)
				break;
		}
		closedir(dp);
		n = strlen(de->d_name);
		if (rp - res <= n + 1 || ulen + 4 >= MAXPATHLEN - MAXNAMLEN)
			goto bad;
		for (cp = de->d_name + n; cp > de->d_name;)
			*--rp = *--cp;
		*--rp = '/';
		cur.st_dev = par.st_dev;
		cur.st_ino = par.st_ino;
		(void) strcpy(up + ulen, "/..");
	}
	if (*rp == 0)
		*--rp = '/';
	(void) strcpy(buf, rp);
	return (buf);
bad:
	(void) strcpy(buf, "getwd: cannot read the path\n");
	return (NULL);
}

bzero(cp, n)
	register char *cp;
	register int n;
{

	while (--n >= 0)
		*cp++ = 0;
}

extern	char *sys_errlist[];
extern	int sys_nerr;

char *
syserrlst(e)
	int e;
{

	if (e >= 0 && e < sys_nerr)
		return (sys_errlist[e]);
	return ("Unknown error");
}

#ifdef JOBCTL
int (*
bsdsig(n, h))()
	int (*h)();
{
	struct sigvec v, o;

	v.sv_handler = h;
	v.sv_mask = 0L;
	v.sv_onstack = 0;
	if (sigvec(n, &v, &o) < 0)
		return ((int (*)()) -1);
	return (o.sv_handler);
}

/*
 * The terminal characters of job control (the MUTOS kernel keeps them per terminal): at the open the stop character
 * is off and ^Z ends the input.  A shell with job control sets ^Z to stop and ^D to end, and puts back what it
 * found when it leaves -- so a csh in a csh leaves the outer one its characters.
 */
static struct tchars jt_old;
static struct ltchars jl_old;
static int jt_set;

jtset(fd)
{
	struct tchars t;
	struct ltchars l;

	if (ioctl(fd, TIOCGETC, (char *)&t) < 0 || ioctl(fd, TIOCGLTC, (char *)&l) < 0)
		return;
	if (!jt_set) {
		jt_old = t;
		jl_old = l;
	}
	jt_set = 1;
	t.t_eofc = '\004';
	l.t_suspc = '\032';
	(void) ioctl(fd, TIOCSETC, (char *)&t);
	(void) ioctl(fd, TIOCSLTC, (char *)&l);
}

jtrest(fd)
{

	if (!jt_set)
		return;
	(void) ioctl(fd, TIOCSETC, (char *)&jt_old);
	(void) ioctl(fd, TIOCSLTC, (char *)&jl_old);
}

/* did we get the terminal from a shell with job control?  Without one the suspend character was off */
jtpar()
{

	return (jt_set && (jl_old.t_suspc & 0377) != 0377);
}

/* before the shell is replaced by another program: terminal and stop signals as we found them */
jexec()
{

	if (tpgrp <= 0)
		return;
	untty();
	(void) signal(SIGTSTP, SIG_DFL);
	(void) signal(SIGTTIN, SIG_DFL);
	(void) signal(SIGTTOU, SIG_DFL);
}
#endif

#ifndef JOBCTL
/* job control: the V7 terminal driver and the kernel have none */
nojobs()
{

	bferr("No job control on this system");
}
#endif
