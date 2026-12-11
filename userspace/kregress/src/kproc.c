/* kproc.c -- Plan 60 R2, group PROC: fork / exec / wait / exit status / zombies / orphans / getpid / nice.
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as  /mnt/kproc  (it execs itself as /mnt/kproc <mode> for the exec checks).  Self checking, nothing left behind.
 * Needs the helper src/kgetppid.s (getppid(): the MUTOS libc has none).
 */
#include <stdio.h>
#include <signal.h>

extern int errno;
char *me = "/mnt/kproc";
char big[70][81];	/* argument strings of the exec checks (global: the process stack is small) */
char *av[80];

ok(n)
char *n;
{
	printf("%s: ok\n", n);
	fflush(stdout);
}

/* a system call failed unexpectedly: report the raw error */
sysbad(n, e)
char *n;
int e;
{
	printf("%s: rc=-1 errno=%d\n", n, e);
	fflush(stdout);
}

/* value check: got must equal want */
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

/* expected failure of a system call: rc must be -1 with errno want */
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

/* child side of the exec checks: argv[1] is the mode */
child(argc, argv)
int argc;
char **argv;
{
	int i, n, l, k;
	char *p, *e;

	if (strcmp(argv[1], "exit42") == 0)
		exit(42);
	if (strcmp(argv[1], "args") == 0) {
		/* argv[2] = number of strings, argv[3] = length of each, string i = len copies of 'a' + i % 26 */
		n = atoi(argv[2]);
		l = atoi(argv[3]);
		if (argc != n + 4)
			exit(1);
		for (i = 0; i < n; i++) {
			p = argv[4 + i];
			if (strlen(p) != l)
				exit(2);
			for (k = 0; k < l; k++)
				if (p[k] != 'a' + i % 26)
					exit(3);
		}
		e = getenv("KRENV");
		if (e == 0 || strcmp(e, "val") != 0)
			exit(4);
		exit(0);
	}
	exit(99);
}

/* build av[0..3+n] = kproc args <n> 80 <n strings>, terminated by 0 */
mkargs(n, cnt)
char *n;
int cnt;
{
	int i, k;

	for (i = 0; i < cnt; i++) {
		for (k = 0; k < 80; k++)
			big[i][k] = 'a' + i % 26;
		big[i][80] = 0;
		av[4 + i] = big[i];
	}
	av[0] = "kproc";
	av[1] = "args";
	av[2] = n;
	av[3] = "80";
	av[4 + cnt] = 0;
}

