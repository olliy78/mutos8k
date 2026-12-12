while :; do :; done &
$P $!
echo r=$?
/v7/h/kill -9 $! >/dev/null 2>&1
wait
echo wait=$?
while :; do :; done &
$P -9 $!
echo r=$?
/v7/h/kill -9 $! >/dev/null 2>&1
wait
echo wait=$?
$P 9999
echo r=$?
$P
echo r=$?
$P abc
echo r=$?
