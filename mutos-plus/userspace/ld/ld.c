/*
 *  link editor
 *
 *  mutos-plus (plan 68 F1): option -n (V7 nflag) is back.  It makes an E810 file: the text is rounded to
 *  4096 bytes (one mapper page), the file is filled with zeros up to that length, a_text is the rounded
 *  length and the data start at this address in the SAME 64 KB space, so the file loads like E807.
 *  Differs from V7 410: page 4096 instead of V7's 8 KB segment, and a_text includes the fill.
 *  -i wins over -n (rounding 256, E811); -r (also set by undefined symbols) switches -n off as in V7.
 *  _etext keeps the unrounded length, as in V7.
 *
 *  mutos-plus (plan 68 M4): overlays, options -Z (a new overlay starts) and -Y (back to the root), only with -i,
 *  after the model of 2.11BSD ld (usr/src/bin/ld.c, github.com/RetroBSD/2.11BSD).  Magic E831:
 *  16 byte header (a_text = root text), 16 words overlay header (largest overlay length, then the 15 lengths in
 *  bytes, 0 = absent), root text, overlay 1..n, data, symbols.  Root and overlays are filled to 4096; all overlays
 *  start at the end of the root; root + largest overlay <= 64 KB; data start at 0.
 *  A function of an overlay gets a thunk in the root when it is called from outside that overlay or its address is
 *  taken (data included); all those references and function pointers use the thunk, only `call` inside the overlay
 *  is direct.  A `call` is told from an address by the unrelocated word 5F00 in front of the address, a `jp` by
 *  5Exx.  Thunk block of overlay k, after the root text:
 *  	head:  push @r15,#k ; jp ovcom
 *  	thunk: push @r15,#function ; calr head
 *  (the function address comes as an immediate: the text cannot be read as data).
 *  ovcom and the rest of the runtime are in ovl.o (userspace/ovl).  Differs from 2.11BSD: thunks only where
 *  needed; the overlay number of a text symbol is in the unused byte of the symbol entry (as n_ovly there),
 *  so nm and adb read the table as before.
 */

#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>

/*	Layout of a.out file :
 *
 *	header of 8 words	magic number 405, 407, 410, 411
 *				text size	)
 *				data size	) in bytes but even
 *				bss size	)
 *				symbol table size
 *				entry point
 *				{unused}
 *				flag set if no relocation
 *
 *
 *	header:		0
 *	text:		16
 *	data:		16+textsize
 *	relocation:	16+textsize+datasize
 *	symbol table:	16+2*(textsize+datasize) or 16+textsize+datasize
 *
 */
#define TRUE	1
#define FALSE	0


#define	ARCMAGIC 0177545
/* Differs from V7: Z8000 magic numbers (a.out header) */
#define OMAGIC	0xE805
#define	FMAGIC	0xE807
#define	NMAGIC	0xE810
#define	IMAGIC	0xE811
#define	OVMAGIC	0xE831

#define	NOVL	15	/* overlays */
#define	NTHUNK	800
#define	NFENT	400	/* function entries of one object */
#define	OVHDR	32	/* bytes of the overlay header */
#define	PUSHI15	0x0DF9	/* push @r15,#n */
#define	THHEAD	8	/* bytes of the head of a thunk block */
#define	THLEN	6	/* bytes of a thunk */
#define	JPUNC	0x5E08	/* jp addr */
#define	CALLA	0x5F00	/* call addr */
#define	CALR	0xD000

#define	EXTERN	040
#define	UNDEF	00
#define	ABS	01
#define	TEXT	02
#define	DATA	03
#define	BSS	04
#define	COMM	05	/* internal use only */

#define	RABS	00
#define	RTEXT	02
#define	RDATA	04
#define	RBSS	06
#define	REXT	010

#define	RELFLG	01
#define	NROUT	256
#define	NSYM	1103
#define	NSYMPR	1000

char	premeof[] = "Premature EOF";
char	goodnm[] = "__.SYMDEF";

/* table of contents stuff */
#define TABSZ	700
struct tab
{	char cname[8];
	long cloc;
} tab[TABSZ];
int tnum;


/* input management */
struct page {
	int	nuser;
	int	bno;
	int	nibuf;
	int	buff[256];
} page[2];

struct {
	int	nuser;
	int	bno;
} fpage;

struct stream {
	int	*ptr;
	int	bno;
	int	nibuf;
	int	size;
	struct page	*pno;
};

struct stream text;
struct stream reloc;

struct {
	char	aname[14];
	long	atime;
	char	auid, agid;
	int	amode;
	long	asize;
} archdr;

struct {
	int	fmagic;
	unsigned	tsize;	/* Differs from V7: unsigned (zero-extended when added to long offsets) */
	unsigned	dsize;
	int	bsize;
	int	ssize;
	int	entry;
	int	pad;
	int	relflg;
} filhdr;


/* one entry for each archive member referenced;
 * set in first pass; needs restoring for overlays
 */
struct liblist {
	long	loc;
};

struct liblist	liblist[NROUT];
struct liblist	*libp = liblist;


/* symbol management */
struct symbol {
	char	sname[8];
	char	stype;
	char	spare;
	int	svalue;
};

struct local {
	int locindex;		/* index to symbol in file */
	struct symbol *locsymbol;	/* ptr to symbol table */
};

