/* ksig.c -- Plan 60 R2, group SIG: kill, signal (catch / ignore / default / reset after delivery), exit status with the
 * signal number, core file on SIGQUIT, alarm + pause, EINTR of read and wait.
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/ksig; it execs itself as "/mnt/ksig ignchk" for the check that SIG_IGN survives exec.
 * Wait status: low 7 bits = signal, 0200 = core dumped, bits 8..15 = exit code.
 */
#include <stdio.h>
#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>

extern int errno;
long time();
int flag;	/* set by the handler */
int cnt;

ok(n)
char *n;
{
	printf("%s: ok\n", n);
	fflush(stdout);
}

chk(n, got, want)
char *n;
int got, want;
{
	if (got == want)
		ok(n);
	else {
		printf("%s: FAIL got=%d want=%d\n", n, got, want);
		fflush(stdout);
	}
}

chkerr(n, rc, e, want)
char *n;
int rc, e, want;
{
	if (rc == -1 && e == want)
		ok(n);
	else {
		printf("%s: FAIL rc=%d errno=%d want errno=%d\n", n, rc, e, want);
		fflush(stdout);
	}
}

/* wait for the given pid, return its status word or -1 */
reap(pid)
int pid;
{
	int st, w;

	for (;;) {
		w = wait(&st);
		if (w == pid)
			return st;
		if (w == -1)
			return -1;
	}
}

hand(s)
int s;
{
	flag++;
}

/* handler that does not re-arm: V7 resets the action to SIG_DFL on delivery */
hand1(s)
int s;
{
	cnt++;
}

