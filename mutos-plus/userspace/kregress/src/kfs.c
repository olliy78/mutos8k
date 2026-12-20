/* kfs.c -- Plan 60 R3, group FS: files: create, read, write, lseek, link/unlink counters, directories (sections 1 2 3 5)
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/kfs.  Everything lives in /tmp/kfs.d (created here, removed at the end; leftovers of an aborted
 * earlier run are removed first).  No disk-full test (plan 60 section 8.3: that belongs to a separate disk, stage 2).
 * The root disk has no mkdir / rmdir / rm programs, so directories are made the V7 way (mknod with the directory
 * mode, then link "." and ".."), and removed with unlink.
 * Sections: 1 mknod/mkdir/rmdir  2 create/read/write  3 lseek  5 link/unlink counters (4 and 6 are in kfb, 7..11 in kfa).
 * Parameter: a string of section characters (/mnt/kfs 12: sections 1 and 2; a = 10, b = 11) runs only those sections (debugging aid).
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
#define DIRNAME "/tmp/kfs.d"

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

/* a long result (lseek) that must be negative with errno = want: the libc lseek returns only -1 in r2 on an error, the low word of
   the long is undefined, so only the sign counts */
chkerrl(n, l, want)
char *n;
long l;
int want;
{
	int e;

	e = errno;
	if (l < 0L && e == want)
		ok(n);
	else {
		printf("%s: FAIL got=%ld errno=%d want negative and errno=%d\n", n, l, e, want);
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

/* verify D/s: n bytes of the pattern, then EOF; returns the number of wrong bytes (100000 for a read error / wrong length) */
vfile(s, n, seed)
char *s;
int n, seed;
{
	int fd, i, m, bad;

	path(s);
	fd = open(nm, 0);
	if (fd < 0)
		return 100000;
	bad = 0;
	for (i = 0; i < n; i += m) {
		m = read(fd, buf2, sizeof buf2);
		if (m <= 0 || i + m > n) {
			bad = 100000;
			break;
		}
		bad += badb(buf2, i, m, seed);
	}
	if (bad < 100000 && read(fd, buf2, 10) != 0)
		bad = 100000;
	close(fd);
	return bad;
}

/* big file: nb blocks of 512 bytes, one write per block, block j holds the pattern from stream offset j * 512 (int wraps: fine) */
bigw(s, nb, seed)
char *s;
int nb, seed;
{
	int fd, j;

	path(s);
	fd = creat(nm, 0644);
	if (fd < 0)
		return -1;
	for (j = 0; j < nb; j++) {
		fillb(buf, j * 512, 512, seed);
		if (write(fd, buf, 512) != 512) {
			close(fd);
			return -1;
		}
	}
	close(fd);
	return 0;
}

/* number of wrong bytes (100000 for a short read or too much data) */
bigv(s, nb, seed)
char *s;
int nb, seed;
{
	int fd, j, bad;

	path(s);
	fd = open(nm, 0);
	if (fd < 0)
		return 100000;
	bad = 0;
	for (j = 0; j < nb; j++) {
		if (read(fd, buf2, 512) != 512) {
			bad = 100000;
			break;
		}
		bad += badb(buf2, j * 512, 512, seed);
	}
	if (bad < 100000 && read(fd, buf2, 10) != 0)
		bad = 100000;
	close(fd);
	return bad;
}

/* number of non zero bytes in b[0..n-1] */
nonzero(b, n)
char *b;
int n;
{
	return nz(b, 0, n) ;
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

sec1()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime, l0;
	int pp[2];
	char c;

	/* 1: directories the V7 way.  mknod(dir mode) makes an empty directory with link count 1; the links "." and ".."
	   make it a valid directory (and raise the link count of the directory and of its parent).  The kernel itself
	   never creates "." or "..". */
	path("sub");
	chkok("mkdir_make", mkd(nm, 0755));
	chk("mkdir_stat", stat(nm, &st), 0);
	chk("mkdir_type", st.st_mode & S_IFMT, S_IFDIR);
	chk("mkdir_perm", st.st_mode & 07777, 0755);
	chk("mkdir_nlink", st.st_nlink, 2);
	chkl("mkdir_size", st.st_size, 32L);	/* "." and ".." = two 16 byte entries */
	sprintf(nm2, "%s/.", nm);
	stat(nm2, &st2);
	chk("mkdir_dot", st2.st_ino == st.st_ino && st2.st_dev == st.st_dev, 1);
	sprintf(nm2, "%s/..", nm);
	stat(nm2, &st2);
	stat(D, &sd);
	chk("mkdir_dotdot", st2.st_ino == sd.st_ino && st2.st_dev == sd.st_dev, 1);
	chk("mkdir_parent_nlink", sd.st_nlink, 3);	/* D itself: ".", its entry in /tmp, and ".." of sub */
	rc = mknod(nm, 040777, 0);
	chkerr("mkdir_exists", rc, EEXIST);
	rc = mknod("/tmp/kfs.d/nodir/x", 040777, 0);
	chkerr("mknod_noent", rc, ENOENT);
	path("mknreg");
	rc = mknod(nm, 0100640, 0);
	chkok("mknod_reg", rc);
	stat(nm, &st);
	chk("mknod_reg_mode", st.st_mode, 0100640);
	chkl("mknod_reg_size", st.st_size, 0L);
	chk("mknod_reg_unlink", unlink(nm), 0);
	/* rmdir: "." and ".." go, then the directory; the parent's link count drops back */
	chk("dirfile_in_sub", mkfile("sub/f", 5, 0644, 1), 0);
	path("sub/f");
	unlink(nm);
	path("sub");
	chk("rmdir_run", rmd(nm), 0);
	rc = stat(nm, &st);
	chkerr("rmdir_gone", rc, ENOENT);
	stat(D, &sd);
	chk("rmdir_parent_nlink", sd.st_nlink, 2);
}

sec2()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime, l0;
	int pp[2];
	char c;

	/* 2: create, write, read.  Pattern file of 1000 bytes (spans two blocks), read back in 300 byte reads. */
	chk("creat_write", mkfile("f1", 1000, 0644, 5), 0);
	path("f1");
	stat(nm, &st);
	chkl("creat_size", st.st_size, 1000L);
	chk("creat_mode", st.st_mode, 0100644);
	chk("creat_nlink", st.st_nlink, 1);
	fd = open(nm, 0);
	chkok("open_rd", fd);
	n = 0;
	k = 0;
	while ((rc = read(fd, buf, 300)) > 0) {
		k += badb(buf, n, rc, 5);
		n += rc;
	}
	chk("read_len", n, 1000);
	chk("read_data", k, 0);
	chk("read_eof", read(fd, buf, 10), 0);
	/* a write on a descriptor opened for reading: EBADF; a read on one opened for writing: EBADF */
	rc = write(fd, buf, 10);
	chkerr("write_rdonly", rc, EBADF);
	close(fd);
	fd = open(nm, 1);
	rc = read(fd, buf, 10);
	chkerr("read_wronly", rc, EBADF);
	close(fd);
	path("missing");
	rc = open(nm, 0);
	chkerr("open_noent", rc, ENOENT);
	rc = open(D, 1);
	chkerr("open_dir_write", rc, EISDIR);
	/* V7: the empty name is the current directory (rmdir uses stat("") for it) */
	fd = open("", 0);
	chkok("open_empty_name", fd);
	fstat(fd, &st);
	stat(".", &st2);
	chk("open_empty_is_cwd", st.st_ino == st2.st_ino && st.st_dev == st2.st_dev && (st.st_mode & S_IFMT) == S_IFDIR, 1);
	close(fd);
	path("nodir/x");
	rc = creat(nm, 0644);
	chkerr("creat_nodir", rc, ENOENT);
	/* creat on an existing file truncates it and keeps the mode */
	path("f1");
	fd = creat(nm, 0600);
	chkok("creat_trunc", fd);
	close(fd);
	stat(nm, &st);
	chkl("creat_trunc_size", st.st_size, 0L);
	chk("creat_trunc_mode", st.st_mode & 07777, 0644);
	chk("creat_trunc_read", vfile("f1", 0, 5), 0);
	/* open read/write, overwrite in the middle, append through lseek(fd, 0, 2) */
	mkfile("f1", 600, 0644, 9);
	fd = open(nm, 2);
	lseek(fd, 100L, 0);
	write(fd, "0123456789", 10);
	lseek(fd, 0L, 2);
	write(fd, "END", 3);
	close(fd);
	stat(nm, &st);
	chkl("rw_size", st.st_size, 603L);
	fd = open(nm, 0);
	read(fd, buf, 603);
	close(fd);
	chk("rw_middle", mcmp(buf + 100, "0123456789", 10), 0);
	chk("rw_around", badb(buf, 0, 100, 9) + badb(buf + 110, 110, 490, 9), 0);
	chk("rw_append", mcmp(buf + 600, "END", 3), 0);
	unlink(nm);
}

sec3()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime, l0;
	int pp[2];
	char c;

	/* 3: lseek.  The result is the new offset; a negative result is EINVAL (and does not move the offset); a pipe cannot seek. */
	mkfile("f2", 1000, 0644, 3);
	path("f2");
	fd = open(nm, 0);
	chkl("lseek_set", lseek(fd, 100L, 0), 100L);
	read(fd, buf, 50);
	chkl("lseek_cur", lseek(fd, 10L, 1), 160L);
	chkl("lseek_cur_back", lseek(fd, -60L, 1), 100L);
	chk("lseek_read_after", read(fd, buf, 20) == 20 && badb(buf, 100, 20, 3) == 0, 1);
	chkl("lseek_end", lseek(fd, 0L, 2), 1000L);
	chkl("lseek_end_back", lseek(fd, -10L, 2), 990L);
	chkl("lseek_past_end", lseek(fd, 5000L, 0), 5000L);
	chk("lseek_past_read", read(fd, buf, 10), 0);
	l0 = lseek(fd, -1L, 0);
	chkerrl("lseek_negative", l0, EINVAL);
	chkl("lseek_after_neg", lseek(fd, 0L, 1), 0L);		/* MUTOS (sys2.c seek): a negative offset is EINVAL and the offset becomes 0 */
	close(fd);
	pipe(pp);
	l0 = lseek(pp[0], 0L, 0);
	chkerrl("lseek_pipe", l0, ESPIPE);
	close(pp[0]);
	close(pp[1]);
	/* dup shares the offset, a second open does not */
	fd = open(nm, 0);
	fd2 = dup(fd);
	read(fd, buf, 100);
	chkl("dup_offset", lseek(fd2, 0L, 1), 100L);
	i = open(nm, 0);
	chkl("open_offset", lseek(i, 0L, 1), 0L);
	close(i);
	close(fd);
	chk("dup_still_open", read(fd2, buf, 10), 10);
	close(fd2);
	unlink(nm);
}

