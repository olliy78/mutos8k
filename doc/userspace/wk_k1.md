# K1: Kleinkram der Restliste W10 (Triage, Host-Arbeiten)

Stand 2026-12-10.  Plan 52, Abschnitt 5c Punkt 4.  Branch `us-wk-k1` (von main 10ec73a).  **Keine Gastlaeufe**; alles auf dem Host
gemessen (`pytest -m "not gast"`, `c2gegen.py`, `hostc2.py`).  *Gemessen* = mit genanntem Befehl; sonst *Annahme*.

## Tabelle der sechs Punkte

| # | Punkt | Stand | Einordnung | Was K1 getan hat |
|---|---|---|---|---|
| 1 | `xdeny` fuer `E P 1 2 M H B K D` nur auf dem Host | offen in c2x, Host jetzt vollstaendig | c2x-Quelle = Gastbau (K2) | Host-Abwehr fuer alle Gruppenbuchstaben und alle Wege; c2x-Aenderung als Patch vorbereitet |
| 2 | R80-R91 (ed), R113-R116 (cpp): Quellform statt Regel? | ohne Gast nicht entscheidbar; Analyse spricht fuer Regeln | Analyse + 1 kurzer Gastlauf (K3) | Lesebefund je Regel, Plan fuer `snip` |
| 3 | `bau passwd --libc alt` ohne xcc nicht bytegleich | **erledigt / Fehlablesung** | - | Beleg unten |
| 4 | as_code ohne `S`: 64-KB-Ueberlauf | **hinfaellig** seit W7w | - | Beleg unten |
| 5 | `xpush`-Modell: cpp.cpp (R102) und ed.ed | **ed erledigt**, cpp.cpp eingegrenzt (ein Block) | Host | ed-Regeln automatisch, `cpp102.py` |
| 6 | sync `libc_alt` | **erledigt** (W10ar) | - | Beleg unten |

## 1. xdeny

Gemessen (`mutos8000/userspace/c2/c20.c`, `xparse`): c2x lehnt nur `f h i j` (C2X_LD), `y` (C2X_CC), `b l` (C2X_C0), `V` (C2X_CV) ab.  `E P 1 2 B M H K D`
werden in jeder Variante ohne die Gruppe **stillschweigend ignoriert** (kein Treffer in `xl1`/`xl2`), der Bau wuerde ohne die Regel weiterlaufen.
Die Host-Abwehr `pipeline.xcc_einstellung` pruefte bisher nur die Programmbuchstaben (`c2x_flags`); nicht geprueft waren die je Modul
angehaengten Buchstaben in `xcc_je_modul` (c1 `B`, adb `b`, as `D`) und der c1-Zweig.

**Geaendert (Host):** `pipeline.xcc_pruefe_flags(name, flags, var)` prueft alle Buchstaben aus `GRUPPENBUCHSTABEN` (alle neun Gruppen, also auch
`E P 1 2 M H B K D`) gegen `variante_erlaubt(var)`; aufgerufen in `xcc_einstellung` (statt der Inline-Pruefung, gleiche Meldung), am Ende von
`xcc_je_modul` und im c1-Zweig.  Der Kernelweg (`gesamtbau.py --xcc`: `XCC_FLAGS=K`, fest `c2xk`) ist konsistent.  Alle 55 Programme bestehen die
Pruefung (Skript ueber `c2x_flags`/`c2x_variante`: kein `FREMD`).  Test: `tests/test_c2x_varianten.py::test_host_deny_covers_every_group_letter`.

**Vorbereitet, nicht eingebaut (K2):** `doc/userspace/wk_k1_xdeny.patch` (gegen `mutos8000/userspace/c2/c20.c`): `xdeny` immer definieren und je
`#ifndef C2X_ED/CPP/C1/K/AS` die Buchstaben `E`; `P`; `1 2 B M H`; `K`; `D` ablehnen.  Am Host geprueft (je `hostc2.py bauen` + `vergleich
--variante V --gegen plain`, V = c2x c2xed c2xcpp c2xc1 c2xk c2xas): **71/71 gleich**; `c2x -xE` -> Meldung, Exit 1; `c2xed -xE` laeuft;
`c2gegen.py tokcheck` mit dem Patch gruen.  Nicht gemessen: Bildgroesse, `as`-Symboltabelle (`c20.c` ist schon an der Grenze, W10ak/W10al2).

## 3. passwd `--libc alt` ohne xcc

