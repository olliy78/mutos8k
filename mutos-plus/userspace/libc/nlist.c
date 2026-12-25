#include <a.out.h>
/* mutos-plus (plan 68): E810 = pure text (ld -n), E831 = separate spaces with overlays (ld -i -Z): a header of 16 words
 * (largest overlay, 15 overlay lengths) behind the a.out header, the overlays between base text and data */
#define	A_MAGIC2	0xE810
#define	A_MAGIC5	0xE831
int a_magic[] = {A_MAGIC1, A_MAGIC2, A_MAGIC3, A_MAGIC4, A_MAGIC5, 0};
#define SPACE 100		/* number of symbols read at a time */

nlist(name, list)
char *name;
struct nlist *list;
{
	/* Differs from V7: f, n, m and i are register variables (R11..R8) */
	register struct nlist *p, *q;
	register int f, n, m, i;
	long sa;
	unsigned ovh[16];
	struct exec buf;
	struct nlist space[SPACE];

	for(p = list; p->n_name[0]; p++) {
		p->n_type = 0;
		p->n_value = 0;
	}
	f = open(name, 0);
	if(f < 0)
		return(-1);
	read(f, (char *)&buf, sizeof buf);
	for(i=0; a_magic[i]; i++)
		if(a_magic[i] == buf.a_magic) break;
	if(a_magic[i] == 0){
		close(f);
		return(-1);
	}
	sa = buf.a_text + (long)buf.a_data;
	if(buf.a_flag != 1) sa *= 2;
	sa += sizeof buf;
	/* mutos-plus (plan 68): the symbols of an E831 file are behind the overlay header and the overlays */
	if(buf.a_magic == A_MAGIC5) {
		read(f, (char *)ovh, sizeof ovh);
		sa += sizeof ovh;
		for(i=1; i<16; i++)
			sa += ovh[i];
	}
	lseek(f, sa, 0);
	n = buf.a_syms;

	while(n){
		m = sizeof space;
		if(n < sizeof space)
			m = n;
		read(f, (char *)space, m);
		n -= m;
		for(q = space; (m -= sizeof(struct nlist)) >= 0; q++) {
			for(p = list; p->n_name[0]; p++) {
				for(i=0;i<8;i++)
					if(p->n_name[i] != q->n_name[i]) goto cont;
				p->n_value = q->n_value;
				p->n_type = q->n_type;
				break;
		cont:		;
			}
		}
	}
	close(f);
	return(0);
}
