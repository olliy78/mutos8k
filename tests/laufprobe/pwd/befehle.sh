$P
echo r=$?
mkdir d
mkdir d/e
cd d/e
$P
cd /
$P
echo r=$?
cd /usr/include/sys
$P
cd /v7/in
$P
cd /tmp/w_pwd
mkdir x
cd x
rmdir /tmp/w_pwd/x
$P
echo r=$?
cd /tmp/w_pwd
