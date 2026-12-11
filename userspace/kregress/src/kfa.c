/* kfa.c -- Plan 60 R3, group FS: attributes: chmod/chown/umask, EACCES as uid 1000, stat fields, time stamps, descriptors (sections 7..11)
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/kfa.  Everything lives in /tmp/kfa.d (created here, removed at the end; leftovers of an aborted
 * earlier run are removed first).  No disk-full test (plan 60 section 8.3: that belongs to a separate disk, stage 2).
 * The root disk has no mkdir / rmdir / rm programs, so directories are made the V7 way (mknod with the directory
 * mode, then link "." and ".."), and removed with unlink.
 * Sections: 7 chmod/chown/umask  8 EACCES as uid 1000  9 stat fields  10 time stamps (time, utime, stime)  11 descriptors.
 * Parameter: a string of section characters (/mnt/kfa 12: sections 1 and 2; a = 10, b = 11) runs only those sections (debugging aid).
 */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>

#define EPERM	1
#define ENOENT	2
#define EBADF	9
#define EACCES	13
#define EEXIST	17
#define EXDEV	18
#define ENOTDIR	20
#define EISDIR	21
#define EINVAL	22
#define ESPIPE	29
#define DIRNAME "/tmp/kfa.d"

extern int errno;
long lseek(), time();
char *sel;
char buf[2048], buf2[2048];
char *D = DIRNAME;
char nm[80], nm2[80], nm3[80];

want(k)
int k;
{
	return sel == 0 || index(sel, k < 10 ? '0' + k : 'a' + k - 10) != 0;
}

ok(n)
char *n;
{
	printf("%s: ok\n", n);
	fflush(stdout);
}

/* int values (a result of a call that returns int, or a condition 0/1) */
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

/* long values: BOTH arguments must be long (cast or L suffix), there are no prototypes */
chkl(n, got, want)
char *n;
long got, want;
{
	if (got == want)
		ok(n);
	else {
		printf("%s: FAIL got=%ld want=%ld\n", n, got, want);
		fflush(stdout);
	}
}

/* rc must be -1 and errno must be want (errno is read first: no call between the failing call and chkerr) */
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

/* rc must not be -1 */
chkok(n, rc)
char *n;
int rc;
{
	int e;

	e = errno;
	if (rc != -1)
		ok(n);
	else {
		printf("%s: rc=-1 errno=%d\n", n, e);
		fflush(stdout);
	}
}

mcmp(a, b, n)
char *a, *b;
int n;
{
	while (n-- > 0)
		if (*a++ != *b++)
			return 1;
	return 0;
}

mset(a, c, n)
char *a;
int c, n;
{
	while (n-- > 0)
		*a++ = c;
}

/* number of bytes of b[0..n-1] that differ from c */
nz(b, c, n)
char *b;
int c, n;
{
	int i, k;

	k = 0;
	for (i = 0; i < n; i++)
		if (b[i] != c)
			k++;
	return k;
}

/* name = D/s (in nm) or D/s (in nm2) */
path(s)
char *s;
{
	sprintf(nm, "%s/%s", D, s);
	return 0;
}

path2(s)
char *s;
{
	sprintf(nm2, "%s/%s", D, s);
	return 0;
}

/* byte i of the pattern "seed": (i * 3 + seed) & 0377 (int arithmetic wraps, the low byte stays right) */
fillb(b, off, n, seed)
char *b;
int off, n, seed;
{
	int i;

	for (i = 0; i < n; i++)
		b[i] = ((off + i) * 3 + seed) & 0377;
}

/* number of wrong bytes in b[0..n-1] against the pattern starting at stream offset off */
badb(b, off, n, seed)
char *b;
int off, n, seed;
{
	int i, bad;

	bad = 0;
	for (i = 0; i < n; i++)
		if ((b[i] & 0377) != (((off + i) * 3 + seed) & 0377))
			bad++;
	return bad;
}

