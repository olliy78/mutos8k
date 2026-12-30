/^b/ { print "start-b", $1 }
/t$/ { print "end-t", $1 }
/^[a-c]/ { a++ }
/[^a-z0-9 ]/ { print "punct" }
/e(r|f)/ { print "alt", $1 }
/ro?a/ { print "opt", $1 }
/dr+e/ { print "plus", $1 }
/c.rl/ { print "dot", $1 }
$1 ~ /a$/ { print "match", $1 }
$1 !~ /a/ { print "nomatch", $1 }
$2 ~ /^[0-9][0-9]$/ { two++ }
END { print a, two }
