BEGIN {
	print length("hello"), length(""), substr("hello", 2, 3), substr("hello", 3)
	print index("hello", "ll"), index("hello", "z")
	n = split("x:y:z", p, ":"); print n, p[1], p[2], p[3]
	s = sprintf("%03d|%-4s|%4s|", 7, "ab", "cd"); print s, length(s)
	print sqrt(16), int(3.9), int(-3.9), exp(0), log(1)
	printf "%.4f %.4f %.4f\n", sqrt(2), exp(1), log(10)
}
{ n = length($1); t = t n }
END { print t, length(t) }
