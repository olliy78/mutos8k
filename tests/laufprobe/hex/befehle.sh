$P /v7/in/a.txt
echo r=$?
$P /v7/in/long.txt
$P /v7/in/b.txt /v7/in/utmp
$P </v7/in/b.txt
>leer
$P leer
echo r=$?
dd if=/v7/in/echo of=kopf bs=256 count=2
$P kopf
cat /v7/in/b.txt /v7/in/b.txt /v7/in/b.txt /v7/in/b.txt /v7/in/b.txt /v7/in/b.txt /v7/in/b.txt /v7/in/b.txt >rep
cat rep rep rep rep >rep4
$P rep4
dd if=/v7/in/a.txt of=odd bs=1 count=17
$P odd
$P nofile /v7/in/b.txt
echo r=$?
