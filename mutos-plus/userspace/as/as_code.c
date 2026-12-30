/* as_code.c: reconstructed /usr/bin/as, original addresses 1C0C..2DAC (function order measured).
   W7w: encode is the only function of this module and is compiled WITHOUT -O (`noopt` in link.txt): the original encode is plain c1
   output (prologue jump to the function end, no jr, no merged tails, measured), while setcon at 2DAC is optimized.  *Annahme*: the
   shipped c2 ran out of its 64 KB on encode ("out of space", exit 1; with the reconstruction encode needs 61K) and cc took the
   unoptimized c1 output (cc.c: callsys(pass2) failed -> assource = tmp5).  The rest of the former as_code.c is in as_main.c.
   All functions are reconstructed (no stubs since doc/userspace/wk_w7o.md). */
#include "as.h"

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* write pointers of the code and relocation word buffers and the start of the current instruction in them
   (original data 69A8..69AE, initialized) */
int *cwp = g90e6;
int *rwp = g91ae;
int *cws = g90e6;
int *rws = g91ae;

/* encode (original 1C0C, W7j: FIRST HALF = prologue, pass 0 length switch, pass 1/2 code switch up to class 108/103/104
   and the common tail, W7k: second half 22BE..29DA, see doc/userspace/wk_w7j.md):
   builds the code words of the instruction of the mnemonic entry MN in g90e6 (relocation words in g91ae) from the
   operand cells g90b0[] and writes them; pass 0 only counts the length into g9046. */
