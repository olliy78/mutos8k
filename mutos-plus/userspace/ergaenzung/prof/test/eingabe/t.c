int buf[600];
extern etext();
idle() { return(1); }
busy(n) { int i, s; s = 0; for (i = 0; i < n; i++) s += i; return(s); }
main() {
	int i;
	monitor(2, etext, buf, 600, 10);
	for (i = 0; i < 400; i++) { busy(1000); idle(); }
	monitor(0);
	printf("run\n");
}
