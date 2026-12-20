import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))   # plan 66: was a fixed path to the plus worktree
sys.path[:0] = [os.path.join(ROOT, "tools", "kernel"), os.path.join(ROOT, "tools", "userspace")]
import gast_as
# three probes: integer printf only; %f of a double constant (no arithmetic); arithmetic on doubles
q = {
 "pi.c": 'main(){printf("int %d\\n", 42);}\n',
 "pf.c": 'double d = 1.5;\nmain(){printf("start\\n");printf("f=%f\\n", d);printf("end\\n");}\n',
 "pa.c": 'main(){double a; int i; i = 3; printf("start\\n"); a = i; a = a * 2.5; i = a; printf("i=%d\\n", i);}\n',
}
bef = []
for n in ("pi", "pf", "pa"):
    bef.append("cd /tmp;cc -s -o %s /mnt/%s.c >/tmp/%s.err 2>&1;ls -l %s >>/tmp/%s.err;cd /mnt" % (n, n, n, n, n))
    bef.append("cd /tmp;/tmp/%s >/tmp/%s.out 2>&1;echo r=$? >>/tmp/%s.out;cd /mnt" % (n, n, n))
r = gast_as.gast_befehle(sys.argv[1], q, bef, [f"{n}.{e}" for n in ("pi","pf","pa") for e in ("err","out")], frist=6_000_000_000)
for k in sorted(r):
    print("==", k); print((r[k] or b"").decode("latin-1").replace("\r", ""))
