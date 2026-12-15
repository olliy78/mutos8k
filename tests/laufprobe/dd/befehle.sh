$P if=/v7/in/long.txt of=a bs=100
cmp a /v7/in/long.txt
echo cmp=$?
$P if=/v7/in/long.txt of=b bs=64 skip=2 count=3
od -c b
$P if=/v7/in/a.txt conv=ucase
$P if=/v7/in/a.txt of=c conv=swab
od -c c
$P if=/v7/in/a.txt ibs=16 obs=32 of=d
$P if=/v7/in/b.txt of=e seek=1
od -c e
$P </v7/in/b.txt >g
cmp g /v7/in/b.txt
echo cmp=$?
$P if=/v7/in/a.txt conv=ebcdic of=h
od -b h
$P if=h conv=ascii
$P if=nofile of=x
echo r=$?
$P ibs=0 obs=10
echo r=$?
$P xyz=1
echo r=$?
