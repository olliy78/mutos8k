$P /v7/in/a.txt f
echo r=$?
cmp f /v7/in/a.txt
echo cmp=$?
ls -l f
$P /v7/in/echo e
ls -l e
cmp e /v7/in/echo
echo cmp=$?
./e ran copy
mkdir d
$P f d
echo r=$?
ls -l d
$P /v7/in/b.txt f
cat f
$P f f
echo r=$?
$P nofile x
echo r=$?
$P f
echo r=$?
$P d y
echo r=$?
$P f nodir/y
echo r=$?
