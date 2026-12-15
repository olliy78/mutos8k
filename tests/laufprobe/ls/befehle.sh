cp /v7/in/a.txt one
cp /v7/in/b.txt two
mkdir d
cp /v7/in/a.txt d/x
cp /v7/in/a.txt d/.hidden
$P
echo r=$?
$P d
$P -a d
$P -l
$P -l d one
$P -ld d
$P -s
$P -r
$P -i /v7/in/fs.img
$P -l /v7/in/echo /v7/in/a.txt
$P -1 d
$P -g -l one
$P -p d
$P nofile
echo r=$?
$P one nofile two
echo r=$?
