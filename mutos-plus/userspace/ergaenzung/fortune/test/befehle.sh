mkdir /usr/games
mkdir /usr/games/lib
cat <<'M'
--- one fortune
M
cat one >/usr/games/lib/fortunes
fortune
echo rc=$?
cat <<'M'
--- one of three lines
M
cat three >/usr/games/lib/fortunes
case "`fortune`" in
red|green|blue) echo ok;;
*) echo bad;;
esac
cat <<'M'
--- no file
M
rm /usr/games/lib/fortunes
fortune
echo rc=$?
