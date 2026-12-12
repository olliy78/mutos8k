echo x >f
echo y >g
$P 7 f
echo r=$?
ls -l f
$P root f g
echo r=$?
ls -l f g
$P nobody f
echo r=$?
$P root nofile
echo r=$?
$P
echo r=$?
ls -l f g
