$P -T1152 /v7/in/b.txt
echo r=$?
/etc/umount /dev/rk1
mkdir /usr/lib /usr/lib/term /usr/lib/tmac
cp /v7/in/tab1152 /usr/lib/term/tab1152
for m in s scover sdisp silrefs skeep
do cp /v7/in/tmac.$m /usr/lib/tmac/tmac.$m
done
$P -T1152 /v7/in/nr.txt >f
echo r=$?
od -c f
$P -T1152 -ms /v7/in/ms.txt >g
echo r=$?
od -c g
$P -T1152 -i </v7/in/b.txt
$P -T1152 nofile
echo r=$?
$P -Tnone /v7/in/b.txt
echo r=$?
$P -Z /v7/in/b.txt
echo r=$?
rm /usr/lib/term/tab1152
for m in s scover sdisp silrefs skeep
do rm /usr/lib/tmac/tmac.$m
done
rmdir /usr/lib/term /usr/lib/tmac /usr/lib
/etc/mount /dev/rk1 /usr