Gemessen an den Berichten im Hauptbaum `mutos8000/userspace/passwd/work/bau/`: `neu.bericht` (**ausgeliefertes c2 ohne Modell**) 635/9124, `JR Z` statt
`JP Z`; `neu_c2_s.bericht` (**Modell**, wie `bau` es fuer die Gruppe G nutzt) `9124 of 9124 ... BYTE-IDENTICAL`.  Das Hostmodell setzt
R69 in `c2_emu_s` (`uspace.py`), und es feuert auf `neu.s`: `c2gegen.modell("passwd", ...)` zaehlt `R69 = 1`, Ausgabe `jp eq L21`.  Ohne
Modell fehlt R69 erwartungsgemaess (sie ist eine Regel des aelteren c2, kein Fehler).  Die Restlistenzeile war eine Fehlablesung der
unmodellierten Variante `neu`.  *Annahme:* kein Handlungsbedarf; wer sicher gehen will: ein `bau passwd --libc alt` (3 min) und `vergleich passwd --ist neu_c2_s`.

## 4. as_code ohne S

`mutos8000/userspace/as/link.txt`: `as_code.c noopt` -- seit W7w ist `encode` unoptimierte c1-Ausgabe (`wk_w7w.md`), das Modul laeuft gar nicht mehr durch c2/c2x
(`pipeline` ueberspringt `noopt`-Module).  `SHARE_MODS`/`S` sind fuer `as` damit ohne Wirkung; das Problem (Halde bei c2x ueber `encode`) tritt
nicht mehr auf.  Gast-Plan nur falls die Frage fuer andere Programme wieder auftaucht: `C2GEGEN_NOS=1 pipeline.py bau as --xcc --libc alt`
(ca. 7 min, Abnahme `vergleich as --ist neu_x` = 35798/35798) -- *Annahme*, dass es jetzt durchlaeuft, da kein c2x-Lauf ueber `encode` mehr stattfindet.

## 5. xpush-Modell

Neue Messung am Host (ohne Gast): `.sn` aller 71 Korpusmodule frisch mit `hostc2` (Variante und Buchstaben je Programm wie `pipeline`), dann
`c2gegen.xpush` mit `xcc.REGELN`, `--extra R3,R33,R39`.  Wichtig: die `.sn` im Hauptbaum `work/gegen` sind alte Laeufe mit anderen Buchstaben
(51 Abweichungen) und taugen nicht als Referenz.
* **ed.ed:** `xpush` wendete die ed-Regeln (R80-R91) und die mkfs-Regeln (R49-R59) nur mit `--spezial` an.  Jetzt gilt: sie sind im Regelsatz
  (`R80` bzw. `R49` in `akt`) -> gelten ohne `--spezial` (`c2gegen.py`).  Ergebnis: ed.ed und mkfs.mkfs **EQUAL ohne `--spezial`**.
* Gesamt am Host: **68 gleich, 3 abweichend** (cpp.cpp; cpp.cpy und sh.fault sind die bekannten Host-Gast-Paare aus `hostc2.md`, im Gast
  gleich).  Das alte Ziel 65/65 gilt damit fuer das Gastkorpus ausser cpp.cpp: Gast-Neumessung von `xpush` waere K2-Beifang (kein Aufwand ausser dem 65-Modul-Lauf, 37 min).
* **cpp.cpp:** Ursache gemessen: `xqpre` (c2x) fuehrt R102 **vor** dem Optimierer aus (`ldk r3,#k ; ldb @r2,rl3`), das Modell danach
  auf dem Text des ausgelieferten c2; die Schleifenfenster in `codemove` sehen andere Knotenzahlen.  `tools/userspace/cpp102.py DIR MOD`
  bildet die c2x-Reihenfolge nach (s0 -> R102 als Text -> Host-c2 -> `uspace.c2_cpp_s(..., pre=True)`): cpy **EQUAL**, cpp.cpp bleibt **ein**
  Schleifenblock (`L81` in `cotoken`, Folge von `jr`/`jp`-Reihenfolge).  Dieser Rest haengt an den Knotenzahlen von R1 (`p`), R4 (`c`), R5 (`5`):
  ohne eines dieser Zeichen aendert c2x denselben Block (24/54/41 Zeilen Differenz, sonst gleich) -- also dieselbe Art Fenster-Nachbildung wie
  `c2_r4fenster` (passwd, W10ak2).  Nicht weiter verfolgt (Aufwand hoch, kein Nutzen fuer das Original: cpp ist mit xcc bytegleich).  **Entscheidung Projektinhaber 2026-12-17: bleibt so**, nicht mehr geplant.
  `cpp102.py` ist **nicht** in `xpush` eingehaengt: cpy wuerde dort gegen die Gast-`.sn` laufen, die vom Host-c2 an drei Stellen abweicht.

