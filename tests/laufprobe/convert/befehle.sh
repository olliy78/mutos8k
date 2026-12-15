cp /v7/in/fs.img d
$P d to
echo r=$?
cp /v7/in/fs2.img f
$P f to
echo r=$?
cp f other
dd if=f of=blk bs=512 skip=1 count=1
od -x blk
dd if=f of=blk bs=512 skip=2 count=2
od -x blk
dd if=f of=blk bs=512 skip=7 count=2
od -x blk
$P f from
echo r=$?
cmp f /v7/in/fs2.img
echo cmp=$?
$P other from
echo r=$?
cmp other /v7/in/fs2.img
echo cmp=$?
$P f from
echo r=$?
dd if=f of=blk bs=512 skip=1 count=1
od -x blk
$P f
echo r=$?
mkfs g 200
cp g h
$P h to
echo r=$?
cmp g h >/dev/null
echo cmp=$?
$P h from
echo r=$?
cmp g h
echo cmp=$?
$P f sideways
echo r=$?
$P nofile to
echo r=$?
