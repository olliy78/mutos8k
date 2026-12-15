cp /v7/in/fs.img img
$P img 3
echo r=$?
ncheck -a img
icheck img
dcheck img
dd if=img of=blk bs=512 skip=2 count=1
od blk
$P img 4 5 6
echo r=$?
dd if=img of=blk bs=512 skip=2 count=1
od blk
$P img
echo r=$?
$P img abc
echo r=$?
$P img 0
echo r=$?
$P nofile 3
echo r=$?
$P img 9999
echo r=$?
cmp img /v7/in/fs.img
echo cmp=$?
