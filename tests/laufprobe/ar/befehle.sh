cp /v7/in/a.txt one
cp /v7/in/b.txt two
$P r x.a /v7/in/a.txt /v7/in/b.txt
echo r=$?
$P t x.a
$P tv x.a
$P p x.a b.txt
$P r x.a one two
$P t x.a
$P d x.a a.txt
echo r=$?
$P t x.a
$P q x.a one
$P t x.a
$P m x.a two
$P t x.a
mkdir o
cd o
$P x ../x.a
echo r=$?
ls
cat one two
cd ..
$P rv x.a one
echo r=$?
$P cr y.a /usr/lib/crt0.o
od -c y.a
$P x x.a zz
echo r=$?
$P t nofile.a
echo r=$?
$P t /v7/in/a.txt
echo r=$?
$P
echo r=$?
