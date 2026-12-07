/* as_tab.c: reconstructed /usr/bin/as, original addresses 448A..44F0: the data from 8310 and tabmsg (W7w: the only unoptimized function of the group; hashfind.. are in as_hash.c).
   All functions are reconstructed (no stubs since doc/userspace/wk_w7o.md). */
#include "as.h"

#include "as_tabd.h"

/* Not V7: reconstructed from the MUTOS binary */

/* initialized scalar data, original 8310..8322 */
int pass = 0;
char *yysptr = yysbuf;
FILE *yyin = stdin;
FILE *yyout = stdout;
char *symend = symtab + 13584;
char *symcur = symtab;
char *symlim = symtab + 13584;
int d831e = 6;
char *lptr = lbuf;

/* BSS in the ORIGINAL address order (W7g).  The original BSS starts at 8BD6 with the yacc output's yylval, yyval, yyv (in as_y.c, = 8BD6..8D06);
   everything below follows from 8D06.  Addresses/sizes are measured from the listing (every referenced address and its access width; the
   gaps between two references are filled with gXXXX arrays, whose content is *Annahme* unknown).  Variables are named after their address
   unless the code shows the role.  End of own BSS = CCEE (libc follows)  */
int g8d06, g8d08, g8d0a, g8d0c, g8d0e, g8d10, g8d12;
char g8d14[14];
int g8d22;
int yycnt, yyskip;
char yysbuf[200];			/* 8D28 */
int yytchar, yylineno;			/* 8DF0, 8DF2 */
int lflag;				/* 8DF4 */
char lbuf[128];				/* 8DF6 */
char yytext[200];			/* 8E76 */
int yyleng;				/* 8F3E */
int g8f40;
int cls[128];				/* 8F42 */
int g9042, g9044;
unsigned g9046;
int g9048, g904a;
struct obj objtab[10];			/* 904C */
/* 90B0..90C3: operand cells of the current instruction (oppush).  W7s: ONE array of 10 words as in the original (90B0 up to
   g90c4 at 90C4); before it was int[3] plus an unused char[14], and the 4th operand cell of CPIR/CPSIR/CPD... (cc as 4th
   operand: crt0, execle, mcrt0, doprnt) was stored beyond the array (*Annahme*: not where opmatch reads it) */
int *g90b0[10];
int g90c4, g90c6;
char *bufp2;				/* 90C8 */
int g90ca, g90cc, g90ce, g90d0;
int g90d2[5];				/* 90D2..90DB: operand type masks of the matched entry (opmatch) */
int g90dc, g90de, g90e0;
int *g90e2;				/* 90E2: current operand cell (opreg, opmask) */
int uflag;				/* 90E4 */
char g90e6[200];
char g91ae[200];
int g9276, g9278;
int fd_o, fd_q;				/* 927A, 927C */
char numcls[8];				/* 927E */
int errcount, g9288, cflag;		/* 9286, 9288, 928A */
char *oname;				/* 928C */
char symtab[13584 + 616];		/* 928E..CA06: symbol cells 928E..C79E, then the constant pool gc79e (C79E..CA06, see as.h) */
char *gca06;				/* CA06: fill pointer of the constant pool gc79e (cpool) */
char *curname;				/* CA08 (error() pushes it as the module name) */
struct sect sectab[8];			/* CA0A..CA6A: 12-byte section records (cp_o/cp_q/cp_p/cp_r are fields of it, see as.h) */
int fd_p, fd_r, fd_s;			/* CA6A, CA6C, CA6E */
/* W7q: the 16-byte object header (gca70..gca78 + 6 zero bytes gca7a) is ONE array: modend writes 16 bytes from &gca70, and
   the linker did not keep the declaration order (gca80 landed behind gca78 -> garbage in header words 5..7). */
int objhdr[8];
int gca80;
char gca82[40], gcaaa[80], gcafa[40];
char *bufp1;				/* CB22 */
char area3[100];			/* CB24 */
char *bufp3;				/* CB88 */
char area4[150];			/* CB8A */
char *bufp4;				/* CC20 */
char lname[20];				/* CC22 */
int gcc36;
char ucbuf[128];
int *gccb8;
int gccba;
char gccbc[50];
/* CCEE: the libc BSS starts here (measured: environ D0EE = CCEE + 400h as in the build; LD R2,#CCEE = a libc buffer) */

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme* (the name follows the message text or the use). */
/* Not V7: reconstructed from the MUTOS binary (W7w).  tabmsg (original 448A): an error report like error(), but to the listing
   (lflag) or stderr and without counting; never called in the original (no reference) -- its three strings at 8A52 are the 26
   data bytes that were missing.  Name *Annahme* */
tabmsg(s)
char *s;
{
	FILE *f;

	f = lflag ? lstfile : stderr;
	fprintf(f, " %s : ", curname);
	fprintf(f, "  line: %d. ", yylineno);
	fprintf(f, " %s \n", s);
	return (0);
}
