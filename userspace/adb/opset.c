/* opset.c, part 1 of the Z8000 disassembler: the name and opcode tables and printins.
   The tables were read from the original image (/usr/bin/adb, data 585A..62F3) by a host script; this C text is the source. */

/* Not V7: reconstructed from the MUTOS binary (listing address 1E10-20AD, data 585A-62F3, doc/userspace/wk_a4.md).
 * The original opset is TWO modules (the string pool of a module lies behind its data and switch tables; the first pool
 * 5F4C-62F3 ends at "kein code %x" and the operand table 62F4 follows it): this file (tables, printins) and opset2.c
 * (operand table, system call names, operand/register output).  All names are invented (Annahme); the 8-character limit holds.
 * printins is still a PLACEHOLDER (A5): it only carries what the layout needs (a switch of 5 table words at 5F42, the literal
 * "kein code %x", the static buffer at 7834 and the six common words 6F5A..6F65).
 * Every pointer in a table gets its own string (no merging, "" too): the pool is the strings in table order. */

#include "defs.h"

/* opcode table entry: instruction word pattern, mask, operand class, mnemonic, size code.  printins passes the size code on
 * to opclass: 1 byte, 2 word, 3 long, 5 quad (all measured as arguments of opreg), 4 = byte or word by bit 8 of the instruction,
 * 6 = floating point (size from the second word, becomes 7/8/9), 7 = no size.  So op_len is NOT a length in bytes. */
struct opent {
	int	op_code;
	int	op_mask;
	int	op_class;
	char	*op_name;
	int	op_len;
};

/* common (bss) words of the disassembler; original 6F5A..6F65 in this order (A3: 12 bytes before digitptr).
 * Names are invented (Annahme) from the use in printins/opclass/opoperand. */
INT		opmode;		/* 6F5A: address mode passed to psymoff (7 = DSYM, 2 = ISYM for code operands) */
INT		opspace;	/* 6F5C: the idsp argument of printins */
INT		opoff;		/* 6F5E: bytes of the instruction fetched so far (starts at 2: the first word is passed in) */
INT		opseen;		/* 6F60: opcur holds a second instruction word that is valid */
unsigned	opins;		/* 6F62: first instruction word */
unsigned	opcur;		/* 6F64: second instruction word (valid if opseen), later the word an operand is taken from */

extern INT	hexpfx;		/* output.c: printdbl writes '%' instead of '#' while set */
extern INT	dotinc;		/* command.c: increment of dot (printins sets it to the instruction length) */

/* 10-byte scratch buffer, module bss at the original 7834 (after the commons, behind crt0's bss word) */
static char opbuf[10];

/* 585A */
char dbjnz[] = "dbjnz";

/* 5860: control register names (index = register number), 5870: "user", 5872: floating point names: 4 rounding modes, then the 16 flag
 * names from 587A (opoperand indexes it at 5872+2*(f+3) and 5872+2*(x+11): ONE array in the original, A4 had it split in two) */
