$P /dev/rk1
echo r=$?
ls /usr
/etc/mount
$P /dev/rk1
echo r=$?
$P /dev/nodev
echo r=$?
$P
echo r=$?
/etc/mount /dev/rk1 /usr
cd /usr
$P /dev/rk1
echo r=$?
cd /tmp/w_umount
$P /usr
echo r=$?
/etc/mount
ls /usr
