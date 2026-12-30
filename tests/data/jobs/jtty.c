/* jtty.c -- plan 69 J2 (tests/test_plus_d_jobs.py): the terminal side of job control.  jtty - (the console) or
 * jtty /dev/tty1: the program acts as a shell with job control on that terminal, the test types at the prompts R<n>.
 * The results go to /tmp/jtres. */

#include <stdio.h>
#include <sgtty.h>

extern int errno;
int	(*signal())();
long	sigblock(), sigsetmask();

#define	SIGINT	2
#define	SIGKILL	9
#define	SIGALRM	14
#define	SIGTERM	15
#define	SIGTSTP	18
#define	SIGCONT	19
#define	SIGTTIN	21
#define	SIGTTOU	22
#define	WNOHANG	1
#define	WUNTR	2

#define	SIGIGN	((int (*)())1)
#define	SIGDFL	((int (*)())0)

#define	TCSETC	(('t'<<8)|17)
#define	TCGETC	(('t'<<8)|18)
#define	TCSETP	(('t'<<8)|9)
#define	TCGETP	(('t'<<8)|8)
#define	GLTC	(('t'<<8)|116)
#define	SLTC	(('t'<<8)|117)
#define	SPGRP	(('t'<<8)|118)
#define	GPGRP	(('t'<<8)|119)
#define	LGET	(('t'<<8)|124)
#define	LBIC	(('t'<<8)|126)
#define	LBIS	(('t'<<8)|127)
#define	TOSTOP	0100

struct lt {
	char	lc[6];
};
struct tch {
	char	tc_i, tc_q, tc_s, tc_p, tc_e, tc_b;
};

FILE	*res;
int	me, job;

out(s)
char *s;
{
	write(1, s, strlen(s));
}

melde(n, a, b)
char *n;
{
	fprintf(res, "%s %d %d\n", n, a, b);
	fflush(res);
}

/* wait3 -> status of the job, -1 an error */
st(opt)
{
	int s, r;

	do {
		errno = 0;
		r = wait3(&s, opt);
	} while (r < 0 && errno == 4);
	if (r != job) {
		melde("st", r, errno);
		return(-1);
	}
	return(s);
}

setc(e)
{
	struct tch t;

	ioctl(0, TCGETC, &t);
	t.tc_e = e;
	ioctl(0, TCSETC, &t);
}

suspc(c)
{
	struct lt l;

	ioctl(0, GLTC, &l);
	l.lc[0] = c;
	ioctl(0, SLTC, &l);
}

fg(pg)
{
	int p;

	p = pg;
	ioctl(0, SPGRP, &p);
}

/* start a job in its own group; -> 0 in the job */
start(vorn)
{
	int pid;

	if ((pid = fork()) == 0) {
		setpgrp(0, getpid());
		if (vorn)
			fg(getpid());
		signal(SIGTSTP, SIGDFL);
		signal(SIGTTIN, SIGDFL);
		signal(SIGTTOU, SIGDFL);
		return(0);
	}
	setpgrp(pid, pid);
	if (vorn)
		fg(pid);
	job = pid;
	return(pid);
}

/* read one line and report it */
lies(n)
char *n;
{
	char b[40];
	int r, s;

	b[0] = 0;
	errno = 0;
	r = read(0, b, sizeof(b) - 1);
	s = r < 0 ? errno : b[0] & 0377;
	melde(n, r, s);
}

wecker()
{
	melde("ZEIT", 0, 0);
	if (job)
		kill(job, SIGKILL);
	exit(1);
}

