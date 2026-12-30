/* kfork.c -- Plan 60 R2, group PROC: fork up to the limits.  Root is limited by the process table (NPROC 30) or by free
 * swap space (fork reserves swap for the image first, ENOMEM); a non-root user additionally by MAXUPRC (15, since
 * plan 71 C6 NPROC on the plus kernel) and by the last table entry (sys1.c: u_uid != 0 && (p2 == &proc[NPROC-1] ||
 * count > MAXUPRC)).  A kernel that hands out memory as it is used (plan 68 M2, NPROC 50)
 * runs into the process table.  On the original kernel the swap limit comes first (measured 12
 * children as root, 11 as user: ENOMEM, not EAGAIN), so NPROC/MAXUPRC themselves are not reached.
 *
 * Children block in read() on a pipe and leave when the parent closes the write end; the parent reaps all of them and
 * checks that fork works again.  The number of children that fit depends on the processes already running (init, sh,
 * ...), so the count itself goes to stderr (an info file); stdout only says whether the limit behaved.
 * Output: "name: ok" | "name: FAIL ..." | "name: rc=-1 errno=N".
 */
#include <stdio.h>

extern int errno;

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

/* Fork children until fork() fails; each child closes the write end and waits for EOF on the read end.
   Returns the number of children; *e gets the errno of the failing fork().  uid != 0: setuid() first (done by the caller). */
swarm(rd, wr, e)
int rd, wr, *e;
{
	int n, pid;
	char c;

	n = 0;
	for (;;) {
		pid = fork();
		if (pid == 0) {
			close(wr);
			read(rd, &c, 1);	/* blocks until the parent closes wr; then 0 = EOF */
			_exit(0);
		}
		if (pid < 0) {
			*e = errno;
			return n;
		}
		n++;
	}
}

/* close the write end (children see EOF), reap n children, count clean exits */
drain(wr, n)
int wr, n;
{
	int i, st, good;

	close(wr);
	good = 0;
	for (i = 0; i < n; i++)
		if (wait(&st) > 0 && st == 0)
			good++;
	return good;
}

main(argc, argv)
int argc;
char **argv;
{
	int p[2], n, e, good, pid, st, w, nroot, nuser, eroot, euser;

	/* phase 1: as root, fork until fork() fails.  The limit that is hit first on the original kernel is NOT the process
	   table: fork() first reserves swap space for the image (sys1.c: malloc(swapmap, size) -> ENOMEM 12) and the swap is
	   only 244 blocks; with enough swap it is the table (NPROC 30) -> EAGAIN 11.  Both are accepted, the number goes
	   to the info file. */
	pipe(p);
	e = 0;
	n = swarm(p[0], p[1], &e);
	nroot = n;
	eroot = e;
	chk("fork_root_limit", e == 11 || e == 12, 1);
	chk("fork_root_count", n >= 5 && n < 50, 1);	/* 50 = NPROC of the largest kernel */
	good = drain(p[1], n);
	chk("fork_root_reaped", good, n);
	close(p[0]);

	/* everything is free again: one more fork works, the child is reaped */
	pid = fork();
	if (pid == 0)
		_exit(0);
	w = wait(&st);
	chk("fork_again", pid > 0 && w == pid && st == 0, 1);

	/* phase 2: a non-root user (setuid in a child, plan 60 section 8 item 2) is limited by MAXUPRC or the last table entry
	   (EAGAIN) or, as above, by the swap (ENOMEM).  The child reports through its exit status: bit 0 = limit errno was 11 or 12,
	   bit 1 = all children left cleanly, bit 2 = errno was 11, bits 3.. = number of children. */
	pid = fork();
	if (pid == 0) {
		pipe(p);
		setuid(1000);
		e = 0;
		n = swarm(p[0], p[1], &e);
		good = drain(p[1], n);
		_exit((e == 11 || e == 12 ? 1 : 0) | (good == n ? 2 : 0) | (e == 11 ? 4 : 0) | (n << 3));
	}
	w = wait(&st);
	st = (st >> 8) & 0377;
	nuser = st >> 3;
	euser = st & 4 ? 11 : 12;
	chk("fork_user_limit", st & 1, 1);
	chk("fork_user_reaped", (st & 2) >> 1, 1);
	chk("fork_user_count", nuser >= 5 && nuser < 50, 1);	/* 50 = NPROC of the largest kernel; MAXUPRC: test_plus_c6.py */

	/* the counts go to stderr (info file, not compared) */
	fprintf(stderr, "root: %d children, limit errno %d; user: %d children, limit errno %d\n", nroot, eroot, nuser, euser);

	/* all free again, also after the user limit */
	pid = fork();
	if (pid == 0)
		_exit(0);
	w = wait(&st);
	chk("fork_final", pid > 0 && w == pid && st == 0, 1);
	/* last line: shows that the program ran to its end (a crash or hang leaves it out) */
	ok("end");
	exit(0);
}
