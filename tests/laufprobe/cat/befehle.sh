$P /v7/in/a.txt
echo r=$?
$P /v7/in/a.txt /v7/in/b.txt
cat /v7/in/b.txt | $P
$P - /v7/in/b.txt </v7/in/a.txt
$P /v7/in/echo >copy
cmp copy /v7/in/echo
echo cmp=$?
$P -u /v7/in/b.txt
$P nofile
echo r=$?
$P /v7/in/b.txt nofile /v7/in/b.txt
echo r=$?
cp /v7/in/a.txt f
$P f >>f
echo r=$?
ls -l f
>leer
$P leer
echo r=$?
