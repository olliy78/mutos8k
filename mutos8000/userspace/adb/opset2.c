/* opset2.c, part 2 of the Z8000 disassembler: operand table, system call names, operand and register output.
   The tables were read from the original image (data 62F4..65FB) by a host script; this C text is the source. */

/* Not V7: reconstructed from the MUTOS binary (listing address 20AE-2B2D, data 62F4-67E9, doc/userspace/wk_a4.md, wk_a5.md).
 * Second module of the original opset (see opset.c).  Names are role names, not the originals (unknown).  The string literals
 * of the functions lie in source order behind the system call names (663C, then 678C). */

#include "defs.h"

/* common words and tables of opset.c */
extern INT	opmode, opoff, opseen;
extern unsigned	opins, opcur;
extern INT	hexpfx;
extern L_INT	dot;
extern char	*ctlnam[], *usrnam, *fpnam[], *condnam[];
extern int	clsa[], clsb[];

/* operand table entry: class code and four mask/shift words (meaning: wk_a4.md) */
struct opnd {
	int	od_class;
	int	od_w[4];
};

/* system call name entry (index = system call number of MUTOS: sysent.c, 0 = clearsig) */
struct sysnam {
	int	sy_nargs;
	char	*sy_name;
};

/* 62F4: operand classes: class code, then mode and field mask of the first operand and of the second (mode -1/-2: depends on the
 * instruction, 0: none; mask -1 = the operand is the next word) -- order of od_w: mode1, mode2, mask1, mask2 (read by opclass) */
struct opnd opndtab[] = {
	{ 0xA, { 0xFFFE, 0xFFFE, 0x0, 0x0 } },
	{ 0xB, { 0xFFFF, 0x0, 0xF0, 0x0 } },
	{ 0xC, { 0xFFFF, 0x3, 0xF0, 0xF } },
	{ 0xD, { 0x8, 0xFFFF, 0xF, 0xF0 } },
	{ 0xE, { 0x8, 0x1, 0xF, 0xF0 } },
	{ 0xF, { 0xFFFF, 0xD, 0xF0, 0xF } },
	{ 0x10, { 0xFFFE, 0xFFFE, 0x0, 0x0 } },
	{ 0x11, { 0xF, 0x0, 0xF0, 0x0 } },
	{ 0x12, { 0xF, 0xF, 0xF0, 0xF00 } },
	{ 0x14, { 0x1, 0xFFFF, 0xF, 0xF0 } },
	{ 0x15, { 0x1, 0xFFFF, 0xF, 0xF0 } },
	{ 0x16, { 0xFFFF, 0x1, 0xF0, 0xF } },
	{ 0x17, { 0xFFFF, 0x0, 0xF0, 0x0 } },
	{ 0x18, { 0xFFFF, 0x0, 0xF0, 0x0 } },
	{ 0x19, { 0x2, 0xFFFF, 0xF0, 0xF } },
	{ 0x1A, { 0xFFFF, 0x2, 0xF, 0xF0 } },
	{ 0x1B, { 0x11, 0x0, 0xF, 0x0 } },
	{ 0x1C, { 0x10, 0x0, 0xF, 0x0 } },
	{ 0x1D, { 0xFFFE, 0xFFFE, 0xF, 0x0 } },
	{ 0x33, { 0xFFFF, 0x3, 0xF0, 0xFFFF } },
	{ 0x34, { 0x1, 0x3, 0xF0, 0x3 } },
	{ 0x35, { 0xFFFF, 0x3, 0xF0, 0xFFFF } },
	{ 0x3D, { 0x1, 0xFFFF, 0xF00, 0xF0 } },
	{ 0x3E, { 0xFFFF, 0x1, 0xF0, 0xF00 } },
	{ 0x42, { 0x1, 0x1, 0xF0, 0xF00 } },
	{ 0x1F, { 0x1, 0xC, 0xF00, 0x7F } },
	{ 0x20, { 0x1, 0x3, 0xF00, 0xFF } },
	{ 0x21, { 0x8, 0xC, 0xF00, 0xFF } },
	{ 0x22, { 0xC, 0x0, 0xFFF, 0x0 } },
	{ 0x29, { 0x7, 0x1, 0xF0, 0xF } },
	{ 0x2A, { 0x6, 0x1, 0xF0, 0xF } },
	{ 0x2B, { 0x1, 0x7, 0xF, 0xF0 } },
	{ 0x2C, { 0x1, 0x6, 0xF, 0xF0 } },
	{ 0x2D, { 0xC, 0x1, 0xFFFF, 0xF } },
	{ 0x2E, { 0x1, 0xC, 0xF, 0xFFFF } },
	{ 0x40, { 0x2, 0x2, 0xF0, 0xF0 } },
	{ 0x41, { 0x1, 0x2, 0xF0, 0xF0 } },
	{ 0x43, { 0x2, 0x2, 0xF0, 0xF0 } },
	{ 0x44, { 0x2, 0x2, 0xF0, 0xF0 } },
	{ 0x3F, { 0x1, 0x1, 0xF00, 0xF } },
	{ 0x47, { 0x1, 0x4, 0xF0, 0xFFFF } },
	{ 0x48, { 0x4, 0x1, 0xFFFF, 0xF0 } },
	{ 0x49, { 0x1, 0x2, 0xF, 0xF0 } },
	{ 0x4A, { 0x2, 0x1, 0xF0, 0xF } },
	{ 0x51, { 0x9, 0x1, 0xF, 0xF0 } },
	{ 0x52, { 0x1, 0x9, 0xF0, 0xF } },
	{ 0x53, { 0x1, 0x0, 0xF0, 0x0 } },
	{ 0x5B, { 0xA, 0x0, 0xF0, 0x0 } },
	{ 0x5C, { 0xB, 0x0, 0x3, 0x0 } },
	{ 0x5D, { 0x0, 0x0, 0x0, 0x0 } },
	{ 0x5E, { 0x8, 0x0, 0xF, 0x0 } },
	{ 0x5F, { 0xE, 0x0, 0xFF, 0x0 } },
};

