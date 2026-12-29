mkdir /usr/games
mkdir /usr/dict
cat dict >/usr/dict/words
cat /v7/bin/words1 >/usr/games/words1
chmod 755 /usr/games/words1
cat <<'M'
--- letters eat
M
sh /v7/lib/words eat
cat <<'M'
--- letters ttae
M
sh /v7/lib/words ttae
cat <<'M'
--- letters tee
M
sh /v7/lib/words tee
cat <<'M'
--- the sed program of words1
M
/usr/games/words1 abba
cat <<'M'
--- usage
M
/usr/games/words1
echo rc=$?
