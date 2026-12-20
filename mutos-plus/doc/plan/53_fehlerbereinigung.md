# Plan 53: Fehlerbereinigung und bewusster Einsatz der Optimierer (`mutos-plus`)

Stand 2026-12-11 (Neufassung; erste Fassung 2026-11-23 mit "einheitlichem Regelsatz", §7).  Gilt nur im Branch `mutos-plus` (Regeln aus Plan 47 §2).
Auftrag des Projektinhabers 2026-11-23, geaendert 2026-12-11.  Aussagen sind *gemessen* (mit Fundstelle), *abgeleitet* oder *Annahme*.

## 1. Ziel

1. **Latente Fehler beheben.**  Fehler im Originalcode, die bei geaenderter Speicheranordnung oder Optimierung wirken, werden gefunden und behoben -- sonst
   ist jede Optimierung ein Gluecksspiel.  Auf `main` bleiben sie erhalten (sie gehoeren zum Original), gesammelt in `doc/system/bekannte_fehler.md`.
2. **Optimierer bewusst einsetzen.**  Jedes Programm (Userspace, Werkzeugkette) wird mit einem **festgelegten Compilerprofil** gebaut, und fuer jedes Profil,
   das vom Standard abweicht, steht ein **gemessener Grund** in der Profiltabelle (§3).  Ziel ist Platz (64-KB-Grenze je Prozess) und Geschwindigkeit dort,
   wo es zaehlt -- nicht Bytegleichheit.
3. Massstab ist die **Funktion** (Gasttests je Programm) und der **Selbstbau** der Werkzeugkette im Gast (Plan 52 W9, Plan 47 Ziel 1).

Der Kernel ist eigener Gegenstand von **Plan 62** (optimierter Kernelbau); dieser Plan liefert ihm die Fehlerbehebungen im c2 (B1) und teilt mit ihm Profile und Optimierer (§3, §4).

## 2. Ausgangslage

### 2.1 Wie MUTOS 8000 seine Programme gebaut hat (gemessen auf `main`, Plan 52)
* Die Originale wurden mit **aelteren c2-Staenden** gebaut als dem ausgelieferten, darunter `c2` selbst und `cpp` (`doc/userspace/wk_w5e.md`, Plan 52 §5c).
* `sh` und `ed` mit einem **anderen c2-Stand** als die uebrigen Programme (Plan 52 Einleitung; Regelgruppen `C2_NUR_SH`, `C2_NUR_ED`, `tools/userspace/pipeline.py`).
* `c1`, `c2`, `adb` und `tar`: die Regeln des Modells weitgehend **aus** (`C2_AUS`); `c1`, `cmp`, `icheck`, `dcheck`, `dd`, `getty` mit dem c2-Stand von `c1`
  (`C2_MIT_C1`); einzelne Module ganz **ohne `-O`** (`noopt`-Marke, z. B. `as_y.c`).
* Fuer diese Verteilung ist **kein Grund erkennbar** (weder Groesse noch Geschwindigkeit; *abgeleitet* aus den Messungen von Plan 52: die Gruppen folgen
  Bauzeitpunkten, nicht Programmeigenschaften).  Insgesamt waren **12 Regelgruppen und Varianten** noetig, um die Originale nachzubilden (`c2gegen.VARIANTEN`).

### 2.2 Gemessene Grenzen in Werkzeugkette und grossen Programmen
* **64 KB je Prozess** fuer Text, Daten, BSS und Stapel zusammen; kein getrenntes I/D (`E811` nimmt der Kernel nicht, `doc/userspace/exp_ldi.md`).
* `yacc` laeuft nur in der Groessenklasse **SMALL** (56 714 B; 300 Zustaende, 200 Produktionen, 127 Terminale), groessere Grammatiken scheitern mit `out of space`
  (`doc/userspace/README.md` E3, `erg_e3a.md`).
* `as`: **symbol table overflow** ab ~1500 lokalen Marken je Unterprogramm, `overflow of __constk__` ab ~3000 Konstanten (`doc/werkzeugkette/as_dialekt.md`);
  getroffen beim Bau von c2x-Varianten (`wk_w10af.md`, `wk_k1.md`) und bei grossen Schnipseldateien (`wk_k3.md`).
* `c2x`: Bild 27 138 B (`wk_w10af.md`); vier Regelgruppen zusammen sprengen die Symboltabelle von `as` (`c2gegen.VARIANTEN`, `c2xall`).
* **Heap gegen Stapel ohne Pruefung** (F5, `sbreak`): ein Programm am Limit stuerzt ab oder haengt, statt `out of space` zu melden (`wk_w10w.md`).

