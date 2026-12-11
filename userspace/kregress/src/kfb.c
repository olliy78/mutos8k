/* kfb.c -- Plan 60 R3, group FS: holes, big files over the indirect blocks, directory of more than one block (sections 4 6)
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/kfb.  Everything lives in /tmp/kfb.d (created here, removed at the end; leftovers of an aborted
 * earlier run are removed first).  No disk-full test (plan 60 section 8.3: that belongs to a separate disk, stage 2).
 * The root disk has no mkdir / rmdir / rm programs, so directories are made the V7 way (mknod with the directory
 * mode, then link "." and ".."), and removed with unlink.
 * Sections: 4 holes + big file over single and double indirect blocks  6 directory of more than one block.
 * Parameter: a string of section characters (/mnt/kfb 12: sections 1 and 2; a = 10, b = 11) runs only those sections (debugging aid).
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
#define DIRNAME "/tmp/kfb.d"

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

struct dent {
	unsigned short d_ino;
	char d_name[14];
};

/* index i of a name <pre><two digits> (made by fname), -1 for any other name */
fidx(p, pre)
char *p;
int pre;
{
	if (p[0] != pre || p[1] < '0' || p[1] > '9' || p[2] < '0' || p[2] > '9' || p[3] != 0)
		return -1;
	return (p[1] - '0') * 10 + (p[2] - '0');
}

/* out = dir/<pre><two digits of i>: built by hand */
fname(out, dir, pre, i)
char *out, *dir;
int pre, i;
{
	int n;

	strcpy(out, dir);
	strcat(out, "/");
	n = strlen(out);
	out[n] = pre;
	out[n + 1] = '0' + i / 10;
	out[n + 2] = '0' + i % 10;
	out[n + 3] = 0;
}

sec4()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 4: holes and the big file.  V7 inode: 10 direct blocks, blocks 10..137 through the single indirect block, from block 138
	   on the double indirect block (128 x 128).  The sparse file has a marker in each interesting block; the holes between
	   them must read as zero and cost no data block.  Then a dense file of 150 blocks (over the border at 138) with a
	   pattern check, an overwrite across the border, truncation and rewrite. */
	path("hole");
	fd = creat(nm, 0644);
	write(fd, "A", 1);
	lseek(fd, 20000L, 0);
	write(fd, "B", 1);
	close(fd);
	stat(nm, &st);
	chkl("hole_size", st.st_size, 20001L);
	fd = open(nm, 0);
	k = 0;
	n = 0;
	while ((rc = read(fd, buf, 512)) > 0) {
		if (n == 0)
			k += (buf[0] != 'A') + nonzero(buf + 1, rc - 1);
		else if (n + rc == 20001)
			k += (buf[rc - 1] != 'B') + nonzero(buf, rc - 1);
		else
			k += nonzero(buf, rc);
		n += rc;
	}
	close(fd);
	chk("hole_read_len", n, 20001);
	chk("hole_read_data", k, 0);
	unlink(nm);

	/* markers (offset 7 inside the block) in blocks 0, 9, 10, 137, 138, 139, 266, 267, 3000 */
	path("sparse");
	{
		static int blk[] = { 0, 9, 10, 137, 138, 139, 266, 267, 3000 };
		static int hol[] = { 1, 5, 11, 100, 140, 200, 268, 2000 };

		fd = creat(nm, 0644);
		for (i = 0; i < 9; i++) {
			lseek(fd, (long)blk[i] * 512L + 7L, 0);
			c = 'a' + i;
			write(fd, &c, 1);
		}
		close(fd);
		stat(nm, &st);
		chkl("sparse_size", st.st_size, 3000L * 512L + 8L);
		fd = open(nm, 0);
		k = 0;
		for (i = 0; i < 9; i++) {
			lseek(fd, (long)blk[i] * 512L, 0);
			n = i == 8 ? 8 : 512;		/* the last block holds 8 bytes only (the file ends after the marker byte) */
			if (read(fd, buf, 512) != n || buf[7] != 'a' + i || nonzero(buf, 7) || nonzero(buf + 8, n - 8)) {
				k++;
				fprintf(stderr, "sparse marker in block %d wrong\n", blk[i]);
			}
		}
		chk("sparse_markers", k, 0);
		k = 0;
		for (i = 0; i < 8; i++) {
			lseek(fd, (long)hol[i] * 512L, 0);
			if (read(fd, buf, 512) != 512 || nonzero(buf, 512))
				k++;
		}
		chk("sparse_holes", k, 0);
		close(fd);
	}
	unlink(nm);

	chk("big_write", bigw("big", 150, 11), 0);
	path("big");
	stat(nm, &st);
	chkl("big_size", st.st_size, 76800L);
	chk("big_data", bigv("big", 150, 11), 0);
	/* overwrite blocks 137 and 138 (each side of the border) with 'Z'; the neighbours 136 and 139 stay */
	fd = open(nm, 2);
	mset(buf, 'Z', 512);
	lseek(fd, 137L * 512L, 0);
	write(fd, buf, 512);
	write(fd, buf, 512);
	close(fd);
	fd = open(nm, 0);
	k = 0;
	lseek(fd, 136L * 512L, 0);
	read(fd, buf2, 512);
	k += badb(buf2, 136 * 512, 512, 11);
	read(fd, buf2, 512);
	k += nz(buf2, 'Z', 512);
	read(fd, buf2, 512);
	k += nz(buf2, 'Z', 512);
	read(fd, buf2, 512);
	k += badb(buf2, 139 * 512, 512, 11);
	close(fd);
	chk("big_border_overwrite", k, 0);
	/* creat truncates (frees the blocks); a new big file fits again */
	fd = creat(nm, 0644);
	close(fd);
	stat(nm, &st);
	chkl("big_truncate", st.st_size, 0L);
	chk("big_rewrite", bigw("big", 150, 12), 0);
	chk("big_rewrite_data", bigv("big", 150, 12), 0);
	unlink(nm);
	rc = stat(nm, &st);
	chkerr("big_unlinked", rc, ENOENT);
}

