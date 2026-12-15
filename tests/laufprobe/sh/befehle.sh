cat >s1 <<\!
echo args $# first $1 all $*
for i in a b c
do echo -n $i
done
echo
for i
do echo arg $i
done
case $1 in
x*) echo starts-x;;
y|z) echo yz;;
*) echo other;;
esac
set p q r
echo $3$2$1
shift
echo $*
n=""
while case $n in xxx) cmp -s /v7/in/a.txt /v7/in/b.txt;; *) :;; esac
do n=x$n
done
echo $n
if :; then echo T; else echo F; fi
if cmp -s /v7/in/a.txt /v7/in/b.txt; then echo T; else echo F; fi
V=val W=${U-def}
echo $V $W ${V+set} ${U+set}
echo "q `echo back  quoted` $V" '$V' \$V
(cd /; echo u*); echo *.* s?
read a b c
echo "$c|$b|$a"
export V
$P -c 'echo sub $V'
cmp -s /v7/in/a.txt /v7/in/b.txt || echo or
: && echo and
exit 7
!
echo one two three four five | $P s1 x1 y2
echo r=$?
$P s1 y <s1 >s1.out
echo r=$?
cat s1.out
$P -c 'echo a | cat | cat >p; cat p; cat <<X
here $HOME
X
echo >>p more; cat p'
$P -c 'echo *.out s?'
$P -c 'set -e; cmp -s /v7/in/a.txt /v7/in/b.txt; echo not reached'
echo r=$?
$P -c 'nosuchcmd'
echo r=$?
$P -c 'cat </nofile'
echo r=$?
$P -c 'echo (' 
echo r=$?
$P -c 'trap "echo trapped" 0; echo body'
$P -c 'set -x; echo traced'
$P nofile
echo r=$?