### 2.3 Werkzeuge
* Rekonstruierte, bytegleiche Werkzeugkette `cc c0 c1 c2 as ld` (Plan 52) -- aenderbar.  `c2x` mit Regelgruppen und Laufzeitbuchstaben, `xcc` mit Buchstaben **je Modul**
  (`uspace.xcc_je_modul`), `hostc2.py` (c2 nativ, Korpus mit 71 Eingaben, `doc/werkzeugkette/hostc2.md`).
* Gasttests: Plan 45/56 (`erg.py`, Gasttest je Ergaenzungsprogramm), Arbeitstests; fuer viele Originalprogramme fehlt ein Funktionstest (B0 zaehlt).

## 3. Compilerprofile

Ein Profil ist ein fester Satz aus Optimierer, Buchstaben und Schaltern; zugeordnet **je Programm**, wo noetig **je Modul**.  Dieselben Profile gelten fuer Plan 62 (Kernel).

| Profil | Inhalt | Wann |
|---|---|---|
| `o` **Standard** | `cc -O` mit **unserem c2 mit Fehlerbehebungen** (F1, F2, F6; ohne Buchstaben = Verhalten des ausgelieferten c2) | Vorgabe fuer alles |
| `s` **Groesse** | `o` + Groessenregeln (Plan 62 O4) | Programme nahe der 64-KB-Grenze oder mit Tabellen, die von frei werdendem Platz profitieren |
| `p` **Geschwindigkeit** | `o` + Geschwindigkeitsregeln (Plan 62 O6), nur fuer gemessen heisse Module | haeufig laufende oder lange laufende Programme (Werkzeugkette im Baulauf, `sh`) |
| `n` **ohne `-O`** | kein Optimierer | nur mit Grund (reine Datenmodule, Fehlersuche) |

Regeln fuer die Zuordnung:
1. Vorgabe ist `o`.  Abweichung nur mit Messung: Groesse (Text/Daten/BSS, **Abstand zur 64-KB-Grenze**), Laufzeit (Maschinenzeit des Gastes, Messwerkzeug aus Plan 61 M1),
   oder ein konkretes Limit (z. B. `yacc`-Tabellen, `as`-Symboltabelle).
2. Jede Zuordnung steht mit Grund und Messwert in **`mutos-plus/doc/compilerprofile.md`** (Programm, Modul, Profil, Grund, Messung, Datum).
3. Ein Profil darf nur Regeln enthalten, die auf dem Host-Korpus **und** im Gast nachgewiesen sind (Plan 62 §4); jede Regel bleibt einzeln abschaltbar.
4. Wo frei gewordener Platz ein Limit hebt (z. B. groessere `yacc`-Tabellen, mehr `as`-Symbole), ist das eine **eigene Entscheidung** mit eigenem Test, kein Nebeneffekt.

## 4. Optimierer

* **Eine Quelle fuer alle Profile:** die c2x-Variante aus Plan 62 O3 (`c2xkopt`, dann allgemein `c2xopt`): `C2X` + Fehlerbehebungen + Gruppen "Groesse" und "Geschwindigkeit".
  Die Nachbildungsgruppen des Originals (`C2X_LD`, `C2X_ED`, ... , `C2X_K`) gehoeren **nicht** dazu -- sie bilden Bauzufaelle nach und bleiben auf `main`.
* Regeln werden zuerst am Kernelkorpus entwickelt (Plan 62 O4) und vor dem Einsatz im Userspace am **Userspace-Korpus** (71 Eingaben + neue Eingaben der grossen Programme)
  gegengeprueft.
* Groesse des Optimierers selbst: `c2x` steht nahe an der `as`-Grenze (§2.2) -- neue Regeln in eigene Module (Muster `c25.c`/`c27.c`), Bild und Bau messen.

## 5. Arbeitspakete

