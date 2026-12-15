cp /v7/in/a.txt one
cp /v7/in/a.txt two
$P one two
echo r=$?
$P /v7/in/a.txt /v7/in/b.txt
echo r=$?
$P -l /v7/in/b.txt /v7/in/a.txt
echo r=$?
$P -s /v7/in/a.txt /v7/in/b.txt
echo r=$?
$P -s one two
echo r=$?
$P /v7/in/echo /v7/in/wcbin
echo r=$?
cat /v7/in/a.txt /v7/in/b.txt >long
$P /v7/in/a.txt long
echo r=$?
$P - /v7/in/a.txt </v7/in/a.txt
echo r=$?
$P one nofile
echo r=$?
$P one
echo r=$?