main(argc, argv)
int argc;
char **argv;
{
	int pid, w, st, i, rc, p[2], me0, seen;
	int ps[3];
	char *ev[2];

	if (argc > 1)
		child(argc, argv);

	/* wait without children: -1 ECHILD (10) */
	rc = wait(&st);
	chkerr("wait_nochild", rc, errno, 10);

	/* fork + exit(7) + wait: wait returns the child pid, status = exit code << 8 */
	pid = fork();
	if (pid == 0)
		exit(7);
	if (pid < 0)
		sysbad("fork_exit", errno);
	else {
		w = wait(&st);
		chk("fork_wait_pid", w, pid);
		chk("fork_exit_stat", st, 7 << 8);
	}

	/* pid relations: the child sees its own pid as fork() returned it, and the parent as getppid() */
	me0 = getpid();
	pipe(p);
	pid = fork();
	if (pid == 0) {
		close(p[0]);
		i = getpid();
		write(p[1], (char *)&i, sizeof i);
		i = getppid();
		write(p[1], (char *)&i, sizeof i);
		exit(0);
	}
	close(p[1]);
	rc = read(p[0], (char *)&w, sizeof w);
	chk("pid_child_self", rc == sizeof w && w == pid, 1);
	rc = read(p[0], (char *)&w, sizeof w);
	chk("pid_child_ppid", rc == sizeof w && w == me0, 1);
	close(p[0]);
	reap(pid);
	chk("pid_distinct", pid != me0 && pid > 1, 1);

	/* exec: the child execs itself with mode exit42; the exit status passes through exec */
	pid = fork();
	if (pid == 0) {
		execl(me, "kproc", "exit42", (char *)0);
		exit(98);
	}
	st = reap(pid);
	chk("exec_status", st, 42 << 8);

	/* exec of a missing file: -1 ENOENT (2), the process goes on */
	rc = execl("/mnt/nonexist", "x", (char *)0);
	chkerr("exec_noent", rc, errno, 2);

	/* exec of a file without execute permission (/etc/passwd is plain data): -1 EACCES (13) */
	rc = execl("/etc/passwd", "x", (char *)0);
	chkerr("exec_noexec", rc, errno, 13);

	/* exec with a large argument list: 50 strings of 80 characters (4000 bytes + terminators, below NCARGS 5120)
	   and an environment variable; the child verifies every character */
	mkargs("50", 50);
	ev[0] = "KRENV=val";
	ev[1] = 0;
	pid = fork();
	if (pid == 0) {
		execve(me, av, ev);
		exit(98);
	}
	st = reap(pid);
	chk("exec_bigargs", st, 0);

	/* argument list above NCARGS (5120): 70 strings of 80 characters = 5670 bytes -> -1 E2BIG (7);
	   reported through the exit status of the forked child (60 + errno) */
	mkargs("70", 70);
	pid = fork();
	if (pid == 0) {
		rc = execve(me, av, ev);
		exit(rc == -1 ? 60 + errno : 97);
	}
	st = reap(pid);
	chk("exec_toobig", st, (60 + 7) << 8);

	/* zombie: an exited child stays in the process table (kill(pid,0) finds it) until wait, then it is gone */
	pid = fork();
	if (pid == 0)
		exit(0);
	sleep(1);		/* the child has certainly exited */
	rc = kill(pid, 0);
	chk("zombie_present", rc, 0);
	w = wait(&st);
	rc = kill(pid, 0);
	chkerr("zombie_gone", rc, errno, 3);

	/* three children with exit codes 1, 2, 3: all collected, each pid once, then ECHILD */
	for (i = 0; i < 3; i++) {
		ps[i] = fork();
		if (ps[i] == 0)
			exit(i + 1);
	}
	seen = 0;
	for (i = 0; i < 3; i++) {
		w = wait(&st);
		if (w == ps[0] && st == (1 << 8))
			seen |= 1;
		else if (w == ps[1] && st == (2 << 8))
			seen |= 2;
		else if (w == ps[2] && st == (3 << 8))
			seen |= 4;
	}
	chk("wait_three", seen, 7);
	rc = wait(&st);
	chkerr("wait_none_left", rc, errno, 10);

	/* orphan: a grandchild whose parent has exited is adopted by init (pid 1); it reports getppid() */
	pipe(p);
	pid = fork();
	if (pid == 0) {
		w = fork();
		if (w == 0) {
			close(p[0]);
			sleep(2);	/* the middle process has exited by now */
			i = getppid();
			write(p[1], (char *)&i, sizeof i);
			exit(0);
		}
		exit(0);
	}
	close(p[1]);
	reap(pid);
	rc = read(p[0], (char *)&w, sizeof w);
	chk("orphan_init", rc == sizeof w && w == 1, 1);
	close(p[0]);

	/* nice: returns 0 for root (also with a negative value); as non-root a negative value fails: kernel nice() calls
	   suser(), which sets EPERM, and the libc stub returns -1 (the priority is then clamped to 0 and still changed
	   by the positive part).  A child does it so this process stays fast. */
	pid = fork();
	if (pid == 0) {
		rc = nice(5);
		if (rc != 0)
			exit(1);
		rc = nice(-3);
		if (rc != 0)
			exit(2);
		setuid(1000);
		rc = nice(-10);
		exit(rc == -1 && errno == 1 ? 0 : 3);
	}
	st = reap(pid);
	chk("nice_ret", st, 0);

	/* last line: shows that the program ran to its end (a crash or hang leaves it out) */
	ok("end");
	exit(0);
}
