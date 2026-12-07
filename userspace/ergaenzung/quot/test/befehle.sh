cat <<'M'
--- blocks per owner on the usr disk (raw)
M
quot /dev/rrk1
cat <<'M'
--- -n with ncheck-like input not used; -c: file size histogram, first lines
M
quot -c /dev/rrk1 | sed -n 1,5p