/* create D/s with n (< 32768) bytes of pattern; returns 0 or -1 */
mkfile(s, n, mode, seed)
char *s;
int n, mode, seed;
{
	int fd, i, m;

	path(s);
	fd = creat(nm, mode);
	if (fd < 0)
		return -1;
	for (i = 0; i < n; i += m) {
		m = n - i < sizeof buf ? n - i : sizeof buf;
		fillb(buf, i, m, seed);
		if (write(fd, buf, m) != m) {
			close(fd);
			return -1;
		}
	}
	close(fd);
	return 0;
}

/* V7 mkdir: mknod with the directory mode, then "." and ".." links; returns 0 or -1 (errno set) */
mkd(d, mode)
char *d;
int mode;
{
	char p[100], dn[100];
	int i, slash;

	slash = 0;
	for (i = 0; d[i]; i++)
		if (d[i] == '/')
			slash = i + 1;
	strncpy(p, d, slash);
	p[slash] = 0;
	strcat(p, ".");
	if (mknod(d, 040000 | mode, 0) < 0)
		return -1;
	sprintf(dn, "%s/.", d);
	if (link(d, dn) < 0)
		return -1;
	sprintf(dn, "%s/..", d);
	if (link(p, dn) < 0)
		return -1;
	return 0;
}

/* V7 rmdir of an empty directory: unlink ".", "..", the directory itself */
rmd(d)
char *d;
{
	char dn[100];
	int rc;

	sprintf(dn, "%s/.", d);
	rc = unlink(dn);
	sprintf(dn, "%s/..", d);
	rc |= unlink(dn);
	rc |= unlink(d);
	return rc;
}

/* remove directory d with everything below it, no complaints (cleanup also after an aborted earlier run) */
cleandir(d)
char *d;
{
	struct { unsigned short d_ino; char d_name[14]; } de;
	struct stat s;
	char f[120];
	char names[64][15];
	int fd, i, n;

	fd = open(d, 0);
	if (fd < 0)
		return;
	n = 0;
	while (read(fd, &de, 16) == 16) {
		if (de.d_ino == 0 || (de.d_name[0] == '.' && (de.d_name[1] == 0 || (de.d_name[1] == '.' && de.d_name[2] == 0))))
			continue;
		if (n < 64) {
			strncpy(names[n], de.d_name, 14);
			names[n][14] = 0;
			n++;
		}
	}
	close(fd);
	for (i = 0; i < n; i++) {
		sprintf(f, "%s/%s", d, names[i]);
		if (stat(f, &s) == 0 && (s.st_mode & S_IFMT) == S_IFDIR)
			cleandir(f);
		else
			unlink(f);
	}
	rmd(d);
}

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

/* run check k as uid 1000 in a child; returns its result (0 = the call worked, else errno) or -1 */
asuser(k)
int k;
{
	int pid, st;

	pid = fork();
	if (pid < 0)
		return -1;
	if (pid == 0) {
		if (setuid(1000) < 0)
			exit(200);
		exit(usercheck(k));
	}
	st = reap(pid);
	if (st == -1)
		return -1;
	return (st >> 8) & 0377;
}

/* result code of a call in the child: 0 when it worked, else errno (rcode is called with the result and must read errno first) */
rcode(rc)
int rc;
{
	int e;

	e = errno;
	return rc == -1 ? e : 0;
}

usercheck(k)
int k;
{
	int fd, r;
	long lt;

	switch (k) {
	case 1:
		path("priv");
		return rcode(open(nm, 0));
	case 2:
		path("pub");
		return rcode(open(nm, 1));
	case 3:
		path("pub");
		fd = open(nm, 0);
		r = rcode(fd);
		if (fd >= 0)
			close(fd);
		return r;
	case 4:
		path("own");
		fd = open(nm, 2);
		r = rcode(fd);
		if (fd >= 0)
			close(fd);
		return r;
	case 5:
		path("d700/f");
		return rcode(open(nm, 0));
	case 6:
		path("d755/n");
		return rcode(creat(nm, 0644));
	case 7:
		path("d777/n");
		fd = creat(nm, 0644);
		r = rcode(fd);
		if (fd < 0)
			return r;
		close(fd);
		return rcode(unlink(nm));
	case 8:
		path("d755/f");
		return rcode(unlink(nm));
	case 9:
		path("priv");
		return rcode(chmod(nm, 0777));
	case 10:
		path("own");
		return rcode(chmod(nm, 0644));
	case 11:
		path("own");
		return rcode(chown(nm, 1000, 5));
	case 12:
		path("nodev");
		return rcode(mknod(nm, 0100644, 0));
	case 13:
		path("priv");
		r = access(nm, 4);
		if (r != -1)
			return 99;
		if (errno != EACCES)
			return 98;
		path("pub");
		return rcode(access(nm, 4));
	case 14:
		lt = 600000000L;
		return rcode(stime(&lt));
	case 15:
		return rcode(setuid(0));
	case 16:
		path("link_u");
		path2("pub");
		return rcode(link(nm2, nm));
	}
	return 250;
}

