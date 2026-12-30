define N 10
# comment line
subroutine s(a, b)
integer a(N), i
for (i = 1; i <= N; i = i + 1) {
	if (a(i) > 0 & a(i) != 5)
		b = b + 1
	else if (a(i) == 0 | a(i) < -1) next
	else break
}
while (b >= 3)
	b = b - 1
repeat {
	i = i - 1
} until (i == 0)
do j = 1, 5
	a(j) = j
switch (b) {
	case 1: a(1) = 2
	case 2, 3: a(2) = 3
	default: b = 0
}
x = "string"
return
end