| AP | Inhalt | Abnahme |
|---|---|---|
| **B0** | **Bestand:** je Programm Bauweg auf `mutos-plus` (Regelsatz, `noopt`, `libc_alt`/Disketten-`libc`), Text/Daten/BSS und **Abstand zur 64-KB-Grenze**, bekannte Limits mit Beleg (§2.2), Funktionstest vorhanden?  Erste Fassung der Profiltabelle (alle `o`). | `mutos-plus/doc/fehler.md` (Fehler, Bauwege), `mutos-plus/doc/compilerprofile.md` (Profile, Groessen, Limits) |
| **B1** | **Bekannte Fehler beheben** (`doc/system/bekannte_fehler.md`): c2 `opsetup` (F1), Nullpruefungen `retopt`/`iterate` (F2), `as` `loc2` (F3), c2 `addsob` (F6); Kernel: F4 (ohne K6, schon so), F5 `sbreak` ohne Pruefung Halde gegen Stapel (Behebung im Kernel: `ENOMEM` statt Absturz; Regression Plan 60), F7 (K6.2c, erledigt), F8 (Plan 54d, erledigt). | je Fehler ein Test, der ihn ohne Behebung zeigt; Plan 60 Stufe 1+2 fuer F5 |
| **B2** | **Basisbau `o`:** alle Userspace-Programme und die Werkzeugkette mit Profil `o` im Gast; je Programm ohne Funktionstest eine **Laufprobe** (unten), erst gegen das Original-Binary aufnehmen. | jedes Programm baut, jede Probe gleich dem Original |
| **B2a** | **Speichermangel behandeln** (unten): jede Anforderung von Halde pruefen; libc `sbrk` gegen 16-Bit-Ueberlauf. | Bestandsliste vollstaendig; je geaendertem Programm ein Test, der ohne Aenderung rot ist |
| **B3** | **Fehlersuche durch Variation:** jedes Programm zusaetzlich mit anderer Anordnung/anderen Regeln bauen (ohne `-O`, BSS-Reihenfolge vertauscht, spaeter mit `s`/`p`) und das Verhalten vergleichen; Abweichungen = Kandidaten fuer latente Fehler. | Liste der Kandidaten mit Ursache |
| **B4** | Gefundene Fehler beheben; jeden in `mutos-plus/doc/abweichungen.md` (Behebung) **und** auf `main` in `doc/system/bekannte_fehler.md` (Befund) eintragen. | B2-Tests gruen mit allen Bauweisen aus B3 |
| **B5** | **Profile zuordnen:** Kandidaten aus B0 (nahe an der Grenze; Werkzeugkette, `sh`, `ed`, `yacc`, `as`, `c1`, `c2x`, `adb` ...) und aus Laufzeitmessungen (Baulauf des Kernels, `cc`-Folge) mit `s`/`p` bauen, messen, zuordnen; Limits, die frei gewordener Platz heben kann, als Einzelentscheidung vorlegen. | Profiltabelle mit Grund und Messung je Abweichung; Funktionstests gruen; Selbstbau-Fixpunkt der Werkzeugkette (Plan 52 W9) gruen |
| **B6** | **Werkzeugkette auf den Disketten:** die mit ihren Profilen gebaute Kette (`cc c0 c1 c2x as ld`, `libc`) auf den Auslieferungsdisketten; Selbstbau im Gast. | Fixpunkt des Selbstbaus; Kernelbau (Plan 62) mit dieser Kette gruen |

**Testtiefe fuer B2 (Entscheidung Projektinhaber 2026-12-12):** keine vollstaendige Abdeckung.  Geprueft wird nur, ob aus dem mutmasslich richtigen Code ein
lauffaehiges Programm entsteht: **Differenzprobe** -- wenige typische Aufrufe (mit mindestens einem Fehlerfall) mit dem Original-Binary und dem neuen; Ausgabe,
Exitstatus und erzeugte Dateien gleich.  `ed`/`adb` mit Skripteingabe, `tar`/`mt` auf Testdiskette; nicht Pruefbares mit Grund in `compilerprofile.md` §6.
`cc`/`as`/`ld`/`c2`: die damit gebauten Programme bestehen ihre Proben, Selbstbau-Fixpunkt haelt.  **Hohe Abdeckung** nur fuer neue oder stark veraenderte
Programme (B4, B5), um die Richtigkeit des Codes zu zeigen.

**B2a Speichermangel (Auftrag Projektinhaber 2026-12-12).**  Seit B1b liefert `sbrk` `ENOMEM`, statt die Halde in den Stapel laufen zu lassen.  Das nuetzt nur,
wenn das Programm es merkt: auf einem 16-Bit-System ist der richtige Umgang mit knappem Speicher ein **ausreichender Grund, ein Programm zu aendern**.
1. **Bestand:** alle Aufrufstellen von `malloc`/`calloc`/`realloc`/`sbrk`/`brk` in Userspace, Werkzeugkette und libc: Ergebnis geprueft ja/nein, Folge bei 0
   (Meldung, Absturz, stille Fehlausgabe).  Ergebnis in `mutos-plus/doc/speichermangel.md`.
