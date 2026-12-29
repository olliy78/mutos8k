NR == 2 { next }
NR == 4 { exit 3 }
{ print NR, $1 }
END { print "done", NR }
