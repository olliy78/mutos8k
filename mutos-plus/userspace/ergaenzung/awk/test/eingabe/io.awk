BEGIN { print "one" > "f1"; print "two" > "f1"; print "three" >> "f1"
	print "b" | "sort"; print "a" | "sort"
}
