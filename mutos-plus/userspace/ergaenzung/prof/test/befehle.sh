cc t.c -o t
./t
prof t | sed 's/^ *\([^ ]*\).*/\1/' | sed 2q
prof nofile 2>&1
rm mon.out
prof t 2>&1
