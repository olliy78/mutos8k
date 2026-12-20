cat <<'M'
--- unbalanced .EQ/.EN and delimiters
M
checkeq /tmp/e1
cat <<'M'
--- ok file
M
checkeq /tmp/e2
