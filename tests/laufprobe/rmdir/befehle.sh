mkdir a b c
$P a b
echo r=$?
ls
cp /v7/in/b.txt c/f
$P c
echo r=$?
rm c/f
$P c
echo r=$?
ls
$P nodir
echo r=$?
cp /v7/in/b.txt file
$P file
echo r=$?
$P .
echo r=$?
$P
echo r=$?
mkdir x
cd x
$P ../x
echo r=$?
cd ..
ls
