BEGIN {
	x = "10"; y = 9
	if (x > y) print "numeric"; else print "string"
	if ("abc" < "abd") print "lt"
	if (x y == "109") print "cat"
	print x + y, x y
	print v + 1, "[" w "]"
}
