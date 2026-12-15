$P d
echo r=$?
ls -ld d
ls -al d
$P d/e f g
echo r=$?
ls -l
$P d
echo r=$?
$P nodir/x
echo r=$?
$P /v7/in/a.txt/x
echo r=$?
$P
echo r=$?