## 2. R80-R91 (ed), R113-R116 (cpp): Quellform?

Ohne c1-Ausgabe der Kandidaten (ein Gastlauf `fnvergleich.py snip`) nicht messbar; am Host nur gelesen:
* **R113** (`strdex`, `while (*s) if (*s++==c) return(--s)`): die c1-Ausgabe (`cpp.s0`) hat `ldb rl0,@r2 ; cpb rl0,%7(FP)`; der ausgelieferte c2
  macht daraus `ldb rl0,rl3 ; cpb rl3,..` (Kopiepropagation), der alte c2 liess `cpb rl0,..`.  Der c1-Text ist schon die Original-Quellform
  (Quelle stimmt mit dem Original-Code ueberein) -- die Abweichung liegt im c2.  *Annahme:* Regel richtig, keine Quellform.
* **R114/R115/R116/R85/R86/R88/R89**: Flag-/Registerkopie-/R4-Entscheidungen des c2 an Einzelstellen (Muster `and..ld..ld..jr`, `ld r2,#ADDR ; ld M,r2 ; add`,
  `cp @r2,#k`).  Dieselbe Quellform gibt im c1 denselben Text; *Annahme:* Regeln.
* **R80-R91** (ed): wie `wk_w10al2.md`; R90 (Schleifenkopf) und R91 (`jp`->`jr`) sind Layoutfragen des c2.  Eine Quellform kaeme nur in Frage fuer R90
  (`while (a && b) switch`): Kandidat `for (;;)`-Form oder Umstellung der Bedingung.
Plan K3 (1 Gastlauf, 3-8 min, kein Bau): Schnipsel je Kandidat (R90: 3 Schleifenformen; R113: `p = s; while (*p++ != c) ...`-Varianten) mit
`timeout -k 30 1800 python3 -I tools/userspace/fnvergleich.py snip ed DIR --noopt`, dann am Host `hostc2` mit den ed-Buchstaben (`c2_c2xed -x...E`)
und `c2fnvgl.py`.  Nur wenn eine Form die Originalbefehle **ohne** Regel gibt, in die Quelle (dann Gastbau von ed/cpp mit `xcc`, `vergleich` = bytegleich, 6-13 min).

## Plaene

**K2 (Gastbau, ca. 1,5 h Wanduhr, ein Agent):**
1. `git apply doc/userspace/wk_k1_xdeny.patch`; `c2gegen.py tokcheck` (gruen), dann alle Varianten neu bauen (`c2gegen.py var NAME`,
   `pipeline.py bau c2 --c2emu --libc alt --quelle NAME=userspace/c2/work/var/NAME`, je ca. 6 min, 11 Varianten); Abbruch bei `symbol table overflow` (c2xed/c2xall) -> dann
   `xdeny` fuer C2X_ED-Variante weglassen oder in `c22.c` verlagern.
2. Abnahme: `c2x -xE` im Gast Exit 1; je Variante `vergleich`-Stichprobe mit `bau X --xcc --libc alt`: echo (c2x), ed (c2xed), cpp (c2xcpp), c1 (c2xc1), od, ld: alle bytegleich; Kernel `gesamtbau.py --xcc` (c2xk) unveraendert; Bildgroessen in `wk_k2.md` neben W10aj/ak2.
3. Danach `test_c2x_varianten.py`: `KEIN_XDENY` leeren (Tests `test_variant_source_has_group_code_only_when_selected`, `test_deny_letters_match_missing_groups`).
4. Optional im selben Lauf: `xpush`-Neumessung der 65 Module im Gast (37 min) fuer die Zahl 65/65 (erwartet: cpp.cpp bleibt).
**K3 (Quellform-Schnipsel, 1 Gastlauf ohne Bau):** siehe Abschnitt 2.

## Geaenderte Dateien
`tools/userspace/pipeline.py` (`xcc_pruefe_flags`), `tools/userspace/c2gegen.py` (xpush: ed/mkfs-Regeln automatisch), `tools/userspace/uspace.py`
(`c2_cpp_s(..., pre=False)`: R102 vor dem Optimierer; Standardverhalten unveraendert), `tools/userspace/cpp102.py` (neu), `tests/test_c2x_varianten.py`,
`doc/userspace/wk_k1_xdeny.patch`.  Tests: `pytest -q -m "not gast"` fuer `test_c2x_varianten test_hostc2 test_c2x_cpp test_userspace_pipeline test_c2_tokcheck test_c2x_ed`:
23 bestanden, 2 uebersprungen, `tokcheck` gruen (c20.c f52f21b0..., c21.c db0f37eb...).
