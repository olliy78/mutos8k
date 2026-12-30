cat <<'M'
--- first board, illegal moves, skipped move
M
backgam <in1 | sed 's/your roll is [1-6],  [1-6]$/ROLL/;s/roll is [1-6],  [1-6]/ROLL/' | sed '/red.s move skipped/q'
cat <<'M'
--- instructions, end of input
M
backgam <in2 >o2
echo rc=$?
sed '/Choose the level/q' o2
