/*
 * mutos-plus (plan 68 M5): what csh of 2.11BSD needs and MUTOS (V7) does not have.  Own text, not from 2.11BSD.
 * sh.h includes it.
 *
 * JOBCTL is the one switch for job control: not defined, the kernel is V7 and the #else / #ifndef JOBCTL branches
 * are built.  Defined, the code of 2.11BSD is built, which needs a kernel and a libc that do not exist yet.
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

#ifndef JOBCTL
extern	int inthld, intpnd;	/* SIGINT held back / arrived while held */
int	intsig();
#endif
char	*getwd();
char	*syserrlst();