/* overlays (plan 68 M4) */
struct thunk {
	unsigned taddr;		/* function, relative to the overlay origin */
	char	tovl;
	char	tfill;
	int	tidx;		/* index inside the block of its overlay */
};
struct thunk	thunk[NTHUNK];
int	nthunk;
int	novl;			/* number of -Z */
int	curov;			/* overlay of the file being read, 0 = root */
int	scanning;		/* pass between 1 and 2: find the thunks */
int	refkind;		/* 0 address, 1 call, 2 jp */
int	intext;			/* load2td reads the text */
long	lseek();
unsigned ovsize[NOVL+1];	/* pass 1: text bytes of each overlay */
unsigned ovlen[NOVL+1];		/* the same filled to 4096 */
unsigned ovnext[NOVL+1];	/* scan and pass 2: next text offset of each overlay */
unsigned thcnt[NOVL+1];		/* thunks of each overlay */
unsigned thbase[NOVL+1];	/* address of the thunk block */
long	ovfpos[NOVL+1];		/* next file position of each text segment, [0] = root */
int	tseg;			/* segment toutb is writing */
unsigned ovorg;			/* address of all overlays */
unsigned thorg;			/* address of the first thunk block */
unsigned ovcom;
unsigned fent[NFENT];		/* function entries of the object being read */
int	nfent;

struct symbol	cursym;			/* current symbol */
struct symbol	symtab[NSYM];		/* actual symbols */
struct symbol	**symhash[NSYM];	/* ptr to hash table entry */
struct symbol	*lastsym;		/* last symbol entered */
int	symindex;		/* next available symbol table entry */
struct symbol	*hshtab[NSYM+2];	/* hash table for symbols */
struct local	local[NSYMPR];

/* internal symbols */
struct symbol	*p_etext;
struct symbol	*p_edata;
struct symbol	*p_end;
struct symbol	*entrypt;

int	trace;
/* flags */
int	xflag;		/* discard local symbols */
int	Xflag;		/* discard locals starting with 'L' */
int	Sflag;		/* discard all except locals and globals*/
int	rflag;		/* preserve relocation bits, don't define common */
int	arflag;		/* original copy of rflag */
int	sflag;		/* discard all symbols */
int	Oflag;		/* set magic # to 0405 (overlay) */
int	dflag;		/* define common even with rflag */
int	iflag;		/* I/D space separated */
int	nflag;		/* pure text, data on the next 4 KB boundary */

int	ofilfnd;
char	*ofilename = "l.out";
int	infil;
char	*filname;

/* cumulative sizes set in pass 1 */
int	tsize;
int	dsize;
int	bsize;
int	ssize;

/* symbol relocation; both passes */
int	ctrel;
int	cdrel;
int	cbrel;

int	errlev;
int	delarg	= 4;
char	tfname[] = "/tmp/ldaXXXXX";


/* output management */
struct buf {
	int	fildes;
	int	nleft;
	int	*xnext;
	int	iobuf[256];
};
struct buf	toutb;
struct buf	doutb;
struct buf	troutb;
struct buf	droutb;
struct buf	soutb;

struct symbol	**lookup();
struct symbol	**slookup();
struct symbol	*lookloc();

delexit()
{
	unlink("l.out");
	if (delarg==0)
		chmod(ofilename, 0777 & ~umask(0));
	exit(delarg);
}

main(argc, argv)
char **argv;
{
	register int c, i; 
	int num;
	register char *ap, **p;
	int found; 
	int vscan; 
	char save;

	if (signal(SIGINT, SIG_IGN) != SIG_IGN)
		signal(SIGINT, delexit);
	if (signal(SIGTERM, SIG_IGN) != SIG_IGN)
		signal(SIGTERM, delexit);
	if (argc == 1)
		exit(4);
	p = argv+1;

	/* scan files once to find symdefs */
	for (c=1; c<argc; c++) {
		if (trace) printf("%s:\n", *p);
		filname = 0;
		ap = *p++;

		if (*ap == '-') {
			for (i=1; ap[i]; i++) {
			switch (ap[i]) {
			case 'o':
				if (++c >= argc)
					error(2, "Bad output file");
				ofilename = *p++;
				ofilfnd++;
				continue;

			case 'u':
			case 'e':
				if (++c >= argc)
					error(2, "Bad 'use' or 'entry'");
				enter(slookup(*p++));
				if (ap[i]=='e')
					entrypt = lastsym;
				continue;

			case 'D':
				if (++c >= argc)
					error(2, "-D: arg missing");
				num = atoi(*p++);
				if (dsize>num)
					error(2, "-D: too small");
				dsize = num;
				continue;

			case 'l':
				save = ap[--i]; 
				ap[i]='-';
				load1arg(&ap[i]); 
				ap[i]=save;
				break;

			case 'x':
				xflag++;
				continue;

			case 'X':
				Xflag++;
				continue;

			case 'S':
				Sflag++; 
				continue;

			case 'r':
				rflag++;
				arflag++;
				continue;

			case 's':
				sflag++;
				xflag++;
				continue;

			case 'n':
				nflag++;
				continue;

			case 'd':
				dflag++;
				continue;

			case 'Z':
				if (++novl > NOVL)
					error(2, "too many overlays");
				curov = novl;
				enter(slookup("ovcom"));
				continue;

			case 'Y':
				curov = 0;
				continue;

			case 'i':
				iflag++;
				continue;

			case 'O':
				Oflag++;
				continue;

			case 't':
				trace++;
				continue;

			default:
				error(2, "bad flag");
			} /*endsw*/
			break;
			} /*endfor*/
		} else
			load1arg(ap);
	}
	endload(argc, argv);
}

/* used after pass 1 */
int	nsym;
int	nsegz;			/* -Z seen in the current pass */
int	torigin;
int	dorigin;
int	borigin;

int	gargc;
char	**gargv;