sec7()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 7: chmod, chown, umask.  Only the permission bits (07777) change; V7 chown keeps the set-uid bit. */
	mkfile("c1", 10, 0644, 1);
	path("c1");
	chk("chmod_rc", chmod(nm, 0600), 0);
	stat(nm, &st);
	chk("chmod_mode", st.st_mode, 0100600);
	chmod(nm, 04755);
	stat(nm, &st);
	chk("chmod_suid", st.st_mode, 0104755);
	chmod(nm, 01777);
	stat(nm, &st);
	chk("chmod_sticky_root", st.st_mode & 07777, 01777);	/* root keeps the sticky bit (a user would lose it) */
	chmod(nm, 0666);
	rc = chmod("/tmp/kfa.d/missing", 0600);
	chkerr("chmod_noent", rc, ENOENT);
	chk("chown_rc", chown(nm, 1000, 50), 0);
	stat(nm, &st);
	chk("chown_ids", st.st_uid == 1000 && st.st_gid == 50, 1);
	chk("chown_keeps_mode", st.st_mode, 0100666);
	chmod(nm, 04755);
	chown(nm, 3, 4);
	stat(nm, &st);
	chk("chown_keeps_suid", st.st_mode, 0104755);
	unlink(nm);
	/* umask: returns the old mask; applies to creat */
	i = umask(077);
	k = umask(i);
	chk("umask_ret", k, 077);
	umask(077);
	chk("umask_creat", mkfile("c2", 1, 0666, 1), 0);
	path("c2");
	stat(nm, &st);
	chk("umask_mode", st.st_mode & 0777, 0600);
	unlink(nm);
	umask(022);
	mkfile("c2", 1, 0666, 1);
	stat(nm, &st);
	chk("umask_022", st.st_mode & 0777, 0644);
	unlink(nm);
	umask(0);
}

sec8()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 8: access as uid 1000 (a child does setuid(1000), plan 60 section 8.2).  The child reports 0 (the call worked) or the
	   errno.  Files: priv 0600 root, pub 0644 root, own 0600 uid 1000; directories d700 (0700), d755 (0755), d777 (0777). */
	mkfile("priv", 5, 0600, 1);
	mkfile("pub", 5, 0644, 1);
	mkfile("own", 5, 0600, 1);
	path("priv");
	chown(nm, 0, 77);
	path("pub");
	chown(nm, 0, 77);
	path("own");
	chown(nm, 1000, 77);
	path("d700");
	mkd(nm, 0700);
	mkfile("d700/f", 5, 0644, 1);
	path("d755");
	mkd(nm, 0755);
	mkfile("d755/f", 5, 0644, 1);
	path("d777");
	mkd(nm, 0777);
	chk("user_open_priv", asuser(1), EACCES);
	chk("user_write_pub", asuser(2), EACCES);
	chk("user_read_pub", asuser(3), 0);
	chk("user_own_rw", asuser(4), 0);
	chk("user_dir_search", asuser(5), EACCES);
	chk("user_dir_creat", asuser(6), EACCES);
	chk("user_dir_creat_ok", asuser(7), 0);
	chk("user_dir_unlink", asuser(8), EACCES);
	chk("user_chmod_other", asuser(9), EPERM);
	chk("user_chmod_own", asuser(10), 0);
	chk("user_chown", asuser(11), EPERM);
	chk("user_mknod", asuser(12), EPERM);	/* V7 mknod needs the super user, so mkdir is a privileged program */
	chk("user_access", asuser(13), 0);
	chk("user_stime", asuser(14), EPERM);
	chk("user_setuid_back", asuser(15), EPERM);
	chk("user_link", asuser(16), 0);	/* V7 link needs write permission in the target directory only; D is 0777 */
	path("link_u");
	unlink(nm);
	/* root is not stopped by the permission bits (only exec needs some x bit) */
	path("priv");
	chmod(nm, 0);
	fd = open(nm, 2);
	chkok("root_open_mode0", fd);
	close(fd);
	chk("root_access_rw", access(nm, 6), 0);
	chk("root_access_x", access(nm, 1), 0);		/* V7 access(): the super user passes every test */
	execl(nm, "x", 0);
	chkerr("root_exec_nobit", -1, EACCES);		/* execl returns only on failure; errno is that of the exec */
}

