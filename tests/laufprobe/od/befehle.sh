$P /v7/in/a.txt
$P -c /v7/in/a.txt
$P -b /v7/in/a.txt
$P -x /v7/in/b.txt
$P -d /v7/in/b.txt
$P -o /usr/lib/crt0.o
$P -x /usr/lib/crt0.o +20
$P -c /v7/in/long.txt +100
cat /v7/in/b.txt | $P -c
>leer
$P leer
$P nofile
echo r=$?
