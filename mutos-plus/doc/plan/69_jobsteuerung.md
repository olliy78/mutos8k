# Plan 69: Jobsteuerung (`Strg-Z`, `fg`, `bg`)

**Stand 2026-12-25: Entwurf, eingeplant nach Plan 68 (Projektinhaber 2026-12-25).  J0 bis J4 umgesetzt (2026-12-30, Zweig `plan71-d`), siehe unten.**  Gilt nur fuer `mutos-plus`.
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

## Entwurf und Stand J0/J1 (2026-12-30, nur EM1024)

J1 fertig auf dem Zweig `plan71-d` (`tests/test_plus_d_jobs.py`, 12 Gasttests; Gegenproben `jwait jorphan jtrace jcont jkill jstopc jchld` und `plus-m13`); Abnahme des Kernels (Stufe 3) einmal am Ende von D.
Entscheidung der Hauptsitzung zu ^Z (Inhaber kann sie aendern): `t_suspc` ist beim Oeffnen aus; nur `csh` setzt `t_suspc` = ^Z und `t_eofc` = ^D, `sh` bleibt unveraendert.

Befunde der Durchsicht, in J2/J3 zu beachten:

* `sleep()` kehrt bei einem anliegenden, verworfenen Signal frueh zurueck.  Alle Aufrufer pruefen in Schleifen, **ausser `lpclose()`** (`lp.c`): der Drucker galt dann mitten im Druck als geschlossen, der Rest geht verloren.  Auf Schleife umstellen, mit Test.
* J3: ein gesperrtes, haengiges Signal darf `sleep()` **nicht** frueh zurueckkehren lassen, sonst kreisen die Schleifen der Aufrufer ohne zu schlafen.

### 1. Anforderungen (gelesen)

* csh `JOBCTL`: SIGTSTP/TTIN/TTOU/CONT/STOP/CHLD; `sigvec`/`sigblock`/`sigsetmask`/`sigpause` (long-Masken, Handler bleiben); `wait3(&union wait, WNOHANG|WUNTRACED, &rusage)`;
  `getpgrp(pid)`, `setpgrp(pid,pgrp)`, `killpg`; ioctl `TIOCGPGRP/TIOCSPGRP/TIOCGETD/TIOCSETD`; `gettimeofday`, `getrusage`, `setpriority` (J4: durch V7 ersetzen oder in der libc nachbilden).
* ex/vi (`#ifdef SIGTSTP`): `signal(SIGTSTP, onsusp)`, in `onsusp` `sigsetmask(0L)`, `signal(SIGTSTP,SIG_DFL)`, `kill(0,SIGTSTP)`; `TIOCGWINSZ` nur mit SIGWINCH (wird nicht definiert).
* 2.11BSD weicht ab: `p_sigignore/p_sigcatch/p_sigmask` in `proc`, verkettete Kinderlisten, `tsleep`; MUTOS uebernimmt nur die Semantik.

### 2. Signalnummern und Aufrufe

| Nr. | Name | Grundzustand | AP |
|---|---|---|---|
| 17 | SIGSTOP | anhalten, nicht fangbar/ignorierbar | J1 |
| 18 | SIGTSTP | anhalten | J1 (Terminal J2) |
| 19 | SIGCONT | fortsetzen, sonst nichts | J1 |
| 20 | SIGCHLD | nichts | J1 |
| 21, 22 | SIGTTIN, SIGTTOU | anhalten | J1 (Terminal J2) |

`NSIG` bleibt 17 (Grenze von `p_sig`/`u_signal`), neu `NSIGX` 23.  Nummern wie 2.11BSD; 16 (SIGURG) und ab 23 gibt es nicht (csh nennt sie nur in der Namenstabelle).

| sc | Aufruf | AP |
|---|---|---|
| 39 | setpgrp(pid, pgrp) (Platz war reserviert) | J2 |
| 49 | wait3(options) -> r4 pid (0 mit WNOHANG), r5 Status; WNOHANG 1, WUNTRACED 2 | J1 |
| 50 | sigblock(lo, hi) | J3 |
| 51 | sigsetmask(lo, hi) | J3 |
| 52 | sigpause(lo, hi) | J3 |
| 53 | killpg(pgrp, sig) | J2 |
| 57 | getpgrp(pid) | J2 |
| 58 | sigvec-Schalter "Handler bleiben" (Maske der Signale) | J3 |

Status: Ende wie V7; angehalten `(sig<<8)|0177`.  `rusage` kennt der Kernel nicht (libc/csh rechnen mit `times()`).

### 3. Strukturen (in J1 einmal festgelegt)

