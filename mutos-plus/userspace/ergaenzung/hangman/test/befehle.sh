cat <<'M'
--- one word: win, then lose
M
hangman dict <in
echo rc=$?
cat <<'M'
--- no dictionary
M
hangman nofile
echo rc=$?
