echo hello >f
$P 755 f
echo r=$?
ls -l f
$P 0 f
echo r=$?
ls -l f
$P 4711 f
ls -l f
$P 644 f
$P u+x f
echo r=$?
ls -l f
$P go-r f
ls -l f
$P a=rw f
ls -l f
echo x >g
$P 600 f g
ls -l f g
$P 644 nofile
echo r=$?
$P zzz f
echo r=$?
ls -l f
$P
echo r=$?
