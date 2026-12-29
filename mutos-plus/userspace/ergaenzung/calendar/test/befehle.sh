cat <<'M'
--- Thursday 5 March 1987: today and tomorrow
M
date 8703051200 >/dev/null
calendar
cat <<'M'
--- Friday: up to Monday
M
date 8703061200 >/dev/null
calendar
cat <<'M'
--- Saturday: up to Monday
M
date 8703071200 >/dev/null
calendar
cat <<'M'
--- Sunday: today and tomorrow
M
date 8703081200 >/dev/null
calendar
cat <<'M'
--- end of the month
M
date 8703311200 >/dev/null
calendar
mkdir /usr/lib >/dev/null 2>&1
cp /v7/bin/calendar /usr/lib/calendar
date 8703061200 >/dev/null
cat <<'M'
--- the command: calendar file in the current directory
M
sh /v7/lib/calendar.sh
