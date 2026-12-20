/* kraw.c -- Plan 60 R5, group DEV (raw part): the raw device /dev/rrk3 against the block device /dev/rk3 against the file contents.
 *
 * Run as /mnt/kraw (drive D, mounted as /mnt; needs /mnt/dd and /mnt/cmp).  It writes /mnt/kraw.dat (16 blocks, every block
 * starts with the marker "KRAWnnnn" and has its own pattern), syncs, and then
 *   - scans the data area of the disk through the RAW device for the 16 marker blocks (found, in file order, equal to the pattern),
 *   - reads the same blocks through the BLOCK device (equal to the raw ones) and through the file (equal),
 *   - compares the whole data area through rk and rrk (sum and bytes; both read 4096 bytes at a time),
 *   - runs dd on the raw and on the block device for the first and the last file block and cmp's the results with the
 *     expected block (dd and cmp are the commands of the cmd disk).
 * The block numbers (physical, only informational) go to stderr.  Output: "name: ok" | "name: FAIL ..." | "name: rc=-1 errno=N"; "end: ok".
 */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>

#define NB	16

extern int errno;
long lseek();
char pb[512], rb[512], big1[4096], big2[4096];
int blk[NB];
char name[48];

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

/* block k of the file: "KRAWkkkk" then byte j = k * 11 + j * 5 */
pat(b, k)
char *b;
int k;
{
	int j;

	for (j = 0; j < 512; j++)
		b[j] = k * 11 + j * 5;
	sprintf(b, "KRAW%04d", k);
	b[8] = k * 11 + 8 * 5;
}

same(a, b, n)
char *a, *b;
int n;
{
	while (n-- > 0)
		if (*a++ != *b++)
			return 0;
	return 1;
}

writefile()
{
	int fd, k, bad;

	fd = creat("/mnt/kraw.dat", 0644);
	bad = fd < 0;
	for (k = 0; !bad && k < NB; k++) {
		pat(pb, k);
		bad = write(fd, pb, 512) != 512;
	}
	close(fd);
	sync();
	return bad;
}

rdblk(fd, b, buf, n)
int fd, n;
long b;
char *buf;
{
	lseek(fd, b * 512L, 0);
	return read(fd, buf, n);
}

/* scan blocks lo..hi-1 through the raw device for the markers; sets blk[]; returns the number found in file order */
scan(fdr, lo, hi)
int fdr;
long lo, hi;
{
	long b;
	int found, k;

	found = 0;
	for (b = lo; b < hi; b++) {
		if (rdblk(fdr, b, rb, 512) != 512)
			break;
		if (rb[0] == 'K' && rb[1] == 'R' && rb[2] == 'A' && rb[3] == 'W') {
			k = found;
			pat(pb, k);
			if (found < NB && same(rb, pb, 512))
				blk[found] = b;
			found++;
		}
	}
	return found;
}

/* every file block through the three paths */
paths(fdr, fdb)
int fdr, fdb;
{
	int k, fd, nraw, nblk, nfile;

	fd = open("/mnt/kraw.dat", 0);
	nraw = nblk = nfile = 0;
	for (k = 0; k < NB; k++) {
		pat(pb, k);
		if (rdblk(fdr, (long)blk[k], rb, 512) == 512 && same(rb, pb, 512))
			nraw++;
		if (rdblk(fdb, (long)blk[k], rb, 512) == 512 && same(rb, pb, 512))
			nblk++;
		if (read(fd, rb, 512) == 512 && same(rb, pb, 512))
			nfile++;
	}
	close(fd);
	chk("raw_pattern", nraw, NB);
	chk("blk_pattern", nblk, NB);
	chk("file_pattern", nfile, NB);
}

