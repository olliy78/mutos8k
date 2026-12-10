import re, difflib, sys
fa, fb, out = sys.argv[1:4]
a = open(fa, encoding='latin-1').read().split('\n')
b = open(fb, encoding='latin-1').read().split('\n')


def fn(L, i):
    for j in range(i, -1, -1):
        if L[j].startswith('~~'):
            return L[j]
    return '?'


sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
n = 0
o = open(out, 'w')
for t, i1, i2, j1, j2 in sm.get_opcodes():
    if t == 'equal':
        continue
    n += 1
    print('#%d %s (line %d)' % (n, fn(a, i1), i1), file=o)
    for l in a[max(0, i1 - 5):i1]:
        print('     ', l.strip(), file=o)
    for l in a[i1:i2]:
        print('   -', l.strip(), file=o)
    for l in b[j1:j2]:
        print('   +', l.strip(), file=o)
    for l in a[i2:i2 + 3]:
        print('     ', l.strip(), file=o)
