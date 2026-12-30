: 'Differs from V7: only nroff -- troff and the typesetter are not there, so -t -k -e -ek are gone --,'
: 'no man7/eqnchar, and the output goes through more: the screen has 24 lines.'
: 'Without options the pages set when the disk was built (cat?) are shown: the nroff of MUTOS dies on the'
: 'EM1024 kernel on pages longer than one sheet, and setting takes long.'
cmd=n sec=\? all= opt= cats= nocat=
cd /usr/man
for i
do
	case $i in

	[1-8])
		sec=$i ;;
	-n)
		cmd=n ;;
	-ne | -en)
		cmd=ne ;;

	-w)
		cmd=where ;;
	-*)
		opt="$opt $i" ;;

	*)
		fil=`echo man$sec/$i.*`
		case $fil in
		*\*)
			echo $i not found 1>&2 ;;
		*)
			all="$all $fil"
			c=`echo cat$sec/$i.*`
			case $c in
			*\*)
				nocat=y ;;
			*)
				cats="$cats $c" ;;
			esac ;;
		esac
	esac
done
case $all in
	"")
		exit ;;
esac
case $cmd in

n)
	case "$opt$nocat" in
	"")
		more $cats ;;
	*)
		nroff $opt -man $all | more ;;
	esac ;;
ne)
	neqn $all | nroff $opt -man | more ;;

where)
	echo $all ;;
esac