/* 64FC: system calls (argument count, name) */
struct sysnam systab[] = {
	{ 0, "clearsig" },
	{ 1, "exit" },
	{ 0, "fork" },
	{ 3, "read" },
	{ 3, "write" },
	{ 2, "open" },
	{ 1, "close" },
	{ 0, "wait" },
	{ 2, "creat" },
	{ 2, "link" },
	{ 1, "unlink" },
	{ 2, "exec" },
	{ 1, "chdir" },
	{ 0, "time" },
	{ 3, "mknod" },
	{ 2, "chmod" },
	{ 3, "chown" },
	{ 1, "break" },
	{ 2, "stat" },
	{ 4, "seek" },
	{ 0, "getpid" },
	{ 3, "mount" },
	{ 1, "umount" },
	{ 1, "setuid" },
	{ 0, "getuid" },
	{ 2, "stime" },
	{ 4, "ptrace" },
	{ 1, "alarm" },
	{ 2, "fstat" },
	{ 0, "pause" },
	{ 2, "utime" },
	{ 2, "stty" },
	{ 2, "gtty" },
	{ 2, "access" },
	{ 1, "nice" },
	{ 1, "ftime" },
	{ 0, "sync" },
	{ 2, "kill" },
	{ 0, "38" },
	{ 0, "39" },
	{ 0, "40" },
	{ 2, "dup" },
	{ 0, "pipe" },
	{ 1, "times" },
	{ 4, "profil" },
	{ 0, "45" },
	{ 1, "setgid" },
	{ 0, "getgid" },
	{ 2, "signal" },
	{ 0, "49" },
	{ 0, "50" },
	{ 0, "51" },
	{ 0, "52" },
	{ 0, "53" },
	{ 3, "ioctl" },
	{ 0, "55" },
	{ 0, "56" },
	{ 0, "57" },
	{ 0, "58" },
	{ 3, "exece" },
	{ 1, "umask" },
	{ 1, "chroot" },
	{ 0, "62" },
	{ 0, "63" },
};

/* 20AE, 38 bytes: fetch the next instruction word (the word at dot + the bytes read so far) */
opnextw()
{
	opoff += 2;
	return(chkget(inkdot(opoff - 2), ISP));
}

/* 20D4, 1272 bytes: operand class decoder.  cls = class code of the opcode table, sz = size code (see opset.c), space is passed
 * on (unused by opoperand), f is unused.  Looks the class up in opndtab, which gives the mode and the field mask of two operands
 * (a mode of -1/-2 means: depends on the size bits / the instruction), and prints the operands through opoperand. */