2. **libc:** `sbrk` erkennt den 16-Bit-Ueberlauf (`fehler.md`, "Von F5 nicht abgedeckt") und meldet Fehler.
3. **Programme:** je Programm ein Schritt.  Mindestforderung: klare Meldung (`name: out of memory`) und Exitstatus ungleich 0, keine halbe Ausgabedatei als
   Erfolg.  Wo ohne grossen Umbau moeglich (z. B. `sort`: kleinerer Puffer, `ed`: Befehl ablehnen und Puffer behalten), mit weniger Speicher weiterarbeiten.
4. **Test:** Mangel gezielt erzwingen (grosse Eingabe; wo das nicht reicht, ein Testbau mit begrenzter Halde) und Meldung/Exitstatus pruefen.  Diese
   Programme gelten als geaendert: volle Abdeckung der geaenderten Pfade.
Reihenfolge im Bestand: zuerst die Werkzeugkette und die Programme mit dem kleinsten Abstand zur 64-KB-Grenze (`compilerprofile.md`).

Reihenfolge: B0 -> B1 -> B2 -> B2a -> B3/B4 im Wechsel -> B5 -> B6.  Jedes AP klein schneiden (ein Programm oder eine Fehlerklasse je Schritt).

## 6. Einordnung und Zeitpunkt

* **B0 und B1** direkt nach Plan 60 (Regression); B1 ist Voraussetzung fuer Plan 62 (der optimierte Kernelbau setzt auf dem fehlerbereinigten c2 auf).
* **B2-B4** unabhaengig vom Kernel, parallel zu Plan 61 moeglich (nur ein Agent zugleich: abwechselnd).
* **B5** erst, wenn Plan 62 die Groessenregeln (O4) und die Geschwindigkeitsregeln (O6) nachgewiesen hat; B5 bewertet sie fuer den Userspace neu.
* **B6** zum Auslieferungsstand (`naechste_schritte.md` §2 Punkt 4).

## 7. Fehlerklassen, nach denen B3 sucht

Aus den bisherigen Funden (`doc/system/bekannte_fehler.md`):

1. Schreiben ueber Feldgrenzen in einen Nachbarn (F1).
2. Verlass auf Nachbarschaft getrennter Variablen (bei der Rekonstruktion von `as` dreimal aufgetreten).
3. Lesen ueber Nullzeiger (F2) -- unter MUTOS harmlos, sonst Absturz.
4. Uninitialisierte lokale Felder, die durch das Loeschen beim `exec` zufaellig 0 sind (F3).
5. Feste Adressen in Bibliotheks- oder Programmcode, die nur bei Originallaenge passen (`libc_alt`, `ps`-Adressen, Plan 47 P2).
6. Compilerfehler, die falschen Code erzeugen (F4) -- nicht im Programm zu beheben, sondern im Optimierer.
7. Reihenfolgefehler in Kernel-Listen, die erst bei anderer Lage sichtbar werden (F8, `wakeup`).
8. Heap gegen Stapel ohne Meldung (F5) -- bei Programmen nahe der 64-KB-Grenze.

## 8. Entscheidungen und Verlauf

* 2026-11-23: erste Fassung -- **ein einheitlicher Regelsatz** (ausgelieferter `cc -O` mit ausgeliefertem `c2`, ohne Schalter) fuer alles.
* **2026-12-11 (Projektinhaber):** ersetzt durch **bewussten Einsatz der Optimierer** mit Profilen und begruendeter Zuordnung je Programm (§3).  Anlass: Plan 62
  (optimierter Kernelbau), die gemessenen Grenzen der grossen Programme (§2.2) und die grundlos wechselnden c2-Staende im Original (§2.1).
  Die erste offene Frage der alten Fassung (ausgelieferter oder rekonstruierter c2) ist damit entschieden: **unser c2** -- nur er laesst sich beheben und erweitern.
* Offen: wie weit F4 (Fehlcode des alten `c2`) als eigene Klasse gesucht wird -- mit unserem c2 als Basis faellt der alte Fehlcode weg; B3 vergleicht dazu
  `o` gegen den ausgelieferten c2 an allen Programmen (Unterschiede = Kandidaten).
* **2026-12-12 B1a (F1, F2, F3, F6 im Werkzeug) erledigt**, Vorgabe des Projektinhabers: auf `mutos-plus` gilt Funktion, nicht Bytegleichheit; die Behebungen stehen
  **direkt im Quelltext** (kein Schalter fuer den Weg "Original nachbilden"; `-DC2_UNFIXED[_Fn]`/`-DAS_UNFIXED` nur fuer Tests und `c2gegen.py tokcheck`).
  Tests: `tests/test_c2_fixes.py`, `tests/test_as_f3.py` (je Fehler rot ohne, gruen mit).  Messungen und Gastlauf: `mutos-plus/doc/abweichungen.md` (53 B1a), `mutos-plus/doc/fehler.md`.
  Folge fuer §3: das Profil `o` ist damit der c2 des Baums; die Nachbildungswaechter (`xccalle`) gelten nur noch fuer unveraenderte Teile.
