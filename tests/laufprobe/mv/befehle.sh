cp /v7/in/a.txt f
$P f g
echo r=$?
ls -l f g
cat g
mkdir d
$P g d
echo r=$?
ls -l d
cp /v7/in/b.txt h
$P h d/g
echo r=$?
cat d/g
$P d e
echo r=$?
ls -l e
$P nofile y
echo r=$?
$P e/g e/g
echo r=$?
cp /v7/in/a.txt k
cp /v7/in/b.txt l
$P k l e
echo r=$?
ls e
$P
echo r=$?
