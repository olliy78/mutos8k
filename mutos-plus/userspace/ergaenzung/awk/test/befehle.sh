cd /tmp
echo == basics
awk -f basics.awk people
echo == arrays
awk -f arrays.awk people
echo == funcs
awk -f funcs.awk people
echo == printf
awk -f printf.awk; cat out
echo == regex
awk -f regex.awk people
echo == range
awk -f range.awk range
echo == flow
awk -f flow.awk
echo == cmp
awk -f cmp.awk
echo == sep
awk -f sep.awk colon
echo == args
awk -F: '{ print NF, $3 }' colon
awk '{ print FILENAME, $0 }' colon range
awk '{ print tag, $1 }' tag=t1 colon
echo == next
awk -f next.awk people
echo status $?
echo == getline
awk -f getl.awk people
echo == io
awk -f io.awk | cat; cat f1
echo == errors
awk 'BEGIN {' 2>/dev/null
echo status $?
awk '{ print }' nofile 2>/dev/null
echo status $?
awk -f nofile 2>/dev/null
echo status $?
