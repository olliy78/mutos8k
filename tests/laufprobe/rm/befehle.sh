cp /v7/h/rmdir /bin/rmdir
cp /v7/in/a.txt one
cp /v7/in/a.txt two
cp /v7/in/a.txt three
cp /v7/in/a.txt ro
chmod 444 ro
$P one two
echo r=$?
ls
$P nofile
echo r=$?
$P -f nofile
echo r=$?
mkdir d d/e
cp /v7/in/a.txt d/e/x
cp /v7/in/a.txt d/y
$P d
echo r=$?
$P -r d
echo r=$?
ls
echo y >ja
echo n >nein
$P -i three <nein
echo r=$?
ls three
$P -i three <ja
echo r=$?
ls
$P ro </dev/null
echo r=$?
ls
$P
echo r=$?
$P -z x
echo r=$?
mkdir dd
$P -rf dd ..
echo r=$?
ls
rm /bin/rmdir
