/etc/umount /dev/rk1
$P
echo r=$?
ls /usr
$P /dev/rk1 /usr
echo r=$?
ls /usr
$P
$P /dev/rk1 /usr
echo r=$?
$P /dev/nodev /mnt
echo r=$?
$P /dev/rk1 /nodir
echo r=$?
$P /dev/rk1
echo r=$?
/etc/umount /dev/rk1
$P /dev/rk1 /usr -r
echo r=$?
$P
ls /usr
cp /v7/in/b.txt /usr/b
echo cp=$?
/etc/umount /dev/rk1
/etc/mount /dev/rk1 /usr
ls /usr
