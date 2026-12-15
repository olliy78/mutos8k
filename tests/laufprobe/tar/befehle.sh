cp /v7/h/pwd /bin/pwd
cd /v7/in
$P cf /tmp/w_tar/t.tar a.txt b.txt
echo r=$?
cd /tmp/w_tar
$P tf t.tar
$P tvf t.tar
mkdir out
cd out
$P xf ../t.tar
echo r=$?
cmp a.txt /v7/in/a.txt
cmp b.txt /v7/in/b.txt
ls -l
$P xvf ../t.tar b.txt
cd ..
mkdir src src/sub
cp /v7/in/long.txt src/long
cp /v7/in/echo src/sub/prog
ln src/long src/again
$P cvf d.tar src
echo r=$?
$P tf d.tar
mkdir out2
cd out2
$P xf ../d.tar
echo r=$?
cmp src/long ../src/long
cmp src/sub/prog /v7/in/echo
ls -l src src/sub
cd ..
$P rvf t.tar src/long
$P tf t.tar
$P cbf 2 b.tar src
echo r=$?
$P tf b.tar
$P cf - src/long >s.tar
$P tf - <s.tar
echo y >ja
$P xwf ../w_tar/t.tar a.txt <ja
$P cf x.tar nofile
echo r=$?
$P tf nofile.tar
echo r=$?
$P tf /v7/in/long.txt
echo r=$?
$P zf t.tar
echo r=$?
$P
echo r=$?
rm /bin/pwd
