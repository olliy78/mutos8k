cat <<'M'
--- addition, a wrong answer is asked again
M
arith + 0 <i1 >o
echo rc=$?
echo >>o
cat o
cat <<'M'
--- subtraction
M
arith - 0 <i2 >o
echo rc=$?
echo >>o
cat o
cat <<'M'
--- multiplication
M
arith x 0 <i3 >o
echo rc=$?
echo >>o
cat o
cat <<'M'
--- score after 20 problems
M
arith + 0 <i4 >o
echo rc=$?
echo >>o
sed 's/^Total time .*/TIME/' o
cat <<'M'
--- range too large
M
arith 100
echo rc=$?
