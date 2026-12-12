cp /v7/in/a.txt f
$P f g
echo r=$?
ls -l f g
cmp f g
echo cmp=$?
mkdir d
$P f d
echo r=$?
ls -l d
$P f g
echo r=$?
$P nofile x
echo r=$?
$P d dlink
echo r=$?
$P
echo r=$?
rm f
cat g
ls -l g d/f
