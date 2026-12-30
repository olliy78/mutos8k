/* ab.c -- plan 69 J4 (tests/test_plus_jobs_csh.py): a traced program gets SIGTSTP, adb names it */
main()
{
	kill(getpid(), 18);
	return(0);
}