opclass(cls,sz,space,f)
{
	register struct opnd *t;
	INT fld, mode2, mode1, wide2, wide1, size, mask2, mask1, regf, saved, k1, k2;

	k1 = 0;
	k2 = 0;
	size = sz;
	if (cls == 0x5D)
		return;
	for (t = opndtab; t->od_class != cls; t++)
		;
	mask2 = t->od_w[3];
	mask1 = t->od_w[2];
	mode2 = t->od_w[1];
	mode1 = t->od_w[0];
	wide2 = wide1 = 0;
	if (mode2 == -1 || mode1 == -1) {
		fld = (opins & 0xC000) >> 14;
		regf = (cls == 0x19 || cls == 0x1A) ? opins & 0xF : opins & 0xF0;
		if (mode2 == -1) {
			mode2 = regf ? clsb[fld] : clsa[fld];
			if (mode2 == 3)
				mask2 = -1;
		} else
			mode1 = regf ? clsb[fld] : clsa[fld];
	} else if (mode2 == -2) {
		switch (((opins & 0xC000) >> 14) + (opins & 0xF)) {
		/* The shared tails are written with goto: only this form gives the original block order (wk_a5.md 4.2). */
		case 6:
			mode1 = 15;
			goto m1f0;
		case 12:
			mode1 = 2;
			goto m1f0;
	m1five:
			mode1 = 5;
	m1f0:
			mask1 = 0xF0;
			goto m2f00;
		case 13:
			opseen = 0;
			k2 = 1;
			if (opins & 0xF0)
				goto m1five;
			mode1 = 4;
			mask1 = -1;
	m2f00:
			mask2 = 0xF00;
			mode2 = 15;
			break;
		case 10:
			mask2 = 0xF00;
			mode2 = 1;
			mask1 = 0xF0;
			mode1 = 15;
			break;
		case 2:
			mask2 = 0xF0;
			mode2 = 15;
			mask1 = 0xF00;
			mode1 = 1;
			break;
		case 4:
			mask2 = 0xF0;
			mode2 = 2;
			goto m1f00;
		case 5:
			k1 = 1;
			if (opins & 0xF0) {
				mask2 = 0xF0;
				mode2 = 5;
			} else {
				mask2 = -1;
				mode2 = 4;
			}
			k1 = 1;
	m1f00:
			mode1 = 15;
			mask1 = 0xF00;
			break;
		}
		if (mask2 == 0xF00)
			wide2 = 1;
		else if (mask1 == 0xF00)
			wide1 = 1;
		if (cls == 0x1D) {
			if (mode2 == 15)
				mode2 = 0x12;
			else
				mode1 = 0x12;
		}
	}
	switch (cls) {
	case 0x14:
		if ((opins & 0x3F00) == 0x1800 || (opins & 0x3F00) == 0x1A00)
			size = 5;
		else if ((opins & 0x3F00) == 0x1900 || (opins & 0x3F00) == 0x1B00)
			size = 3;
		break;
	case 0x3D:
	case 0x3F:
	case 0x40:
	case 0x41:
	case 0x44:
		wide1 = 1;
		break;
	case 0x3E:
		if (mode1 != 2) {
			saved = opnextw();
			opcur = opnextw();
			opseen = 1;
		}
		wide2 = 1;
		break;
	case 0x12:
	case 0x42:
	case 0x43:
		wide2 = 1;
		break;
	}
	if (k2)
		saved = opcur;
	opoperand(size, mode1, mask1, wide1, space);
	if (cls == 0x3E && mode1 != 2 || k2)
		opcur = saved;
	if (mode2 == 0)
		return;
	if (mode1 == 8)
		printc('\t');
	else if (cls != 0x34)
		printc(',');
	if (cls == 0x42 || cls == 0x3F || cls == 0x33)
		size = 2;
	else
		size = sz;
	if (cls == 0x35)
		opseen = 0;
	if (cls == 0x3D && mode2 != 2) {
		saved = opcur;
		opcur = opnextw();
		opseen = 1;
	}
	if (k1) {
		saved = opcur;
		opseen = 0;
	}
	opoperand(size, mode2, mask2, wide2, space);
	if (cls == 0x3D && mode2 != 2 || k1)
		opcur = saved;
	if (cls == 0x3D || cls == 0x3E) {
		printc(',');
		opoperand(2, 13, 15, 1);
	} else if (cls == 0x10) {
		opseen = 1;
		printc(',');
		opoperand(2, 3, 12, 1);
	} else {
		if (cls == 0x40 || cls == 0x41 || cls == 0x43 || cls == 0x44) {
			printc(',');
			opoperand(2, 1, 0xF00, 1);
		}
		if (cls == 0x41 || cls == 0x44) {
			printc(',');
			opoperand(2, 8, 0xF, 1);
		}
	}
}

/* 25CC, 910 bytes: output of one operand.  sz = size code, mode = kind of operand (1..18, see the cases), mask = field of the
 * instruction word, wide = the operand needs a word of its own (the next instruction word, fetched once into opcur) */
