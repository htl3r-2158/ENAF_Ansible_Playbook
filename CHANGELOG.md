# Changelog

Versionierung nach [Semantic Versioning](https://semver.org/lang/de/): `MAJOR.MINOR.PATCH`.
Ein Release entsteht durch einen Tag `vX.Y.Z` auf `main` (Workflow `.github/workflows/enaf-release.yml`);
`product/VERSION` muss dazu passen. Änderungen kommen über Feature-Branches + Pull Request (CI muss grün sein).

## [0.1.0] - unveröffentlicht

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

### Dokumentation
- `docs/H5-H7_Arbeitsprotokoll.md`, `docs/H7_Semaphore_Fork_Analyse.md`, `docs/H5_H6_H7_Anleitung.md`,
  `docs/Abhaengigkeiten_Team.md`
