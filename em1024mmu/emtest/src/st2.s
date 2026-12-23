! st2.s - EMTEST step program 2: Adressleitungen
! Loaded at cell 0 of segment 0.  Every bus cycle is listed in build.py (SPEC) and
! shown by EMTEST in step mode; keep both in step (build.py checks the lengths).
  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  LD R1,#%5555
  LD <<0>>%5554,R1
  LD R2,#%AAAA
  LD <<0>>%AAAA,R2
  LD R3,<<0>>%5554
  LD R4,<<0>>%AAAA
  LD <<0>>%FFFE,R1
  LD R3,<<0>>%FFFE
  MBIT
  JR MI,START
  MSET
DONE:
  JR DONE
  END