sec9()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 9: stat fields: type, mode, nlink, ids, size, device, i-number; fstat equals stat. */
	mkfile("s1", 321, 0640, 1);
	path("s1");
	chown(nm, 12, 34);
	stat(nm, &st);
	fd = open(nm, 0);
	fstat(fd, &st2);
	close(fd);
	chk("stat_fstat_same", st.st_dev == st2.st_dev && st.st_ino == st2.st_ino && st.st_mode == st2.st_mode && st.st_nlink == st2.st_nlink
	    && st.st_uid == st2.st_uid && st.st_gid == st2.st_gid && st.st_size == st2.st_size && st.st_mtime == st2.st_mtime
	    && st.st_ctime == st2.st_ctime, 1);
	chk("stat_type", st.st_mode & S_IFMT, S_IFREG);
	chk("stat_ids", st.st_uid == 12 && st.st_gid == 34, 1);
	chkl("stat_size", st.st_size, 321L);
	chk("stat_nlink", st.st_nlink, 1);
	stat(D, &sd);
	chk("stat_same_dev", st.st_dev == sd.st_dev, 1);
	chk("stat_ino_nonzero", st.st_ino > 1, 1);
	mkfile("s2", 1, 0644, 1);
	path2("s2");
	stat(nm2, &st2);
	chk("stat_ino_differ", st.st_ino != st2.st_ino, 1);
	stat("/tmp", &st2);
	stat("/mnt", &sd);
	chk("stat_dev_differ", st2.st_dev != sd.st_dev, 1);	/* /tmp and /mnt are two disks */
	chk("stat_dir_type", st2.st_mode & S_IFMT, S_IFDIR);
	stat("/", &st2);
	chk("stat_root_ino", st2.st_ino, 2);
	stat("/dev/null", &st2);
	chk("stat_chr_type", st2.st_mode & S_IFMT, S_IFCHR);
	stat("/dev/rk0", &st2);
	chk("stat_blk_type", st2.st_mode & S_IFMT, S_IFBLK);
	path("missing");
	rc = stat(nm, &st2);
	chkerr("stat_noent", rc, ENOENT);
	rc = fstat(99, &st2);
	chkerr("fstat_ebadf", rc, EBADF);
	stat(D, &sd);
	chk("stat_trailing_slash", stat("/tmp/kfa.d/", &st2) == 0 && st2.st_ino == sd.st_ino, 1);
	path("s1");
	unlink(nm);
	path("s2");
	unlink(nm);
}

