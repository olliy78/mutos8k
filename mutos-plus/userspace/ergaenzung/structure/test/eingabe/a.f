      SUBROUTINE SORT(A,N)
      INTEGER A(N),T
      I=1
10    IF (I.GE.N) GOTO 40
      J=I+1
20    IF (J.GT.N) GOTO 30
      IF (A(I).LE.A(J)) GOTO 25
      T=A(I)
      A(I)=A(J)
      A(J)=T
25    J=J+1
      GOTO 20
30    I=I+1
      GOTO 10
40    CONTINUE
      WRITE(6,100) (A(K),K=1,N)
100   FORMAT(5HSORT ,10I5)
      DO 50 K=1,N
      IF (A(K).EQ.0) A(K)=1
50    CONTINUE
      GOTO (60,70,80),N
60    RETURN
70    STOP
80    CONTINUE
      END
