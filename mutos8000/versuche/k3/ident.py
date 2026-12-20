import re


def blocks(p):
    t = open(p, encoding='latin-1').read()
    d = {}
    for m in re.finditer(r'^~~(\w+):\n(.*?)^end ', t, re.S | re.M):
        d[m.group(1)] = m.group(2)
    return d


def nm(s):
    return re.sub(r'\bL\d+\b', 'L', s)


mp = {'xa': 'address', 'xs': 'setall', 'xd': 'dosub', 'xn': 'substitu', 'xm': 'main', 'xc': 'compile', 'xv': 'move',
      'ys': 'strdex', 'yb': 'subst', 'yp': 'main', 'yq': 'yyparse'}
for f in ['snip1ed/edv.s', 'snip2/edv.s', 'snip1/cppv.s', 'snip2/cppv.s', 'snip3/cpyv.s']:
    try:
        b = blocks('/tmp/claude-1000/k3/' + f)
    except FileNotFoundError:
        continue
    for n in sorted(b):
        if re.match(r'^(x[a-z]|y[a-z])\d$', n):
            base = mp[n[:2]]
            print(f.split('/')[0], n, base, 'c1 identical' if nm(b[n]) == nm(b[base]) else 'c1 DIFFERS')
