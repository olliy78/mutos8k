/usr/lib/cpp -Dlint u.c u.i
lint1 -Lu.c <u.i >o
sort o | lint2