/* the data area lo..hi-1 through rk and rrk, 8 blocks at a time: bytes and 16-bit sums equal */
area(fdr, fdb, lo, hi)
int fdr, fdb;
long lo, hi;
{
	long b;
	int i, bad, nr, nb;
	unsigned sr, sb;

	bad = 0;
	sr = sb = 0;
	for (b = lo; b + 8 <= hi; b += 8) {
		nr = rdblk(fdr, b, big1, 4096);
		nb = rdblk(fdb, b, big2, 4096);
		if (nr != 4096 || nb != 4096) {
			bad++;
			break;
		}
		if (!same(big1, big2, 4096))
			bad++;
		for (i = 0; i < 4096; i++) {
			sr += big1[i] & 0377;
			sb += big2[i] & 0377;
		}
	}
	chk("area_equal", bad, 0);
	chk("area_sum", sr == sb, 1);
	fprintf(stderr, "area %ld..%ld sum %u\n", lo, hi, sr);
}

/* run the program av[0] with the argument vector av (stderr to /dev/null); returns its exit status */
run(av)
char **av;
{
	int pid, st;

	pid = fork();
	if (pid == 0) {
		close(2);
		open("/dev/null", 1);
		execv(av[0], av);
		_exit(99);
	}
	wait(&st);
	return (st >> 8) & 0377;
}

/* dd of one block of device dev (to file of) */
dd1(dev, of, skip)
char *dev, *of, *skip;
{
	char *av[8];
	char ifa[32], ofa[32];

	sprintf(ifa, "if=%s", dev);
	sprintf(ofa, "of=%s", of);
	av[0] = "/mnt/dd";
	av[1] = ifa;
	av[2] = ofa;
	av[3] = "bs=512";
	av[4] = skip;
	av[5] = "count=1";
	av[6] = 0;
	return run(av);
}

cmp2(f1, f2)
char *f1, *f2;
{
	char *av[4];

	av[0] = "/mnt/cmp";
	av[1] = f1;
	av[2] = f2;
	av[3] = 0;
	return run(av);
}

/* dd of file block k from the raw and the block device; cmp with each other and with the expected block */
ddtest(k, label)
int k;
char *label;
{
	char sk[24], dn[32];
	int fd;

	sprintf(sk, "skip=%d", blk[k]);
	dd1("/dev/rrk3", "/tmp/kr_r", sk);
	dd1("/dev/rk3", "/tmp/kr_b", sk);
	pat(pb, k);
	fd = creat("/tmp/kr_e", 0644);
	write(fd, pb, 512);
	close(fd);
	sprintf(dn, "dd_raw_%s", label);
	chk(dn, cmp2("/tmp/kr_r", "/tmp/kr_e"), 0);
	sprintf(dn, "dd_blk_%s", label);
	chk(dn, cmp2("/tmp/kr_b", "/tmp/kr_e"), 0);
	unlink("/tmp/kr_r");
	unlink("/tmp/kr_b");
	unlink("/tmp/kr_e");
}

main(argc, argv)
int argc;
char **argv;
{
	struct { unsigned short s_isize; long s_fsize; } *sb;
	int fdr, fdb, n;
	long isize, fsize;

	fdr = open("/dev/rrk3", 0);
	fdb = open("/dev/rk3", 0);
	chk("open_raw_blk", fdr >= 0 && fdb >= 0, 1);
	chk("write_file", writefile(), 0);
	rdblk(fdb, 1L, rb, 512);
	sb = (char *)rb;
	isize = sb->s_isize;
	fsize = sb->s_fsize;
	chk("super_fields", isize > 2 && fsize > isize, 1);
	n = scan(fdr, isize + 2, fsize);
	chk("raw_found", n, NB);
	if (n != NB) {
		ok("end");
		exit(1);
	}
	fprintf(stderr, "file blocks %d %d ... %d, isize %ld fsize %ld\n", blk[0], blk[1], blk[NB - 1], isize, fsize);
	paths(fdr, fdb);
	area(fdr, fdb, isize + 2, fsize);
	ddtest(0, "first");
	ddtest(NB - 1, "last");
	close(fdr);
	close(fdb);
	ok("end");
	exit(0);
}
