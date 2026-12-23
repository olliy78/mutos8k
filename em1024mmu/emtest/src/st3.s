! st3.s - EMTEST step program 3: Bytezugriffe
! Loaded at cell 0 of segment 0.  Every bus cycle is listed in build.py (SPEC) and
! shown by EMTEST in step mode; keep both in step (build.py checks the lengths).
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  LD R1,#%A55A
  LDB <<0>>%2000,RH1
  LDB <<0>>%2001,RL1
  LD R2,<<0>>%2000
  LDB RL3,<<0>>%2000
  LDB RL3,<<0>>%2001
  MBIT
  JR MI,START
  MSET
DONE:
  JR DONE
  END
