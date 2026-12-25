#
/*
 * UNIX shell
 *
 * S. R. Bourne
 * Bell Telephone Laboratories
 *
 */

#include	"defs.h"

STKPTR		stakbot=nullstr;



/* ========	storage allocation	======== */

STKPTR	getstak(asize)
	INT		asize;
{	/* allocate requested stack */
	REG STKPTR	oldstak;
	REG INT		size;

	size=round(asize,BYTESPERWORD);
	oldstak=stakbot;
	staktop = stakbot += size;
	stakfit(staktop);	/* mutos-plus: the caller fills it */
	return(oldstak);
}

/* mutos-plus: no memory fault extends the break here (V7 sh relies on it).  Memory beyond the break is cleared when
 * the break grows over it, is not swapped, and may be invalid.  So the shell never touches it: make the break reach
 * beyond `p' before `p' is written.  staktop stays below the break.
 */
VOID	stakfit(p)
	STKPTR		p;
{
	WHILE ADR(p)>=ADR(brkend)
	DO	IF setbrk(brkincr)==-1
		THEN	error(nospace);
		FI
	OD
}

pushst(c)	/* mutos-plus: pushstak() */
	CHAR		c;
{
	*staktop++=c;
	IF staktop>=brkend
	THEN	stakfit(staktop);	/* room for the next one (zerostak) */
	FI
}

STKPTR	locstak()
{	/* set up stack for local use
	 * should be followed by `endstak'
	 */
	IF brkend-stakbot<BRKINCR
	THEN	IF setbrk(brkincr)==-1	/* mutos-plus: plan 53 B2a step 3 */
		THEN	error(nospace);
		FI
		IF brkincr < BRKMAX
		THEN	brkincr += 256;
		FI
	FI
	return(stakbot);
}

STKPTR	savstak()
{
	assert(staktop==stakbot);
	return(stakbot);
}

STKPTR	endstak(argp)
	REG STRING	argp;
{	/* tidy up after `locstak' */
	REG STKPTR	oldstak;
	stakfit(argp);		/* mutos-plus */
	*argp++=0;
	oldstak=stakbot; stakbot=staktop=round(argp,BYTESPERWORD);
	stakfit(stakbot);	/* mutos-plus */
	return(oldstak);
}

VOID	tdystak(x)
	REG STKPTR 	x;
{
	/* try to bring stack back to x */
	WHILE ADR(stakbsy)>ADR(x)
	DO free(stakbsy);
	   stakbsy = stakbsy->word;
	OD
	staktop=stakbot=max(ADR(x),ADR(stakbas));
	rmtemp(x);
}

stakchk()
{
	IF (brkend-stakbas)>BRKINCR+BRKINCR
	THEN	setbrk(-BRKINCR);
	FI
}

STKPTR	cpystak(x)
	STKPTR		x;
{
	REG STKPTR	p=locstak();

	stakfit(p+length(x));	/* mutos-plus */
	return(endstak(movstr(x,p)));
}