* **2026-12-12 B1b (F5 im Kernel) erledigt:** `sbreak()` lehnt unter `-DPLUSCFG` ein Wachsen ueber (Benutzer-SP - 512 B) mit `ENOMEM` ab.  Der Abstand ist gemessen: ausgelieferter `c2` auf `as_code`
  SP `FF5C`, groesster Break `FB02` (1114 B); 1280 B (V7 `SSIZE`) waeren zu viel.  Test `brk` (`kregress`, Stufe 2).  Damit ist B1 abgeschlossen; offene Randfaelle: `mutos-plus/doc/fehler.md`.
  Stufe 3 (*gemessen* 2026-12-12, Wanduhr 5840 s bei fremder Last): alle Jobs und die vier LAGE-Varianten 0 Abweichungen, Kontrolle `f8lage` wie verlangt rot; `g2` hatte 6 Abweichungen durch das zusaetzliche Programm auf `/mnt`, `brk` laeuft seitdem im eigenen Job `mem`; `g2` und `mem` danach neu: 11 Tests, 0 Abweichungen (739 s).
* **2026-12-15 B2 Laufproben fertig (Schritt 1+2):** 44 der 56 Programme haben eine Differenzprobe gegen das Original (`mutos-plus/doc/laufprobe.md`); alle 44 mit den
  Originalen gleich, vertauschte Kandidaten rot; Dauer 644 s.  Offen in B2: Basisbau `o` im Gast und die Proben gegen dessen Binaerdateien.
* **2026-12-15 B2a Schritt 1+2:** Bestand aller Haldenanforderungen in `mutos-plus/doc/speichermangel.md` (78 Stellen, 21 ungeprueft mit Folge); libc `sbrk`
  meldet den 16-Bit-Ueberlauf mit `ENOMEM` (`mutos-plus/userspace/libc/sbrk.s`, Test `tests/test_plus_sbrk.py`, ohne Behebung rot).  Offen: `libc.a` neu bauen
  (erst nach dem Basisbau `o`, damit dessen Vergleich eine feste Grundlage hat), dann Schritt 3 je Programm.
* **2026-12-15 B2 erledigt (Basisbau `o`):** unser c2 (F1/F2/F6) im Gast gebaut, Fixpunkt Stufe 1 = Stufe 2 (20 374 B); alle 55 Programme mit `cc -O -s` und
  diesem c2 gebaut (1 h, 4 Sitzungen), Laufproben 43/43 gleich dem Original (`nroff` ohne Quelle).  Groessen: rund +1340 B Text durch die ausgelieferte
  `libc.a` (die Originale sind gegen den aelteren Stand `libc_alt` gebunden), Rest wenige Byte.  `tools/plus/basisbau.py`, `mutos-plus/doc/basisbau_o.md`.
  Offen: Selbstbau-Fixpunkt der ganzen Kette mit diesen Binaerdateien (B6), Laufzeitvergleich.  Naechster Schritt: `libc.a` mit dem `sbrk` aus B2a neu
  bauen, Basisbau damit wiederholen (Proben), dann B2a Schritt 3.
* **2026-12-15 Groesse der libc (Entscheidung Projektinhaber):** die rund 1340 B Mehrgroesse des Basisbaus kommen von der Gleitkomma-Ausgabe
  (`fltpr ecvt gcvt modf`, 1374 B), die die ausgelieferte `libc.a` mangels Platzhalter `ffltpr` in jedes `printf`-Programm bindet.  Der V7-Mechanismus
  `fltused`/`ffltpr` wird zurueckgeholt: **Plan 63** (`doc/plan/63_fltused.md`), Teil von B5; Gleitkomma selbst wird mit **Plan 64** (Emulation) nutzbar.
* **2026-12-15 B2a libc und Plan 63 erledigt:** `libc.a` mit `sbrk`-Behebung (+26 B je Programm) und `fltused`/`ffltpr`; Basisbau wiederholt (55/55): 48 Programme
  -1364 B Text, Laufproben 43 ok.  Die `adb`-Probe hing an der Prozessnummer und beginnt jetzt immer eine neue Sitzung (`laufprobe.py`).  Noch nicht auf den
  Disketten (B6); beim Einspielen `libc.a` vor dem neuen `c1`.  Offen: B2a Schritt 3 (Programme), zwei `c1`-Fehler (`mutos-plus/doc/fltused.md` §7).
