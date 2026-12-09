/* Host shell for c2 (see tools/userspace/hostc2.py): freestanding i386 Linux runtime for the reconstructed K&R c2.
 * Only what c20.c/c21.c (+ c22..c27) use: stdio subset, sbrk, _exit, read/write/open/creat.
 * int and pointers are both 32 bit here, as the sources need (they cast pointers to int); the guest has 16-bit int. */
typedef unsigned int size_t;

static int sys3(int n, int a, int b, int c)
{
	int r;
	__asm__ volatile ("int $0x80" : "=a"(r) : "0"(n), "b"(a), "c"(b), "d"(c) : "memory");
	return r;
}

int read(int fd, char *b, int n) { return sys3(3, fd, (int)b, n); }
int write(int fd, char *b, int n) { return sys3(4, fd, (int)b, n); }
int open(char *p, int m) { return sys3(5, (int)p, m, 0); }
int creat(char *p, int m) { return sys3(5, (int)p, 01 | 0100 | 01000, m); }	/* O_WRONLY|O_CREAT|O_TRUNC */
void _exit(int s) { for (;;) sys3(1, s, 0, 0); }

void *memcpy(void *d, const void *s, size_t n)
{
	char *a = d; const char *b = s;
	while (n--) *a++ = *b++;
	return d;
}
char *strcpy(char *d, const char *s) { char *r = d; while ((*d++ = *s++)); return r; }
size_t strlen(const char *s) { const char *p = s; while (*p) p++; return p - s; }
int strcmp(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return (unsigned char)*a - (unsigned char)*b; }
void *memset(void *d, int c, size_t n)
{
	char *a = d;
	while (n--) *a++ = c;
	return d;
}

/* the heap: zero-filled (as the guest's fresh pages), contiguous like sbrk(2) */
#define ARENA (64 * 1024 * 1024)
static char arena[ARENA] __attribute__((aligned(16)));
static int brk_;
char *sbrk(int n)
{
	char *p = arena + brk_;
	if (brk_ + n > ARENA) return (char *)-1;
	brk_ += n;
	return p;
}

/* buffered stdin/stdout, unbuffered stderr */
char hostnull[64];
static char ib[4096], ob[4096];
static int in_, ip_, on_, ifd, ofd = 1;
static void flush_(void) { if (on_ > 0) write(ofd, ob, on_); on_ = 0; }
int putchar(int c) { if (on_ >= (int)sizeof ob) flush_(); ob[on_++] = c; return c; }
int getchar(void)
{
	if (ip_ >= in_) {
		ip_ = 0;
		if ((in_ = read(ifd, ib, sizeof ib)) <= 0) { in_ = 0; return -1; }
	}
	return ib[ip_++] & 0377;
}
int freopen(char *name, char *mode, int fp)
{
	int fd;
	if (fp == 0) fd = ifd = open(name, 0);
	else fd = ofd = creat(name, 0666);
	return fd >= 0;
}
void abort(void) { exit(134); }
int exit(int s) { flush_(); _exit(s); return 0; }

/* formats %d %s %x %% with at most one argument (what c2 uses) */
static void out(int fp, char **to, int c)
{
	if (fp == 0) *(*to)++ = c;
	else if (fp == 1) putchar(c);
	else { char ch = c; write(fp, &ch, 1); }
}
static void fm(int fp, char *to, char *f, int a)
{
	int c, n, k;
	char *s, t[16];
	while ((c = *f++)) {
		s = 0;
		if (c == '%' && *f) {
			c = *f++;
			if (c == 's') s = (char *)a;
			else if (c == 'd' || c == 'x') {
				unsigned u;
				n = a; k = c == 'd' ? 10 : 16;
				if (c == 'd' && n < 0) { out(fp, &to, '-'); u = -n; } else u = n;
				s = t + 15; *s = 0;
				do { *--s = "0123456789ABCDEF"[u % k]; u /= k; } while (u);
			}
		}
		if (s == 0) out(fp, &to, c);
		else while (*s) out(fp, &to, *s++);
	}
	if (fp == 0) *to = 0;
}
int fprintf(int fp, char *f, int a) { fm(fp, 0, f, a); return 0; }
int printf(char *f, int a) { fm(1, 0, f, a); return 0; }
int sprintf(char *b, char *f, int a) { fm(0, b, f, a); return 0; }

extern int main(int, char **);
void __attribute__((used)) cstart(int *sp)
{
	exit(main(sp[0], (char **)(sp + 1)));
}
__asm__(".globl _start\n_start:\n\tmov %esp,%eax\n\tand $-16,%esp\n\tsub $12,%esp\n\tpush %eax\n\tcall cstart\n");