endload(argc, argv)
int argc; 
char **argv;
{
	register int c, i; 
	int dnum;
	register char *ap, **p;
	filname = 0;
	gargc = argc;
	gargv = argv;
	middle();
	setupout();
	p = argv+1;
	libp = liblist;
	curov = 0;
	tseg = 0;
	nsegz = 0;
	for (c=1; c<argc; c++) {
		ap = *p++;
		if (trace) printf("%s:\n", ap);
		if (*ap == '-') {
			for (i=1; ap[i]; i++) {
			switch (ap[i]) {
			case 'D':
				for (dnum = atoi(*p); dorigin<dnum; dorigin += 2) {
					putw(0, &doutb);
					if (rflag)
						putw(0, &droutb);
				}
			case 'u':
			case 'e':
			case 'o':
			case 'v':
				++c; 
				++p;

			default:
				continue;

			case 'Z':
				curov = ++nsegz;
				continue;

			case 'Y':
				curov = 0;
				continue;

			case 'l':
				ap[--i]='-'; 
				load2arg(&ap[i]);
				break;
			} /*endsw*/
			break;
			} /*endfor*/
		} else
			load2arg(ap);
	}
	finishout();
}

/* scan file to find defined symbols */
load1arg(acp)
char *acp;
{
	register char *cp;
	long nloc;

	cp = acp;
	switch ( getfile(cp)) {
	case 0:
		load1(0, 0L);
		break;

	/* regular archive */
	case 1:
		nloc = 1;
		while ( step(nloc))
			nloc += (archdr.asize + sizeof(archdr) + 1) >> 1;
		break;

	/* table of contents */
	case 2:
		tnum = archdr.asize / sizeof(struct tab);
		if (tnum >= TABSZ) {
			error(2, "fast load buffer too small");
		}
		lseek(infil, (long)(sizeof(filhdr.fmagic)+sizeof(archdr)), 0);
		read(infil, (char *)tab, tnum * sizeof(struct tab));
		while (ldrand());
		libp->loc = -1;
		libp++;
		break;
	/* out of date table of contents */
	case 3:
		error(0, "out of date (warning)");
		for(nloc = 1+((archdr.asize+sizeof(archdr)+1) >> 1); step(nloc);
			nloc += (archdr.asize + sizeof(archdr) + 1) >> 1);
		break;
	}
	close(infil);
}

step(nloc)
long nloc;
{
	dseek(&text, nloc, sizeof archdr);
	if (text.size <= 0) {
		libp->loc = -1;
		libp++;
		return(0);
	}
	mget((int *)&archdr, sizeof archdr);
	if (load1(1, nloc + (sizeof archdr) / 2)) {
		libp->loc = nloc;
		libp++;
	}
	return(1);
}

ldrand()
{
	int i;
	struct symbol *sp, **pp;
	struct liblist *oldp = libp;
	for(i = 0; i<tnum; i++) {
		/* Differs from V7: tests the hash cell (*pp), V7 tests the pointer (never 0) */
		if (*(pp = slookup(tab[i].cname)) == 0)
			continue;
		sp = *pp;
		if (sp->stype != EXTERN+UNDEF)
			continue;
		step(tab[i].cloc >> 1);
	}
	return(oldp != libp);
}

add(a,b,s)
int a, b;
char *s;
{
	long r;

	r = (long)(unsigned)a + (unsigned)b;
	if (r >= 0200000)
		error(1,s);
	return(r);
}


/* single file or archive member */
load1(libflg, loc)
long loc;
{
	register struct symbol *sp;
	int savindex;
	int ndef, nloc, type, mtype;

	readhdr(loc);
	ctrel = curov ? ovsize[curov] : tsize;
	cdrel += dsize;
	cbrel += bsize;
	ndef = 0;
	nloc = sizeof cursym;
	savindex = symindex;
	if ((filhdr.relflg&RELFLG)==1) {
		error(1, "No relocation bits");
		return(0);
	}
	loc += (sizeof filhdr)/2 + filhdr.tsize + filhdr.dsize;
	dseek(&text, loc, filhdr.ssize);
	while (text.size > 0) {
		mget((int *)&cursym, sizeof cursym);
		type = cursym.stype;
		if (Sflag) {
			mtype = type&037;
			if (mtype==1 || mtype>4) {
				continue;
			}
		}
		if ((type&EXTERN)==0) {
			if (Xflag==0 || cursym.sname[0]!='L')
				nloc += sizeof cursym;
			continue;
		}
		symreloc();
		if (enter(lookup()))
			continue;
		if ((sp = lastsym)->stype != EXTERN+UNDEF)
			continue;
		if (cursym.stype == EXTERN+UNDEF) {
			if (cursym.svalue > sp->svalue)
				sp->svalue = cursym.svalue;
			continue;
		}
		if (sp->svalue != 0 && cursym.stype == EXTERN+TEXT)
			continue;
		ndef++;
		sp->stype = cursym.stype;
		sp->svalue = cursym.svalue;
		sp->spare = cursym.stype == EXTERN+TEXT ? curov : 0;
	}
	if (libflg==0 || ndef) {
		if (curov)
			ovsize[curov] = add(ovsize[curov],filhdr.tsize,"text overflow");
		else
			tsize = add(tsize,filhdr.tsize,"text overflow");
		dsize = add(dsize,filhdr.dsize,"data overflow");
		bsize = add(bsize,filhdr.bsize,"bss overflow");
		ssize = add(ssize,nloc,"symbol table overflow");
		return(1);
	}
	/*
	 * No symbols defined by this library member.
	 * Rip out the hash table entries and reset the symbol table.
	 */
	while (symindex>savindex)
		*symhash[--symindex]=0;
	return(0);
}

