cp /etc/passwd save
ln /dev/tty /dev/tty.sav
rm /dev/tty
$P nobody
echo r=$?
echo "" >/dev/tty
$P root
echo r=$?
cmp save /etc/passwd
echo cmp=$?
echo Abc12xyz >/dev/tty
$P root
echo r=$?
cat /etc/passwd
echo '/v7/h/echo logged-in' >cmds
/bin/login root <cmds
echo r=$?
echo wrong1x >/dev/tty
/bin/login root <cmds
echo r=$?
cp save /etc/passwd
echo ab >/dev/tty
$P root
echo r=$?
cat /etc/passwd
cp save /etc/passwd
echo 12 >/dev/tty
$P
echo r=$?
>/etc/ptmp
echo longenough >/dev/tty
$P root
echo r=$?
rm /etc/ptmp
cp save /etc/passwd
rm /dev/tty
ln /dev/tty.sav /dev/tty
rm /dev/tty.sav
$P nobody
