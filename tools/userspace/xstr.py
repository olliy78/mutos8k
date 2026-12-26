"""Move the message strings of a program into a file (plan 68 M5, the idea of BSD mkstr/xstr).

transform() replaces a string literal that is the FIRST argument of one of the given functions by `xs(OFFSET)` and collects
the strings, each with its NUL byte, in one blob.  The program reads them from that file at run time (xs.c of the program).
The checked-in sources stay as they are: the transformation happens when the files are given to the guest (ovbau.py).
Only calls outside preprocessor lines are touched; a literal followed by anything but `,` or `)` stays.
"""
import re

TOKEN = re.compile(r'/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\])*\'|^[ \t]*#(?:[^\n\\]|\\.|\\\n)*|[A-Za-z_]\w*|\s+|.',
                   re.S | re.M)
ESC = {"n": "\n", "t": "\t", "b": "\b", "r": "\r", "f": "\f"}


def cstring(lit):
    """The bytes of a C string literal, as the K&R compiler reads it."""
    def one(m):
        e = m.group(1)
        if e[0] in "01234567":
            return chr(int(e, 8) & 0xFF)
        return "" if e == "\n" else ESC.get(e, e)
    return re.sub(r"\\([0-7]{1,3}|.|\n)", one, lit[1:-1], flags=re.S).encode("latin-1")


def transform(quellen, funktionen):
    """quellen: {name: text} of the .c files.  -> ({name: new text}, blob, longest string + NUL)"""
    blob, ort, laengste, neu = bytearray(), {}, 1, {}
    for name in sorted(quellen):
        toks = TOKEN.findall(quellen[name])
        sig = [i for i, t in enumerate(toks) if not (t.isspace() or t.startswith("/*"))]
        geaendert = False
        for k in range(len(sig) - 3):
            f, auf, lit, nach = (toks[sig[k + j]] for j in range(4))
            if f not in funktionen or auf != "(" or not lit.startswith('"') or nach not in (",", ")"):
                continue
            s = cstring(lit) + b"\0"
            if s not in ort:
                ort[s] = len(blob)
                blob += s
                laengste = max(laengste, len(s))
            toks[sig[k + 2]] = "xs(%d)" % ort[s]
            geaendert = True
        neu[name] = ("char *xs();\n" if geaendert else "") + "".join(toks)
    assert len(blob) < 32768, "offsets are int"
    return neu, bytes(blob), laengste
