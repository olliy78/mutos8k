cat <<'M'
--- instructions
M
fish <in1 >o1
sed '/Good Luck!/q' o1
cat <<'M'
--- an empty line shows the count; unknown input
M
sed -n '/cards in my hand/p;/what?/p' o1
cat <<'M'
--- a whole game: the books add up to 13
M
fish <game >o2
echo rc=$?
set `sed -n 's/^I have \([0-9]*\), you have \([0-9]*\)$/\1 \2/p' o2`
expr $1 + $2
sed -n '/win!!!$/p' o2 | sed 's/^I /WIN /;s/^You /WIN /'