encode(mn)
register struct mncl *mn;
{
	register int u1, u2;		/* unused in the original (R12, R11) */
	register int cls;
	register int k;
	register int ty;
	int *xp;
	int *yp;
	int n;
	int msk;			/* displacement mask (original FFEC) */
	int iv;
	long lv;
	long lt;
	char *endp;
	char *begp;

	begp = g90e6;
	cwp = g90e6;
	rwp = g91ae;
	begp = g90e6;
	cws = cwp;
	rws = rwp;
	cls = mn->mc_cls;
	if (cls > 100) {
		*cwp++ = 0;
		xp = cwp;
		*cwp++ = mn->mc_w[4];
	} else {
		*cwp++ = mn->mc_w[4];
		*cwp = 0;
	}
	*rwp++ = 0;
	*rwp = 0;
	opclass(cws, mn);
	n = 0;
	g90c4 = 0;
	switch (cls = mn->mc_cls) {	/* W7w: the original loads the class again here */
	case 44:
	case 62:
	case 72:
	case 106:
	case 67:
	case 101:
	case 105:
	case 109:
		g90c4 = 1;
		break;
	case 51:
	case 97:
		if (*mn->mc_name == 'S')
			g9278 = g9276 = 0;	/* 15th step: the original stores g9276 first */
	default:	/* 15th step: the table default is the end jump of the switch body (original 1CE4); an empty statement, no second jump */
		;
	}
	g90e2 = g90b0[g90c4];
	ty = *g90e2;
	k = 4;
	if (pass == 0) {
		/* pass 0: only the length */
		g9046 += 2;
		switch (cls) {
		case 13:
		case 14:
		case 81:
			if (ty == 64)
				g90e2 = g90b0[1];
		case 11: case 12: case 22: case 23: case 51: case 97: case 98:
			/* W7r: original switch 2 (69B4) group 1D8E: the operand g90b0[g90c4] takes its words (CALL, CLR, LD to
			   a direct address, ...); W7q had only 11 and an invented second pass for class 21.  W7w: the case labels
			   stand at len1 itself (table entry 1D8E), no goto */
len1:
			ty = *g90e2;
			if (ty == 1 || ty == 2)
				g9046 += 2;
			else if (ty == 16) {
				if (g9278)
					g9046 += 2;
				g9046 += 2;
			}
			if (cls == 51 || cls == 97) {
				g9046 += 2;
				if (g9278)
					g9046 += 2;
			}
		default:	/* W7w (15th step): the table default (69B4..) is this break (original 1DE4), not the end of the switch */
			break;
		case 21:
			g90e2 = g90b0[1];
			goto len1;
		case 41: case 42: case 43: case 44:
		case 63: case 64: case 65: case 66: case 67:
		case 71: case 72: case 103: case 104: case 107: case 108: case 118:
			g9046 += 2;
			break;
		case 61:
			g90e2 = g90b0[1];
			g9046 += 2;
			goto len1;
		case 62:
			/* mutos-plus (plan 71 B): in the store form `ldm addr,r1,#n` the address is operand 0 (the original takes
			   the register and so counts no address word: all following offsets are wrong, ld: "symbol not found") */
			g90e2 = g90b0[0];
		case 101: case 102: case 105: case 106: case 109:
		case 115: case 116: case 119:
			g9046 += 2;
			goto len1;
		}
		iniobj();
		g90de = 0;
		return;
	} else {
		switch (cls) {
		case 11:
			if (g90de == 2) {
				g90e2 = g90b0[1];
				*cws |= opmask(3) & 2;
				g90e2 = g90b0[0];
			}
			goto L29DA;
		case 12:
		case 98:
			g90e2 = g90b0[1];
			if (*mn->mc_name == 'I' || *mn->mc_name == 'D')
				((struct obj *)g90e2)->o_val--;
			if (cls == 98)
				*cws |= opmask(7);
			else
				*cws |= opmask(15);
			g90e2 = g90b0[0];
			goto L29DA;
		case 13:
			if (ty == 64) {
				*cws |= opmask(15);
				g90e2 = g90b0[1];
			} else
				*cws |= 8;
			goto L29DA;
		case 81:
			*cws |= opmask(15);
			*cws |= opmask(15) << 4;
			break;
		case 82:
			*cws |= opmask(15) << 4;
			*cws |= opmask(15);
			break;
		case 14:
			*cws |= opmask(15);
			g90e2 = g90b0[1];
			goto L29DA;
		case 102:
		case 115:
		case 116:
		case 119:
			k = 1;
			goto L1FC2;
		case 101:
		case 105:
		case 106:
		case 109:
			k = 0;
L1FC2:
			g90e2 = g90b0[k];
			ty = opmask(15);
			g90e2 = g90b0[k ? 0 : 1];
			switch (*g90e2) {
			case 0x4000:
				*cws |= 0x0E04;
				*xp &= 0xFFF0;
				goto L2044;
			case 8:
				if (k)
					*cws |= 0x0F00;
				else
					*cws |= 0x0F08;
L2044:
				*cws |= ty << 4;
				*xp |= opmask(15) << 8;
				break;
			case 4:
				*cws |= opmask(15) << 4 | 0x0F04;
				if (k)
					*cws |= 8;
				goto L215E;
			case 1:
				lv = ((struct obj *)g90e2)->o_val >> 16;
				if (lv & 0x000FFFF0 && (lv & 0x000FFFF0) != 0x000FFFF0 && pass == 1)
					error("illegal value");
				*cws |= (15 & lv) << 4;
			case 2:
				*cws |= 0x0F04;
				rwp++;
				*rwp++ = opreg();
				*cwp++ = opmask(-1);
				if (k)
					*cws |= 8;
L215E:
				*xp |= ty << 8;
			}
			if (cls == 106 || cls == 116) {
				g90e2 = g90b0[2];
				if (((struct obj *)g90e2)->o_val == 1)
					*xp |= 4;
				else
					*xp |= 9;
			}
			break;
		case 118:
			*cws |= 4;
			goto L2216;
		case 107:
			g90e2 = g90b0[1];
			*xp |= opmask(15) << 8;
			g90e2 = g90b0[0];
L2216:
		case 108:
			*cws |= opmask(15) << 4 | 0x8E00;
			break;
		case 103:
			*cws = 0x8E24;
			lv = opmask(31);
			if (lv > 8)
				*xp |= (lv - 8) << 8;
			else
				*xp |= lv;
			break;
		case 104:
			*cws |= 0x8E04;
			*xp |= opmask(15);
			break;
		case 21:
		case 73:
			*cws |= opmask(15);
			g90e2 = g90b0[1];
			goto L29DA;
		case 22:
		case 74:
			g90e2 = g90b0[1];
			*cws |= opmask(15);
			g90e2 = g90b0[0];
			goto L29DA;
		case 71:
			*cws |= opmask(15) << 4;
			k = 0;
			g90e2 = g90b0[1];
			goto L29DA;
		case 72:
			g90e2 = g90b0[1];
			*cws |= opmask(15) << 4;
			g90e2 = g90b0[0];
			k = 0;
			goto L29DA;
		case 91:
			*cws |= opmask(240);
			break;
		case 92:
			*cws &= ~opmask(3);
			break;
		case 94:
			if (g90de == 1)
				*cws |= opmask(15);
			break;
		case 93:
			break;
		case 31:
			*cws |= opmask(15) << 8;
			msk = 255;
L23F0:
			/* relative displacement: lt = address of the next instruction */
			lt = g9046 + 2;
			lt &= 0xFFFFL;
			lv = opmask(-1);
			lv = lv - lt;
			k = msk >> 1;
			if (cls != 33 && cls != 96)
				lv = -lv;
			lv >>= 1;
			if (-k >= lv || k < lv || (cls == 31 && lv <= 0))
				if (pass == 1)
					error("ILLEGAL VALUE");
			*cws |= msk & lv;
			break;
		case 32:
			*cws |= opmask(15) << 8;
			*cws |= opmask(255);
			break;
		case 96:
			*cws |= opmask(15) << 8;
		case 33:
			msk = 255;
			goto L23F0;
		case 34:
			msk = 4095;
			goto L23F0;
		case 41:
			*rwp++ = 0;
			*cwp++ = (15 & (((struct obj *)g90e2)->o_val >> 16)) << 8;
			*cws |= opmask(15) << 4;
			*cws |= opmask(15);
			break;
		case 43:
			*cws |= opmask(15);
			*rwp++ = 0;
			*cwp++ = (15 & (((struct obj *)g90e2)->o_val >> 16)) << 8;
			*cws |= opmask(15) << 4;
			break;
		case 42:
		case 44:
			while (g90de--) {
				g90c4++;
				g90c4 &= 1;
				g90c4--;
				if (*g90e2 == 32) {
					*rwp++ = opreg();
					*cwp++ = opmask(-1);
					continue;
				}
				if (*g90e2 == 1024) {
					*cws |= (15 & (((struct obj *)g90e2)->o_val >> 16)) << 4;
					*rwp++ = opreg();
					*cwp++ = opmask(-1);
					continue;
				}
				if (*g90e2 == 8)
					*cws |= opmask(15);
			}
			break;
		case 51:
		case 97:
			goto L29DA;
L2700:
			/* the same operand format dispatch as case 16 below, for the second operand */
			g90e2 = g90b0[1];
			if (g9278) {
				*rwp++ = 0;
				*cwp++ = ((struct obj *)g90e2)->o_val >> 16;
				*rwp++ = 0;
				*cwp++ = opmask(-1);
			} else if (g9276) {
				*rwp++ = 0;
				*cwp++ = opmask(255);
				*(cwp - 1) |= *(cwp - 1) << 8;
			} else {
				*rwp++ = opreg();
				iv = opmask(-1);
				if (cls == 97)
					iv = -iv;
				*cwp++ = iv;
			}
			break;
		case 61:
		case 62:
			*cwp |= opmask(15) << 8;
			g90e2 = g90b0[2];
			((struct obj *)g90e2)->o_val--;
			*rwp++ = 0;
			*cwp++ |= opmask(15);
			g90e2 = g90b0[1];
			if (cls == 62)
				g90e2 = g90b0[0];
			goto L29DA;
		case 63:
			*rwp++ = 0;
			*cwp++ = opmask(15) << 8;
			*(cwp - 2) |= opmask(15);
			break;
		case 67:
			g90c4++;
			g90c4 &= 1;
			g90c4--;
		case 64:
		case 65:
			*cwp |= (*cws & 0xE0) >> 4;
			*cws &= 0xFF0F;
			*rwp++ = 0;
			*cwp++ |= opmask(15) << 4;
			*cws |= opmask(15) << 4;
			g90e2 = g90b0[2];
			*(cws + 1) |= opmask(15) << 8;
			if (g90de == 4)
				*(cws + 1) |= opmask(15);
			break;
		case 66:
			*cws |= opmask(15) << 4;
			*rwp++ = 0;
			*cwp++ = opmask(15) << 8;
			break;
		case 95:
			*cws |= opmask(255);
			break;
		default:
L29DA:
			/* dispatch on the type word of the operand cell g90e2 (original 29DA..2BEA) */
			switch (*g90e2) {
			case 4:
			case 8:
			case 64:
			case 256:
			case 2048:
				*cws |= opmask(15) << k;
				break;
			case 1:
				lv = ((struct obj *)g90e2)->o_val >> 16;
				if (lv & 0x000FFFF0 && (lv & 0x000FFFF0) != 0x000FFFF0 && pass == 1)
					error("illegal value");
				lv &= 15;
				*cws |= lv << k;
			case 2:
				*rwp++ = opreg();
				*cwp++ = opmask(-1);
				break;
			case 16:
				if (g9278) {
					*rwp++ = 0;
					*cwp++ = ((struct obj *)g90e2)->o_val >> 16;
					*rwp++ = 0;
					*cwp++ = opmask(-1);
				} else if (g9276) {
					*rwp++ = 0;
					*cwp++ = opmask(255);
					*(cwp - 1) |= *(cwp - 1) << 8;
				} else {
					*rwp++ = opreg();
					iv = opmask(-1);
					if (cls == 97)
						iv = -iv;
					*cwp++ = iv;
				}
				break;
			default:
				error(" illegal operation format");
			}
			if (cls == 51 || cls == 97)
				goto L2700;
			if (*mn->mc_name == 'P') {
				/* swap the two register nibbles of the first word */
				k = *cws & 15;
				cls = *cws & 0xF0;
				*cws &= 0xFF00;
				*cws |= k << 4;
				*cws |= cls >> 4;
			}
			break;
			/* W7w: dead code in the original (2C48), kept by the unoptimized c1 output; source form *Annahme* */
			error("no code");
		}
	}
	/* common tail (original 2C6A) */
	endp = (char *)cwp;
	n = endp - begp;
	if (pass == 1 && lflag) {
		xp = cws;
		yp = rws;
		while (xp < cwp) {
			/* W7w (15th step): format as in the original (6BB4): no blank between the address and the section letter */
			fprintf(lstfile, "%04x%c %04x %04x\n", g9046, segch[g90d0], *xp, *yp);
			xp++;
			yp++;
		}
	}
	g9046 += n;
	begp = endp;
	if (endp > g90e6) {
		if (pass == 1) {
			n = endp - g90e6;
			swabw(n, g90e6);
			swabw(n, g91ae);
			owrite(fd_o, g90e6, n);
			owrite(fd_q, g91ae, n);
		}
		cwp = g90e6;
		rwp = g91ae;
		for (g90ca = 0; g90ca < 4; g90ca++, rwp++, cwp++) {
			*cwp = 0;
			*rwp = 0;
		}
	}
	iniobj();
	g90de = 0;
	return;
}
