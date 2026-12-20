/* as_hash.c: reconstructed /usr/bin/as, original addresses 44F0..4988 (hash table, keywords, symbol table).  W7w: a module of
   its own -- these functions are optimized in the original, the module before (as_tab.c, tabmsg) is not (module boundary
   *Annahme*, from the optimization state; the strings from 8A76 on are this module's). */
#include "as.h"
#ifdef ASX
extern int asxend;
#endif

/* hashfind (original 44F0): look up name S in the open-addressing hash table at *bufp1 (1601 words, filled by the
   pass-2 set-up); IND = 1: the entries point to {name pointer, ...} (keyword/mnemonic tables), IND = 0: the entries
   point to symbol table cells with the name at +8.  Hash = first three characters, 4 bits apart; step 32. */
hashfind(s, ind)
char *s;
int ind;
{
	register char *p;
	register int h;
	register char c;	/* W7w: char (h += c widens through r3 as in the original), `if (c = *p++)` */
	int *e;

	p = s;
	h = *p++;
	if (c = *p++) {
		h <<= 4;
		h += c;
		if (c = *p++) {
			h <<= 4;
			h += c;
		}
	}
	h = h % 1601;
	while (h < 0)
		h += 1601;
	while (e = ((int *)bufp1)[h]) {
		if (ind)
			p = (char *)*e;
		else
			p = (char *)e + 8;
		if (cmp8(s, p))
			return ((int)e);
		if ((h -= 32) < 0)
			h += 1601;
	}
	return (0);
}

/* hashini (original 459C): enters the mnemonics (not the names starting with '#'), the keywords and both condition tables
   into the hash table (hashins, IND = 1) */
hashini()
{
	register struct kwent *kp;
	register struct mnent *mp;
	register struct ctent *cp;

	for (mp = mnem; *mp->m_name; mp++)
		if (*mp->m_name != '#')
			hashins(mp, 1);
	for (kp = kwtab; *kp->k_name; kp++)
		hashins(kp, 1);
	for (cp = ctab1; *cp->c_name; cp++)
		hashins(cp, 1);
	for (cp = ctab2; *cp->c_name; cp++)
		hashins(cp, 1);
}

/* hashins (original 4628): enters the entry P into the hash table (counterpart of hashfind; same hash, step 32 backwards
   on collisions; more than 1601 steps: message and fatal) */
