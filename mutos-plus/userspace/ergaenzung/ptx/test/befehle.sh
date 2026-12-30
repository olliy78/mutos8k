cp /v7/bin/sort /bin/sort
cat <<'M'
--- ignore file: the, a
M
ptx -i ign in
cat <<'M'
--- only file: fox, lazy; output file
M
ptx -o only in out
cat out
cat <<'M'
--- -f folds case in the sort
M
ptx -f -i ign fold
cat <<'M'
--- without -f capitals first
M
ptx -i ign fold
cat <<'M'
--- -r: the first word is a reference
M
ptx -r -i ign ref
cat <<'M'
--- default ignore file /usr/lib/eign (contains the, a, of)
M
cp /v7/lib/eign /usr/lib/eign
ptx eig
cat <<'M'
--- -w 20: every field at most 9 characters, truncation marked with /
M
ptx -w 20 -i ign long >w
sed -n '$=' w
sed -n '/"[^"][^"][^"][^"][^"][^"][^"][^"][^"][^"]/p' w
sed -n '/[/]/p' w | sed -n '$='
cat <<'M'
--- error: no data file
M
ptx -i ign nofile
echo rc=$?
