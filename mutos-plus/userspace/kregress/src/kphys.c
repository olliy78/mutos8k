/* kphys.c -- plan 68 safety net: raw I/O (physio) with buffers across 4 KB boundaries, on heap and stack, full 4 KB
 * transfers, the refused buffers (EFAULT), while other processes are swapped; /dev/mem and /dev/kmem at a segment
 * boundary.  Run in /mnt (drive D = /dev/rrk3); writes raw only to blocks of its own file kphys.dat.
 */
#include <sys/types.h>
#include <sys/stat.h>

#define NB	8
#define HOGS	3
#define MAXHOG	16	/* with 4 MB nslot() asks for 61, and all of them stay in core: 40 want more than the whole CPU, and the
			 * scheduler (last in, first out at equal priority, as V7) then never runs the worker (2026-12-30) */

extern int errno;
extern char *sbrk();
long lseek();

char *area, *ref;	/* allocated by the worker only: the hogs stay small (244 blocks of swap on a floppy) */
char sect[512];
int blk[NB];
int fdr, fdb;

pstr(s)
char *s;
{
	write(1, s, strlen(s));
}

say(n, b)
char *n;
int b;
{
	char z[8];
	register int i;

	pstr(n);
	if (b == 0) {
		pstr(": ok\n");
		return;
	}
	pstr(": FAIL n=");
	i = 7;
	z[i] = 0;
	do {
		z[--i] = '0' + b % 10;
		b /= 10;
	} while (b && i);
	pstr(z + i);
	pstr("\n");
}

/* plan 68 M2: the kernel of export version 3 hands out memory as it is used: a process that shall fill memory grows its stack
 * (about 36 KB stay with it, a swap writes only what lies above the stack pointer) */
int fat;
int psize = 28;		/* size of struct proc */

bloat(n)
int n;
{
	char f[1000];

	f[0] = n;
	f[999] = n;
	if (n > 0)
		bloat(n - 1);
	return (f[0] + f[999]);
}

