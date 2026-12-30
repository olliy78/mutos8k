/* lsh.c -- plan 69 J4 (tests/test_plus_jobs_csh.py): csh as a login shell, as login(1) starts a shell */
main()
{
	execl("/mnt/csh", "-csh", (char *)0);
	exit(1);
}