middle()
{
	register struct symbol *sp, *symp;
	register t, csize;
	int nund, corigin;

	torigin=0; 
	dorigin=0; 
	borigin=0;

	p_etext = *slookup("_etext");
	p_edata = *slookup("_edata");
	p_end = *slookup("_end");
	/*
	 * If there are any undefined symbols, save the relocation bits.
	 */
	symp = &symtab[symindex];
	if (rflag==0) {
		for (sp = symtab; sp<symp; sp++)
			if (sp->stype==EXTERN+UNDEF && sp->svalue==0
				&& sp!=p_end && sp!=p_edata && sp!=p_etext) {
				rflag++;
				dflag = 0;
				break;
			}
	}
	if (novl) {
		if (!iflag)
			error(2, "-Z needs -i");
		if (rflag) {
			for (sp = symtab; sp<symp; sp++)
				if (sp->stype==EXTERN+UNDEF && sp->svalue==0
					&& sp!=p_end && sp!=p_edata && sp!=p_etext)
					printf("%.8s undefined\n", sp->sname);
			error(2, "-Z: undefined symbols or -r");
		}
		ovcheck("csv");
		ovcheck("cret");
		ovcheck("_setjmp");
		ovcheck("_longjmp");
		ovcheck("_signal");
		ovcheck("ovcom");
	}
	if (rflag)
		nflag = sflag = iflag = Oflag = 0;
	/*
	 * Assign common locations.
	 */
	csize = 0;
	if (dflag || rflag==0) {
		ldrsym(p_etext, tsize, EXTERN+TEXT);
		ldrsym(p_edata, dsize, EXTERN+DATA);
		ldrsym(p_end, bsize, EXTERN+BSS);
		for (sp = symtab; sp<symp; sp++)
			if (sp->stype==EXTERN+UNDEF && (t = sp->svalue)!=0) {
				t = (t+1) & ~01;
				sp->svalue = csize;
				sp->stype = EXTERN+COMM;
				csize = add(csize, t, "bss overflow");
			}
	}
	if (novl) {
		ovthunks(gargc, gargv);
	}
	/*
	 * Now set symbols to their final value
	 */
	/* Differs from V7: segment alignment 0400 with -i and 010000 with -n (V7: 0100 for both) */
	if (iflag) {
		nflag = 0;
		if (novl)
			ovplace();
		else
			tsize = (tsize + 0377) & ~0377;
	}
	if (nflag) {
		if ((unsigned)tsize > 0170000)
			error(2, "text overflow");
		tsize = (tsize + 07777) & ~07777;
	}
	dorigin = tsize;
	if (iflag)
		dorigin = 0;
	corigin = dorigin + dsize;
	borigin = corigin + csize;
	nund = 0;
	for (sp = symtab; sp<symp; sp++) switch (sp->stype) {
	case EXTERN+UNDEF:
		if (arflag==0 && sp->svalue==0) {
			/* Differs from V7: errlev is set only for an unresolved, non-weak symbol (V7 sets it before the test) */
			errlev |= 01;
			if (nund==0)
				printf("Undefined:\n");
			nund++;
			printf("%.8s\n", sp->sname);
		}
		continue;

	case EXTERN+ABS:
	default:
		continue;

	case EXTERN+TEXT:
		sp->svalue += sp->spare ? ovorg : torigin;
		continue;

	case EXTERN+DATA:
		sp->svalue += dorigin;
		continue;

	case EXTERN+BSS:
		sp->svalue += borigin;
		continue;

	case EXTERN+COMM:
		sp->stype = EXTERN+BSS;
		sp->svalue += corigin;
		continue;
	}
	if (sflag || xflag)
		ssize = 0;
	bsize = add(bsize, csize, "bss overflow");
	nsym = ssize / (sizeof cursym);
	if (novl) {
		sp = *slookup("ovcom");
		ovcom = sp->svalue;
		if (entrypt && entrypt->spare)
			error(2, "entry point in an overlay");
	}
}

/* the runtime and the functions that handle stack frames must be in the root */
ovcheck(s)
char *s;
{
	register struct symbol *sp;

	sp = *slookup(s);
	if (sp == 0)
		return;
	if (sp->stype == EXTERN+TEXT && sp->spare) {
		printf("%.8s: ", sp->sname);
		error(2, "must be in the root (link ovl.o and libraries after -Y)");
	}
	if (sp->stype == EXTERN+UNDEF && s[0] == 'o')
		error(2, "-Z: ovcom undefined (link ovl.o)");
}

/* read the relocations of all files once and collect the thunks */
ovthunks(argc, argv)
char **argv;
{
	register int c, k;
	register char *ap;
	char **p;
	int i;
	char save;

	scanning = 1;
	ovorg = 0;
	torigin = dorigin = borigin = 0;
	for (k = 0; k <= NOVL; k++)
		ovnext[k] = 0;
	p = argv+1;
	libp = liblist;
	curov = 0;
	nsegz = 0;
	for (c=1; c<argc; c++) {
		ap = *p++;
		if (*ap == '-') {
			for (i=1; ap[i]; i++) {
			switch (ap[i]) {
			case 'D':
			case 'u':
			case 'e':
			case 'o':
			case 'v':
				++c;
				++p;
			default:
				continue;

			case 'Z':
				curov = ++nsegz;
				continue;

			case 'Y':
				curov = 0;
				continue;

			case 'l':
				save = ap[--i];		/* the argument is read again in pass 2 */
				ap[i]='-';
				load2arg(&ap[i]);
				ap[i]=save;
				break;
			} /*endsw*/
			break;
			} /*endfor*/
		} else
			load2arg(ap);
	}
	filname = 0;
	torigin = dorigin = borigin = 0;
	for (k = 0; k <= NOVL; k++)
		ovnext[k] = 0;
	scanning = 0;
}

