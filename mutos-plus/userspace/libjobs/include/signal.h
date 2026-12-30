/*
 * MUTOS-plus (plan 69): <signal.h> with the job control signals and the signal masks of the EM1024 kernel.  1..15 as
 * V7; the numbers 17..22 are those of 2.11BSD.  Not installed yet (libc.a and /usr/include come with E3b).
 */
#define NSIG 17		/* V7: the signals 1..16 */
#define NSIGX 23	/* with job control */

#define	SIGHUP	1	/* hangup */
#define	SIGINT	2	/* interrupt */
#define	SIGQUIT	3	/* quit */
#define	SIGILL	4	/* illegal instruction (not reset when caught) */
#define	SIGTRAP	5	/* trace trap (not reset when caught) */
#define	SIGIOT	6	/* IOT instruction */
#define	SIGEMT	7	/* EMT instruction */
#define	SIGFPE	8	/* floating point exception */
#define	SIGKILL	9	/* kill (cannot be caught or ignored) */
#define	SIGBUS	10	/* bus error */
#define	SIGSEGV	11	/* segmentation violation */
#define	SIGSYS	12	/* bad argument to system call */
#define	SIGPIPE	13	/* write on a pipe with no one to read it */
#define	SIGALRM	14	/* alarm clock */
#define	SIGTERM	15	/* software termination signal from kill */
#define	SIGSTOP	17	/* stop (cannot be caught, ignored or blocked) */
#define	SIGTSTP	18	/* stop from the terminal */
#define	SIGCONT	19	/* continue a stopped process */
#define	SIGCHLD	20	/* child stopped or ended */
#define	SIGTTIN	21	/* background read of the terminal */
#define	SIGTTOU	22	/* background write of the terminal */

int	(*signal())();
#define	SIG_DFL	(int (*)())0
#define	SIG_IGN	(int (*)())1

#define	sigmask(s)	(1L << ((s) - 1))

struct sigvec {
	int	(*sv_handler)();
	long	sv_mask;	/* blocked while the handler runs, besides the signal */
	int	sv_onstack;	/* not supported, 0 */
};

long	sigblock(), sigsetmask();
