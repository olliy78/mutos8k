/*
 * kstat -- counters of the mutos-plus EM1024 kernel (plan 61 T6).
 *
 *	kstat			totals since the start of the system
 *	kstat command [arg ...]	run the command, then print the differences (standard error)
 *
 * A kernel with a disk cache (plan 71 C5) has three more counters (blocks looked up, found, dropped or units
 * invalidated) and exports its state: the totals also name its size and whether it is switched on.
 *
 * The kernel exports the address of its counters in the table behind the word at 023CH, entry 22 (kernel/conf/conf.c,
 * doc/em1024.md 7.4); the EM256 and the original kernel have 0 there.  The counters are those of the whole system, so
 * a difference holds what other processes did meanwhile and the little kstat itself needs.
 * Own design for mutos-plus (V7 has no such command).  K&R C for the MUTOS cc, 7-bit ASCII, names unique in 8 characters.
 */
#include <stdio.h>
#include <signal.h>

#define CEXIDX	22		/* index of the export pointer in the kernel's table of addresses */
#define CEXVER	4
#define NC	8		/* counters this program knows */
#define NCOLD	5		/* of these, the ones every kernel with counters has */

struct cexport {
	int	ce_ver;
	unsigned ce_uslb;
	int	ce_nslot;
	int	ce_nproc;
	int	ce_ninod;
	int	ce_nfile;
	int	ce_nbuf;
	int	ce_ncnt;
	unsigned ce_cnt;	/* address of long kcnt[] */
	int	ce_psize;
	unsigned ce_cmap;
	int	ce_ntext;
	unsigned ce_text;
	int	ce_tsize;
	unsigned ce_kc;		/* state of the disk cache, only when ce_ncnt >= NC */
};

long	lseek();
int	fd;
unsigned cntadr, kcadr;
int	ncnt;
long	before[NC], after[NC];

main(argc, argv)
int argc;
char **argv;
{
	int i, pid, p, st;

	setup();
	if (argc < 2) {
		readcnt(after);
		show(stdout, after);
		exit(0);
	}
	readcnt(before);
	if ((pid = fork()) == 0) {
		close(fd);
		execvp(argv[1], &argv[1]);
		fprintf(stderr, "kstat: cannot run %s\n", argv[1]);
		_exit(127);
	}
	if (pid == -1) {
		fprintf(stderr, "kstat: cannot fork\n");
		exit(1);
	}
	signal(SIGINT, SIG_IGN);
	signal(SIGQUIT, SIG_IGN);
	while ((p = wait(&st)) != pid && p != -1)
		;
	readcnt(after);
	for (i = 0; i < ncnt; i++)
		after[i] -= before[i];
	show(stderr, after);
	exit((st & 0377) ? 1 : (st >> 8) & 0377);
}

/* find the counters; ends the program when this kernel has none */
setup()
{
	struct cexport x;
	unsigned w, p;

	if ((fd = open("/dev/kmem", 0)) < 0) {
		fprintf(stderr, "kstat: cannot open /dev/kmem\n");
		exit(1);
	}
	kread(0x23C, (char *)&w, 2);
	kread(w + 2 + CEXIDX * 2, (char *)&p, 2);
	if (p == 0) {
		fprintf(stderr, "kstat: this kernel exports no counters\n");
		exit(1);
	}
	kread(p, (char *)&x, sizeof x);
	if (x.ce_ver < 1 || x.ce_ver > CEXVER || x.ce_ncnt < NCOLD) {
		fprintf(stderr, "kstat: unknown export table of the kernel\n");
		exit(1);
	}
	cntadr = x.ce_cnt;
	ncnt = x.ce_ncnt >= NC ? NC : NCOLD;
	kcadr = ncnt == NC ? x.ce_kc : 0;
}

kread(a, b, n)
unsigned a;
char *b;
{
	lseek(fd, (long)a, 0);
	if (read(fd, b, n) != n) {
		fprintf(stderr, "kstat: cannot read /dev/kmem\n");
		exit(1);
	}
}

readcnt(z)
long *z;
{
	kread(cntadr, (char *)z, ncnt * sizeof(long));
}

show(f, z)
FILE *f;
long *z;
{
	long all, hit;
	int pct;

	all = z[0];
	hit = z[1];
	fprintf(f, "bread          %10ld\n", all);
	fprintf(f, "cache hits     %10ld", hit);
	while (all > 1000000L) {	/* keep hit * 100 in a long (and the cc in its registers) */
		all = all >> 1;
		hit = hit >> 1;
	}
	if (all > 0) {
		hit = hit * 100;
		pct = hit / all;
		fprintf(f, "  %d%%", pct);
	}
	fprintf(f, "\ndelayed writes %10ld\n", z[2]);
	fprintf(f, "swap outs      %10ld\n", z[3]);
	fprintf(f, "swap ins       %10ld\n", z[4]);
	if (ncnt == NC)
		cache(f, z);
}

cache(f, z)
FILE *f;
long *z;
{
	int k[3];		/* on, pages, sets */

	fprintf(f, "disk reads     %10ld\n", z[5]);
	fprintf(f, "disk hits      %10ld\n", z[6]);
	fprintf(f, "disk drops     %10ld\n", z[7]);
	kread(kcadr, (char *)k, sizeof k);
	fprintf(f, "disk cache     %10d pages %s\n", k[1], k[0] ? "on" : "off");
}
