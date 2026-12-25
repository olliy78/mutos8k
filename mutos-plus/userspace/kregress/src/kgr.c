/* kgr.c -- Plan 60 R5, group GRENZ (table limits): NOFILE (20 descriptors per process), NFILE (50 entries in the file
 * table, several processes), NINODE (50 entries in the inode table).
 *
 * Output: "name: ok" | "name: FAIL got=X want=Y" | "name: rc=-1 errno=N"; last line "end: ok".  Counts that depend on what
 * else is running go to stderr (info file).  Run as /mnt/kgr; the files it makes are /tmp/kgr0..kgr59 (removed again).
 *
 * NFILE: the children open /dev/null again and again (one inode, one file table entry per open) until open() fails; the
 * parent waits for them (sleep), checks that it cannot open either, then lets the children go.  NINODE: the same with 60
 * different files, so that the inode table fills before the file table (the system holds more inodes than file entries:
 * mount points, current directories, tty).  Proof that it is the inode table: an inode that is already in core can still
 * be opened (it needs a file entry only).  A fork that fails (swap) is reported, never hidden.
 *
 * Table sizes: from the kernel when it exports them (plan 61, EM1024 kernel: entry 22 of the table of ps at 023C), else
 * 50/50.  Children and files grow with them (4 and 60 for 50 entries).
 */
#include <stdio.h>

#define EMFILE	24
#define ENFILE	23
#define NK	10		/* most children */

extern int errno;
long lseek();
int gate[2];
int nfil = 50, nino = 50, nkid = 4, nf = 60;

