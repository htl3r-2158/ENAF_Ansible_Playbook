# Changelog

Versionierung nach [Semantic Versioning](https://semver.org/lang/de/): `MAJOR.MINOR.PATCH`.
Ein Release entsteht durch einen Tag `vX.Y.Z` auf `main` (Workflow `.github/workflows/enaf-release.yml`);
`product/VERSION` muss dazu passen. Änderungen kommen über Feature-Branches + Pull Request (CI muss grün sein).

## [0.1.0] - unveröffentlicht

### Neu (Variable Groups als Code)
- `semaphore/enaf_projekt.yml` → `variablen_gruppen`: `windows`, `ENAF Secrets`, `standard`. „ENAF Semaphore
  einrichten“ legt fehlende an; bestehende (mit Secrets) werden nie verändert, ins Repository kommen keine Secrets.

### Neu (alle Templates als Code)
- `semaphore/enaf_projekt.yml` enthält alle 21 Templates des Projekts (Henry H1/H2, Mattias H3/H4, Laurin H5–H7)
  wie im Schul-Semaphore; Reiter wie live (`H1_GNS3VM`, `H2_Topologie`). Templates können mehrere Variable Groups
  haben (`environment: [windows, ENAF Secrets]`). Installer legt zusätzlich die Variable Group `standard` an.
  Entfällt: `bestehende_templates` und die nie angelegten Reiter Konfigurationen/Einrichtung.

### Neu (Aufgaben ohne GitHub)
- „Neue Aufgabe aus Musterlösung“ legt Bewertungsschema und Topologie am Semaphore-Server ab
  (`/tmp/semaphore/enaf_aufgaben`) und die Musterlösung der Router/Switches als H3-Sicherung (Version
  `musterloesung`), sodass Mattias' Config-Recovery sie einspielen kann. Auswertung und „Unterricht starten“
  finden Aufgaben am Server (Vorrang vor dem Repository). Template „Auswahllisten aktualisieren“ frischt nur die
  Auswahllisten auf. Henrys H2- und Mattias' H3/H4-Dateien bleiben unverändert.

### Entfernt
- Eigene Test-Playbooks und -Dateien (`tests/e2e/`, `tests/durchlauf/`) sowie die TEST-Templates in Semaphore:
  Tests am Client laufen nur noch über die Team-Templates (H2, H3 „Backup“, H4 „Config-Recovery“, H6).

### Geändert
- „Neue Aufgabe aus Musterlösung“: Der Aufgabenname wird automatisch in einen gültigen Dateinamen umgewandelt
  (klein, `_` statt Leerzeichen, Umlaute ausgeschrieben) statt den Lauf abzubrechen.

### Neu
- **H6/O4 Zentrale Auswertung** (`playbooks/h6_auswertung.yml`, Rolle `enaf_eval`): Topologien der Schüler-PCs
  per Konsole auslesen (nur lesend, parallel), mit Bewertungsschema bewerten, Punkte + Note + Feedback je Fehler
  („erwartet / gefunden / Diagnose / warum“) im Semaphore-Log, Klassenübersicht; optional HTML-Feedback am PC.
- Bewertungsschemata (`evaluation/`): NovaTech (Katalognummer automatisch erkannt), Berlin/Paris,
  VLAN/Router-on-a-Stick/EtherChannel (mit Bonus). Formatbeschreibung `evaluation/README.md`.
- **H5 Workflows**: „Unterricht starten“ (PCs prüfen → Topologie prüfen → aufbauen + starten) und
  „Abgabe & Auswertung“ (optional H3-Sicherung → H6).
- **H5/H7 Semaphore als Code** (`semaphore/enaf_projekt.yml`, `playbooks/enaf_semaphore_setup.yml`):
  Reiter, Templates und Auswahllisten aus dem Repo, idempotent, Vorschau als Standard, Testmodus für Branches.
- **ENAF-Server** (`product/`): Debian-Paket `enaf-server` und Windows-Installer (Docker Desktop), richtet
  Semaphore (gepinnte Version) und das Projekt automatisch ein. Doku `docs/ENAF_Produkt.md`.
- CI (`.github/workflows/enaf-ci.yml`): Unit-Tests, Syntax-Check aller Playbooks, Integrationstest gegen
  GNS3/Cisco-Simulator, H6-Lauf mit simulierten PCs, Ende-zu-Ende-Test des Linux-Installers.

### Behoben (Ende-zu-Ende-Test am UCS-Client, 12.11.2026)
- Auswertung brach am echten PC ab: `win_powershell` gibt Ergebnisse standardmäßig nur bis Tiefe 2 zurück →
  `depth` (`enaf_eval_result_depth`, 10) in allen Aufrufen, Strukturprüfung des Ist-Stands mit klarer Meldung.
- Gratispunkte im unkonfigurierten Netz durch IOSv-Werkseinstellung (`no ip domain lookup`) → `voraussetzung`
  gilt gerätegenau; NovaTech-Schema und Generator angepasst.
- Survey-Titel mit Komma wurde abgeschnitten; der Semaphore-Planer meldet so etwas jetzt als Fehler.
- Klassenübersicht im Modus Selbstkontrolle ohne „Punkte/Note“-Kopf.
- „x konnte nicht erkannt werden“ nennt jetzt nicht gestartete/nicht auslesbare Geräte.

### Durchlauf mit den Team-Skripten (12.11.2026)
- `tests/durchlauf/`: Musterlösung und unvollständiger Schülerstand (NovaTech, x = 12) als `.cfg`/`.vpc`,
  eingespielt mit H4, gesichert mit H3, ausgewertet mit H6: 58,5/95 bzw. 95/95. VPCS-Testskript mit Wiederholung.

### Dokumentation
- `docs/H5-H7_Arbeitsprotokoll.md`, `docs/H7_Semaphore_Fork_Analyse.md`, `docs/H5_H6_H7_Anleitung.md`,
  `docs/Abhaengigkeiten_Team.md`
