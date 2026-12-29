cat <<'M'
--- conversions, conformability, unknown unit, end of input
M
units /v7/lib/units <in | sed 's/^[0-9].* units; .*bytes$/(counts)/'
cat <<'M'
--- no table
M
units nofile
echo rc=$?
