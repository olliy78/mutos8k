#include	<stdio.h>
#include 	<a.out.h>

/*
	size -- determine object size

*/

/* mutos-plus (plan 68): E810 = pure text (ld -n), E831 = separate spaces with overlays (ld -i -Z): a header of 16 words
 * (largest overlay, 15 overlay lengths) behind the a.out header, the overlays between base text and data */
#define	A_MAGIC2	0xE810
#define	A_MAGIC5	0xE831
int a_magic[] = {A_MAGIC1,A_MAGIC2,A_MAGIC3,A_MAGIC4,A_MAGIC5,0};

main(argc, argv)
char **argv;
{
	struct exec buf;
	long sum;
	int gorp,i;
	FILE *f;

	if (argc==1) {
		*argv = "a.out";
		argc++;
		--argv;
	}
	gorp = argc;
	while(--argc) {
		++argv;
		if ((f = fopen(*argv, "r"))==NULL) {
			printf("size: %s not found\n", *argv);
			continue;
		}
		fread((char *)&buf, sizeof(buf), 1, f);
		for(i=0;a_magic[i];i++)
			if(a_magic[i] == buf.a_magic) break;
		if(a_magic[i] == 0) {
			printf("size: %s not an object file\n", *argv);
			fclose(f);
			continue;
		}
		if (gorp>2)
			printf("%s: ", *argv);
		/* Differs from V7 (%u): the original binary prints the three sizes in hex. */
		printf("%x+%x+%x = ", buf.a_text,buf.a_data,buf.a_bss);
		sum = (long) buf.a_text + (long) buf.a_data + (long) buf.a_bss;
		/* Differs from V7 (%Ob): the original binary prints the sum in hex. */
		printf("%Db = 0%Xb\n", sum, sum);
		if (buf.a_magic == A_MAGIC5)
			overlays(f);
		fclose(f);
	}
}

/* mutos-plus (plan 68): second line of an E831 file: the lengths of its overlays and their sum */
overlays(f)
FILE *f;
{
	unsigned ovh[16];
	long sum;
	register i;
	char *sep;

	if (fread((char *)ovh, sizeof(ovh), 1, f) != 1)
		return;
	sum = 0;
	sep = "overlays: ";
	for (i = 1; i < 16; i++)
		if (ovh[i]) {
			printf("%s%x", sep, ovh[i]);
			sep = "+";
			sum += ovh[i];
		}
	if (sum)
		printf(" = %Db = 0%Xb\n", sum, sum);
}
