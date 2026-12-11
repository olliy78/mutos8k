#
/*
 *	UNIX/INTERDATA debugger
 */

/* unix parameters */
/* prompt after an interrupt (measured: string "adb\n" at 55FA, printed by main 1D4E) */
#define DBNAME "adb\n"
#define LPRMODE "%Q"
/* Differs from V7: hex offsets (measured: "+%x" at 6BE1) */
#define OFFMODE "+%x"
/* V7 constant (a 0410 text segment is rounded to 8 KB); not referenced by the MUTOS adb: setsym and setcor have no call of
 * round() (measured: no multiply/divide by 0x2000 in 45AC and 47BA, the data map always starts at 0) */
#define TXTRNDSIZ 8192L

/* header of the a.out file: 8 words, see defs.h (struct exec of include/a.out.h; setsym reads 16 bytes, TXTHDRSIZ) */
TYPE	unsigned TXTHDR[8];
/* symbol value: 16 bits (struct nlist n_value is unsigned; SYMTABSIZ is 12: 8 name bytes, type, unused byte, 16-bit value) */
TYPE	unsigned SYMV;

/* symbol table in a.out file: struct nlist of include/a.out.h (n_name[8], n_type, n_unused, n_value; 12 bytes, measured as
 * the divisor 12 in setsym 4618) */
struct symtab {
	char	symc[8];
	char	symf;	/* Differs from V7: char (measured: LDB in lookupsym 0EC6) */
	SYMV	symv;
};
#define SYMTABSIZ (sizeof (struct symtab))

/* n_type of struct nlist (include/a.out.h of the disk): N_UNDF 0, N_ABS 1, N_TEXT 2, N_DATA 3, N_BSS 4, N_TYPE 0x1F, N_EXT 0x20
 * (V7 values 037 and 040 as well).  Differs from V7 in the text only: the external test is written symflg>040, not >=041
 * (measured: CP #0020 ; JR GT at 477C in setsym, the V7 form gives CP #0021 ; JR GE). */
#define SYMCHK 047
#define SYMTYPE(symflg) (( symflg>040 || (symflg>=02 && symflg<=04))\
				?  ((symflg&07)>=3 ? DSYM : (symflg&07))\
				: NSYM\
			)
