# Plan 69: Jobsteuerung (`Strg-Z`, `fg`, `bg`)

**Stand 2026-12-25: Entwurf, eingeplant nach Plan 68 (Projektinhaber 2026-12-25).  Nichts umgesetzt.**  Gilt nur fuer `mutos-plus`.
Aussagen sind *gelesen* (Fundstelle), *abgeleitet* oder *Annahme*.  Vorlage: 2.11BSD (`sys/kern_sig.c`, `kern_exit.c`, `kern_prot.c`, `tty.c`; vor Beginn zu lesen).

## 1. Ziel

`csh` (Plan 68 M5) haelt mit `Strg-Z` einen Vordergrundjob an und setzt ihn mit `fg` oder `bg` fort; `vi` laesst sich anhalten und stellt dabei das Terminal zurueck.
Programme und Shells ohne Jobsteuerung (`sh`) verhalten sich wie bisher.

## 2. Was da ist, was fehlt

| | Bestand (*gelesen*) | fehlt |
|---|---|---|
| Signale | `NSIG` 17, 15 von 16 Nummern belegt; `p_sig` ist **ein** Wort, `u_signal[17]` liegt mitten in `struct user` | `SIGSTOP`, `SIGTSTP`, `SIGCONT`, `SIGTTIN`, `SIGTTOU`, `SIGCHLD`; zweites Wort bzw. `long` in `proc`, groessere Tabelle in `user` |
| Anhalten | `SSTOP` und `stop()` (`sig.c`), nur fuer `ptrace`; verwaiste Prozesse enden dort | Anhalten ohne `STRC`, Fortsetzen durch `SIGCONT`, Vaterprozess benachrichtigen |
| `wait` | `wait()` meldet `SSTOP`-Kinder nur fuer `ptrace` | `wait3` mit `WNOHANG` und `WUNTRACED` |
| Prozessgruppen | `p_pgrp`, `t_pgrp`, `signal(pgrp, sig)`; Gruppe entsteht beim ersten Oeffnen des Terminals (`tty2.c`) | `setpgrp` (Systemaufruf 39 ist reserviert und leer), `killpg` |
| Terminal | `ttyinput` erkennt `t_intrc` und `t_quitc` | `t_suspc`, `TIOCSPGRP`/`TIOCGPGRP`, `SIGTTIN` beim Lesen aus dem Hintergrund, `SIGTTOU` wahlweise |
| Signalbehandlung | V7: die Behandlung wird vor dem Aufruf zurueckgesetzt, Sperren geht nicht | `sigblock`/`sigsetmask`/`sigpause`; ohne sie verpasst die Shell Ereignisse zwischen Pruefen und Warten |

## 3. Entwurfsregeln

* **Alte Programme bleiben gueltig:** Nummern 1..15, Systemaufrufe und das V7-Verhalten von `signal()` bleiben.  Neues Verhalten nur ueber neue Aufrufe.
* Die neuen Signale stehen im Grundzustand auf Ignorieren (`SIGCHLD`, `SIGCONT`) bzw. Anhalten.  Angehalten wird nur, wer in einer Gruppe laeuft, die eine Shell mit Jobsteuerung angelegt hat;
  unter `sh` bleibt `Strg-Z` ein gewoehnliches Zeichen (*Vorschlag:* `t_suspc` ist beim Oeffnen aus, `csh` schaltet es ein).
* **`struct user`:** die zusaetzlichen Eintraege hinter die vorhandenen Felder legen, damit die Versaetze fuer `ps`, `adb` und `low.s` bleiben (*Vorschlag*, Platz in `u_fparea` pruefen).
* Overlay-Programme (Plan 68 M4): die Overlaynummer je Signalebene muss auch bei gesperrten und nachgeholten Signalen stimmen.
* Angehaltene Prozesse duerfen ausgelagert werden; `sched` waehlt `SSTOP` schon heute bevorzugt (`slp.c`).

## 4. Arbeitspakete

| AP | Inhalt | Abnahme |
|---|---|---|
| **J0** | 2.11BSD-Quellen lesen, Schnittstelle festlegen; Liste der Anforderungen aus `csh` und `ex` (`JOBCTL`-Zweig, Bericht Plan 68 M5); Tastaturcode von `Strg-Z` an der Konsole messen | Entwurf in diesem Plan |
| **J1** | Signale ueber 16, `SIGSTOP`/`SIGTSTP`/`SIGCONT`/`SIGCHLD`, Anhalten und Fortsetzen, `wait3` | Gasttests je Uebergang, auch mit `ptrace`, Auslagern, Elternende; Gegenproben |
| **J2** | `setpgrp`, `killpg`, Terminalgruppe, `t_suspc`, `SIGTTIN`/`SIGTTOU` | Gasttests an Konsole und serieller Leitung |
| **J3** | `sigblock`/`sigsetmask`/`sigpause`, libc, Header | Test auf verlorene Signale unter Last |
| **J4** | `csh` mit `JOBCTL`, `ex`/`vi` mit `SIGTSTP`; `ps`, `pstat`, `adb`, `kill` | Bedientest: anhalten, `bg`, `fg`, `jobs`, `kill %1`; `vi` anhalten und fortsetzen |
| **J5** | Auslieferung, Doku, kregress Stufe 3 fuer beide Kernel | wie Plan 68 M7 |

## 5. Risiken und offene Fragen

* **Beide Kernel aendern sich.**  Der EM256-Kernel ist danach nicht mehr bytegleich `plus-p7`; sein Platz in Segment 0 ist knapp.  *Offen (J0):* Jobsteuerung auch auf der EM256?
  Dort laeuft `csh` nicht (`E831`), Nutzen haette nur eine Shell im Grundsystem.  *Vorschlag:* nur EM1024, dann bleibt der EM256-Kernel unveraendert.
* Signale, Prozesstabelle und Terminaltreiber sind die Stellen, die Plan 68 M2 bis M4 umbaut: erst nach M7 beginnen.
* Groesse der Prozesstabelle: `ps`, `pstat` und die Exporttabelle ziehen mit (neue Version).

## 6. Was der `JOBCTL`-Zweig der `csh` verlangt (Bericht Plan 68 M5, *gelesen*; der Zweig wurde noch nie uebersetzt)

* **Signale:** `SIGTSTP`, `SIGTTIN`, `SIGTTOU`, `SIGCONT`, `SIGSTOP`, `SIGCHLD`; in der Namenstabelle ausserdem `XCPU`, `XFSZ`, `URG`, `IO`, `VTALRM`, `PROF`, `WINCH`, `USR1`, `USR2`.
* **Signalaufrufe:** `sigvec`, `sigblock`, `sigsetmask`, `sigpause` mit `long`-Masken; Handler bleiben gesetzt.
* **Aufrufe:** `wait3` (`union wait`, `WNOHANG`, `WUNTRACED`, `struct rusage`), `getpgrp(pid)`, `setpgrp(pid, pgrp)`, `killpg`, `gettimeofday`, `getrusage`, `setpriority`.
* **ioctl:** `TIOCGPGRP`, `TIOCSPGRP`, `TIOCGETD`, `TIOCSETD` (`NTTYDISC`), `FIOCLEX`, `FIONBIO`; `errno` `EWOULDBLOCK`.
* **Semantik:** `^Z` und `^C` gehen an die Vordergrundgruppe des Terminals; Anhalten wird dem Elternprozess gemeldet, `SIGCHLD` bei jedem Zustandswechsel eines Kindes; Lesen und Schreiben aus dem Hintergrund haelt an.
