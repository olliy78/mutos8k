/* as_emit.c: reconstructed /usr/bin/as, original addresses 2DAC..31BA (function order measured, module boundaries *Annahme*).
   Split off as_code.c in W7w: encode is the only function of its module (see as_code.c). */
#include "as.h"

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* setcon (original 2DAC): the cell A becomes a constant (type 0x128); in pass 1 the high word of its value is B.  Returns 0 */
setcon(a, b)
register int *a;
register int b;
{
	if (pass == 0)
		a[1] = b;
	*a = 296;
	return (0);
}

/* symdef (original 2DCC): definition of the cell A (size B) by the directive class g8d06: 5 = type 0x12B; 32 = bit 5;
   6, 7 = (6: bit 5 and) the type bits g90d0 and the value g9046, which advances by B (pass 1 only); else message */
symdef(a, b)
register int *a;
register int b;
{
	if (pass == 0) {
		a[2] = b;
		switch (g8d06) {
		case 5:
			*a = 299;
			break;
		case 6:
			*a |= 32;
		case 7:
			*a |= g90d0;
			a[1] = g9046;
			g9046 += b;
			break;
		case 32:
			*a |= 32;
			break;
		default:
			error("error in typdf");
		}
	}
	return ((int)a);
}

/* passini (original 2E38): start of a module with the header record P.  Common: local area stack empty, symbol limits =
   gc79e, scanner cells free.  Pass 1: constant pool at gc79e + 16, module name = the 8 bytes at P + 8 copied to curname
   (area D0F0), *P = 0x40.  Pass 2: section sizes rounded up to even and summed into the section bases (se_d),
   the output files are positioned at the section starts and the header words gca70..gca76 set (magic 0xE807, sizes).
   Finally the section counters 1..4 are cleared. */
passini(p)
int *p;
{
	long a, b, c, e, d;	/* e: unused, the original frame has 5 longs */
	register int i;
	register char *r;
	register char *q;

	g90c6 = 0;
	symend = symlim = gc79e;
	iniobj();
	if (pass == 0) {
		gca06 = gc79e + 16;
		curname = r = (char *)0xD0F0;
		q = (char *)p + 8;
		*p = 64;
		for (i = 0; i < 8; i++)
			*r++ = *q++;
	} else {
		for (i = 1; i < 8; i++) {
			sectab[i].se_pc++;
			sectab[i].se_pc &= ~1;
		}
		for (i = 3; i < 8; i++)
			sectab[i].se_d = sectab[i - 1].se_pc + sectab[i - 1].se_d;
		a = 16;
		b = sectab[2].se_pc;
		c = sectab[3].se_pc;
		d = sectab[4].se_pc;
		lseek(fd_o, a, 0);
		lseek(fd_p, a + b, 0);
		lseek(fd_q, a + b + c, 0);
		lseek(fd_r, a + c + (b << 1), 0);
		lseek(fd_s, a + ((b + c) << 1), 0);
		gca70 = -6137;
		gca72 = b;
		gca74 = c;
		gca76 = d;
		gca78 = 0;
	}
	g90e2 = (int *)objtab;
	g9046 = 0;
	for (i = 1; i <= 4; i++)
		sectab[i].se_pc = 0;
	gca80 = 1;
	g90d0 = 3;
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme* (invented; the original had no symbols). */
/* swabw (original 2FF4): with cflag set, swap the two bytes of each of the (N + 1) / 2 words at P, in place */
swabw(n, p)
register int n;
register unsigned *p;
{
	register unsigned *q;

	if (cflag) {
		if (n & 1)
			n++;
		n >>= 1;
		for (q = p; n; n--)
			*q++ = *p >> 8 | *p++ << 8;
	}
}

/* owrite (original 3038): output of N bytes at P to the file FD.  Pass 2 only.  Up to 20 bytes of the files 1, 3, 4, 5
   are collected in the 40-byte buffers of obtab (flushed when full); longer pieces and file 2 are written directly.
   A write error is fatal. */
owrite(fd, p, n)
int fd;
register char *p;
int n;
{
	register char *d;

	if (pass) {
		if (n > 20)
			goto big;
		switch (fd) {
		case 1:
		case 3:
		case 4:
		case 5:
			if (obtab[fd].ob_n + n >= 40)
				goto big;
			d = obtab[fd].ob_p;
			while (n--) {
				*d++ = *p++;
				obtab[fd].ob_n++;
			}
			obtab[fd].ob_p = d;
			return;
		default:
			goto direct;
		}
big:
		oflush(fd);
direct:
		if (write(fd, p, n) < 0) {
			error("fatal output error");
			fatal();
		}
	}
}

/* oflush (original 3100): write the collected bytes of the buffer N, then empty it */
oflush(n)
int n;
{
	if (obtab[n].ob_n > 0)
		if (write(n, obtab[n].ob_b, obtab[n].ob_n) < 0) {
			error("fatal output error");
			fatal();
		}
	obtab[n].ob_n = 0;
	obtab[n].ob_p = obtab[n].ob_b;
}

/* oflall (original 3188): flush all buffers (1, 3, 4, 5) */
oflall()
{
	int i;

	oflush(1);
	for (i = 3; i < 6; i++)
		oflush(i);
}

/* fatal (original 31BA): flush, truncate the object file (creat) and leave with exit status 4 */
fatal()
{
	oflall();
	creat(oname, 0666);
	fprintf(stderr, "error exit from assembler\n");
	exit(4);
}
