#
/*
 *	UNIX shell
 *
 *	S. R. Bourne
 *	Bell Telephone Laboratories
 *
 */

#include	"defs.h"

#ifdef BRKTEST
/* test build (tests/test_plus_shell.py): the shell must never write beyond the break.  Before the break grows, the
 * bytes from the highest break so far to the end of the new click must still be zero.  Behind the page of the old break
 * there is no memory on the EM1024 kernel (plan 68 M2), so the check ends there.
 */
#define CLICK	256
#define PAGE	4096

LOCAL BYTPTR	brkhigh;

brkchk(incr)
{
	REG BYTPTR	p, last;
	BYTPTR		top;
	INT		i, d;
	CHAR		msg[5];

	IF brkend==0 THEN return FI
	IF brkend>brkhigh THEN brkhigh=brkend FI
	last=(BYTPTR)(((int)brkend+incr+CLICK-1)&~(CLICK-1));
	top=(BYTPTR)(((int)brkend+PAGE-1)&~(PAGE-1));
	IF last>top THEN last=top FI
	FOR p=brkhigh; p<last; p++
	DO	IF *p
		THEN	i=4; d=(int)p;
			msg[4]='\n';
			WHILE --i>=0 DO msg[i]="0123456789ABCDEF"[d&017]; d >>= 4; OD
			write(2,"BRKTEST: written beyond the break at ",37);
			write(2,msg,5);
			exit(3);
		FI
	OD
}
#endif

setbrk(incr)
{
	REG BYTPTR	a;

#ifdef BRKTEST
	brkchk(incr);
#endif
	a=sbrk(incr);
	IF a==(BYTPTR)-1	/* mutos-plus: refused (plan 53 B2a step 3); brkend stays right */
	THEN	return(-1);
	FI
	brkend=a+incr;
	return(a);
}
