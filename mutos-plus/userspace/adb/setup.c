#
/*
 *
 *	UNIX debugger
 *
 */

#include "defs.h"


MSG		BADNAM;
MSG		BADMAG;

MAP		txtmap;
MAP		datmap;
SYMSLAVE	*symvec;
INT		wtflag;
INT		fcor;
INT		fsym;
L_INT		maxfile;
L_INT		maxstor;
L_INT		txtsiz;
L_INT		datsiz;
L_INT		datbas;
L_INT		stksiz;
STRING		errflg;
POS		magic;
L_INT		symbas;
L_INT		symnum;
L_INT		entrypt;

INT		argcount;
INT		signo;
/* Not V7: option -m (main.c); treat the object file as a raw data file although it has an a.out magic number */
INT		mflag;
POS		corhdr[512];
POS		*endhdr &corhdr[512];

STRING		symfil	"a.out";
STRING		corfil	"core";

#define TXTHDRSIZ	(sizeof(txthdr))

setsym()
{
	INT		relflg;
	INT		symval, symflg;
	SYMSLAVE	*symptr;
	SYMPTR		symp;
	TXTHDR		txthdr;
	/* mutos-plus (plan 68): E831 overlay header, size of the overlays, file offset of the text */
	POS		ovhdr[16];
	L_INT		ovsize, txtoff;
	INT		i, onemap;

	fsym=getfile(symfil,1);
	txtmap.ufd=fsym;
	IF read(fsym, txthdr, TXTHDRSIZ)==TXTHDRSIZ
	THEN	magic=txthdr[0];
		/* Differs from V7: the MUTOS magic numbers (defs.h) and the -m option (measured 45F2..460A: three compares, then TEST of
		 * the word 55EE that main sets to 1 for -m, then magic=0) */
		IF (magic!=A_MAGIC1 ANDF magic!=A_MAGIC2 ANDF magic!=A_MAGIC3 ANDF magic!=A_MAGIC4 ANDF magic!=A_MAGIC5) ORF mflag
		THEN	magic=0;
		ELSE	symnum=txthdr[4]/SYMTABSIZ;
			txtsiz=txthdr[1];
			datsiz=txthdr[2];
			symbas=txtsiz+datsiz;
			ovsize=0; txtoff=TXTHDRSIZ;
			/* mutos-plus (plan 68): only the base text of an overlaid program is mapped */
			IF magic==A_MAGIC5 ANDF read(fsym, ovhdr, sizeof ovhdr)==sizeof ovhdr
			THEN	i=1;
				WHILE i<16 DO ovsize += leng(ovhdr[i]); i++; OD
				txtoff += sizeof ovhdr;
				printf("overlaid program: only the base text is accessible\n");
			FI
			/* mutos-plus (plan 68): E810 has text and data in one space like E807 (the text is filled up in the file) */
			onemap = magic==A_MAGIC1 ORF magic==A_MAGIC2;
			txtmap.b1=0;
			/* Differs from V7: only A_MAGIC1 has text and data in one map, and the data map always starts at 0
			 * (measured 4664: constant 0 for datbas and b2, no round() call; the file has no 0410 case) */
			txtmap.e1=(onemap?symbas:txtsiz);
			txtmap.f1 = txtoff;
			txtmap.b2=datbas=0;
			txtmap.e2=txtmap.b2+(onemap?symbas:datsiz);
			txtmap.f2 = txtoff+(onemap?0:txtmap.e1+ovsize);
			entrypt=txthdr[5];
			relflg=txthdr[7];
			IF relflg!=1 THEN symbas =<< 1; FI
			symbas += txtoff+ovsize;

			/* set up symvec */
			symvec=sbrk(shorten((1+symnum))*sizeof (SYMSLAVE));
			IF (symptr=symvec)==-1
			THEN	printf("%s\n",BADNAM);
				symptr=symvec=sbrk(sizeof (SYMSLAVE));
				/* mutos-plus (plan 53 B2a step 3): no storage at all: no symbol vector (findsym handles 0) */
				IF symvec==-1 THEN symptr=symvec=0; FI
			ELSE	symset();
				WHILE (symp=symget()) ANDF errflg==0
				DO  symval=symp->symv; symflg=symp->symf;
				    symptr->valslave=symval;
				    symptr->typslave=SYMTYPE(symflg);
				    symptr++;
				OD
			FI
			IF symptr THEN symptr->typslave=ESYM; FI
		FI
	FI
	IF magic==0 THEN txtmap.e1=maxfile; FI
}

setcor()
{
	fcor=getfile(corfil,2);
	datmap.ufd=fcor;
	IF read(fcor, corhdr, ctob(USIZE))==ctob(USIZE)
	/* Differs from V7: MUTOS click is 256 bytes (measured: SLL #8 in setcor 47F0, 47FE); the stack size does not come from u_ssize
	 * but from the saved user SP: the kernel core() writes the stack segment from (SP & 0xFF00) to 0x10000 (kernel/c/sig.c, 0D56),
	 * so stksiz = 0x10000 - (SP & 0xFF00) (measured 4806..481E: LDL #00010000 ; endhdr[-5] & FF00 ; SUBL); the data map starts at 0
	 * and E807 has no separate text (u_tsize is 0 there: sys1.c getxfile folds text into data), see also setsym */
	THEN	txtsiz = leng(corhdr->u_tsize) << 8;	/* mutos-plus (plan 68 M3): a text may fill 64 KB */
		datsiz = leng(corhdr->u_dsize) << 8;
		stksiz = 65536L - (endhdr[sp]&0xFF00);
		/* mutos-plus (plan 68 M3): the core of E810 holds the data behind the shared text, that of E811 the data from 0;
		 * E807 has no text of its own (u_tsize 0) */
		datmap.b1 = datbas = (magic==A_MAGIC2 ? txtsiz : 0);
		datmap.e1 = datmap.b1+datsiz;
		datmap.f1 = ctob(USIZE);
		datmap.b2 = maxstor-stksiz;
		datmap.e2 = maxstor;
		datmap.f2 = ctob(USIZE)+datsiz;	/* the stack follows the data in the core file */
		/* Differs from V7: the MUTOS user structure keeps the header words in u_ex[] (kernel/h/user.h: u_ex at 0x118, measured:
		 * CP magic,%7082 = corhdr+0x118 at 488E) */
		IF magic ANDF magic!=corhdr[0].u_ex[0]
		THEN	printf("%s\n",BADMAG);
		FI
	ELSE	datmap.e1 = maxfile;
	FI
}

create(f)
STRING	f;
{	int fd;
	IF (fd=creat(f,0644))>=0
	THEN close(fd); return(open(f,wtflag));
	ELSE return(-1);
	FI
}

getfile(filnam,cnt)
STRING	filnam;
{
	REG INT		fsym;

	IF !eqstr("-",filnam)
	THEN	fsym=open(filnam,wtflag);
		IF fsym<0 ANDF argcount>cnt
		THEN	IF wtflag
			THEN	fsym=create(filnam);
			FI
			IF fsym<0
			THEN printf("cannot open `%s'\n", filnam);
			FI
		FI
	ELSE	fsym = -1;
	FI
	return(fsym);
}