hashins(p, ind)
int *p;
int ind;
{
	register int h;
	register char *s;
	register char c;	/* W7w: as in hashfind */
	register int n;

	n = 0;
	if (ind)
		s = (char *)*p;
	else
		s = (char *)p + 8;
	h = *s++;
	if (c = *s++) {
		h <<= 4;
		h += c;
		if (c = *s++) {
			h <<= 4;
			h += c;
		}
	}
	h = h % 1601;
	while (h < 0)
		h += 1601;
	while (((int *)bufp1)[h]) {
		if ((h -= 32) < 0)
			h += 1601;
		if (++n >= 1601) {
			prmsg("fatal error: HASHSZ too small \n");
			fatal();
		}
	}
	((int *)bufp1)[h] = (int)p;
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* kwlook (original 46DA): look the name S up in the table (hashfind(s, 1)) and return the token of an entry of the
   keyword (706E..), condition (7102..), flag (722E..) or mnemonic (729A..) table; sets yylval and the scanner state.
   The original performs the lookup twice (the first result is thrown away). */
/* W7w (15th step): block order as in the original (host c2xas: 0 differing lines): the one `return (0)` carries the label ret0 and
   stands behind the first lookup, every other failure is `goto ret0`; the class chain (ctab2/mnem) and the `$` test come last. */
kwlook(s)
char *s;
{
	register char *p;
	register char *r;
	register struct mnent *mp;
	register struct ctent *cp;
	register int *q;

	if ((p = hashfind(s, 1)) == 0) {
ret0:
		return (0);
	}
	if ((p = hashfind(s, 1)) == 0)
		goto ret0;
	if (p < (char *)kwtab || p >= (char *)&pass)
		goto ret0;
	if (g9044)
		goto dollar;
	if (p >= (char *)ctab1)
		goto chain;
	yylval = (int)p;
	if (((struct kwent *)p)->k_tok == 15) {
		stpush();
		g8d0e = 0;
		g9042 = 0;
		g8d22 = 0;
	}
	return (((struct kwent *)p)->k_tok);
ct1:
	cp = (struct ctent *)p;
	yylval = cp->c_val;
	if (cp->c_tok == 0x130) {
		g8d22 = 1;
		gccba = -1;
		g9048 = cp->c_val;
	}
	return (cp->c_tok);
mn:
	mp = (struct mnent *)p;
	q = &mp->m_w[1];
	g90dc = 0;
	goto m1;
m0:
	q++;
m1:
	g90dc |= *q;
	if (*q)
		goto m0;
	g9042 = 1;
	g9278 = 0;
	g9276 = 0;
	if (mp - mnem > 16) {
		r = s;
		while (*r++)
			;
		r -= 2;
		if (*r == 'L')
			g9278++;
		if (*r == 'B')
			g9276++;
	}
	yylval = (int)mp;
	g90e0 = (int)mp;
	return (0x131);
chain:
	if (p < (char *)ctab2)
		goto ct1;
	if (p >= (char *)mnem)
		goto mn;
dollar:
	if (yytext[0] != '$')
		goto ret0;
	cp = (struct ctent *)p;
	yylval = cp->c_val;
	return (cp->c_tok);
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* symadd (original 4814): allocate a symbol table cell for yytext.  N = 6: from the low end (symcur, grows up),
   otherwise from the high end (symend, grows down) and d831e = 0.  The cell is 16 bytes: type at +0, value at +2,
   -1 at +6 (not yet numbered), the first 8 characters of the name at +8. */
symadd(n)
register int n;
{
	register char *p;
	register char *q;
	register struct sym *sp;

	if (pass == 1) {
		error("illegal --totab-- in PASS1 ");
		return;
	}
	if (n == 6) {
		sp = (struct sym *)symcur;
		symcur += 16;
	} else {
		sp = (struct sym *)symend;
		symend -= 16;
		d831e = 0;
	}
	if (symend < symcur) {
		prmsg(" fatal error: symbol table overflow");
		fatal();
	}
	p = sp->s_name;
	q = yytext;
	while (q < yytext + 8 && (*p++ = *q++))
		;
	sp->s_w = -1;
	if (n == 6)
		hashins(sp, 0);
	return ((int)sp);
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* symget (original 48A4): find the symbol named yytext.  N = 6: through the hash table, otherwise by a linear search of the
   cells from symend + 16 to symlim.  In pass 1 (pass == 1) an undefined symbol gets a running number (gca78); depending on its
   type bits it is declared (uflag) or reported, or its value is relocated by the table at gca12 (12-byte records). */
symget(n)
register int n;
{
	register struct sym *sp;
	register struct sym *lo;
	register struct sym *hi;

	if (n == 6) {
		if (!(sp = hashfind(yytext, 0)))
			return (0);
	} else {
		lo = (struct sym *)(symend + 16);
		hi = (struct sym *)symlim;
		for (sp = lo; sp <= hi; sp++)
			if (cmp8(yytext, sp->s_name))
				goto found;
		return (0);
	}
found:
	d831e = 0;
	if (pass == 1) {
		switch (sp->s_t) {	/* W7w: the original tests 0x102/0x128 as a two-case switch (loaded once into r2) */
		case 0x102:
		case 0x128:
			break;
		default:
			if (sp->s_w == -1) {
				sp->s_w = gca78;
				gca78++;
				switch (sp->s_t & ~0x20) {
				case 0:
					if (uflag)
						sp->s_t = 0x20;
					else {
						error(sp->s_name);
						error("undefined symbol");
					}
					break;
#ifdef ASX
				case 30:
					/* W8c ASSUMPTION (see asxend in as_ini.c): module ends in a $SECTION -> section symbol = total size */
					if (asxend)
						sp->s_v = sectab[5].se_d;
					break;
#endif
				case 3:
				case 4:
					if (g9288 == 0)
						sp->s_v += sectab[sp->s_t & 7].se_d;
					break;
				}
				symout(sp);
			}
		}
	}
	return ((int)sp);
}