* `struct proc` unveraendert (ps, pstat, adb, Exporttabelle bleiben; alte `ps` braechen an groesserem `ce_psize` ab).
* Neu `struct pjob pjob[NPROC]` (8 B: `pj_sig` Signale 17.., `pj_stop`, `pj_flag` PJWTD|PJCHLD, `pj_mask`, `pj_mask2` J3), 400 B unterhalb der Textlaenge (`abs.s`).
* `struct user` (+1EC, hinter dem FP-Bereich 0x90): `u_sig2[6]`, `u_jres[4]` (J3: Handler bleiben, Maske fuer sigpause/sigret).  Freier Raum fuer den Kernelstapel 532 -> 508 B (groesste frueher gemessene Tiefe 332 B).
* Platz: Text waechst um 1038 B und zehrt die BSS-Reserve bis D000 fast auf (1056 -> 18 B).  Deshalb wandern `file[]` (800 B) und `text[]` (288 B) aus dem BSS unter die Textlaenge: Reserve 1106 B (frei unter der Textlaenge danach 10 156 B).

### 4. Uebergaenge

| Zustand des Ziels | Stop-Signal (Grundaktion) | SIGCONT | SIGKILL |
|---|---|---|---|
| laufend/bereit | haengig; haelt in `issig()` beim Verlassen des Kerns | loescht haengige Stops | V7 |
| Schlaf unterbrechbar (pri > PZERO) | wird geweckt, haelt in `sleep()`; nach SIGCONT kehrt `sleep()` zurueck, der Aufrufer prueft und schlaeft weiter (kein EINTR) | Grundaktion: fruehes Aufwachen ohne Wirkung | V7 |
| Schlaf ununterbrechbar | haengig bis zur Rueckkehr aus dem Kern | - | V7 |
| angehalten (SSTOP ohne STRC) | bleibt | laeuft wieder, Handler falls vorhanden | laeuft und endet |
| angehalten, anderes Signal (TERM ...) | bleibt haengig bis SIGCONT | | |
| ausgelagert | wie oben; Einlagern durch `setrun` wie ueblich, angehaltene sind bevorzugte Opfer von `sched` | | |
| `ptrace` (STRC) | wie jedes Signal an den Tracer (V7-Weg), nie Jobstopp; SIGCONT setzt ihn nicht fort; `ptrace` verlangt jetzt STRC | | |

* Anhalten passiert immer im Kontext des Prozesses selbst; `sleep()` nimmt ihn vorher aus der Schlafschlange (kein Eingriff in `wakeup`).
* Stop loescht haengiges SIGCONT, SIGCONT haengige Stops.  pid 0 und 1 halten nie; TSTP/TTIN/TTOU halten kein Kind von `init` an (2.11BSD).
* Elternmeldung: `wakeup(parent)`; SIGCHLD nur, wenn der Elternprozess es faengt (`PJCHLD`), damit alte Programme keine neuen Frueh-Aufweckungen bekommen.  Bei Stopp und Ende, nicht beim Fortsetzen.
* Elternende: angehaltene, nicht verfolgte Kinder bekommen SIGHUP und SIGCONT.  Waehrend `exit()` sind die neuen Signale ignoriert.
* `wait()`: meldet angehaltene nur unter `ptrace`; `wait3(WUNTRACED)` jeden Stopp einmal.
* Overlay: `sendsig`/`sigret` sind nummernunabhaengig.  `signal()` in `ovl.s` kann nur < 20 (18, 19 ja; SIGCHLD erst mit J3).

### 5. Vorschau J2/J3

* J2 braucht keine neuen Felder (`p_pgrp`, `t_pgrp`); `t_suspc` in `struct tty`/`tc` (Groesse vorher rechnen: BSS), beim Oeffnen aus, `csh` schaltet es ein; `kill` erlaubt SIGCONT an eigene Kinder auch bei fremder uid.
* J3: Masken in `pj_mask/pj_mask2`, `issig` ueberspringt gesperrte; `psignal` weckt fuer gesperrte Signale nicht.  libc: `jsignal.s`, `wait3.s` und `ovl.s` in `libc.a`/Laufzeit (libc-Kette neu).

### 6. Strg-Z an der Konsole

*Gemessen* (`work/d/strgz/messen.py`, EM1024, Kernel J1, Konsole ueber CP/A): die Tasten `'A^ZB'` erreichen das Programm als `A B` (oktal `101 102`); das 1AH fehlt.
Strg-Z kommt also als 032 im Terminaltreiber an und wird dort verbraucht, denn **032 ist auf diesem System das Dateiende** (`CEOT`, `h/tty.h`; `t_eofc`), nicht ^D.
Folge fuer J2: `t_suspc` = ^Z kollidiert mit dem Dateiende.  *Vorschlag:* `t_suspc` beim Oeffnen aus; `csh` setzt beim Einschalten `t_suspc` = ^Z **und** `t_eofc` = ^D.  `sh` bleibt wie bisher.

## Stand J2/J3 (2026-12-30)