/* sizes and addresses of the root, the thunk blocks and the overlays */
ovplace()
{
	register k;
	unsigned n, max;
	long t;

	thorg = tsize;
	t = (unsigned)tsize;
	for (k = 1; k <= novl; k++)
		if (thcnt[k]) {
			thbase[k] = t;
			t += THHEAD + (long)THLEN*thcnt[k];
		}
	if (t > 0170000L)
		error(2, "text overflow: root");
	tsize = t;
	if (p_etext && p_etext->stype == EXTERN+TEXT)
		p_etext->svalue = t;		/* the thunks belong to the root text */
	n = (tsize + 07777) & ~07777;
	max = 0;
	for (k = 1; k <= novl; k++) {
		if (ovsize[k] > 0170000)
			error(2, "text overflow: overlay");
		ovlen[k] = (ovsize[k] + 07777) & ~07777;
		if (ovlen[k] > max)
			max = ovlen[k];
	}
	if ((long)n + max > 0200000L)
		error(2, "text overflow: root and overlay");
	tsize = n;
	ovorg = n;
	ovlen[0] = max;
}

/*
 * The address a reference to the function `a` of overlay tov has to use: the function itself for call and jp
 * inside the overlay, else the thunk in the root.  refkind tells the kind of the reference.
 */
ovref(a, tov)
unsigned a;
{
	register struct thunk *tp;
	register unsigned rel;

	if (tov == 0 || (refkind && tov == curov))
		return(a);
	if (refkind == 2) {
		error(1, "jump into another overlay");
		return(a);
	}
	rel = a - ovorg;
	for (tp = thunk; tp < &thunk[nthunk]; tp++)
		if (tp->tovl == tov && tp->taddr == rel)
			break;
	if (tp == &thunk[nthunk]) {
		if (nthunk >= NTHUNK)
			error(2, "too many overlay thunks");
		nthunk++;
		tp->tovl = tov;
		tp->taddr = rel;
		tp->tidx = thcnt[tov]++;
	}
	if (scanning)
		return(a);
	return(thbase[tov] + THHEAD + THLEN*tp->tidx);
}

isfent(a)
unsigned a;
{
	register i;

	for (i = 0; i < nfent; i++)
		if (fent[i] == a)
			return(1);
	return(0);
}

/* toutb goes on in text segment k (0 = root), NOVL+1 = behind all text */
tsetseg(k)
{
	long at;
	register i;

	if (k == tseg)
		return;
	flush(&toutb);
	if (tseg <= NOVL)
		ovfpos[tseg] = lseek(toutb.fildes, 0L, 1);
	if (k <= NOVL)
		at = ovfpos[k];
	else {
		at = 16L + OVHDR + ovorg;
		for (i = 1; i <= novl; i++)
			at += ovlen[i];
	}
	lseek(toutb.fildes, at, 0);
	tseg = k;
}

/* the thunk blocks behind the root text and the fill of all text segments */
ovfinish()
{
	register k, i;
	register struct thunk *tp;
	unsigned a, d;
	long end;

	curov = 0;
	tsetseg(0);
	for (k = 1; k <= novl; k++) {
		if (thcnt[k] == 0)
			continue;
		putw(PUSHI15, &toutb);
		putw(k, &toutb);
		putw(JPUNC, &toutb);
		putw(ovcom, &toutb);
		a = thbase[k] + THHEAD;
		for (i = 0, tp = thunk; i < nthunk; i++, tp++) {
			if (tp->tovl != k)
				continue;
			/* calr: target = address of the next instruction - 2*d */
			d = (a + THLEN - thbase[k]) >> 1;
			if (d > 2047)
				error(2, "too many functions in one overlay");
			putw(PUSHI15, &toutb);
			putw(ovorg + tp->taddr, &toutb);
			putw(CALR | d, &toutb);
			a += THLEN;
		}
		torigin += THHEAD + THLEN*thcnt[k];
	}
	for (a = torigin; a != ovorg; a += 2)
		putw(0, &toutb);
	end = 16L + OVHDR + ovorg;
	for (k = 1; k <= novl; k++) {
		tsetseg(k);
		for (a = ovnext[k]; a != ovlen[k]; a += 2)
			putw(0, &toutb);
	}
	tsetseg(NOVL+1);
}

ldrsym(asp, val, type)
struct symbol *asp;
{
	register struct symbol *sp;

	if ((sp = asp) == 0)
		return;
	if (sp->stype != EXTERN+UNDEF || sp->svalue) {
		printf("%.8s: ", sp->sname);
		error(1, "Multiply defined");
		return;
	}
	sp->stype = type;
	sp->svalue = val;
}

setupout()
{
	tcreat(&toutb, 0);
	mktemp(tfname);
	tcreat(&doutb, 1);
	if (sflag==0 || xflag==0)
		tcreat(&soutb, 1);
	if (rflag) {
		tcreat(&troutb, 1);
		tcreat(&droutb, 1);
	}
	filhdr.fmagic = (Oflag ? OMAGIC :( iflag ? IMAGIC : ( nflag ? NMAGIC : FMAGIC )));
	if (novl)
		filhdr.fmagic = OVMAGIC;
	filhdr.tsize = tsize;
	filhdr.dsize = dsize;
	filhdr.bsize = bsize;
	filhdr.ssize = sflag? 0: (ssize + (sizeof cursym)*symindex);
	if (entrypt) {
		if (entrypt->stype!=EXTERN+TEXT)
			error(1, "Entry point not in text");
		else
			filhdr.entry = entrypt->svalue | 01;
	} else
		filhdr.entry=0;
	filhdr.pad = 0;
	filhdr.relflg = (rflag==0);
	mput(&toutb, (int *)&filhdr, sizeof filhdr);
	if (novl) {
		register k;
		long at;

		/* ovlen[0] is the largest length, ovlen[n > novl] is 0 */
		mput(&toutb, (int *)ovlen, OVHDR);
		at = 16L + OVHDR;
		ovfpos[0] = at;
		at += ovorg;
		for (k = 1; k <= novl; k++) {
			ovfpos[k] = at;
			at += ovlen[k];
		}
		flush(&toutb);
	}
}

