# EM1024 mit MMU

Teilprojekt: eine Speicherkarte EM1024 (1 MB) mit Speicherverwaltung für die A5120.16.  Die Hardware selbst emuliert
das Emulatorprojekt k1520emu; hier liegen Studie, Schaltung, Bauteilliste und die Versuche im Gast.

* [`doc/mmu_studie.md`](doc/mmu_studie.md) -- Studie
* [`doc/em1024_schaltung.md`](doc/em1024_schaltung.md) -- Schaltung
* [`doc/em_steuerkarte_bauteile.md`](doc/em_steuerkarte_bauteile.md) -- Bauteile der Steuerkarte
* `versuche/` -- Gastversuche (logisch `versuche/plus_em1024`, Werkzeug `tools/plus/em1024_m0.py`)

Die Nutzung der EM1024 durch den Kernel (Plan 61) gehört zu MUTOS-plus: [`../mutos-plus/doc/em1024.md`](../mutos-plus/doc/em1024.md).
