! st4.s - EMTEST step program 4: E/A: A33, A35, Status-8, Mapperregister
! Loaded at cell 0 of segment 0.  Every bus cycle is listed in build.py (SPEC) and
! shown by EMTEST in step mode; keep both in step (build.py checks the lengths).
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  LD R1,#%A505
  OUT %0080,R1
  IN R2,%0080
  CLR R3
  SOUT %0000,R3
  LD <<0>>%2000,R2
  MBIT
  JR MI,START
  MSET
DONE:
  JR DONE
  END