tcreat(buf, tempflg)
struct buf *buf;
{
	register int ufd; 
	char *nam;
	nam = (tempflg ? tfname : ofilename);
	if ((ufd = creat(nam, 0666)) < 0)
		error(2, tempflg?"cannot create temp":"cannot create output");
	close(ufd); 
	buf->fildes = open(nam, 2);
	if (tempflg)
		unlink(tfname);
	buf->nleft = sizeof(buf->iobuf)/sizeof(int);
	buf->xnext = buf->iobuf;
}

load2arg(acp)
char *acp;
{
	register char *cp;
	register struct liblist *lp;

	cp = acp;
	if (getfile(cp) == 0) {
		while (*cp)
			cp++;
		while (cp >= acp && *--cp != '/');
		if (!scanning)
			mkfsym(++cp);
		load2(0L);
	} else {	/* scan archive members referenced */
		for (lp = libp; lp->loc != -1; lp++) {
			dseek(&text, lp->loc, sizeof archdr);
			mget((int *)&archdr, sizeof archdr);
			if (!scanning)
				mkfsym(archdr.aname);
			load2(lp->loc + (sizeof archdr) / 2);
		}
		libp = ++lp;
	}
	close(infil);
}

load2(loc)
long loc;
{
	register struct symbol *sp;
	register struct local *lp;
	register int symno;
	int type, mtype;

	readhdr(loc);
	ctrel = curov ? ovorg + ovnext[curov] : torigin;
	cdrel += dorigin;
	cbrel += borigin;
	/*
	 * Reread the symbol table, recording the numbering
	 * of symbols for fixing external references.
	 */
	lp = local;
	symno = -1;
	nfent = 0;
	loc += (sizeof filhdr)/2;
	dseek(&text, loc + filhdr.tsize + filhdr.dsize, filhdr.ssize);
	while (text.size > 0) {
		symno++;
		mget((int *)&cursym, sizeof cursym);
		symreloc();
		type = cursym.stype;
		/* the function entries of an overlay object: _name and ~~name, not the labels Ln of the compiler */
		if (curov && (type&037) == TEXT && (cursym.sname[0] == '_'
		    || (cursym.sname[0] == '~' && cursym.sname[1] == '~'))) {
			if (nfent >= NFENT)
				error(2, "too many functions in one file");
			fent[nfent++] = cursym.svalue;
		}
		if (Sflag) {
			mtype = type&037;
			if (mtype==1 || mtype>4) continue;
		}
		if ((type&EXTERN) == 0) {
			if (!scanning&&!sflag&&!xflag&&(!Xflag||cursym.sname[0]!='L')) {
				if (novl && (type&037) == TEXT)
					cursym.spare = curov;
				mput(&soutb, (int *)&cursym, sizeof cursym);
			}
			continue;
		}
		if ((sp = *lookup()) == 0)
			error(2, "internal error: symbol not found");
		if (cursym.stype == EXTERN+UNDEF) {
			if (lp >= &local[NSYMPR])
				error(2, "Local symbol overflow");
			lp->locindex = symno;
			lp++->locsymbol = sp;
			continue;
		}
		if (!scanning && (cursym.stype!=sp->stype || cursym.svalue!=sp->svalue
		    || (cursym.stype == EXTERN+TEXT && sp->spare != curov))) {
			printf("%.8s: ", cursym.sname);
			error(1, "Multiply defined");
		}
	}
	dseek(&text, loc, filhdr.tsize);
	dseek(&reloc, loc + half(filhdr.tsize + filhdr.dsize), filhdr.tsize);
	if (novl && !scanning)
		tsetseg(curov);
	intext = 1;
	load2td(lp, ctrel, &toutb, &troutb);
	dseek(&text, loc+half(filhdr.tsize), filhdr.dsize);
	dseek(&reloc, loc+filhdr.tsize+half(filhdr.dsize), filhdr.dsize);
	intext = 0;
	load2td(lp, cdrel, &doutb, &droutb);
	if (curov)
		ovnext[curov] += filhdr.tsize;
	else
		torigin += filhdr.tsize;
	dorigin += filhdr.dsize;
	borigin += filhdr.bsize;
}

load2td(lp, creloc, b1, b2)
struct local *lp;
struct buf *b1, *b2;
{
	register r, t;
	register struct symbol *sp;
	int prevt, prevr;
	unsigned a;

