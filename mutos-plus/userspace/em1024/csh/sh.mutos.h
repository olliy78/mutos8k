/*
 * mutos-plus (plan 68 M5): what csh of 2.11BSD needs and MUTOS (V7) does not have.  Own text, not from 2.11BSD.
 * sh.h includes it.
 *
 * JOBCTL is the one switch for job control: not defined, the kernel is V7 and the #else / #ifndef JOBCTL branches
 * are built.  Defined (plan 69 J4), the job control code of 2.11BSD is built for the EM1024 kernel of MUTOS-plus and
 * userspace/libjobs.
 */
#ifndef NULL
#define NULL	0
#endif
#define NOFILE	20		/* descriptors per process of the MUTOS kernel */
#define S_ISDIR(m)	(((m) & S_IFMT) == S_IFDIR)
#define S_ISREG(m)	(((m) & S_IFMT) == S_IFREG)
#ifndef JOBCTL
#define SIGCHLD	16		/* does not exist here: only SIGINT is held back by sigblock() */
#define sigmask(s)	(1 << ((s) - 1))
#endif

/* V7 directories, read with opendir()/readdir() of sh.mutos.c; the name is NUL terminated */
#define MAXNAMLEN	14
struct direct {
	ino_t	d_ino;
	char	d_name[MAXNAMLEN + 1];
};
typedef struct {
	int	dd_fd;
} DIR;
DIR	*opendir();
struct	direct *readdir();

#ifdef JOBCTL
#undef NSIG
#define NSIG	22		/* the last signal: kill -l, kill -TTOU */
/* signal() of 4.2BSD: the handler stays and its signal is blocked while it runs */
int	(*bsdsig())();
#define signal	bsdsig
#define WIFSTOPPED(w)	(((w) & 0377) == 0177)
#endif
#ifndef JOBCTL
extern	int inthld, intpnd;	/* SIGINT held back / arrived while held */
int	intsig();
#endif
char	*getwd();
char	*syserrlst();
