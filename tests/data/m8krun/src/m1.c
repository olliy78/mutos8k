extern int tab[];
sum(n)
{
	register i, s;

	for (s = i = 0; i < n; i++)
		s =+ tab[i];
	return(s);
}
