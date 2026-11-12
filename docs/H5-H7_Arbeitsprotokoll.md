# ENAF – Arbeitsprotokoll H5 / H6 / H7 / O4 (Laurin Wolf)

Laufendes Protokoll aller Arbeitsschritte und Überlegungen. Neueste Einträge stehen jeweils am
Ende eines Abschnitts. Personenbezogene Daten (E-Mail, Passwörter, Noten einzelner Schüler) stehen
hier bewusst **nicht** drin.

## 0. Auftrag (aus dem Diplomarbeitsantrag, Kap. 2.4)

| Ziel | Inhalt |
|---|---|
| H5 Zentrale Verwaltung | Steuerung/Ausführung aller Automatisierungsskripte in einer zentralen Plattform (Semaphore), ohne Kommandozeile |
| H6 Plattformgestützte, zentrale Auswertung | Auslesen und Prüfen der Schüler-Topologien direkt aus Semaphore, übersichtliches Feedback |
| H7 Konsolidierung und Optimierung | Modularisierung, weniger manuelle Schritte, Anwenderfreundlichkeit |
| O4 Automatisierte Bewertung | Punktebewertung + Feedback je Aufgabe |

Zusätzliche Vorgaben (Auftrag an Claude, 12.11.2026):
- neue Funktionen immer auf einem eigenen Branch testen, erst danach nach `main`; sinnvolle Versionierung
- Server (10.40.22.164, Docker unter `/opt`) möglichst nicht verändern
- Verwaltung primär über Ansible, in Semaphore so einfach wie möglich bedienbar; Workflows ausprobieren
- Auswertung: Ergebnis direkt im Run oder als Dokument, **nicht** am Server gespeichert
- Punktesystem + Feedback mit konkreten Fehlern und Begründung
- Abhängigkeiten zu Teammitgliedern klar berichten, deren Arbeit nicht übernehmen
- Sicherheit/Datenschutz einhalten
- Machbarkeit eines Semaphore-Forks abschätzen, ggf. maßgeschneiderte Version umsetzen
- lieferbares Produkt mit gängigem Installer (Linux, danach Windows)

---

## 1. Bestandsaufnahme (12.11.2026)

### 1.1 Repository `htl3r-2158/ENAF_Ansible_Playbook`
- H1 (Henry): `h1_*`, Rollen `gns3vm_v4/v6`; H2 (Henry): `h2_*`, Rolle `gns3topo`, `topologies/`, `tools/gns3_to_yaml.py`
- H3/H4 (Mattias): `gns3_config_backup.yml`, `gns3_config_restore.yml`, `gns3_discover.yml`
- Server: `site.yml`, Rollen `docker`, `stacks`, `stacks/semaphore/docker-compose.yml`
- Bisher **keine Tags**, keine CI, keine Branches außer `main`. Branch-Protection ist bei privatem Repo
  im Free-Plan nicht verfügbar (HTTP 403) → Absicherung über Pull Requests + CI-Checks statt Sperre.
- Wichtig für mich: Die H2-Rolle sucht **rekursiv alle `*.yml` unter `topologies/`** und bietet sie als
  Topologie an. Bewertungsschemata dürfen deshalb **nicht** in `topologies/` liegen → eigener Ordner
  `evaluation/` mit gleichem relativen Pfad (`evaluation/klasse1/plf_vorbereitung_novatech.yml`).

### 1.2 Server 10.40.22.164 (nur gelesen, nichts verändert)
- Ubuntu, Semaphore **v2.19.17** als Container (`semaphoreui/semaphore:latest`, SQLite), Port 3000
- Ansible core 2.20.10 im Container; Collections u. a. `ansible.windows`, `cisco.ios`, `ansible.netcommon`; `pywinrm` vorhanden
- Ressourcen: **2 vCPU, 1,6 GB RAM, Root-Disk 11 GB zu 85 % belegt (1,6 GB frei)**
  → auf dem Server kann nichts gebaut werden (kein Go-/Node-Build, keine zusätzlichen großen Images)
- `/opt/semaphore/container-data/tmp/enaf_backups` existiert (H3-Ablage)

### 1.3 Semaphore-Funktionen (API-Doku v2.19.17 ausgewertet)
- Templates haben `view_id` (Reiter), `survey_vars` (Typen: string, int, **enum**, secret, text), `git_branch`
  (**Branch pro Template überschreibbar** → Test-Templates auf Feature-Branch ohne zweites Repository)
- `type: build/deploy` + `build_template_id` + `autorun` → einfache Verkettung in der Community-Edition
- `/project/{id}/workflows` existiert in der API, ist aber im Quellcode (`pro/api/projects/workflows.go`) nur
  ein **Stub der Pro-Version** („Workflows are a Pro feature“). In der CE liefert GET eine leere Liste, POST 404.
  → Workflows in der CE: (a) Playbook-Ebene mit `import_playbook`, (b) Build→Deploy-`autorun`.

### 1.4 Lokale Testumgebung
- WSL Ubuntu + venv mit ansible-core 2.20.11 (offline aus Wheels installiert, da WSL kein Internet hat)
- PowerShell 5.1 lokal → Konsolen-Skript kann gegen einen simulierten Router (Python-Telnet-Server) getestet werden

