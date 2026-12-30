{ city[$3] += $2; seen[$3]++ }
END {
	for (k in city) total += city[k]
	for (k in seen) cnt++
	print city["berlin"], city["dresden"], city["erfurt"], seen["berlin"], total, cnt
}
