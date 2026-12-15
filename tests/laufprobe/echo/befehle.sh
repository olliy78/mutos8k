$P
echo r=$?
$P one two   three
$P "a  b" 'c $d' \*
$P -n no newline
$P -n
$P end
$P -x -n
$P '\n\t\101'
$P a b c d e f g h i j k l m n o p q r s t u v w x y z 0 1 2 3 4 5 6 7 8 9
echo r=$?
$P x >/nodir/f
echo r=$?
