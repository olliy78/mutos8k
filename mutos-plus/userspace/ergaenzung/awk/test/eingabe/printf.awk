BEGIN {
	printf "%d %d\n", 42, -5 > "out"
	printf "%5d|%-5d|%05.1f|%.3s|\n", 42, 42, 3.5, "abcdef"
	printf "%o %c%c 100%%\n", 8, 65, 66
	printf "%g %g %g %g\n", 0.5, 100, -2.25, 1234.5
	print 0.5, 1/4, 7/2, 2+3*4, (2+3)*4, 7%3, -7/2
	print 100000, 3.14159265
}
