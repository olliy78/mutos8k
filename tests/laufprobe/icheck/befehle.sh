cp /v7/in/fs.img img
$P img
echo r=$?
$P -b 8 -b 20 img
cp img img2
clri img2 2 4
$P img2
echo r=$?
$P -s img2
echo r=$?
$P img2
$P nofile
echo r=$?