sec10()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 10: time stamps.  A file made now carries the current time in all three stamps; a read raises atime only, a write mtime
	   and ctime, chmod and link only ctime; utime sets atime and mtime (ctime = now); stime (the `date` setting) moves the clock. */
	t0 = time((long *)0);
	mkfile("t1", 100, 0644, 1);
	t1 = time((long *)0);
	path("t1");
	stat(nm, &st);
	chk("time_create_mtime", st.st_mtime >= t0 && st.st_mtime <= t1, 1);
	chk("time_create_ctime", st.st_ctime >= t0 && st.st_ctime <= t1, 1);
	chk("time_create_atime", st.st_atime >= t0 && st.st_atime <= t1, 1);
	sleep(2);
	t0 = time((long *)0);
	fd = open(nm, 0);
	read(fd, buf, 10);
	close(fd);
	stat(nm, &st2);
	chk("time_read_atime", st2.st_atime >= t0 && st2.st_mtime == st.st_mtime && st2.st_ctime == st.st_ctime, 1);
	sleep(2);
	t0 = time((long *)0);
	fd = open(nm, 1);
	write(fd, "x", 1);
	close(fd);
	stat(nm, &st2);
	chk("time_write_mtime", st2.st_mtime >= t0 && st2.st_ctime >= t0, 1);
	sleep(2);
	t0 = time((long *)0);
	stat(nm, &st);
	chmod(nm, 0600);
	stat(nm, &st2);
	chk("time_chmod_ctime", st2.st_ctime >= t0 && st2.st_mtime == st.st_mtime && st2.st_atime == st.st_atime, 1);
	sleep(2);
	t0 = time((long *)0);
	path2("t2");
	link(nm, nm2);
	stat(nm, &st2);
	chk("time_link_ctime", st2.st_ctime >= t0 && st2.st_mtime == st.st_mtime, 1);
	unlink(nm2);
	tv[0] = 500000000L;
	tv[1] = 600000000L;
	t0 = time((long *)0);
	chk("utime_rc", utime(nm, tv), 0);
	stat(nm, &st2);
	chkl("utime_atime", st2.st_atime, 500000000L);
	chkl("utime_mtime", st2.st_mtime, 600000000L);
	chk("utime_ctime_now", st2.st_ctime >= t0, 1);
	rc = utime("/tmp/kfa.d/missing", tv);
	chkerr("utime_noent", rc, ENOENT);
	/* stime: the clock jumps; a file made afterwards carries the new time; then the clock is put back (old time + the seconds
	   that passed since the jump) */
	t0 = time((long *)0);
	ltime = 600000000L;
	chk("stime_rc", stime(&ltime), 0);
	t1 = time((long *)0);
	chk("stime_clock", t1 >= 600000000L && t1 <= 600000002L, 1);
	mkfile("t3", 1, 0644, 1);
	path("t3");
	stat(nm, &st2);
	chk("stime_file_mtime", st2.st_mtime >= 600000000L && st2.st_mtime <= 600000003L, 1);
	sleep(2);
	chk("stime_runs", time((long *)0) - t1 >= 1L && time((long *)0) - t1 <= 4L, 1);
	ltime = t0 + (time((long *)0) - 600000000L);
	stime(&ltime);
	chk("stime_restored", time((long *)0) - t0 >= 0L && time((long *)0) - t0 <= 12L, 1);
	unlink(nm);
}

sec11()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 11: descriptors.  The lowest free number is handed out; close twice, bad numbers, write of 0 bytes. */
	path("d1");
	fd = creat(nm, 0644);
	fd2 = creat(nm, 0644);
	chk("fd_lowest", fd2, fd + 1);
	close(fd);
	i = open(nm, 0);
	chk("fd_reuse_lowest", i, fd);
	close(i);
	close(fd2);
	rc = close(fd2);
	chkerr("close_twice", rc, EBADF);
	rc = read(99, buf, 1);
	chkerr("read_ebadf", rc, EBADF);
	rc = write(-1, buf, 1);
	chkerr("write_ebadf", rc, EBADF);
	rc = dup(99);
	chkerr("dup_ebadf", rc, EBADF);
	sync();
	fd = open(nm, 1);
	chk("write_zero", write(fd, buf, 0), 0);
	close(fd);
	unlink(nm);
}

main(argc, argv)
int argc;
char **argv;
{
	struct stat sd;
	int rc, mask;

	sel = argc > 1 ? argv[1] : 0;
	mask = umask(0);			/* modes below are exact; the old mask is put back at the end */
	cleandir(D);
	if (mkd(D, 0777) < 0) {
		printf("setup_dir: rc=-1 errno=%d\n", errno);
		printf("end: ok\n");
		exit(1);
	}
	if (want(7))
		sec7();
	if (want(8))
		sec8();
	if (want(9))
		sec9();
	if (want(10))
		sec10();
	if (want(11))
		sec11();
	cleandir(D);
	rc = stat(D, &sd);
	chkerr("cleanup", rc, ENOENT);
	umask(mask);
	printf("end: ok\n");
	fflush(stdout);
	exit(0);
}