sec5()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime, l0;
	int pp[2];
	char c;

	/* 5: link counts.  link adds a name (same inode, count + 1); unlink removes one; the file lives until the last name and
	   the last open descriptor are gone. */
	mkfile("l1", 700, 0644, 17);
	path("l1");
	path2("l2");
	chk("link_rc", link(nm, nm2), 0);
	stat(nm, &st);
	stat(nm2, &st2);
	chk("link_nlink", st.st_nlink, 2);
	chk("link_same_inode", st.st_ino == st2.st_ino && st.st_dev == st2.st_dev && st2.st_nlink == 2, 1);
	chk("link_unlink_one", unlink(nm), 0);
	chk("link_nlink_after", stat(nm2, &st2) == 0 && st2.st_nlink == 1, 1);
	chk("link_data", vfile("l2", 700, 17), 0);
	rc = link(nm2, nm2);
	chkerr("link_exists", rc, EEXIST);
	path("missing");
	rc = link(nm, nm2);
	chkerr("link_noent", rc, ENOENT);
	/* another file system: EXDEV (/tmp and /mnt are different disks) */
	path("l2");
	rc = link(nm, "/mnt/kfs_x");
	chkerr("link_xdev", rc, EXDEV);
	rc = unlink("/tmp/kfs.d/missing");
	chkerr("unlink_noent", rc, ENOENT);
	/* an open file survives unlink; fstat shows link count 0; the data stay readable */
	fd = open(nm, 0);
	chk("unlink_open", unlink(nm), 0);
	rc = stat(nm, &st);
	chkerr("unlink_open_gone", rc, ENOENT);
	fstat(fd, &st);
	chk("unlink_open_nlink", st.st_nlink, 0);
	chk("unlink_open_read", read(fd, buf, 700) == 700 && badb(buf, 0, 700, 17) == 0, 1);
	close(fd);
	chk("unlink_recreate", mkfile("l2", 10, 0644, 1), 0);
	unlink(nm);
	/* three names, removed in turn */
	mkfile("m1", 100, 0644, 1);
	path("m1");
	path2("m2");
	path("m1");
	link(nm, nm2);
	sprintf(nm3, "%s/m3", D);
	link(nm, nm3);
	stat(nm, &st);
	chk("link_three", st.st_nlink, 3);
	unlink(nm);
	unlink(nm2);
	stat(nm3, &st);
	chk("link_last", st.st_nlink, 1);
	unlink(nm3);
	rc = stat(nm3, &st);
	chkerr("link_all_gone", rc, ENOENT);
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
	if (want(1))
		sec1();
	if (want(2))
		sec2();
	if (want(3))
		sec3();
	if (want(5))
		sec5();
	cleandir(D);
	rc = stat(D, &sd);
	chkerr("cleanup", rc, ENOENT);
	umask(mask);
	printf("end: ok\n");
	fflush(stdout);
	exit(0);
}
