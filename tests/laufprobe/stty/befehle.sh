$P >/dev/tty
echo r=$?
$P 1200 >/dev/tty
$P >/dev/tty
$P erase '^X' kill '^U' -echo >/dev/tty
$P >/dev/tty
$P raw cbreak LCASE even odd >/dev/tty
$P >/dev/tty
$P -raw -cbreak -LCASE -even -odd nl1 cr2 tab1 ff1 width 100 length 30 >/dev/tty
$P >/dev/tty
$P ek -tabs -crmod -scope indctl tandem >/dev/tty
$P >/dev/tty
for t in dac ban tek sat
do $P $t >/dev/tty
$P >/dev/tty
done
for t in tty33 tty37 vt05 tn300 ti700 gspeed
do $P $t >/dev/tty
$P >/dev/tty
done
$P nl 3 cr 4 ht 2 vt 1 tabs erase '#' kill @ >/dev/tty
$P >/dev/tty
$P bs0 tab2 bogus >/dev/tty
echo r=$?
/v7/h/stty 0 ek -raw -cbreak -LCASE -even -odd -tandem -indctl scope crmod echo nl 0 cr 0 ht 0 vt 0 -tabs width 80 length 23 >/dev/tty
$P >/dev/tty