Fertig auf `plan71-d`, Kernel `ec0ca996...`, EM256 bytegleich `plus-p10`.  *Gemessen* an diesem Kernel: `test_plus_d_jobs` 25, `test_plus_m3` 17, `test_plus_m4b` 11, `test_plus_m4c -k sturm` 2,
`test_plus_overlay_ld` 27, alle gruen; kregress Stufe 1: 27 Tests, 2 Abweichungen durch die zusaetzliche Textseite (`bootmsg` mem 925 696, `pp` verschobene Adressen).
Gegenproben rot: J1-Kernel, `jsusp jttin jttou jsleep jmask jstay jpause` (gelaufen vor der Aenderung von `nap()` im Testprogramm, nicht wiederholt).

**Offen fuer den zusammengefuehrten Stand:** Sollwerte `bootmsg`/`pp`; die angepassten Gasttests `test_gast_mappertabelle` (`em1024`) und `test_gast_tabelle` (`m1`) sind noch nicht gelaufen;
Stufe 2/3, Selbstbau, Diskettenbau, `./mk test`.  libc und Header werden mit E3b ausgeliefert.

### Schnittstelle, wie gebaut (Vorgabe fuer J4)

* Masken sind `long`, **hohes Wort zuerst** (Signale 17..22; tiefes Wort 1..16); die Tabelle oben nennt noch `(lo, hi)`.
* `sigstay(long mask, int on)` = 58: 0 aus, 1 Handler bleiben, 2 Disposition des Signals `mask` abfragen.  `sigvec` steht in `userspace/libc/sigvec.c`.
* ioctl `('t'<<8)|n`: `TIOCGLTC` 116, `TIOCSLTC` 117, `TIOCSPGRP` 118, `TIOCGPGRP` 119, `TIOCLGET` 124, `TIOCLSET` 125, `TIOCLBIC` 126, `TIOCLBIS` 127; `LTOSTOP` 0100.  Aus `struct ltchars` gilt nur `t_suspc`.
* `SIGTTIN`: `EIO`, wenn ignoriert, gesperrt oder Kind von `init`.  `SIGTTOU`: bei aendernden ioctls immer, bei `write` nur mit `LTOSTOP`.
* `struct proc` unveraendert; `_pjob` 8 B je Prozess; `struct tty`: `t_suspc` 35H, `t_lmode` 3BH.  `adb`: Rahmen mit Maske, `em1024.md` §30.

### Befunde

* `setpgrp(pid, 0)` setzte die Jobmarke `PJJOB` ebenfalls; in J4 behoben.
* `sigvec`: ein Signal aus `sv_mask`, das vor dem `sigblock()` im Vorschalthandler eintrifft, kommt noch durch.
* Druckerleitung: gelegentlich ein doppelter Buchstabe, auch mit dem J1-Kernel; Ursache (U880-Seite oder Emulator) nicht untersucht.  Der Test prueft deshalb nur, ob alle Zeilen ankommen.

## Stand J4 (2026-12-30)

`csh`, `ex`/`vi` (`-DJOBCTL`, bis J4 gegen `userspace/libjobs`, seit E3b gegen die `libc.a` gebunden), `adb`, `ps`; `pstat` und `kill` unveraendert.  Kernel `4acbc482...` (53 760 B, Reserve 4 372 B), EM256 bytegleich `plus-p10`.

*Gemessen:* `test_plus_jobs_csh` 16 (Konsole: ^Z, `jobs`, `bg`, `fg %1`, ^C, `kill %1`, `stop`, Pipeline, Lesen aus dem Hintergrund, ^D, `sh` unter `csh`, `vi`, Abmelden mit angehaltenem Job, `suspend`, `notify`, `ps`, `adb`),
`test_plus_csh` 3, `ex`/`vi` 5, `test_plus_ps` 4, `test_gast_mappertabelle` und `test_gast_tabelle` 2; kregress Stufe 1 nur `pp` und `bootmsg` wie bei J2/J3.
Gegenproben rot: alte `csh`/`ex`, `csh` ohne `jtrest`, Kernvariante `jpgrp`, `suspend` unter `sh` (Terminal steht), altes `ps`.

* **Reserve:** `ex` 4 KB (vorher 8), `csh` 16 KB (vorher 20) im Codebereich von 64 KB.
* Nach `bg` gibt es bei nur einem Job keinen aktuellen; `fg` ohne Argument meldet "No current job" (Verhalten der Original-`csh`).
* `ps root` meldet immer "root not logged in" (V7: Benutzer 0 hat keinen Namen in der Tabelle).
* `adb` wertet Signalrahmen nicht aus; Bit 15 ist dort ohne Belang.
* **J5, fertig 2026-12-30 mit Plan 71 E3b:** ausgeliefert `csh`, `ex`/`vi`, `adb`, `ps` (`v7erg3`, Wurzelsystem der Platte), `libc.a` mit den Aufrufen der Jobsteuerung,
  `signal.h`, `jobctl.h`.  Offen: kregress Stufe 3 am Kernel nach der C7b-Korrektur.