main(argc, argv)
char **argv;
{
	int s, p, n, t;
	struct lt l;
	struct sgttyb sg;
	struct tch tc;

	if (argv[1][0] != '-') {
		setpgrp(0, 0);
		close(0);
		close(1);
		close(2);
		if (open(argv[1], 2) != 0)
			exit(1);
		dup(0);
		dup(0);
	}
	res = fopen("/tmp/jtres", "w");
	me = getpid();
	signal(SIGALRM, wecker);
	alarm(200);
	/* T0: a group that was not made with setpgrp is not stopped by the stop character */
	ioctl(0, GLTC, &l);
	melde("aus", l.lc[0] & 0377, l.lc[1] & 0377);
	suspc(032);
	setc(4);
	ioctl(0, GLTC, &l);
	melde("an", l.lc[0] & 0377, l.lc[1] & 0377);
	if (argv[1][0] == '-') {
		if ((job = fork()) == 0) {
			out("R0\r\n");
			lies("nojob");
			exit(0);
		}
		melde("T0", st(WUNTR), 0);
	}
	/* the shell */
	signal(SIGTSTP, SIGIGN);
	signal(SIGTTIN, SIGIGN);
	signal(SIGTTOU, SIGIGN);
	setpgrp(0, me);
	fg(me);
	p = 0;
	ioctl(0, GPGRP, &p);
	melde("grp", p == me, getpgrp(0) == me);
	/* T1: the stop character stops the foreground job */
	if (start(1) == 0) {
		out("R1\r\n");
		lies("got");
		exit(7);
	}
	melde("T1", st(WUNTR), 0);
	/* T2: continued in the background it stops on the read */
	fg(me);
	killpg(job, SIGCONT);
	melde("T2", st(WUNTR), 0);
	/* T3: continued in the foreground it reads */
	fg(job);
	out("R2\r\n");
	killpg(job, SIGCONT);
	melde("T3", st(0), 0);
	fg(me);
	/* T4: a background job that writes is stopped with LTOSTOP only */
	t = TOSTOP;
	ioctl(0, LBIS, &t);
	t = 0;
	ioctl(0, LGET, &t);
	if (start(0) == 0) {
		out("BG4\r\n");
		exit(0);
	}
	melde("T4", st(WUNTR), t);
	t = TOSTOP;
	ioctl(0, LBIC, &t);
	killpg(job, SIGCONT);
	melde("T4e", st(0), 0);
	/* T5: a background job that changes the terminal is stopped, LTOSTOP or not */
	ioctl(0, TCGETP, &sg);
	if (start(0) == 0) {
		ioctl(0, TCSETP, &sg);
		exit(0);
	}
	melde("T5", st(WUNTR), 0);
	kill(job, SIGKILL);
	st(0);
	/* T6: without LTOSTOP the background job writes */
	if (start(0) == 0) {
		out("BG6\r\n");
		exit(0);
	}
	melde("T6", st(WUNTR), 0);
	/* T7: a background job that ignores SIGTTOU changes the terminal, SIGTTIN ignored: EIO */
	t = TOSTOP;
	ioctl(0, LBIS, &t);
	if (start(0) == 0) {
		signal(SIGTTOU, SIGIGN);
		signal(SIGTTIN, SIGIGN);
		out("BG7\r\n");
		s = ioctl(0, TCSETP, &sg);
		melde("T7i", s, 0);
		lies("T7r");
		exit(0);
	}
	melde("T7", st(WUNTR), 0);
	/* the same with both signals blocked */
	if (start(0) == 0) {
		sigblock((1L << (SIGTTOU - 1)) | (1L << (SIGTTIN - 1)));
		s = ioctl(0, TCSETP, &sg);
		melde("T7bi", s, 0);
		lies("T7br");
		exit(0);
	}
	melde("T7b", st(WUNTR), 0);
	/* setpgrp(0, 0) leaves job control: not stopped any more */
	if (start(0) == 0) {
		setpgrp(0, 0);
		s = ioctl(0, TCSETP, &sg);
		melde("T7z", s, 0);
		exit(0);
	}
	melde("T7y", st(WUNTR), 0);
	ioctl(0, LBIC, &t);
	/* T8: an orphaned background job: EIO */
	if (start(0) == 0) {
		if (fork() == 0) {
			sleep(3);
			lies("T8r");
			exit(0);
		}
		exit(0);
	}
	st(0);
	sleep(8);
	/* T9: the stop character stops a whole group (two processes), fg continues both */
	if (start(1) == 0) {
		if ((n = fork()) == 0) {
			sleep(1000);
			exit(0);
		}
		out("R9\r\n");
		lies("got9");
		kill(n, SIGKILL);
		while (wait(&s) != n)
			;
		melde("T9k", s, 0);
		exit(0);
	}
	melde("T9", st(WUNTR), 0);
	fg(me);
	fg(job);
	out("R10\r\n");
	killpg(job, SIGCONT);
	melde("T9e", st(0), 0);
	/* T10: suspend off again: ^Z is the end of file as under sh */
	fg(me);
	suspc(-1);
	setc(032);
	if (start(1) == 0) {
		out("R11\r\n");
		lies("T10r");
		exit(0);
	}
	melde("T10", st(WUNTR), 0);
	fg(me);
	/* the group of the terminal: not on another terminal, not of another user */
	if ((job = fork()) == 0) {
		setuid(5);
		n = me;
		s = ioctl(0, SPGRP, &n);
		melde("fremd", s, errno);
		exit(0);
	}
	st(0);
	melde("ende", 0, 0);
	fclose(res);
	out("FERTIG\r\n");
	exit(0);
}