opoperand(sz,mode,mask,wide)
{
	register unsigned w;
	register INT f, t;
	register INT n = wide;
	L_INT l;

	if (mask == -1 || mode == 6 || mode == 7 || mode == 5 || mode == 4)
		n = 1;
	if (n && opseen)
		w = opcur;
	else if (n) {
		opcur = w = opnextw();
		opseen = 1;
	} else
		w = opins;
	if (mode == 3 && sz == 3) {
		l = leng(w);
		l <<= 16;
		l += leng(opnextw());
		printc('#');
		psymoff(l, DSYM, "");
		return;
	}
	n = 0;
	if (mask == 0xF0)
		n = 4;
	else if (mask == 0xF00)
		n = 8;
	else if (mask == 0xC)
		n = 2;
	switch (mode) {
	case 1:
		f = (w & mask) >> n;
		opreg(f, sz);
		break;
	case 15:
		f = (w & mask) >> n;
		printf("f%d", f);
		break;
	case 2:
		f = (w & mask) >> n;
		if (f == 15)
			printf("@SP");
		else if (f == 14)
			printf("@FP");
		else
			printf("@r%d", f);
		break;
	case 11:
		f = opins & 3;
		if (f == 0)
			printf("nvi,vi");
		else if (f == 1)
			printf("vi");
		else
			printf("nvi");
		break;
	case 13:
		f = (w & 0xF) + 1;
		printf("#%x", f);
		break;
	case 14:
		w &= 0xFF;
		prints(systab[w].sy_name);
		break;
	case 16:
		f = (opcur & mask) >> 1;
		prints(fpnam[f]);
		break;
	case 17:
		f = opcur & mask;
		if (f)
			prints(fpnam[f + 3]);
		else
			prints(fpnam[((opcur & 0xF00) >> 8) + 11]);
		break;
	case 3:
		opimm(mask, sz, w, n);
		break;
	case 8:
		prints(condnam[(w & mask) >> n]);
		break;
	case 4:
		hexpfx = 0;
		psymoff(leng(w), opmode, "");
		hexpfx = 1;
		break;
	case 12:
		f = w & mask;
		if (mask == 0xFFF && (f & 0x800))
			f |= 0xF000;
		else if (mask == 0xFF && (f & 0x80))
			f |= 0xFF00;
		if (mask == 0xFFF || mask == 0x7F)
			f *= -2;
		else if (mask == 0xFF)
			f <<= 1;
		w = shorten(dot) + f + opoff;
		psymoff(leng(w), ISYM, "");
		break;
	case 5:
		f = opsign(w);
		if ((t = (opins & mask) >> n) == 14)
			printf("%x(FP)", f);
		else
			printf("%x(r%d)", f, t);
		break;
	case 18:
		f = (w & mask) >> n;
		prints(usrnam);
		break;
	case 9:
		f = opins & 7;
		prints(ctlnam[f]);
		break;
	case 6:
		f = (opins & mask) >> n;
		printf("r%d(#", f);
		f = opsign(w);
		printf("%x)", f);
		break;
	case 7:
		f = (opins & mask) >> n;
		t = (w & 0xF00) >> 8;
		printf("r%d(r%d)", f, t);
		break;
	case 10:
		opcond(opins);
		break;
	default:
		printf("def %x", opins);
	}
}

/* 295A, 36 bytes: prints '-' for a negative number and returns its absolute value */
opsign(x)
{
	if (x < 0) {
		printc('-');
		return(-x);
	}
	return(x);
}

/* 297E, 146 bytes: register name: SP/FP for r15/r14 of a word register, else r<n>, rr<n> (long), rq<n> (quad), rh<n>/rl<n> (byte) */
opreg(r,sz)
{
	if (r == 15 && sz == 2)
		printf("SP");
	else if (r == 14 && sz == 2)
		printf("FP");
	else {
		printc('r');
		if (sz == 3)
			printc('r');
		else if (sz == 5)
			printc('q');
		else if (sz == 1) {
			if (r > 7) {
				r -= 8;
				printc('l');
			} else
				printc('h');
		}
		printf("%d", r);
	}
}

/* 2A10, 160 bytes: immediate operand.  mask = field, sz = size code, w = the word, n = shift of the field */
opimm(mask,sz,w,n)
unsigned w;
{
	register INT v;

	if (mask == -1) {
		if (sz == 1) {
			v = w & 0xFF;
			if (v > 0xF0) {
				w = v;
				w |= 0xFF00;
				v = w;		/* a byte above F0 is a small negative number */
			}
		} else
			v = w;
	} else
		v = (w & mask) >> n;
	if (mask == 3) {
		if (v == 0)
			return;
		printc(',');
	}
	if (mask == 12 || mask == 3)
		printf("#%x", v);
	else {
		printc('#');
		psymoff(leng(v), DSYM, "");
	}
}

/* 2AB0, 126 bytes: flag names C Z S V of the bits 7..4 of x, separated by commas */
opcond(x)
unsigned x;
{
	register INT n, f;

	n = 0;
	f = (x & 0xF0) >> 4;
	if (f & 8) {
		printc('C');
		n = 1;
	}
	if (f & 4) {
		if (n)
			printc(',');
		n++;
		printc('Z');
	}
	if (f & 2) {
		if (n)
			printc(',');
		n++;
		printc('S');
	}
	if (f & 1) {
		if (n)
			printc(',');
		printc('V');
	}
}
