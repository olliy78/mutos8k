/* kboot.c -- Plan 60 R3, group BOOT (the part that runs in the guest): what the booted kernel and the loader table look like.
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/kboot (root: it reads /dev/kmem).  Reads the M8KBOOT table at EB80 (m8kc.h), the file systems of the four
 * units, and rootdev, swapdev, pipedev, swplo and nswap (found by a pattern scan: the address differs between kernels).
 * Measured numbers go to stderr (the infofile).
 */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>

extern int errno;
long lseek(), time();
char buf[512];
int sbuf[256];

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

mcmp(a, b, n)
char *a, *b;
int n;
{
	while (n-- > 0)
		if (*a++ != *b++)
			return 1;
	return 0;
}

/* read n bytes at kernel address a (segment 0) */
kread(a, b, n)
long a;
char *b;
int n;
{
	int fd, rc;

	fd = open("/dev/kmem", 0);
	if (fd < 0)
		return -1;
	lseek(fd, a, 0);
	rc = read(fd, b, n);
	close(fd);
	return rc;
}

/* word / long at a kernel address (0 when unreadable) */
kword(a)
long a;
{
	int w;

	w = 0;
	kread(a, &w, 2);
	return w;
}

long klong(a)
long a;
{
	long l;

	l = 0;
	kread(a, &l, 4);
	return l;
}

main()
{
	char tab[40], name[20], id[25];
	struct stat st;
	struct { unsigned short s_isize; long s_fsize; } *sb;
	int fd, i, k, n, fmt[4], blks[4], rootfmt;
	long rootfs, a, kv;
	char kbuf[1024];
	int nhit;
	long t0, t1, fsize;
	unsigned isize;

	/* the loader table at EB80: "M8KC", version 1, number of units, then per unit: format, CP/A drive, number of blocks */
	n = kread(0xEB80L, tab, 40);
	chk("cfg_read", n, 40);
	chk("cfg_magic", mcmp(tab, "M8KC", 4), 0);
	chk("cfg_version", tab[4], 1);
	chk("cfg_units", tab[5], 8);
	for (i = 0; i < 4; i++) {
		fmt[i] = tab[8 + 4 * i];
		blks[i] = ((tab[10 + 4 * i] & 0377) << 8) | (tab[11 + 4 * i] & 0377);
		fprintf(stderr, "unit %d: format %d drive %d blocks %d\n", i, fmt[i], tab[9 + 4 * i], blks[i]);
		sprintf(name, "cfg_unit%d", i);
		chk(name, (fmt[i] >= 1 && fmt[i] <= 3) && (blks[i] >= 0 && blks[i] <= 0x3FFF), 1);
	}
	rootfmt = fmt[2];

	/* every unit has a file system (superblock = block 1 of the block device) that fits into the block count of the table */
	for (i = 0; i < 4; i++) {
		sprintf(name, "/dev/rk%d", i);
		fd = open(name, 0);
		sprintf(name, "unit%d_super", i);
		if (fd < 0) {
			printf("%s: rc=-1 errno=%d\n", name, errno);
			continue;
		}
		lseek(fd, 512L, 0);
		n = read(fd, sbuf, 512);
		close(fd);
		sb = (char *)sbuf;
		isize = sb->s_isize;
		fsize = sb->s_fsize;
		fprintf(stderr, "unit %d: isize %u fsize %ld\n", i, isize, fsize);
		chk(name, n == 512 && isize > 2 && fsize > isize && (blks[i] == 0 || fsize <= blks[i]), 1);
		if (i == 2)
			rootfs = fsize;
	}

	/* the units are the drives the harness mounted: / is unit 2 (the root device of the kernel), /usr 1, /tmp 0, /mnt 3 */
	stat("/", &st);
	chk("root_dev", st.st_dev, 0x0402);
	stat("/usr", &st);
	chk("usr_dev", st.st_dev, 0x0401);
	stat("/tmp", &st);
	chk("tmp_dev", st.st_dev, 0x0400);
	stat("/mnt", &st);
	chk("mnt_dev", st.st_dev, 0x0403);

	/* the kernel variables rootdev, swapdev, pipedev, (word 1), swplo (long), nswap (word): conf.c puts them side by side.  Their
	   address depends on the kernel (original: 887C, mutos-plus: other, the data moved), so they are searched in segment 0 by the
	   pattern 0402 0402 0402 0001 (rootdev swapdev pipedev, the word behind them); exactly one hit is required.  Then
	   rootdev + 8 = swplo, rootdev + 12 = nswap.  Chunks of 1024 bytes advance by 1016: only offsets below 1016 count. */
	nhit = 0;
	kv = 0L;
	for (a = 0x6000L; a < 0xC000L; a += 1016L) {
		n = kread(a, kbuf, 1024);
		if (n != 1024)
			continue;
		for (i = 0; i < 1016; i++)
			if (kbuf[i] == 4 && kbuf[i + 1] == 2 && kbuf[i + 2] == 4 && kbuf[i + 3] == 2 && kbuf[i + 4] == 4 &&
			    kbuf[i + 5] == 2 && kbuf[i + 6] == 0 && kbuf[i + 7] == 1) {
				nhit++;
				kv = a + i;
			}
	}
	chk("kvars_found", nhit, 1);
	if (nhit == 1) {
		fprintf(stderr, "kvars: rootdev at %lx\n", kv);
		chk("kvars_rootdev", kword(kv), 0x0402);
		chk("kvars_swapdev", kword(kv + 2L), 0x0402);
		chk("kvars_pipedev", kword(kv + 4L), 0x0402);
		/* swap behind the root file system, at a place that depends on the disk type of the root unit (table format):
		   1: 250/244 (conf.c; startup decrements swplo: 249), 2: 352/256, 3: 1026/414.  The original kernel ignores the
		   table and always has the type 1 values; the harness boots type 1 disks. */
		fprintf(stderr, "swplo %ld nswap %d\n", klong(kv + 8L), kword(kv + 12L));
		chkl("kvars_swplo", klong(kv + 8L), rootfmt == 3 ? 1025L : rootfmt == 2 ? 351L : 249L);
		chk("kvars_nswap", kword(kv + 12L), rootfmt == 3 ? 414 : rootfmt == 2 ? 256 : 244);
		/* the swap area starts right behind the root file system (startup has decremented swplo: swplo + 1 = first swap block) */
		chkl("kvars_swap_behind_fs", klong(kv + 8L) + 1L, rootfs);
	}

	/* identification string of a mutos-plus kernel at 023E (m8kc.h M8KID); the original kernel has none: the line is left out */
	n = kread(0x023EL, id, 24);
	id[24] = 0;
	if (n == 24 && mcmp(id, "MUTOS-PLUS ", 11) == 0) {
		ok("ident_plus");
		fprintf(stderr, "ident: %s\n", id);
	} else
		fprintf(stderr, "ident: none (not a mutos-plus kernel)\n");

	/* the clock runs: the kernel time moves by about a second in a second (50 Hz clock interrupt) */
	t0 = time((long *)0);
	sleep(2);
	t1 = time((long *)0);
	chk("clock_runs", t1 - t0 >= 1L && t1 - t0 <= 3L, 1);
	/* init (process 1) is alive: kill with signal 0 works for root */
	chk("init_alive", kill(1, 0), 0);
	printf("end: ok\n");
	fflush(stdout);
	exit(0);
}
