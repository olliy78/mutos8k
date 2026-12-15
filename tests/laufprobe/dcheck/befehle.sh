cp /v7/in/fs.img img
$P img
echo r=$?
$P -i 3 -i 2 img
cp img img2
clri img2 4
$P img2
echo r=$?
cp img img3
clri img3 3
$P img3
echo r=$?
$P nofile
echo r=$?
$P -z img
echo r=$?