char *ctlnam[] = {
	"",
	"flags",
	"fcw",
	"refresh",
	"psapseg",
	"psap",
	"nspseg",
	"nsp",
};
char *usrnam = "user";
char *fpnam[] = {
	"rn",
	"rz",
	"rp",
	"rm",
	"inv",
	"fov",
	"",
	"un",
	"",
	"",
	"",
	"dz",
	"inx",
	"de",
	"",
	"nan",
	"",
	"",
	"",
	"ix",
};
/* 589A: two arrays of three operand-mode codes, selected in opclass by the size bits of the instruction (bits 15-14) */
int clsa[] = { 3, 4, 1 };
int clsb[] = { 2, 5, 1 };
/* 58A6: condition code names, index = 4-bit condition field */
char *condnam[] = {
	"f",
	"lt",
	"le",
	"ule",
	"ov",
	"mi",
	"eq",
	"ult",
	"",
	"ge",
	"gt",
	"ugt",
	"nov",
	"pl",
	"ne",
	"uge",
};
/* 58C6: opcode table A, 137 entries and a zero terminator (the first entry has class 0 and the name "f") */
struct opent optab[] = {
	{ 0xE00, 0x3E00, 0x0, "f", 0 },
	{ 0x7A00, 0xFFFF, 0x5D, "halt", 2 },
	{ 0x7B08, 0xFFFF, 0x5D, "mset", 2 },
	{ 0x7B09, 0xFFFF, 0x5D, "mres", 2 },
	{ 0x7B00, 0xFFFF, 0x5D, "iret", 2 },
	{ 0x7B0A, 0xFFFF, 0x5D, "mbit", 2 },
	{ 0x8D07, 0xFFFF, 0x5D, "nop", 2 },
	{ 0x7C00, 0xFFFC, 0x5C, "di", 2 },
	{ 0x7C04, 0xFFFC, 0x5C, "ei", 2 },
	{ 0x9E00, 0xFFF0, 0x5E, "ret", 2 },
	{ 0x8D01, 0xFF0F, 0x5B, "setflg", 2 },
	{ 0x8D03, 0xFF0F, 0x5B, "resflg", 2 },
	{ 0x8D05, 0xFF0F, 0x5B, "comflg", 2 },
	{ 0xB800, 0xFF0F, 0x43, "trib", 2 },
	{ 0xB802, 0xFF0F, 0x43, "trtib", 2 },
	{ 0xB804, 0xFF0F, 0x43, "trirb", 2 },
	{ 0xB806, 0xFF0F, 0x43, "trtirb", 2 },
	{ 0xB808, 0xFF0F, 0x43, "trdb", 2 },
	{ 0xB80A, 0xFF0F, 0x43, "trtdb", 2 },
	{ 0xB80C, 0xFF0F, 0x43, "trdrb", 2 },
	{ 0xB80E, 0xFF0F, 0x43, "trtdrb", 2 },
	{ 0x7F00, 0xFF00, 0x5F, "sc", 2 },
	{ 0x8C09, 0xFF0F, 0x51, "ldctlb", 1 },
	{ 0x8C01, 0xFF0F, 0x52, "ldctlb", 1 },
	{ 0x7D00, 0xFF00, 0x51, "ldctl", 2 },
	{ 0x7D00, 0xFF00, 0x52, "ldctl", 2 },
	{ 0x7B0D, 0xFF0F, 0x53, "mreq", 2 },
	{ 0xF000, 0xF000, 0x1F, "djnz", 2 },
	{ 0xC000, 0xF000, 0x20, "ldb", 1 },
	{ 0xE000, 0xF000, 0x21, "jr", 2 },
	{ 0xD000, 0xF000, 0x22, "calr", 2 },
	{ 0xBA00, 0xFE0F, 0x41, "cpi", 4 },
	{ 0xBA02, 0xFE0F, 0x44, "cpsi", 4 },
	{ 0xBA04, 0xFE0F, 0x41, "cpir", 4 },
	{ 0xBA06, 0xFE0F, 0x44, "cpsir", 4 },
	{ 0xBA08, 0xFE0F, 0x41, "cpd", 4 },
	{ 0xBA0A, 0xFE0F, 0x44, "cpsd", 4 },
	{ 0xBA0C, 0xFE0F, 0x41, "cpdr", 4 },
	{ 0xBA0E, 0xFE0F, 0x44, "cpsdr", 4 },
	{ 0x3A01, 0xFE0F, 0x40, "sini", 4 },
	{ 0x3A02, 0xFE0F, 0x40, "outi", 4 },
	{ 0x3A03, 0xFE0F, 0x40, "souti", 4 },
	{ 0x3A08, 0xFE0F, 0x40, "ind", 4 },
	{ 0x3A09, 0xFE0F, 0x40, "sind", 4 },
	{ 0x3A0A, 0xFE0F, 0x40, "outd", 4 },
	{ 0x3A0B, 0xFE0F, 0x40, "soutd", 4 },
	{ 0x3A00, 0xFE0F, 0x40, "ini", 4 },
	{ 0xBA01, 0xFE0F, 0x40, "ldi", 4 },
	{ 0xBA09, 0xFE0F, 0x40, "ldd", 4 },
	{ 0x2200, 0xFEF0, 0x3F, "res", 4 },
	{ 0x2400, 0xFEF0, 0x3F, "set", 4 },
	{ 0x2600, 0xFEF0, 0x3F, "bit", 4 },
	{ 0x3A04, 0xFE0F, 0x47, "in", 4 },
	{ 0x3A05, 0xFE0F, 0x47, "sin", 4 },
	{ 0x3A06, 0xFE0F, 0x48, "out", 4 },
	{ 0x3A07, 0xFE0F, 0x48, "sout", 4 },
	{ 0x3C00, 0xFE00, 0x49, "in", 4 },
	{ 0x3E00, 0xFE00, 0x4A, "out", 4 },
	{ 0x3000, 0xFEF0, 0x2E, "ldr", 4 },
	{ 0x3200, 0xFEF0, 0x2D, "ldr", 4 },
	{ 0x3400, 0xFFF0, 0x2E, "ldar", 2 },
	{ 0x3500, 0xFFF0, 0x2E, "ldrl", 3 },
	{ 0x3700, 0xFFF0, 0x2D, "ldrl", 3 },
	{ 0x3000, 0xFE00, 0x2C, "ld", 4 },
	{ 0x3200, 0xFE00, 0x2A, "ld", 4 },
	{ 0x3400, 0xFF00, 0x2C, "lda", 2 },
	{ 0x3500, 0xFF00, 0x2C, "ldl", 3 },
	{ 0x3700, 0xFF00, 0x2A, "ldl", 3 },
	{ 0x7000, 0xFE00, 0x2B, "ld", 4 },
	{ 0x7200, 0xFE00, 0x29, "ld", 4 },
	{ 0x7400, 0xFF00, 0x2B, "lda", 2 },
	{ 0x7500, 0xFF00, 0x2B, "ldl", 3 },
	{ 0x7700, 0xFF00, 0x29, "ldl", 3 },
	{ 0x1F00, 0x3F0F, 0x18, "call", 2 },
	{ 0x3900, 0x3F0F, 0x17, "ldps", 2 },
	{ 0x1C01, 0x3F0F, 0x3D, "ldm", 2 },
	{ 0x1C09, 0x3F0F, 0x3E, "ldm", 2 },
	{ 0xB203, 0xFE0F, 0x42, "sdl", 4 },
	{ 0xB20B, 0xFE0F, 0x42, "sda", 4 },
	{ 0xB30F, 0xFF0F, 0x42, "sdal", 3 },
	{ 0xB307, 0xFF0F, 0x42, "sdll", 3 },
	{ 0xC00, 0x3E0F, 0xB, "com", 4 },
	{ 0xC02, 0x3E0F, 0xB, "neg", 4 },
	{ 0xC04, 0x3E0F, 0xB, "test", 4 },
	{ 0xC06, 0x3E0F, 0xB, "tset", 4 },
	{ 0xC08, 0x3E0F, 0xB, "clr", 4 },
	{ 0x1C08, 0x3F0F, 0xB, "testl", 3 },
	{ 0xB000, 0xFF0F, 0xB, "dab", 2 },
	{ 0xB100, 0xFF0F, 0xB, "extsb", 2 },
	{ 0xB107, 0xFF0F, 0xB, "extsl", 5 },
	{ 0xB10A, 0xFF0F, 0xB, "exts", 3 },
	{ 0xC05, 0x3E0F, 0x35, "ld", 4 },
	{ 0xC01, 0x3E0F, 0x35, "cp", 4 },
	{ 0xB201, 0xFE0F, 0x33, "sll", 4 },
	{ 0xB305, 0xFF0F, 0x33, "slll", 3 },
	{ 0xB209, 0xFE0F, 0x33, "sla", 4 },
	{ 0xB30D, 0xFF0F, 0x33, "slal", 3 },
	{ 0xB200, 0xFE0C, 0x34, "rl", 4 },
	{ 0xB204, 0xFE0C, 0x34, "rr", 4 },
	{ 0xB208, 0xFE0C, 0x34, "rlc", 4 },
	{ 0xB20C, 0xFE0C, 0x34, "rrc", 4 },
	{ 0xD09, 0xFF0F, 0x33, "push", 2 },
	{ 0x1E00, 0x3F00, 0xD, "jp", 2 },
	{ 0x1000, 0x3F00, 0x14, "cpl", 3 },
	{ 0x1600, 0x3F00, 0x14, "addl", 3 },
	{ 0x1700, 0x3F00, 0x1A, "pop", 2 },
	{ 0x1200, 0x3F00, 0x14, "subl", 3 },
	{ 0x1400, 0x3F00, 0x14, "ldl", 3 },
	{ 0x1500, 0x3F00, 0x1A, "popl", 3 },
	{ 0x1800, 0x3F00, 0x14, "multl", 3 },
	{ 0x1900, 0x3F00, 0x14, "mult", 2 },
	{ 0x1A00, 0x3F00, 0x14, "divl", 3 },
	{ 0x1B00, 0x3F00, 0x14, "div", 2 },
	{ 0x1100, 0x3F00, 0x19, "pushl", 3 },
	{ 0x1300, 0x3F00, 0x19, "push", 2 },
	{ 0x1D00, 0x3F00, 0x16, "ldl", 3 },
	{ 0x3D00, 0x3F00, 0xC, "ldk", 2 },
	{ 0x2200, 0x3E00, 0xC, "res", 4 },
	{ 0x2400, 0x3E00, 0xC, "set", 4 },
	{ 0x2600, 0x3E00, 0xC, "bit", 4 },
	{ 0x2800, 0x3E00, 0xF, "inc", 4 },
	{ 0x2A00, 0x3E00, 0xF, "dec", 4 },
	{ 0xAE00, 0xFE00, 0xE, "tcc", 4 },
	{ 0x0, 0x3E00, 0x15, "add", 4 },
	{ 0x200, 0x3E00, 0x15, "sub", 4 },
	{ 0x400, 0x3E00, 0x15, "or", 4 },
	{ 0x600, 0x3E00, 0x15, "and", 4 },
	{ 0x800, 0x3E00, 0x15, "xor", 4 },
	{ 0xA00, 0x3E00, 0x15, "cp", 4 },
	{ 0x2000, 0x3E00, 0x15, "ld", 4 },
	{ 0x7600, 0xFF00, 0x15, "lda", 2 },
	{ 0x2C00, 0x3E00, 0x15, "ex", 4 },
	{ 0xB400, 0xFE00, 0x15, "adc", 4 },
	{ 0xB600, 0xFE00, 0x15, "sbc", 4 },
	{ 0xBC00, 0xFF00, 0x15, "rrdb", 1 },
	{ 0xBE00, 0xFF00, 0x15, "rldb", 1 },
	{ 0x2E00, 0x3E00, 0x16, "ld", 4 },
	{ 0, 0, 0, 0, 0 },
};
/* 5E2A: opcode table B (floating point extension), 27 entries and a zero terminator */
struct opent fpoptab[] = {
	{ 0xC640, 0xFFF0, 0x1C, "fsetmode", 7 },
	{ 0x8014, 0xF0FF, 0xA, "fldbcd", 7 },
	{ 0x8023, 0xF0FF, 0xA, "fldiq", 5 },
	{ 0x8041, 0xF0FF, 0xA, "fldtl", 3 },
	{ 0x8043, 0xF0FF, 0xA, "fldtq", 5 },
	{ 0x0, 0xF0FF, 0x11, "fclr", 7 },
	{ 0x8021, 0xF0FF, 0xA, "fldil", 3 },
	{ 0xC001, 0xF0FF, 0x1D, "fldctl", 3 },
	{ 0xC030, 0xF0F0, 0x1B, "fsettrap", 7 },
	{ 0xC020, 0xF0F0, 0x1B, "frestrap", 7 },
	{ 0x8080, 0xF0F0, 0xA, "fabs", 6 },
	{ 0x4010, 0xF0F0, 0xA, "fcp", 6 },
	{ 0x4010, 0xF0F0, 0x12, "fcpf", 7 },
	{ 0x4020, 0xF0F0, 0xA, "fcpx", 6 },
	{ 0x4020, 0xF0F0, 0x12, "fcpfx", 7 },
	{ 0x80D0, 0xF0F0, 0xA, "fint", 6 },
	{ 0x80C0, 0xF0F0, 0xA, "fsqr", 6 },
	{ 0x8030, 0xF0F0, 0x10, "fldm", 5 },
	{ 0x10, 0xF0F0, 0x11, "fcpz", 7 },
	{ 0x40C0, 0xF0F0, 0x11, "fremstep", 7 },
	{ 0x8000, 0xF0F0, 0xA, "fld", 6 },
	{ 0x4080, 0xF0F0, 0xA, "fadd", 6 },
	{ 0x4090, 0xF0F0, 0xA, "fsub", 6 },
	{ 0x40B0, 0xF0F0, 0xA, "fmul", 6 },
	{ 0x40A0, 0xF0F0, 0xA, "fdiv", 6 },
	{ 0x8090, 0xF0F0, 0xA, "fneg", 6 },
	{ 0x20, 0xF0F0, 0x11, "fcpzx", 7 },
	{ 0, 0, 0, 0, 0 },
};

