$P /v7/in/fs.img
echo r=$?
cp /v7/in/fs.img img
clri img 2
$P img img img
echo r=$?
mkfs big 200
$P big /v7/in/fs.img
$P nofile
echo r=$?
$P /v7/in/a.txt
echo r=$?
