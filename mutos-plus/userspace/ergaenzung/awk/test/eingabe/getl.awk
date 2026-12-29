NR == 1 { getline; print "second", $1 }
{ n++ }
END { print n, NR }
