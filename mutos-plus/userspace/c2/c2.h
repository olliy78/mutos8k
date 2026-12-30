/*
 * Header for object code improver (MUTOS 8000 c2, Z8000)
 *
 * Differs from V7: the opcode numbers are the ones of the MUTOS optab (measured at
 * 0x4286 in the binary), registers are tracked in 38 slots, the jump
 * ops come in a short (jr) and a long (jp) form.  All names are Annahme except
 * those taken over from V7 c2.h.  Built with c20.c: every global below has the address of
 * the original (BSS from 0x4A10, checked), `ccpad` fills a 2-byte gap (Annahme).
 */

#include <stdio.h>

/* Plan 53 B1a: the known c2 errors F1, F2, F6 .. F10 (doc/system/bekannte_fehler.md) are fixed in c20.c/c21.c.  -DC2_UNFIXED (all) or C2_UNFIXED_F1 .. _F10 restores the old
 * text of exactly those places (used by the tests that show the errors and by `c2gegen.py tokcheck`, which compares the rest with the original). */
#ifdef C2_UNFIXED
#define C2_UNFIXED_F1	1
#define C2_UNFIXED_F2	1
#define C2_UNFIXED_F6	1
#define C2_UNFIXED_F7	1
#define C2_UNFIXED_F8	1
#define C2_UNFIXED_F9	1
#define C2_UNFIXED_F10	1
#endif

#define	CBRS	1		/* jr cc,L */
#define	CBR	2		/* jp cc,L */
#define	JBR	3		/* jr L */
#define	JMP	4		/* jp L */
#define	JSW	5		/* WV L (jump switch word) */
#define	LABEL	6
#define	DLABEL	7
#define	EROU	8		/* E (entry) */
#define	LDIL	9		/* ldil */
#define	MOV	10		/* ld */
#define	CLR	11
#define	COM	12
#define	INC	13
#define	DEC	14
#define	NEG	15
#define	TST	16		/* test */
#define	ASR	17		/* sra */
#define	ASL	18		/* sla */
#define	SXT	19		/* exts */
#define	CMP	20
#define	ADD	21
#define	SUB	22
#define	BIS	23		/* or */
#define	BIC	24		/* and */
#define	SDL	25
#define	MUL	26		/* mult */
#define	DIV	27
#define	ASH	28		/* sda */
#define	XOR	29
#define	TEXT	30
#define	CODE	31
#define	DSEC	32	/* $SECTION c_d */
#define	SDEF	33
#define	BSS	34
#define	EVEN	35
#define	DATA	36	/* no optab entry: pseudo segment id (lastseg, dead test in iterate) */
#define	CMT	37		/* ! */
#define	MULS	38		/* mul */
#define	CPZX	39
#define	CPFX	40
#define	SET	41
#define	RES	42
#define	BIT	43
#define	EX	44
#define	POP	45
#define	PUSH	46
#define	CALL	47
#define	END	48
#define	SETM	49
#define	SRL	50
#define	SLL	51
#define	SOB	52		/* djnz */
#define	LDIR	53
#define	LDDR	54
#define	LDK	55
#define	LDCTL	56
#define	RESM	57

#define	JEQ	0
#define	JNE	1
#define	JLE	2
#define	JGE	3
#define	JLT	4
#define	JGT	5
#define	JLO	6
#define	JHI	7
#define	JLOS	8
#define	JHIS	9
#define	JPL	10
#define	JMI	11

#define	BYTE	0x40
#define	LONG	0x20
#define	SINGLE	0x11
#define	DOUBLE	0x12
#define	FLTF	0x10
#define	LSIZE	512

struct node {
	char	op;
	char	subop;
	struct	node	*forw;
	struct	node	*back;
	struct	node	*ref;
	int	labno;
	char	*code;
	int	refc;
};

struct optab {
	char	*opstring;
	int	opcode;
};

char	line[LSIZE];
struct	node	first;
char	*curlp;
int	nbrbr;
char	regcl;
int	nsaddr;
int	redunm;
int	iaftbr;
int	njp1;
int	nrlab;
int	nxjump;
int	ncmot;
int	nrevbr;
int	loopiv;
int	nredunj;
int	nskip;
int	ncomj;
int	nsob;
int	nrtst;
int	nlit;

int	nchange;
int	isn;
int	debug;
int	lastseg;
char	*lasta;
char	*lastr;
char	*firstr;

#define	RT1	36
#define	RT2	37
#define	FREG	28
#define	NREG	36
#define	LABHS	127
#define	OPHS	79

char	regs[38][20];
char	rsz[38];
struct node *rnode[38];
char	cregs[8][20];
char	conloc[20];
char	conlsz;
char	conval[20];
char	convsz;
char	ccloc[20];
char	ccpad;		/* Annahme: unreferenced; fills the BSS gap 5096..5098 */
char	ccsz;
int	fflag;
struct optab *ophash[OPHS];