nslot()
{
	unsigned w, p;
	int t[10], f;

	f = open("/dev/kmem", 0);
	lseek(f, (long)0x23C, 0);
	read(f, (char *)&w, 2);
	lseek(f, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(f, (char *)&p, 2);
	t[0] = 0;
	if (p != 0) {
		lseek(f, (long)p, 0);
		read(f, (char *)t, sizeof t);
	}
	close(f);
	if (t[0] >= 3) {		/* t[2] pages are managed, t[9] the size of struct proc */
		fat = 35;
		psize = t[9];
		return (t[2] >> 4);
	}
	if (t[0] == 1 || t[0] == 2)
		return (t[2]);
	if (t[0] != 0) {
		write(1, "nslot: unknown export table\n", 28);
		exit(1);
	}
	return (4);
}

same(a, b, n)
register char *a, *b;
register int n;
{
	while (n-- > 0)
		if (*a++ != *b++)
			return 0;
	return 1;
}

pat(b, k, gen)
register char *b;
int k, gen;
{
	register int j;

	for (j = 0; j < 512; j++)
		b[j] = k * 11 + gen * 3 + j * 5 + (j >> 8);
	strcpy(b, "KPHY");
	b[4] = 'a' + k;
	b[5] = 'a' + gen;
}

xfer(fd, b, buf, n, wr)
int fd, n, wr;
long b;
char *buf;
{
	lseek(fd, b * 512L, 0);
	return wr ? write(fd, buf, n) : read(fd, buf, n);
}

setup(isize, fsize)
long *isize, *fsize;
{
	struct { unsigned short s_isize; long s_fsize; } *sb;
	int fd, k, found;
	long b;

	fd = creat("/mnt/kphys.dat", 0644);
	for (k = 0; k < NB; k++) {
		pat(sect, k, 0);
		write(fd, sect, 512);
	}
	close(fd);
	sync();
	xfer(fdb, 1L, sect, 512, 0);
	sb = (char *)sect;
	*isize = sb->s_isize;
	*fsize = sb->s_fsize;
	found = 0;
	for (b = *isize + 2; b < *fsize && found < NB; b++) {
		if (xfer(fdr, b, sect, 512, 0) != 512)
			break;
		if (sect[0] == 'K' && sect[1] == 'P' && sect[2] == 'H' && sect[3] == 'Y' && sect[5] == 'a') {
			k = sect[4] - 'a';
			blk[k] = b;
			found++;
		}
	}
	return found;
}

/* raw read of 4 KB and raw write of one own block through the buffer p; -> number of failures */
through(p, b0, k, gen)
char *p;
long b0;
int k, gen;
{
	char chk[512];
	int bad;

	bad = 0;
	p[-1] = p[4096] = 0x33;
	if (xfer(fdr, b0, p, 4096, 0) != 4096 || !same(p, ref, 4096) || p[-1] != 0x33 || p[4096] != 0x33)
		bad++;
	pat(p, k, gen);
	if (xfer(fdr, (long)blk[k], p, 512, 1) != 512)
		bad++;
	if (xfer(fdr, (long)blk[k], chk, 512, 0) != 512 || !same(chk, p, 512))
		bad++;
	return bad;
}

refused(n, buf, cnt)
char *n, *buf;
int cnt;
{
	int r;

	lseek(fdr, 0L, 0);
	errno = 0;
	r = read(fdr, buf, cnt);
	say(n, r != -1 || errno != 14);
}

int offs[] = { 0, 2, 0x200, 0x800, 0xF00, 0xFFE };

worker(isize)
long isize;
{
	char stk[4200];
	char *edge, *hp;
	int i, j, ba, bh, bs;
	long b0;

	b0 = isize + 2;
	area = sbrk(13000);
	ref = sbrk(4096);
	for (i = 0; i < 8; i++)
		xfer(fdb, b0 + i, ref + i * 512, 512, 0);	/* block device: not physio */
	edge = (char *)(((unsigned)area + 2 + 4095) & ~4095);
	hp = sbrk(4200);
	ba = bh = bs = 0;
	for (j = 0; j < 4; j++) {
		for (i = 0; i < 6; i++) {
			ba += through(edge + offs[i], b0, i, j + 1);
			sleep(1);
		}
		bh += through(hp + 2, b0, 6, j + 1);
		bs += through(stk + 2, b0, 7, j + 1);
	}
	say("raw_boundary", ba);
	say("raw_heap", bh);
	say("raw_stack", bs);
	refused("ref_odd", edge + 1, 512);
	refused("ref_count", edge, 100);
	refused("ref_large", edge, 4608);
	refused("ref_gap", (char *)(((unsigned)sbrk(0) + 8191) & ~4095), 512);
	refused("ref_wrap", (char *)0xFF00, 512);
}

hog(stop)
int *stop;
{
	register int j, r;
	register char *p;
	char c;

	close(stop[1]);
	if (fat)
		bloat(fat);
	p = sbrk(3000);
	for (r = 0; access("/tmp/kphys.end", 0) != 0; r++) {
		for (j = 0; j < 3000; j++)
			p[j] = r + j;
		sleep(2);
		for (j = 0; j < 3000; j++)
			if (p[j] != (char)(r + j))
				exit(1);
	}
	exit(0);
}

devmem()
{
	int fm, fk;
	char a[32], b[8];

	fm = open("/dev/mem", 0);
	fk = open("/dev/kmem", 0);
	lseek(fm, 0x1FFF0L, 0);
	say("mem_across", read(fm, a, 32) != 32 || lseek(fm, 0L, 1) != 0x20010L);
	lseek(fk, 0x1EB80L, 0);		/* kmem ignores the segment part of the offset */
	read(fk, b, 4);
	say("kmem_alias", b[0] != 'M' || b[1] != '8' || b[2] != 'K' || b[3] != 'C');
	close(fm);
	close(fk);
}

main()
{
	long isize, fsize;
	int n, i, st, bad, pid, w, stop[2];

	fdr = open("/dev/rrk3", 2);
	fdb = open("/dev/rk3", 0);
	say("open", fdr < 0 || fdb < 0);
	devmem();
	n = setup(&isize, &fsize);
	say("own_blocks", n != NB);
	if (n == NB) {
		unlink("/tmp/kphys.end");
		pipe(stop);
		n = HOGS + nslot() - 4;
		if (n > MAXHOG)
			n = MAXHOG;
		for (i = 0; i < n; i++)
			if (fork() == 0)
				hog(stop);
		if ((pid = fork()) == 0) {
			worker(isize);
			exit(0);
		}
		if (pid == -1) {	/* no worker: without this the hogs would never end */
			say("fork", 1);
			close(creat("/tmp/kphys.end", 0644));
		}
		while ((w = wait(&st)) != pid && w != -1)
			;
		say("worker", st);
		close(creat("/tmp/kphys.end", 0644));
		bad = 0;
		while (wait(&st) != -1)
			if (st != 0)
				bad++;
		say("hogs", bad);
		unlink("/tmp/kphys.end");
	}
	close(fdr);
	close(fdb);
	unlink("/mnt/kphys.dat");
	say("end", 0);
	exit(0);
}
