BEGIN {
	for (i = 1; i <= 8; i++) {
		if (i == 2) continue
		if (i == 6) break
		s = s i
	}
	print s
	i = 3
	while (i > 0) { r = r i; i-- }
	print r
	x = 10; x += 5; x -= 3; x *= 4; x /= 8; x %= 5; print x
	y = 1; print y++, y, ++y, y--, y, --y
	if (1 == 2) print "no"; else print "yes"
}