	prevt = prevr = 0;
	for (;;) {
		/*
			 * The pickup code is copied from "get" for speed.
			 */

		/* next text or data word */
		if (--text.size <= 0) {
			if (text.size < 0)
				break;
			text.size++;
			t = get(&text);
		} else if (--text.nibuf < 0) {
			text.nibuf++;
			text.size++;
			t = get(&text);
		} else
			t = *text.ptr++;

		/* next relocation word */
		if (--reloc.size <= 0) {
			if (reloc.size < 0)
				error(2, "Relocation error");
			reloc.size++;
			r = get(&reloc);
		} else if (--reloc.nibuf < 0) {
			reloc.nibuf++;
			reloc.size++;
			r = get(&reloc);
		} else
			r = *reloc.ptr++;

		if (novl) {
			/* `call addr` and `jp addr`: the word in front of the address is the unrelocated opcode */
			refkind = 0;
			if (intext && (prevr&016) == RABS) {
				if (prevt == CALLA)
					refkind = 1;
				else if ((prevt & 0xFF00) == 0x5E00)
					refkind = 2;
			}
			prevt = t;
			prevr = r;
		}

		switch (r&016) {

		/* Not V7: absolute words are not touched by the pc-relative correction below */
		case RABS:
			goto putit;

		case RTEXT:
			t += ctrel;
			if (curov && (r&01) == 0 && isfent(t))
				t = ovref(t, curov);
			break;

		case RDATA:
			t += cdrel;
			break;

		case RBSS:
			t += cbrel;
			break;

		case REXT:
		case REXT+RTEXT:
			sp = lookloc(lp, r);
			if (sp->stype==EXTERN+UNDEF) {
				/* Differs from V7: the relocation word keeps three flag bits (r&07), not one */
				r = (r&07) + ((nsym+(sp-symtab))<<4) + REXT;
				if ((r&03) == 03)
					goto callr;
				break;
			}
			/* Not V7: Z8000 CALLR (relocation flags 3) must reach a text symbol; reconstructed from the MUTOS binary (ld listing 0FF4-108C) */
			if ((r&03) == 03) {
				if (sp->stype == EXTERN+TEXT)
					goto callrtext;
				error(2, "CALLR : illegal destination");
			}
			if (sp->stype == EXTERN+TEXT && sp->spare) {
				if ((r&01) || t != 0) {
					error(1, "reference into an overlay function");
					t += sp->svalue;
				} else
					t = ovref(sp->svalue, sp->spare);
			} else
				t += sp->svalue;
			r = (r&01) + ((sp->stype-(EXTERN+ABS))<<1);
			break;
		callrtext:
			r = 1;
			a = sp->svalue;
			if (sp->spare) {
				refkind = 1;
				a = ovref(a, sp->spare);
			}
			if (scanning)
				goto putit;	/* the addresses are not final yet */
			creloc -= a;
		callr:
			creloc = ((t&07777)<<1) - creloc;
			if (creloc & 0170000)
				error(2, "CALLR : out of range");
			t = (t&0170000) | (creloc>>1);
			goto putit;
		}
		if (r&01)
			t -= creloc;
	putit:
		if (scanning)
			continue;
		putw(t, b1);
		if (rflag)
			putw(r, b2);
	}
}

finishout()
{
	register n, *p;

	if (novl)
		ovfinish();
	else if (iflag || nflag) {
		n = torigin;
		while (n & (nflag ? 07777 : 0377)) {
			n += 2;
			putw(0, &toutb);
			if (rflag)
				putw(0, &troutb);
		}
	}
	copy(&doutb);
	if (rflag) {
		copy(&troutb);
		copy(&droutb);
	}
	if (sflag==0) {
		if (xflag==0)
			copy(&soutb);
		for (p = (int *)symtab; p < (int *)&symtab[symindex];)
			putw(*p++, &toutb);
	}
	flush(&toutb);
	close(toutb.fildes);
	if (!ofilfnd) {
		unlink("a.out");
		link("l.out", "a.out");
		ofilename = "a.out";
	}
	delarg = errlev;
	delexit();
}

copy(buf)
struct buf *buf;
{
	register f, *p, n;

	flush(buf);
	lseek(f = buf->fildes, (long)0, 0);
	while ((n = read(f, (char *)doutb.iobuf, sizeof(doutb.iobuf))) > 1) {
		n >>= 1;
		p = (int *)doutb.iobuf;
		do
			putw(*p++, &toutb);
		while (--n);
	}
	close(f);
}

mkfsym(s)
char *s;
{

	if (sflag || xflag)
		return;
	cp8c(s, cursym.sname);
	cursym.stype = 037;
	cursym.svalue = torigin;
	if (novl) {
		cursym.spare = curov;
		if (curov)
			cursym.svalue = ovorg + ovnext[curov];
	}
	mput(&soutb, (int *)&cursym, sizeof cursym);
}

mget(aloc, an)
int *aloc;
{
	register *loc, n;
	register *p;

	n = an;
	n >>= 1;
	loc = aloc;
	if ((text.nibuf -= n) >= 0) {
		if ((text.size -= n) > 0) {
			p = text.ptr;
			do
				*loc++ = *p++;
			while (--n);
			text.ptr = p;
			return;
		} else
			text.size += n;
	}
	text.nibuf += n;
	do {
		*loc++ = get(&text);
	} 
	while (--n);
}

mput(buf, aloc, an)
struct buf *buf; 
int *aloc;
{
	register *loc;
	register n;

	loc = aloc;
	n = an>>1;
	do {
		putw(*loc++, buf);
	} 
	while (--n);
}

dseek(asp, aloc, s)
long aloc;
struct stream *asp;
{
	register struct stream *sp;
	register struct page *p;
	/* register */ long b, o;
	int n;

	b = aloc >> 8;
	o = aloc & 0377;
	sp = asp;
	--sp->pno->nuser;
	if ((p = &page[0])->bno!=b && (p = &page[1])->bno!=b)
		if (p->nuser==0 || (p = &page[0])->nuser==0) {
			if (page[0].nuser==0 && page[1].nuser==0)
				if (page[0].bno < page[1].bno)
					p = &page[0];
			p->bno = b;
			lseek(infil, (aloc & ~0377L) << 1, 0);
			if ((n = read(infil, (char *)p->buff, 512)>>1) < 0)
				n = 0;
			p->nibuf = n;
	} else
		error(2, "No pages");
	++p->nuser;
	sp->bno = b;
	sp->pno = p;
	sp->ptr = p->buff + o;
	if (s != -1)
		sp->size = half(s);
	if ((sp->nibuf = p->nibuf-o) <= 0)
		sp->size = 0;
}

half(i)
{
	return((i>>1)&077777);
}

get(asp)
struct stream *asp;
{
	register struct stream *sp;

