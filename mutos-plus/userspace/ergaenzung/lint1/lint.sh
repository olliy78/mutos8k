: Differs from V7: cpp is /usr/lib/cpp on MUTOS
: Differs from V7: sort is in /v7/bin
: 'Differs from V7: the passes, E811 programs, are in /m1/lib (EM1024 supplement)'
L=/m1/lib/lint T=/usr/tmp/lint.$$ PATH=/bin:/usr/bin:/v7/bin O="-C -Dlint" X= P=unix
LL=/usr/lib
trap "rm -f $T; exit" 1 2 15
for A in $*
do
	case $A in
	-*n*)	P= ;;
	-*p*)	P=port ;;
	esac
	case $A in
	-l*)	(/usr/lib/cpp $O $LL/llib$A | ${L}1 -v$X-L$A >>$T)2>&1 ;;
	-[IDOU]*)	O="$O $A" ;;
	-X)	LL=/usr/scj/lint L=/usr/scj/lint/lpass ;;
	-*)	X="$X$A" ;;
	*)	(/usr/lib/cpp $O $A | ${L}1 $X-L$A >>$T)2>&1
	esac
	done
case $P in
	unix)	(/usr/lib/cpp $O $LL/llib-lc | ${L}1 -v$X-L-lc >>$T)2>&1 ;;
	port)	(/usr/lib/cpp $O $LL/llib-port | ${L}1 -v$X-L-lc >>$T)2>&1 ;;
	esac
sort -u $T | ${L}2 $X
rm -f $T
