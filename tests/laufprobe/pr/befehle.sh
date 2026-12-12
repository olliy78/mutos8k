$P /v7/in/a.txt
echo r=$?
$P -l20 /v7/in/long.txt
echo r=$?
$P -t /v7/in/a.txt
$P -t -2 /v7/in/long.txt
$P -t -3 -w60 /v7/in/long.txt
$P -h HEADER -l20 /v7/in/b.txt
$P -l20 +2 /v7/in/long.txt
$P -t -m /v7/in/a.txt /v7/in/b.txt
$P -t -s: -2 /v7/in/b.txt
cat /v7/in/b.txt | $P -t
$P nofile
echo r=$?
