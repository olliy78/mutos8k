$P /v7/in/a.txt
echo r=$?
$P /v7/in/a.txt /v7/in/b.txt /v7/in/long.txt
echo r=$?
$P -l /v7/in/a.txt
$P -w /v7/in/a.txt
$P -c /v7/in/a.txt
$P -lc /v7/in/b.txt
cat /v7/in/long.txt | $P
>leer
$P leer
$P nofile
echo r=$?
$P nofile /v7/in/b.txt
echo r=$?
$P /usr/lib/crt0.o
