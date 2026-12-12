cp /usr/lib/crt0.o f
ar x /usr/lib/libc.a doprnt.o
cp doprnt.o g
ls -l f g
$P f
echo r=$?
$P g
echo r=$?
ls -l f g
od -x f
od -x g
nm f
echo nm=$?
$P f
echo r=$?
od -x f
$P /v7/in/a.txt
echo r=$?
$P nofile
echo r=$?
cp /v7/in/echo e
$P e
echo r=$?
ls -l e
cmp e /v7/in/echo
echo cmp=$?