struct	node *nonlab();
char	*copy();
char	*sbrk();
char	*alloc();
struct	node *insertl();
struct	node *codemove();

#ifdef C2X
/* W10aa: c2x does not link stdio (_filbuf/_flsbuf/freopen/_endopen, malloc, isatty) nor the printf family (_doprnt, strout,
 * ffltpr): together ~4 KB of text in an image that is one 64 KB segment (F5).  c20.c has a tiny replacement: two 256-byte
 * buffers on fds 0/1, unbuffered stderr, formats %d %s %x only, ONE argument.  stdin/stdout/stderr become the fd numbers. */
#undef putchar
#undef getchar
#undef stdin
#undef stdout
#undef stderr
#define	putchar	xputc
#define	getchar	xgetc
#define	printf	xpo
#define	fprintf	xpf
#define	sprintf	xsp
#define	freopen	xfro
#define	exit	xexit
#define	stdin	0
#define	stdout	1
#define	stderr	2
#endif

#ifdef C2X
/* c2x run-time switches (W10o): one flag word `xfl`, one bit per rule of the older c2 (doc/userspace/wk_w10o.md).  Set by `-x<letters>` in main(). */
extern int xfl;
extern int xfl2;	/* second flag word (xfl is full): bits XR45.. */
extern int xfl3;	/* third flag word (xfl2 is full, W10ah) */
#define	XRCV	0x2	/* V  (xfl3) R72-R76: the five single sites of convert (c20.c xcvpass, W10ak) */
#define	XRED	0x4	/* E  (xfl3) R80-R89, R91: the ed-only rules of the older c2 (c20.c xedpass, W10al2) */
#define	XRCP	0x8	/* P  (xfl3) R101-R109, R111, R112: the cpp-only rules of the older c2 (c2x_cpp/c23.c xqpass, W10am) */
#define	XRC1	0x10	/* 1  (xfl3) R48, R62: the two single sites of c1 (c20.c xc1pass, W10ao) */
#define	XRC2	0x100	/* 2  (xfl3) R62 alone (c1 must not have it, cmp does; W6) */
#define	XRC3	0x200	/* B  (xfl3) the one BIT site of c1 unoptim (W6): `bit @r2,#8` -> `ld r3,@r2 ; and r3,#%100` */
#define	XRMK	0x40	/* M  (xfl3) R49-R59: the mkfs-only rules of the older c2 (c26.c xmkpass, W10ar) */
#define	XRSH	0x80	/* H  (xfl3) R11-R14, R16: the sh-only rules of the older c2 (c26.c xshpass, W10ar) */
#define	XWVAL	59	/* wval (R16 emits the word of a jr that the guest as rejects) */
#define	XNOP	58	/* nop (only c2x -xM inserts it, R58) */
#define	XRAS	0x400	/* D  (xfl3) as (mkpair): `and rN,#%FFFF` behind `xor rM,rM` of the same pair before `ldl X,rrM` goes (c2x_as/c27.c xasand, W7w) */
#define	XRN	0x8000	/* N  (xfl3) B2: calr to an earlier function of the module (c2x_kopt/c28.c xzpassn, plan 62 O4) */
#define	XRL	0x4000	/* L  (xfl3) B1: leaf function without frame (c2x_kopt/c28.c xzpassl, plan 62 O4) */
#define	XRS	0x2000	/* C  (xfl3) A4: shared jp cret (c2x_kopt/c28.c xzpasss, plan 62 O4) */
#define	XRR	0x1000	/* R  (xfl3) A5/A6: bit/byte compare instead of load + zero extension (c2x_kopt/c28.c xzpassr, plan 62 O4) */
#define	XRQ	0x800	/* Q  (xfl3) A2/A3: dead `inc SP,#n` before `jp cret` and behind `call _panic` (c2x_kopt/c28.c xzpass, plan 62 O4) */
#define	XRK	0x20	/* K  (xfl3) K1-K6: the kernel rules of the older c2 (c2x_k/c25.c xkpass, W10ap) */
#define	XR93	0x1	/* y  (xfl3) R93-R96: the mirror-of-r2 forms of the old c2 for cc (c20.c xccpass, W10ah) */
#define	XR1	0x1	/* p  inc SP,#n+2 ; push stays unmerged */
#define	XR4	0x2	/* c  cp MEM,#k -> ld r0,MEM ; cp r0,#k */
#define	XR38	0x4	/* m  R0 reuse behind a short jr cc (needs c) */
#define	XR2	0x8	/* z  late deletion of a dead xorb before a byte store */
#define	XR30	0x10	/* k  exception to z: testb of the stored value */
#define	XR63	0x20	/* w  exception to z: word move + test of the register behind the store */
#define	XR43	0x40	/* s  exception to z: struct member array element copy */
#define	XR7	0x80	/* 7  xorb kept between ldb rlN,mem and cp rN,.. */
#define	XR3	0x100	/* 3  xorb kept before the final jr behind cp ; jr cc */
#define	XR10	0x200	/* t  xorb kept before add rN behind cp ; jr cc */
#define	XR32	0x400	/* r  xorb kept before the 2nd cp of a compare chain */
#define	XR5	0x800	/* 5  R5: ld rA,rB ; test rB -> test rA, ld rA,rB ; ld DST,rB -> ld DST,rA (W10t) */
#define	XR5T	0x1000	/* T  pseudo rule R5T: with 5 only the `ld DST` form (pr) */
#define	XR42	0x2000	/* 4  R42: ld rN,SRC ; ld MEM,rN ; test rN -> test MEM */
#define	XR64	0x4000	/* 6  R64: long compare chain works on the memory copy first (df) */
#define	XR63C	0x8000	/* W  R63 copy part: ld rK,rN ; ld rX,rN ; test rN behind the store -> ld rX,rK ; test rK (mv, W10v) */
#define	XR71	0x2	/* a  (xfl2) R71: ld rA,%k(FP) ; ld rB,rA ; jr L -> ld rB,%k(FP) (ar, W10w) */
#define	XR34	0x4	/* n  (xfl2) R34: ld MEM,rN ; test rN ; jr eq|ne ; jr mi|pl|lt|ge|gt|le -> test rN repeated after the first jump (cp, W10w) */
#define	XR6	0x8	/* d  (xfl2) R6: ld rA,M ; testb @rA ; jr cc ; ld rB,rA -> ld rB,M (date, W10w) */
#define	XR65	0x10	/* g  (xfl2) R65: ld rN,#k ; ldl rr2,X ; xor r0,r0 ; ld r1,rN ; cpl rr2,rr0 -> ld r1,#k (strip, W10w) */
#define	XR_SH	0x20	/* S  (xfl2) shared strings in copy() above a heap use of XTHR (as_code, W10z) */
#define	XR60	0x40	/* o  (xfl2) R60: and rN,#%FF ; ld MEM,rN ; ld r0,MEM [X4] ; cp r0,#k -> ld r0,rN (od, W10ad) */
#define	XR70	0x80	/* q  (xfl2) R70: div rr2,MEM ; ld MEM2,r3 -> ld r2,r3 ; ld MEM2,r2 (pr, W10ad) */
#define	XR77	0x100	/* u  (xfl2) R77: `ldb rl2,@r13 ; xorb rh2,rh2 ; cp r2,#%1 ; jp ne` becomes jr ne in shortjmp (ps, W10ae) */
#define	XR92	0x200	/* v  (xfl2) R92: `test _rflag ; jp eq L ; test _cflag ; jr eq ; jp L` -> jr eq in shortjmp (tar, W10ae) */
#define	XR97	0x400	/* f  (xfl2) R97: sub r2,r12 ; ld MEM,r2 ; jr mi -> test r2 kept before the jr (ld mget, W10af) */
#define	XR98	0x800	/* h  (xfl2) R98: xorb rh3,rh3 ; xor r2,r2 ; div rr2,#%3 -> ld r2,r3 ; ld r3,r2 before the xor, no R45 (ld main, W10af) */
#define	XR99	0x1000	/* i  (xfl2) R99: mult rr4,#%C ; ld r13,r5 ; add ; ld MEM,r13 ; ld @r2,r13 goes through r3 (ld enter, W10af) */
#define	XR100	0x2000	/* j  (xfl2) R100: ld LOCAL,r3 behind ld r3,@r2 ; ld r2,r3 -> ld r2,LOCAL (ld ldrand, W10af) */
#define	XR130	0x4000	/* b  (xfl2) R130: `inc SP,#%A ; push @SP,x` is merged to `inc SP,#%8 ; ld @SP,x` (atoh knows no capital hex digit; c0, W10ag) */
#define	XR131	0x8000	/* l  (xfl2) R131-R133: three single `jp eq` that the older c2 shortens to `jr eq` (c0 tree/treeout, shortjmp xsite, W10ag) */
/* W10ai: pattern engine of c20.c (xm/xmt): op word = op | sub << 8, special ops and "any sub-opcode" */
extern struct node *xw[];
#define	XP(o, s)	((o) | (s) << 8)
#define	XN(n, o, s)	((n)->op == (o) && (n)->subop == (s))
#define	XCB	60	/* CBR or CBRS */
#define	XBR	61	/* JMP or JBR */
#define	XNL	62	/* neither LABEL nor DLABEL */
#define	XSA	0x7F	/* any sub-opcode */
#define	XR45	0x1	/* e  (in xfl2) R45: xor r2,r2 ; div rr2,#k -> exts rr2 ; div rr2,#k (ld, ncheck, nm; W10v) */
#endif