---

## 2. Entscheidungen und Überlegungen

### 2.1 Wie werden die Geräte ausgewertet? (Variantenvergleich)

| Variante | Pro | Contra | Ergebnis |
|---|---|---|---|
| **Konsole (Telnet über GNS3-Konsolenport) vom Schüler-PC aus** | funktioniert unabhängig davon, was Schüler konfiguriert haben (auch ohne IP/SSH), H3 hat das Verfahren schon erprobt, kein Port nach außen nötig | Bildschirm-Scraping, Prompt-Erkennung nötig | **gewählt** |
| SSH (`cisco.ios`, network_cli) | sauberes Ansible-Modul | braucht erreichbare Management-IP + Zugangsdaten, die Schüler erst konfigurieren (oder falsch konfigurieren) → Auswertung würde an genau den Fehlern scheitern, die sie finden soll | verworfen |
| GNS3-API (Config-Dateien) | kein Konsolenzugriff | IOSv speichert die Config im NVRAM des qcow2-Images, die API liefert sie nicht | nur für **Topologie-Integrität** (Geräte, Links, Status) verwendet |
| RESTCONF/NETCONF (O2) | strukturierte Daten | IOSv 15.9 kann kein RESTCONF; Schüler müssten es aktivieren | verworfen |

Zusätzlich zur Running-Config werden **VPCS** (Endgeräte, `show ip`) ausgelesen, weil Aufgabe 5 der
NovaTech-Topologie die Endgeräte-Konfiguration verlangt. Funktionale Tests (`ping`) sind als eigener
Check-Typ vorgesehen, weil „Konfiguration sieht richtig aus“ ≠ „Netz funktioniert“.

Die Auswertung selbst (Parser + Regeln) läuft **auf dem Controller in Python** (Ansible-Filter-Plugin,
nur Standardbibliothek): testbar mit Unit-Tests, keine zusätzlichen Pakete im Semaphore-Container
(`ciscoconfparse`, `ttp` sind dort nicht installiert und der Server soll nicht verändert werden).

### 2.2 Bewertungsschema (Rubric) pro Topologie
- Datei `evaluation/<klasse>/<topologie>.yml`, gleicher Name wie die Topologie → Semaphore-Survey zeigt
  dieselbe Auswahl wie H2.
- **Deklarativ**, damit Lehrende/Topologie-Autoren (H8: Theo, Nikola) ohne Programmierung Checks schreiben:
  Kategorien → Checks → `points`, `devices`, Typ, Erwartung, `warum` (Begründung), `hinweis` (Tipp).
- **Parameter** wie die Katalognummer `x` der NovaTech-Angabe werden per Jinja in die Erwartungen
  eingesetzt. `x` wird automatisch aus der Konfiguration erkannt (Regex auf ein eindeutiges Interface)
  und kann pro PC/Survey überschrieben werden.
- **Topologie-Integrität** (alle Geräte/Links aus `topologies/…yml` vorhanden, Geräte gestartet) wird
  automatisch aus der H2-Topologiedatei abgeleitet – dafür muss niemand Checks schreiben.

### 2.3 Punktesystem (O4)
- Jeder Check hat Punkte **pro Gerät** (bei 9 Geräten × 1 Punkt = 9 Punkte für „Hostname“) → Teilpunkte
  ergeben sich automatisch und nachvollziehbar.
- Kategorien entsprechen den Aufgaben der Angabe (Grundkonfiguration, Adressierung, Routing, …) →
  Feedback „je Aufgabe“ wie in O4 gefordert.
- Notenschlüssel im Schema konfigurierbar, Standard (österr. Notenskala):
  ≥ 89 % Sehr gut, ≥ 76 % Gut, ≥ 63 % Befriedigend, ≥ 50 % Genügend, sonst Nicht genügend.
- **Negativ-Checks** (z. B. „Provider hat keine Route in private Netze“) für typische Denkfehler.

### 2.4 Feedback
Jeder nicht bestandene Check liefert: Gerät, **was erwartet** wurde, **was gefunden** wurde, **warum**
das eine Fehlkonfiguration ist, optional einen Hinweis. Zusätzlich Diagnosen, z. B. „IP stimmt, aber
Interface ist `shutdown`“ oder „IP stimmt nicht, gehört aber zum richtigen Netz → falsche Hostadresse“.

### 2.5 Wo landet das Ergebnis? (Datenschutz)
- **Im Semaphore-Run**: kompakte Übersichtstabelle (PC, Punkte, %, Note) + Feedback je PC.
- **Dokument** (HTML) wahlweise am **Schüler-PC** (`C:\ENAF\Auswertung\…`) und/oder für die Lehrkraft –
  **nicht** auf dem Server (Vorgabe). Auf dem Controller wird nichts unter `/tmp/semaphore` abgelegt.
- Identifikation nur über PC-Name aus dem Inventory, keine Schülernamen. Passwörter/Hashes aus der
  Running-Config werden **vor jeder Ausgabe maskiert**; die Konsolen-Abfrage läuft mit `no_log`.
