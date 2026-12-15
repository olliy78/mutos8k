$P
echo r=$?
$P rewind
echo r=$?
$P bogus
echo r=$?
>tape
$P -t tape rewind
echo r=$?
$P -t tape fsf 3
echo r=$?
$P -t tape eof
echo r=$?
$P -t tape o
echo r=$?
$P -t /dev/null bsr 12
echo r=$?
$P -t nofile rew
echo r=$?
$P -t
echo r=$?
ls -l tape
