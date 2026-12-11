/* kfull.c -- Plan 60 R5, group GRENZ: disk full (ENOSPC) and inodes full ("Out of inodes").
 *
 * Run as /mnt/kfull space|inode from an EMPTY small floppy that the host has put into drive D (the program is on that
 * floppy; plan 60 section 8 item 3: not on /tmp, so that cc keeps working there).  Everything happens in the root directory
 * of /mnt.  Output: "name: ok" | "name: FAIL got=X want=Y" | "name: rc=-1 errno=N"; last line "end: ok".  Counts go to stderr.
 *
 * space:  write 512-byte blocks (own pattern per block) into one file until write() fails (ENOSPC); the data that did get on
 *         the disk read back correctly; a second file can still be created but not written; after unlink the space is back
 *         (a second fill writes exactly as many blocks as the first) and the disk is usable again.
 * inode:  create empty files until creat() fails (ENOSPC, the kernel prints "Out of inodes"); an existing name can still be
 *         opened/truncated; after unlink of all files exactly as many can be created again.
 */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>

#define ENOSPC	28
#define MAXF	1000

extern int errno;
char buf[512], rb[512];
char name[32];
int lasterr;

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

/* block k of a file: byte j = k * 5 + j * 3 (mod 256) */
pat(b, k)
char *b;
int k;
{
	int j;

	for (j = 0; j < 512; j++)
		b[j] = k * 5 + j * 3;
}

/* write blocks into a new file until write() fails or max blocks; returns the count, lasterr = errno of the failure */
fillfile(f, max)
char *f;
int max;
{
	int fd, n, w;

	fd = creat(f, 0644);
	if (fd < 0) {
		lasterr = errno;
		return -1;
	}
	lasterr = 0;
	for (n = 0; n < max; n++) {
		pat(buf, n);
		w = write(fd, buf, 512);
		if (w != 512) {
			lasterr = errno;
			break;
		}
	}
	close(fd);
	return n;
}

/* read the file back: number of blocks equal to the pattern */
readback(f, n)
char *f;
int n;
{
	int fd, k, j, bad;

	fd = open(f, 0);
	if (fd < 0)
		return -1;
	bad = 0;
	for (k = 0; k < n; k++) {
		if (read(fd, rb, 512) != 512) {
			bad++;
			break;
		}
		pat(buf, k);
		for (j = 0; j < 512; j++)
			if (rb[j] != buf[j]) {
				bad++;
				break;
			}
	}
	close(fd);
	return bad;
}

fsize(f)
char *f;
{
	struct stat st;

	if (stat(f, &st) < 0)
		return -1;
	return (int)(st.st_size / 512);
}

space()
{
	int n1, n2, e1, fd, n3, rc;

	n1 = fillfile("/mnt/big1", MAXF);
	e1 = lasterr;
	chk("full_errno", e1, ENOSPC);
	chk("full_many", n1 >= 100 && n1 < MAXF, 1);
	chk("full_size", fsize("/mnt/big1"), n1);
	chk("full_readback", readback("/mnt/big1", n1), 0);
	fd = creat("/mnt/big2", 0644);		/* an inode is still free, no block is */
	chk("full_creat_ok", fd >= 0, 1);
	rc = write(fd, buf, 512);
	chkerr("full_write_enospc", rc, ENOSPC);
	close(fd);
	unlink("/mnt/big2");
	chk("full_unlink", unlink("/mnt/big1"), 0);
	n3 = fillfile("/mnt/small", 20);
	chk("full_again", n3, 20);
	chk("full_again_read", readback("/mnt/small", 20), 0);
	unlink("/mnt/small");
	n2 = fillfile("/mnt/big3", MAXF);
	chk("full_refill_errno", lasterr, ENOSPC);
	chk("full_refill_same", n2, n1);
	unlink("/mnt/big3");
	fprintf(stderr, "blocks until full: %d, after delete and refill: %d\n", n1, n2);
}

mkn(i)
int i;
{
	sprintf(name, "/mnt/i%d", i);
}

/* create empty files until creat() fails; returns the count, lasterr = errno */
mkmany()
{
	int n, fd;

	lasterr = 0;
	for (n = 0; n < MAXF; n++) {
		mkn(n);
		fd = creat(name, 0644);
		if (fd < 0) {
			lasterr = errno;
			break;
		}
		close(fd);
	}
	return n;
}

rmmany(n)
int n;
{
	int i, bad;

	bad = 0;
	for (i = 0; i < n; i++) {
		mkn(i);
		if (unlink(name) < 0)
			bad++;
	}
	return bad;
}

inode()
{
	int n1, n2, e1, fd, rc;

	n1 = mkmany();
	e1 = lasterr;
	chk("inode_errno", e1, ENOSPC);
	chk("inode_many", n1 >= 20 && n1 < MAXF, 1);
	mkn(n1);
	fd = creat(name, 0644);
	chkerr("inode_still_full", fd, ENOSPC);
	mkn(0);
	fd = creat(name, 0644);			/* an existing name needs no new inode */
	chk("inode_existing_ok", fd >= 0, 1);
	if (fd >= 0) {
		rc = write(fd, "x", 1);
		chk("inode_existing_write", rc, 1);
		close(fd);
	}
	rc = mknod("/mnt/idir", 040755, 0);
	chkerr("inode_mknod", rc, ENOSPC);
	chk("inode_unlink_all", rmmany(n1), 0);
	n2 = mkmany();
	chk("inode_refill_errno", lasterr, ENOSPC);
	chk("inode_refill_same", n2, n1);
	chk("inode_unlink_again", rmmany(n2), 0);
	fd = creat("/mnt/ok", 0644);
	chk("inode_usable", fd >= 0, 1);
	close(fd);
	unlink("/mnt/ok");
	fprintf(stderr, "inodes until full: %d, after delete and refill: %d\n", n1, n2);
}

main(argc, argv)
int argc;
char **argv;
{
	if (argc < 2) {
		printf("usage: kfull space|inode\n");
		exit(2);
	}
	if (argv[1][0] == 's')
		space();
	else
		inode();
	ok("end");
	exit(0);
}