main(argc, argv)
int argc;
char **argv;
{
	int pid, st, rc, p[2], e;
	long t0;
	char c;
	struct stat sbuf;

	/* mode of the exec check: SIGTERM was ignored by the parent; ignoring must survive exec, so this survives the kill */
	if (argc > 1 && strcmp(argv[1], "ignchk") == 0) {
		kill(getpid(), SIGTERM);
		exit(5);
	}

	/* signal() argument errors: signal 0, NSIG and SIGKILL cannot be set: -1 EINVAL (22) */
	rc = (int)signal(0, SIG_IGN);
	chkerr("sig_range_0", rc, errno, 22);
	rc = (int)signal(NSIG, SIG_IGN);
	chkerr("sig_range_nsig", rc, errno, 22);
	rc = (int)signal(SIGKILL, SIG_IGN);
	chkerr("sig_kill_einval", rc, errno, 22);

	/* kill of a process that does not exist: -1 ESRCH (3) */
	rc = kill(30000, 0);
	chkerr("kill_esrch", rc, errno, 3);

	/* non-root cannot signal a process of another user (init, pid 1): the scan skips it, so -1 ESRCH (kernel kill()) */
	pid = fork();
	if (pid == 0) {
		setuid(1000);
		rc = kill(1, 0);
		exit(rc == -1 ? errno : 0);
	}
	st = reap(pid);
	chk("kill_other_user", st, 3 << 8);

	/* catch: the child installs a handler, tells the parent, and pauses; kill delivers, the handler runs, pause returns */
	pipe(p);
	pid = fork();
	if (pid == 0) {
		close(p[0]);
		signal(SIGTERM, hand);
		write(p[1], "r", 1);
		pause();
		/* the libc stub of pause() has no error exit (no cerror): rc and errno are not set, so only the handler is checked */
		exit(flag == 1 ? 0 : 1);
	}
	close(p[1]);
	read(p[0], &c, 1);
	/* the child's write wakes us before it may have reached pause(): a signal sent now would run the handler first and
	   leave the child in pause() for good (seen with the EM1024 kernel, plan 61 T5).  Give it time to get there. */
	t0 = time((long *)0);
	while (time((long *)0) < t0 + 2)
		;
	rc = kill(pid, SIGTERM);
	chk("kill_rc", rc, 0);
	st = reap(pid);
	chk("sig_catch", st, 0);
	close(p[0]);

	/* handler reset: V7 sets the action back to default when the handler is called; a second SIGTERM then kills
	   the child (status = 15).  The child sends both signals to itself. */
	pid = fork();
	if (pid == 0) {
		signal(SIGTERM, hand1);
		kill(getpid(), SIGTERM);	/* caught: cnt = 1 */
		if (cnt != 1)
			exit(1);
		kill(getpid(), SIGTERM);	/* default action now: terminate */
		exit(2);
	}
	st = reap(pid);
	chk("sig_reset", st, SIGTERM);

	/* ignore: the child ignores SIGTERM, signals itself, survives; the old action is returned by signal() */
	pid = fork();
	if (pid == 0) {
		rc = (int)signal(SIGTERM, SIG_IGN);	/* previous action: SIG_DFL = 0 */
		if (rc != 0)
			exit(1);
		kill(getpid(), SIGTERM);
		exit(5);
	}
	st = reap(pid);
	chk("sig_ignore", st, 5 << 8);

	/* ignore survives exec (action 1 stays), handled signals are reset by exec; the child execs "ksig ignchk" */
	pid = fork();
	if (pid == 0) {
		signal(SIGTERM, SIG_IGN);
		execl("/mnt/ksig", "ksig", "ignchk", (char *)0);
		exit(99);
	}
	st = reap(pid);
	chk("sig_ign_exec", st, 5 << 8);

	/* default action: SIGTERM and SIGHUP terminate, status = signal number */
	pid = fork();
	if (pid == 0) {
		kill(getpid(), SIGHUP);
		exit(0);
	}
	st = reap(pid);
	chk("sig_dfl_hup", st, SIGHUP);

	/* SIGKILL cannot be caught: a sleeping child is killed from outside, status 9 */
	pipe(p);
	pid = fork();
	if (pid == 0) {
		close(p[0]);
		write(p[1], "r", 1);
		pause();
		exit(0);
	}
	close(p[1]);
	read(p[0], &c, 1);
	kill(pid, SIGKILL);
	st = reap(pid);
	chk("sig_dfl_kill", st, SIGKILL);
	close(p[0]);

	/* SIGQUIT: terminates with core dump: status 3 | 0200, file "core" in the current directory (chdir /tmp first);
	   the file is then removed */
	unlink("/tmp/core");
	pid = fork();
	if (pid == 0) {
		chdir("/tmp");
		kill(getpid(), SIGQUIT);
		exit(0);
	}
	st = reap(pid);
	chk("sig_quit_stat", st, SIGQUIT | 0200);
	rc = stat("/tmp/core", &sbuf);
	chk("sig_quit_core", rc == 0 && sbuf.st_size > 0, 1);
	unlink("/tmp/core");

	/* alarm + pause: alarm(1) delivers SIGALRM after one second, the handler runs and pause returns (the libc stub
	   gives no error code, see sig_catch) */
	flag = 0;
	signal(SIGALRM, hand);
	alarm(1);
	pause();
	chk("alarm_pause", flag, 1);

	/* alarm(0) cancels a pending alarm: alarm(1), alarm(0), then 3 seconds of polling time(): the handler never runs
	   (the libc alarm() stub does not copy the old value to the return register, so the remaining time is not checked) */
	flag = 0;
	signal(SIGALRM, hand);
	alarm(1);
	alarm(0);
	t0 = time((long *)0);
	while (time((long *)0) < t0 + 3)
		;
	chk("alarm_cancel", flag, 0);

	/* a signal interrupts read() on an empty pipe (writer end open in this process): -1 EINTR (4) */
	pipe(p);
	flag = 0;
	signal(SIGALRM, hand);	/* V7 resets the action after each delivery: arm again */
	alarm(1);
	rc = read(p[0], &c, 1);
	e = errno;
	chk("sig_eintr_read", rc == -1 && e == 4 && flag == 1, 1);
	close(p[0]);
	close(p[1]);

	/* a signal interrupts wait() while a child lives: -1 EINTR (4); the child is then killed and reaped */
	pipe(p);
	pid = fork();
	if (pid == 0) {
		close(p[0]);
		write(p[1], "r", 1);
		pause();
		exit(0);
	}
	close(p[1]);
	read(p[0], &c, 1);
	flag = 0;
	signal(SIGALRM, hand);
	alarm(1);
	rc = wait(&st);
	e = errno;
	chk("sig_eintr_wait", rc == -1 && e == 4 && flag == 1, 1);
	kill(pid, SIGKILL);
	st = reap(pid);
	chk("sig_kill_reaped", st, SIGKILL);
	close(p[0]);

	/* last line: shows that the program ran to its end (a crash or hang leaves it out) */
	ok("end");
	exit(0);
}
