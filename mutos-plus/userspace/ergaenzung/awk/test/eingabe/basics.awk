{ print $2, $1 }
$3 == "berlin" { n++; s += $2 }
END { print n, s, s / n, NR }