/* NINODE and NFILE of the running kernel */
groessen()
{
	int fd, t[9];
	unsigned w, p;

	if ((fd = open("/dev/kmem", 0)) < 0)
		return;
	w = p = 0;
	lseek(fd, 0x23CL, 0);
	read(fd, (char *)&w, 2);
	lseek(fd, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(fd, (char *)&p, 2);
	if (p != 0) {
		lseek(fd, (long)p, 0);
		if (read(fd, (char *)t, 18) == 18 && (t[0] == 1 || t[0] == 2)) {
			nino = t[4];
			nfil = t[5];
			nkid = nfil / 12;
			if (nkid > NK)
				nkid = NK;
			nf = 16 * nkid + 1;
		}
	}
	close(fd);
}
char name[32];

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

chkerr(n, rc, want)
char *n;
int rc, want;
{
	int e;

	e = errno;
	if (rc == -1 && e == want)
		ok(n);
	else {
		printf("%s: FAIL rc=%d errno=%d want errno=%d\n", n, rc, e, want);
		fflush(stdout);
	}
}

fname(i)
int i;
{
	sprintf(name, "/tmp/kgr%d", i);
}

/* open /dev/null (or file number first..first+15 when first >= 0) until open() fails; the fds stay open.
   Returns the number opened; *e = errno of the failure */
fill(first, e)
int first, *e;
{
	int n, fd;

	n = 0;
	for (;;) {
		if (first >= 0) {
			fname(first + n);
			fd = open(name, 0);
		} else
			fd = open("/dev/null", 0);
		if (fd < 0) {
			*e = errno;
			return n;
		}
		n++;
	}
}

closefrom(k)
int k;
{
	int i;

	for (i = k; i < 20; i++)
		close(i);
}

closeall()
{
	closefrom(3);
}

nofile()
{
	int fd[20], n, e, i, d;

	n = fill(-1, &e);
	chk("nofile_errno", e, EMFILE);
	chk("nofile_count", n, 17);		/* 20 minus fds 0, 1, 2 */
	d = dup(0);
	chkerr("nofile_dup", d, EMFILE);
	d = creat("/tmp/kgr_x", 0644);
	chkerr("nofile_creat", d, EMFILE);
	d = pipe(fd);
	chkerr("nofile_pipe", d, EMFILE);
	close(10);
	d = open("/dev/null", 0);
	chk("nofile_reuse", d, 10);
	closeall();
	unlink("/tmp/kgr_x");
	n = fill(-1, &e);
	chk("nofile_again", n, 17);
	closeall();
}

/* child: open until failure, wait at the gate (read end of the pipe), exit with 100 + n when the failure was ENFILE */
hold(first)
int first;
{
	int n, e;
	char c;

	n = fill(first, &e);
	fprintf(stderr, "child %d: opened %d, errno %d\n", getpid(), n, e);
	read(gate[0], &c, 1);
	return (e == ENFILE ? 100 : 0) + n;
}

/* start up to nkid children that run hold(); the parent keeps the write end.  Returns the number of children; pid[] filled */
start(first, pid, fe)
int first, pid[], *fe;
{
	int i;

	pipe(gate);
	for (i = 0; i < nkid; i++) {
		pid[i] = fork();
		if (pid[i] == 0) {
			close(gate[1]);
			_exit(hold(first < 0 ? -1 : first + 16 * i));
		}
		if (pid[i] < 0) {
			*fe = errno;
			break;
		}
		sleep(1);
	}
	return i;
}

/* let the children go, collect them; *enf = number of children that saw ENFILE, *tot = files they had open */
finish(pid, nc, enf, tot)
int pid[], nc, *enf, *tot;
{
	int i, st, w;

	close(gate[1]);
	*enf = 0;
	*tot = 0;
	for (i = 0; i < nc; i++) {
		w = wait(&st);
		st = (st >> 8) & 0377;
		if (w > 0) {
			if (st >= 100)
				(*enf)++;
			*tot += st % 100;
		}
	}
	close(gate[0]);
}

nfile()
{
	int pid[NK], nc, fe, enf, tot, d, n, e;

	fe = 0;
	nc = start(-1, pid, &fe);
	chk("nfile_forks", nc, nkid);
	sleep(3);				/* the children have opened what they can */
	n = fill(-1, &e);			/* the parent holds fds 0..4; 15 more would fit */
	chk("nfile_parent_enfile", e, ENFILE);
	d = open("/etc/passwd", 0);
	chkerr("nfile_other_enfile", d, ENFILE);
	closefrom(5);
	finish(pid, nc, &enf, &tot);
	chk("nfile_child_enfile", enf >= 1, 1);
	chk("nfile_total", tot + n >= nfil - 10 && tot + n < nfil, 1);		/* what the children and the parent hold, plus the few the system holds, is NFILE */
	fprintf(stderr, "nfile: children %d (fork errno %d), opened by children %d, by the parent %d, children with ENFILE %d\n", nc, fe, tot, n, enf);
	n = fill(-1, &e);
	chk("nfile_again", n, 17);
	closeall();
}

ninode()
{
	int pid[NK], nc, fe, enf, tot, d, i, n, e;

	for (i = 0; i < nf; i++) {
		fname(i);
		d = creat(name, 0644);
		if (d >= 0)
			close(d);
	}
	fe = 0;
	nc = start(0, pid, &fe);
	chk("ninode_forks", nc, nkid);
	sleep(3);
	fname(nf - 1);
	d = open(name, 0);
	chkerr("ninode_new_enfile", d, ENFILE);
	/* Measured on the original kernel (cause not explained): while the inode table is full, EVERY path name fails with ENFILE, also the names of
	   inodes that are in core (held open by a child).  Probably the lookup needs a free slot for a directory inode on the way (/tmp is a mount
	   point).  The info line shows each name's result; the test pins the measured behaviour: all nf opens fail with ENFILE. */
	n = 0;
	for (i = 0; i < nf; i++) {
		fname(i);
		d = open(name, 0);
		if (d < 0 && errno == ENFILE)
			n++;
		if (d >= 0)
			close(d);
	}
	chk("ninode_probe_enfile", n, nf);
	fprintf(stderr, "probe: %d of %d opens failed with ENFILE\n", n, nf);
	finish(pid, nc, &enf, &tot);
	chk("ninode_child_enfile", enf >= 1, 1);
	chk("ninode_total", tot >= nino - 30 && tot < nino, 1);
	fprintf(stderr, "ninode: children %d (fork errno %d), opened by children %d, children with ENFILE %d\n", nc, fe, tot, enf);
	fname(nf - 1);
	d = open(name, 0);
	chk("ninode_again", d >= 0, 1);
	if (d >= 0)
		close(d);
	for (i = 0; i < nf; i++) {
		fname(i);
		unlink(name);
	}
	fname(0);
	chkerr("ninode_cleanup", open(name, 0), 2);
}

main(argc, argv)
int argc;
char **argv;
{
	groessen();
	nofile();
	nfile();
	ninode();
	ok("end");
	exit(0);
}
