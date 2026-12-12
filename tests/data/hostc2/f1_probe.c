/* Plan 53 B1a, F1: probe for the table walk of opsetup() (linked by hostc2.sonde() instead of the main of c20.c).
 * exit code: bit 0 = the word BEHIND ophash (ophash[OPHS]) was written, bit 1 = ophash[0] was written.
 * argc == 1: the real optab (does the shipped table ever touch the neighbour?).
 * argc == 2: forced collision: optab = one entry that hashes to slot 65, slots 1..OPHS-1 occupied, slot 0 free.  The walk must wrap
 *            to ophash[0] (`>=`, fixed: code 2); the shipped `>` walks into the word behind the table first (code 1). */
#include "c2.h"

extern struct optab optab[];
extern opsetup();
static char key[3] = { 'a', 0, 0 };	/* (97 << 3) % 79 == 65 */

int main(argc, argv)
int argc;
char **argv;
{
	int i, r;

	ophash[OPHS] = 0;
	if (argc > 1) {
		for (i = 1; i < OPHS; i++)
			ophash[i] = (struct optab *)1;
		optab[0].opstring = key;
		optab[1].opstring = 0;
	}
	opsetup();
	r = (ophash[OPHS] != 0) | ((ophash[0] != 0) << 1);
	if (argc == 1)
		r &= 1;
	return r;
}