	sp = asp;
	if (--sp->nibuf < 0) {
		dseek(sp, (long)(sp->bno + 1) << 8, -1);
		--sp->nibuf;
	}
	if (--sp->size <= 0) {
		if (sp->size < 0)
			error(2, premeof);
		++fpage.nuser;
		--sp->pno->nuser;
		sp->pno = (struct page *)&fpage;
	}
	return(*sp->ptr++);
}

getfile(acp)
char *acp;
{
	register char *cp;
	register int c;
	struct stat x;

	cp = acp; 
	infil = -1;
	archdr.aname[0] = '\0';
	filname = cp;
	if (cp[0]=='-' && cp[1]=='l') {
		if(cp[2] == '\0')
			cp = "-la";
		filname = "/usr/lib/libxxxxxxxxxxxxxxx";
		for(c=0; cp[c+2]; c++)
			filname[c+12] = cp[c+2];
		filname[c+12] = '.';
		filname[c+13] = 'a';
		filname[c+14] = '\0';
		if ((infil = open(filname+4, 0)) >= 0) {
			filname += 4;
		}
	}
	if (infil == -1 && (infil = open(filname, 0)) < 0)
		error(2, "cannot open");
	page[0].bno = page[1].bno = -1;
	page[0].nuser = page[1].nuser = 0;
	text.pno = reloc.pno = (struct page *)&fpage;
	fpage.nuser = 2;
	dseek(&text, 0L, 2);
	if (text.size <= 0)
		error(2, premeof);
	if(get(&text) != ARCMAGIC)
		return(0);	/* regualr file */
	dseek(&text, 1L, sizeof archdr);	/* word addressing */
	if(text.size <= 0)
		return(1);	/* regular archive */
	mget((int *)&archdr, sizeof archdr);
	if(strncmp(archdr.aname, goodnm, 14) != 0)
		return(1);	/* regular archive */
	else {
		fstat(infil, &x);
		if(x.st_mtime > archdr.atime)
		{
			return(3);
		}
		else return(2);
	}
}

struct symbol **lookup()
{
	int i; 
	int clash;
	register struct symbol **hp;
	register char *cp, *cp1;

	i = 0;
	for (cp = cursym.sname; cp < &cursym.sname[8];)
		i = (i<<1) + *cp++;
	for (hp = &hshtab[(i&077777)%NSYM+2]; *hp!=0;) {
		cp1 = (*hp)->sname; 
		clash=FALSE;
		for (cp = cursym.sname; cp < &cursym.sname[8];)
			if (*cp++ != *cp1++) {
				clash=TRUE; 
				break;
			}
		if (clash) {
			if (++hp >= &hshtab[NSYM+2])
				hp = hshtab;
		} else
			break;
	}
	return(hp);
}

struct symbol **slookup(s)
char *s;
{
	cp8c(s, cursym.sname);
	cursym.stype = EXTERN+UNDEF;
	cursym.svalue = 0;
	return(lookup());
}

enter(hp)
struct symbol **hp;
{
	register struct symbol *sp;

	if (*hp==0) {
		if (symindex>=NSYM)
			error(2, "Symbol table overflow");
		symhash[symindex] = hp;
		*hp = lastsym = sp = &symtab[symindex++];
		cp8c(cursym.sname, sp->sname);
		sp->stype = cursym.stype;
		sp->svalue = cursym.svalue;
		sp->spare = cursym.stype == EXTERN+TEXT ? curov : 0;
		return(1);
	} else {
		lastsym = *hp;
		return(0);
	}
}

symreloc()
{
	switch (cursym.stype) {

	case TEXT:
	case EXTERN+TEXT:
		cursym.svalue += ctrel;
		return;

	case DATA:
	case EXTERN+DATA:
		cursym.svalue += cdrel;
		return;

	case BSS:
	case EXTERN+BSS:
		cursym.svalue += cbrel;
		return;

	case EXTERN+UNDEF:
		return;
	}
	if (cursym.stype&EXTERN)
		cursym.stype = EXTERN+ABS;
}

error(n, s)
char *s;
{
	if (errlev==0)
		printf("ld:");
	if (filname) {
		printf("%s", filname);
		if (archdr.aname[0])
			printf("(%.14s)", archdr.aname);
		printf(": ");
	}
	printf("%s\n", s);
	if (n > 1)
		delexit();
	errlev = n;
}

struct symbol *
lookloc(alp, r)
struct local *alp;
{
	register struct local *clp, *lp;
	register sn;

	lp = alp;
	sn = (r>>4) & 07777;
	for (clp = local; clp<lp; clp++)
		if (clp->locindex == sn)
			return(clp->locsymbol);
	error(2, "Local symbol botch");
}

readhdr(loc)
long loc;
{
	register st, sd;

	dseek(&text, loc, sizeof filhdr);
	mget((int *)&filhdr, sizeof filhdr);
	if (filhdr.fmagic != FMAGIC)
		error(2, "Bad format");
	st = (filhdr.tsize+01) & ~01;
	filhdr.tsize = st;
	cdrel = -st;
	sd = (filhdr.dsize+01) & ~01;
	cbrel = - (st+sd);
	filhdr.bsize = (filhdr.bsize+01) & ~01;
}

cp8c(from, to)
char *from, *to;
{
	register char *f, *t, *te;

	f = from;
	t = to;
	te = t+8;
	while ((*t++ = *f++) && t<te);
	while (t<te)
		*t++ = 0;
}

putw(w, b)
register struct buf *b;
{
	*(b->xnext)++ = w;
	if (--b->nleft <= 0)
		flush(b);
}

flush(b)
register struct buf *b;
{
	register n;

	if ((n = (char *)b->xnext - (char *)b->iobuf) > 0)
		if (write(b->fildes, (char *)b->iobuf, n) != n)
			error(2, "output error");
	b->xnext = b->iobuf;
	b->nleft = sizeof(b->iobuf)/sizeof(int);
}
