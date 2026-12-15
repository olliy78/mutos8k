$P /v7/in/fs.img
echo r=$?
$P -a /v7/in/fs.img
$P -i 3 -i 5 /v7/in/fs.img
$P -s /v7/in/fs.img
cp /v7/in/fs.img img
clri img 5
$P img
echo r=$?
$P nofile
echo r=$?
$P -z /v7/in/fs.img
echo r=$?
