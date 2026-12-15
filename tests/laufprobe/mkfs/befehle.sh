$P img 60
echo r=$?
icheck img
dcheck img
ncheck img
ls -l img
cat >proto <<\!
/v7/in/echo
40 32
d--777 0 0
f ---644 3 1 /v7/in/a.txt
s d--755 0 0
g ---600 0 0 /v7/in/long.txt
$
c c--666 0 0 1 2
b b--600 0 0 2 9
$
!
$P img2 proto
echo r=$?
icheck img2
dcheck img2
ncheck -a img2
ls -l img2
dd if=img2 of=blk bs=512 skip=2 count=1
dd if=img2 of=blk bs=512 skip=7
od -c blk
$P img3 100 5 10
echo r=$?
icheck img3
$P
echo r=$?
$P img4 notanumber
echo r=$?
$P img5 2
echo r=$?
$P /nodir/img 20
echo r=$?
