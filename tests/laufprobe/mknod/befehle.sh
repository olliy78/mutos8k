$P c1 c 3 1
echo r=$?
$P b1 b 1 2
echo r=$?
$P p1 c 255 255
ls -l c1 b1 p1
$P c1 c 1 1
echo r=$?
$P x q 1 1
echo r=$?
$P x
echo r=$?
$P
echo r=$?
$P nodir/x c 1 1
echo r=$?
ls -l c1
