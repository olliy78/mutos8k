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

/* W7w: the BSS definitions are in as_y.c (behind yyv), see there */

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
