/* ovj2.c -- overlay 2: the handlers */
extern int ntstp, ncont;

o2wert(x)
{
	return(x + 2000);
}

htstp()
{
	ntstp += o2wert(1);
}

hcont()
{
	ncont += o2wert(2);
}
