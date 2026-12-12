$P /usr/lib/crt0.o
echo r=$?
$P -n /usr/lib/crt0.o
$P -r /usr/lib/crt0.o
$P -g /usr/lib/crt0.o
$P -u /usr/lib/crt0.o
$P -p /usr/lib/crt0.o
ar x /usr/lib/libc.a printf.o doprnt.o
$P printf.o doprnt.o
echo r=$?
$P -gn doprnt.o
$P -o printf.o doprnt.o
$P /v7/in/echo
echo r=$?
$P /v7/in/a.txt
echo r=$?
$P nofile
echo r=$?