/* 1E10, 670 bytes: V7 name, Z8000 body.  Decodes the instruction word ins (read by the caller, the next words are fetched by
 * opnextw), looks it up in optab (or, after the escape entry "f", in fpoptab), prints mnemonic and operands.
 * f is not used (the V7 argument is kept). */
printins(f,idsp,ins)
register unsigned ins;
{
	register struct opent *p;
	INT sz, rep;
	char *name, *dst, *src;

	hexpfx = 1;
	opseen = 0;
	opcur = 0;
	opins = ins;
	dst = opbuf;
	opmode = 7;
	opspace = idsp;
	opoff = 2;
	for (p = optab; (opins & p->op_mask) != p->op_code; p++)
		if (p->op_name == 0)
			break;
	if (*p->op_name == 'f') {
		/* floating point escape: the second word selects the entry of the FPU table */
		opcur = opnextw();
		opseen = 1;
		for (p = fpoptab; (opcur & p->op_mask) != p->op_code; p++)
			if (p->op_name == 0)
				break;
		if (((opcur & 0xF0F0) == 0x4010 || (opcur & 0xF0F0) == 0x4020) && (opins & 0xF) == 0)
			p++;		/* fcp/fcpx without the f variant (fcpf, fcpfx follow) */
	}
	if (p->op_name == 0) {
		printf("kein code %x\n", opins);
		return(0);
	}
	if ((opins & 0xFF00) == 0x7D00 && (opins & 0xF) < 8)
		p++;			/* ldctl: second entry for the direction */
	name = p->op_name;
	if ((opins & 0xF000) == 0xF000 && (opins & 0x80))
		sz = 2;			/* djnz */
	else if ((opins & 0xF000) == 0xF000) {
		sz = 1;
		name = dbjnz;
	}
	if (p->op_class == 0x40) {
		opcur = opnextw();
		opseen = 1;
	}
	rep = 0;
	if (p->op_class == 0x40 && (opcur & 0xF) == 0) {
		/* block instruction with the repeat bit: copy the name into opbuf and shorten it (outi -> oti + r, soutd -> sotd + r) */
		rep = 1;
		src = name;
		while (*dst++ = *src++)
			;
		if (opbuf[0] == 'o') {
			opbuf[1] = 'o';
			name = &opbuf[1];
		} else if (opbuf[1] == 'o') {
			opbuf[2] = 'o';
			opbuf[1] = 's';
			name = &opbuf[1];
		}
	}
	if (p->op_class == 0xD || p->op_class == 0x18 || p->op_class == 0x2D || p->op_class == 0x2E)
		opmode = 2;		/* jp, call, ldr: the operand is a code address */
	prints(name);
	if (rep)
		printc('r');
	if (p->op_len == 4) {
		/* byte or word by bit 8 of the instruction */
		if (opins & 0x100)
			sz = 2;
		else {
			printc('b');
			sz = 1;
		}
	} else if (p->op_len == 6) {
		/* floating point: size from the low nibble of the second word (single, double) */
		switch (opcur & 0xF) {
		case 0:
		case 4:
			sz = 7;
			break;
		case 1:
			sz = 8;
			printc('s');
			break;
		case 3:
			sz = 9;
			printc('d');
			break;
		}
	} else if (p->op_code != 0xF000)
		sz = p->op_len;
	printc('\t');
	opclass(p->op_class, sz, idsp, f);
	hexpfx = 0;
	dotinc = opoff;
}
