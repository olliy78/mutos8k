"""Generate candidate source forms (K3).  Output: DIR/edv.c and DIR/cppv.c (original file + renamed variant functions appended)."""
import re, sys, os, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def func(src, name):
    if name == "yyparse":
        return src[src.index("yyparse() {"):]
    m = re.search(r"^%s\(.*?^}[ \t]*(?:\n|\Z)" % re.escape(name), src, re.S | re.M)
    return m.group(0)


def variant(src, fname, new, subs):
    t = func(src, fname)
    t = t.replace(fname + "(", new + "(", 1)
    for old, rep in subs:
        assert t.count(old) >= 1, (new, old)
        t = t.replace(old, rep, 1)
    return t


ed = open(ROOT + "/userspace/ed/ed.c", encoding="latin-1").read()
ed_cand0 = [
    # id, function, [(old, new)]
    ("xa1", "address", [("n *= 10;\n\t\t\t\tn += c - '0';", "n = n*10 + c - '0';")]),
    ("xa2", "address", [("n *= 10;\n\t\t\t\tn += c - '0';", "n = n*10;\n\t\t\t\tn += c - '0';")]),
    ("xa3", "address", [("n *= 10;\n\t\t\t\tn += c - '0';", "n *= 10;\n\t\t\t\tn = n + c - '0';")]),
    ("xs1", "setall", [("if (dol==zero)", "if (zero==dol)")]),
    ("xs2", "setall", [("addr1 = zero+1;\n\t\taddr2 = dol;\n\t\tif (dol==zero)", "addr1 = zero+1;\n\t\tif ((addr2 = dol)==zero)")]),
    ("xd1", "dosub", [("while (c = *rp++&0377) {", "while ((c = *rp++&0377) != 0) {")]),
    ("xd2", "dosub", [("while (c = *rp++&0377) {", "for (; c = *rp++&0377; ) {")]),
    ("xn1", "substitute", [("nl += zero-ozero;", "nl = nl + (zero-ozero);")]),
    ("xn2", "substitute", [("nl += zero-ozero;", "nl += (zero-ozero);")]),
    ("xm1", "main", [("while (argc > 1 && **argv=='-') {", "for (;;) {\n\t\tif (argc <= 1 || **argv != '-')\n\t\t\tbreak;")]),
    ("xm2", "main", [("while (argc > 1 && **argv=='-') {", "while (argc > 1) {\n\t\tif (**argv != '-')\n\t\t\tbreak;")]),
    ("xm3", "main", [("while (argc > 1 && **argv=='-') {", "if (argc > 1 && **argv=='-') do {"),
                      ("\t\targv++;\n\t\targc--;\n\t}\n\tif(xflag)", "\t\targv++;\n\t\targc--;\n\t} while (argc > 1 && **argv=='-');\n\tif(xflag)")]),
    ("xm4", "main", [("while (argc > 1 && **argv=='-') {", "while (**argv=='-' && argc > 1) {")]),
]
ed_cand = [
    ("xa5", "address", [("switch(c) {", "switch(c+0) {")]),
    ("xa6", "address", [("switch(c) {", "switch((int)c) {")]),
    ("xc1", "compile", [("*ep = ep[-1]+1;", "*ep = 1+ep[-1];")]),
    ("xc2", "compile", [("*ep = ep[-1]+1;", "*ep = (char)(ep[-1]+1);")]),
    ("xc3", "compile", [("*ep = ep[-1]+1;", "*ep = *(ep-1)+1;")]),
    ("xv1", "move", [("delta = zero - ozero;", "delta = (zero - ozero);")]),
]
head = ed[:ed.index("main(argc, argv)")]
body = ed
parts = [body]
for n, f, subs in ed_cand:
    parts.append("\n" + variant(ed, f, n, subs))
open(out + "/edv.c", "w", encoding="latin-1").write("".join(parts))

cp = open(ROOT + "/userspace/cpp/cpp.c", encoding="latin-1").read()
cpp_cand0 = [
    ("ys1", "strdex", [("while (*s) if (*s++==c) return(--s);", "while (*s != '\\0') if (*s++ == c) return(--s);")]),
    ("ys2", "strdex", [("while (*s) if (*s++==c) return(--s);", "while (*s) { if (*s++==c) return(--s); }")]),
    ("ys3", "strdex", [("while (*s) if (*s++==c) return(--s);", "while (*s) if (c==*s++) return(--s);")]),
    ("ys4", "strdex", [("while (*s) if (*s++==c) return(--s);", "for (; *s; ) if (*s++==c) return(--s);")]),
    ("ys5", "strdex", [("while (*s) if (*s++==c) return(--s);", "while (*s) { if (c == *s) return(s); s++; }")]),
    ("ys6", "strdex", [("char *s,c; {", "char *s,c; { register int i;"),
                       ("while (*s) if (*s++==c) return(--s);", "while (i = *s++) if (i==c) return(--s);")]),
    ("yb1", "subst", [("if (0!=(params= *--vp&0xFF)) {", "if ((params= *--vp&0xFF)!=0) {")]),
    ("yb2", "subst", [("if (0!=(params= *--vp&0xFF)) {", "params = *--vp&0xFF;\n\tif (params != 0) {")]),
    ("yb3", "subst", [("if (0!=(params= *--vp&0xFF)) {", "if (params= *--vp&0xFF) {")]),
]
cpp_cand = [
    ("yp1", "main", [("pbeg=buffer+8; pbuf=pbeg+BUFSIZ;", "pbeg=&buffer[8]; pbuf=pbeg+BUFSIZ;")]),
    ("yp2", "main", [("pbeg=buffer+8; pbuf=pbeg+BUFSIZ;", "pbeg=buffer+8; pbuf=BUFSIZ+pbeg;")]),
    ("yp3", "main", [("pbeg=buffer+8; pbuf=pbeg+BUFSIZ;", "pbuf=(pbeg=buffer+8)+BUFSIZ;")]),
]
parts = [cp]
for n, f, subs in cpp_cand:
    parts.append("\n" + variant(cp, f, n, subs))
open(out + "/cppv.c", "w", encoding="latin-1").write("".join(parts))

cy = open(ROOT + "/userspace/cpp/cpy.c", encoding="latin-1").read()
cy_cand = [
    ("yq1", "yyparse", [("yychk[yyact[yyn]] == YYERRCODE", "YYERRCODE == yychk[yyact[yyn]]")]),
    ("yq2", "yyparse", [("yychk[yyact[yyn]] == YYERRCODE", "!(yychk[yyact[yyn]] != YYERRCODE)")]),
    ("yq3", "yyparse", [("yychk[yyact[yyn]] == YYERRCODE", "*(yychk+yyact[yyn]) == YYERRCODE")]),
]
parts = [cy]
for n, f, subs in cy_cand:
    parts.append("\n" + variant(cy, f, n, subs))
open(out + "/cpyv.c", "w", encoding="latin-1").write("".join(parts))
print(len(ed_cand), len(cpp_cand))
