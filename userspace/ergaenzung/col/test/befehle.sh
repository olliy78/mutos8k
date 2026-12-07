cat <<'M'
--- reverse line feeds (ESC 7) are resolved, od -c of the result
M
col </tmp/rlf | od -c
cat <<'M'
--- -b: backspaces, last character wins
M
col -b </tmp/bs | od -c
