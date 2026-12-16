/* Plan 64 U4: the value of a relation with double operands is an int (c1 stored it with the float store `fld`, which as rejects) */
int eq(a, b) double a, b; { int i; i = (a == b); return i; }
int lt(a, b) double a, b; { int i; i = (a < b); return i; }
int ne(a, b) double a, b; { int i; i = (a != b); return i; }
int gv;
int ge(a, b) double a, b; { gv = (a >= b); return gv; }
int ci(a, b) double a, b; { char c; c = (a > b); return c; }