sec6()
{
	struct stat st, st2, sd;
	int fd, fd2, i, j, k, n, rc;
	long t0, t1, tv[2], ltime;
	int pp[2];
	char c;

	/* 6: a directory of more than one block (16 bytes per entry, 32 per block): 40 files + "." + ".." = 42 entries, 672 bytes.
	   Names are found by name and by reading the directory; free slots are reused; a name longer than 14 characters is cut. */
	path("dir");
	mkd(nm, 0755);
	k = 0;
	for (i = 0; i < 40; i++) {
		fname(nm2, nm, 'f', i);
		fd = creat(nm2, 0644);
		if (fd < 0) {
			k++;
			continue;
		}
		write(fd, &i, sizeof i);
		close(fd);
	}
	chk("bigdir_create", k, 0);
	stat(nm, &st);
	chkl("bigdir_size", st.st_size, 672L);
	{
		struct dent de;
		int seen[40];

		fd = open(nm, 0);
		n = 0;
		k = 0;
		for (i = 0; i < 40; i++)
			seen[i] = 0;
		while (read(fd, &de, 16) == 16) {
			if (de.d_ino == 0)
				continue;
			n++;
			j = fidx(de.d_name, 'f');
			if (j >= 0)
				seen[j] = seen[j] + 1;
		}
		close(fd);
		for (i = 0; i < 40; i++)
			if (seen[i] != 1) {
				k++;
				fprintf(stderr, "bigdir: name f%02d seen %d times\n", i, seen[i]);
			}
		chk("bigdir_read_entries", n, 42);
		chk("bigdir_read_names", k, 0);
	}
	k = 0;
	for (i = 0; i < 40; i++) {
		fname(nm2, nm, 'f', i);
		fd = open(nm2, 0);
		if (fd < 0 || read(fd, &j, sizeof j) != sizeof j || j != i)
			k++;
		if (fd >= 0)
			close(fd);
	}
	chk("bigdir_lookup", k, 0);
	/* remove every other entry, create 20 new ones: the free slots are reused, the directory does not grow */
	for (i = 0; i < 40; i += 2) {
		fname(nm2, nm, 'f', i);
		unlink(nm2);
	}
	k = 0;
	for (i = 0; i < 20; i++) {
		fname(nm2, nm, 'g', i);
		fd = creat(nm2, 0644);
		if (fd < 0)
			k++;
		else
			close(fd);
	}
	chk("bigdir_reuse", k, 0);
	stat(nm, &st);
	chkl("bigdir_reuse_size", st.st_size, 672L);
	/* a long name is cut to 14 characters: the 21 character name and its first 14 characters are the same file */
	sprintf(nm2, "%s/abcdefghijklmnopqrstu", nm);
	fd = creat(nm2, 0644);
	close(fd);
	sprintf(nm2, "%s/abcdefghijklmn", nm);
	chk("name_cut", stat(nm2, &st), 0);
	sprintf(nm2, "%s/abcdefghijklmnXYZ", nm);
	chk("name_cut_other", stat(nm2, &st), 0);	/* characters after the 14th are ignored in lookups too */
	/* nesting: a path through three levels, "." and ".." inside a path */
	sprintf(nm2, "%s/n1", nm);
	mkd(nm2, 0755);
	sprintf(nm2, "%s/n1/n2", nm);
	mkd(nm2, 0755);
	sprintf(nm2, "%s/n1/n2/leaf", nm);
	fd = creat(nm2, 0644);
	chkok("path_deep", fd);
	close(fd);
	sprintf(nm2, "%s/n1/n2/../n2/./leaf", nm);
	chk("path_dots", stat(nm2, &st), 0);
	sprintf(nm2, "%s/n1/n2/../../n1/n2/leaf", nm);
	chk("path_updown", stat(nm2, &st), 0);
	sprintf(nm2, "%s/n1/n2/leaf/x", nm);
	rc = open(nm2, 0);
	chkerr("path_notdir", rc, ENOTDIR);
	chk("chdir_deep", chdir("/tmp/kfb.d/dir/n1/n2"), 0);
	chk("chdir_relative", stat("leaf", &st), 0);
	chk("chdir_dotdot", chdir("../..") == 0 && stat("n1/n2/leaf", &st) == 0, 1);
	rc = chdir("/tmp/kfb.d/dir/n1/n2/leaf");
	chkerr("chdir_file", rc, ENOTDIR);
	chdir("/");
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
	if (want(4))
		sec4();
	if (want(6))
		sec6();
	cleandir(D);
	rc = stat(D, &sd);
	chkerr("cleanup", rc, ENOENT);
	umask(mask);
	printf("end: ok\n");
	fflush(stdout);
	exit(0);
}
