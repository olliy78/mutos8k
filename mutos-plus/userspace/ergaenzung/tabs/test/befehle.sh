cat <<'M'
--- tabs without type: stdin is no terminal (gtty fails), nothing is written
M
tabs | od -c
for t in 37 300 450 tn300 hp
do
cat <<M
--- tabs $t
M
tabs $t </dev/null | od -c
done
cat <<'M'
--- tabs -n 300 (no margin)
M
tabs -n 300 | od -c
