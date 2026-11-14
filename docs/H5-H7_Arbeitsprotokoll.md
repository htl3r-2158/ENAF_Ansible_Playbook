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

---

## 3. Umsetzung H6/O4 – Auswertung (12.11.2026)

### 3.1 Topologien der Kollegen (Topologien.zip)
Ausgewertet (nur gelesen, nicht ins Repo übernommen – das ist H2/H8-Arbeit):

| Topologie | Klasse | Was die Auswertung können muss |
|---|---|---|
| PLF_Vorbereitung_NovaTech | 1 | Parameter x (Katalognummer), Grundkonfig, IPs, statische Routen, VPCS, Pings |
| Statisches_Default_Routing_Berlin_Paris | 1 | IPs nach Regeln „erste/letzte gültige“, Routen mit Rückweg |
| Uebungsblatt_01_VLAN_RoaS_EtherChannel | 3 | VLANs (bei VTP **nicht** in der Running-Config → `show vlan brief`), Trunks, Subinterfaces, DHCP-Clients (Adresse aus Netz statt fix), STP-Root, Bonus VTP/LACP |
| Wiederholung_Linz_Graz_Salzburg | 3 | zusätzlich RIPv2, Summenrouten mit Exit-Interface, DHCP-Relay, vorgegebene Passwörter |
| Foederationsnetz_StarTrek | 3 | zusätzlich ACLs, DHCP-Relay, Multilayer-Switch; Passwörter vorgegeben (für den Konsolenzugang nötig!) |

**Folgerung:** Neben festen Check-Typen braucht es einen generischen Typ `ausgabe` (Regex auf die Ausgabe
eines `show`-Befehls), `vpcs` mit `netz`/`ab` für DHCP, `route` mit `interface` für Exit-Interface-Routen,
Bonus-Kategorien (zählen nicht zum Maximum) und `zugang.passwoerter` im Schema.

### 3.2 Gebaut
| Datei | Zweck |
|---|---|
| `playbooks/h6_auswertung.yml` | Einstieg (Semaphore-Template), Play 1 je PC, Play 2 Klassenübersicht |
| `roles/enaf_eval/files/Get-EnafDeviceState.ps1` | Sammler am PC: GNS3-API + Konsolen **parallel** (RunspacePool), IOS + VPCS, `show`-Befehle (Whitelist `^show …`), Pings |
| `roles/enaf_eval/filter_plugins/enaf_eval.py` | Parser (IOS-Config, `show ip int brief`, VPCS), Checks, Punkte, Note, Text/HTML |
| `roles/enaf_eval/tasks/{main,pc,overview}.yml` | Ablauf, block/rescue je PC, Übersicht |
| `evaluation/klasse1/plf_vorbereitung_novatech.yml` | 95 Punkte, 7 Kategorien = 7 Aufgaben der Angabe |
| `evaluation/klasse1/statisches_default_routing_berlin_paris.yml` | 36 Punkte |
| `evaluation/klasse3/uebungsblatt_01_vlan_roas_etherchannel.yml` | inkl. Bonus A/B |
| `tests/unit/*`, `tests/sim/gns3_sim.py` | Unit-Tests, GNS3-/Cisco-Simulator |

Check-Typen: `hostname`, `config` (muss / eines_von / darf_nicht), `abschnitt`, `interface`, `route`,
`keine_route`, `default_gateway`, `vpcs`, `ping`, `ausgabe`; dazu `typische_fehler` (erklärt, was
stattdessen konfiguriert wurde, z. B. „enable password statt enable secret“).

### 3.3 Tests
1. **Unit-Tests** (12): Musterlösung x=5 und x=17 → 100 %; fehlerhafte Lösung → jede eingebaute Fehlerart
   wird mit der richtigen Diagnose erkannt; Passwörter/Hashes erscheinen weder im Log-Text noch im HTML.
2. **Simulator** (Python: GNS3-API + Telnet-Konsolen mit Setup-Dialog, Konsolen-/enable-Passwort,
   Telnet-IAC-Sequenzen): PowerShell-Sammler liest 13 Geräte in 3,5 s (zweiter Lauf 1,1 s).
   Ergebnis aus Simulator-Daten **identisch** mit dem direkten Ergebnis (77,5/95).
   Log des Simulators: es kamen nur `enable/disable/exit/terminal length/show …/ping` an – nie ein
   Konfigurationsbefehl; die Konsole wird zurückgesetzt (`disable` bzw. Logout).
3. **ansible-playbook in WSL** mit Test-Inventory (Ist-Stand aus JSON): kompletter Lauf inkl. Übersicht;
   zusätzlich mit einem absichtlich unerreichbaren PC.
4. **Semaphore** (Test-Repository → Branch `feature/h6-auswertung`, Template „TEST · H6 Auswertung“):
   Checkout, Collections, Schema-Auswahl funktionieren. Der UCS-Client war vom Server aus **nicht
   erreichbar** (WinRM „Host is unreachable“) → echter Gerätetest steht noch aus.

### 3.4 Gefundene und behobene Probleme
| Problem | Ursache | Lösung |
|---|---|---|
| Sammler: HTTP 404 auf GNS3-API | PowerShell 5.1 gibt ein JSON-Array von `Invoke-RestMethod` als **ein** Objekt in die Pipeline → `$proj.project_id` enthielt alle IDs | Antwort explizit mit `foreach` zerlegen |
| Ping-Phase 28 s statt 3 s | Prompt-Muster nach `ping` erwartete genau einen Zeilenumbruch | Muster `(?s)Success rate is.*\n<prompt>#` |
| „enable secret fehlt“ ohne Erklärung | Schüler hatte `enable password` | `typische_fehler` im Schema |
| Default-Route als „überlappende Route“ gemeldet | 0.0.0.0/0 überlappt alles | /0 bei der Diagnose ausnehmen; zusätzlich „richtiger Next-Hop, falsches Netz“ erkennen |
| Ausgeschalteter PC bricht Lauf ab, keine Übersicht | Ansible beendet das Playbook, wenn alle Hosts eines Plays ausfallen | `ignore_unreachable` + `block/rescue`, PC erscheint als FEHLER in der Übersicht |
| Leeres `delegate_to` | wird vor `when` ausgewertet | `delegate_to: "{{ host or 'localhost' }}"` |
| Zeilenenden | Git `core.autocrlf=true` auf Windows | Commits mit `autocrlf=input`; Vorschlag `.gitattributes` (siehe H7) |

### 3.5 Semaphore-Befunde
- Templates in v2.19.17 haben **kein** `git_branch`-Feld → Branch-Tests über ein zweites Repository
  „ENAF Test-Branch“ (additiv, wird nach dem Merge entfernt).
- Inventory „UCS Client“ zeigt auf `inventory/ucs.yml`, das in `main` gelöscht wurde (Commit 12d4bab) → an Team melden.
- Semaphore gibt Debug-Listen im JSON-Format aus → Lesbarkeit; Lösung über Umgebungsvariable
  `ANSIBLE_CALLBACK_RESULT_FORMAT=yaml` nur für die eigenen Templates (siehe H5).

---

## 4. Umsetzung H5/H7 – Zentrale Verwaltung und Konsolidierung (12.11.2026)

### 4.1 Workflows
Semaphore-Workflows sind in der CE nicht verfügbar (Pro-Stub, siehe 1.3). Umgesetzt als Playbooks:
- `enaf_unterricht_starten.yml`: Play 1 WinRM-Test (`ignore_unreachable`, ausgeschaltete PCs per `meta: end_host`
  aus dem Ablauf), Play 2 H2-Rolle `check`, Play 3 H2-Rolle `build` + Geräte starten. Die Rolle von Henry wird
  per `include_role` genutzt, nichts kopiert (Modularisierung, H7).
- `enaf_abgabe_auswertung.yml`: `import_playbook` von H3 (optional, Datenschutz-Standard aus) und H6.
  Getestet: Variablen von `import_playbook` haben Vorrang vor Play-Variablen des importierten Playbooks.

### 4.2 Semaphore als Code
- `semaphore/enaf_projekt.yml` (Soll) + Rolle `enaf_semaphore` (Python-Planer: Soll vs. Ist → API-Aktionen).
- Auswahllisten werden aus `topologies/` und `evaluation/` erzeugt → neue Datei committen = neuer Eintrag im Dropdown.
- Vorschau als Standard, `enaf_semaphore_apply=true` zum Anwenden; Test-Kopien mit Präfix, eigenem Reiter
  „TEST“ und Repository „ENAF Test-Branch“; Team-Templates nur nach Zustimmung einem Reiter zuordnen.
- Getestet in einer **lokalen Semaphore 2.19.17 in WSL** (Binary aus dem offiziellen Release, Prüfsumme geprüft;
  Docker Desktop startete auf dem Entwicklungs-PC nicht – Fehler im „Model Runner“): Vorschau → Anwenden
  (5 Reiter, 5 Templates) → zweiter Lauf „alles OK“. Das Setup-Template läuft auch **innerhalb** von Semaphore
  (Token aus Variable Group). Erkenntnisse: Secrets erscheinen nur in der Detail-Abfrage der API; Templates
  haben `task_params.skip_galaxy_install` (nur für die Offline-Testumgebung genutzt); mehrere Variable Groups
  je Template (`environment_ids`) funktionieren → `ANSIBLE_CALLBACK_RESULT_FORMAT=yaml` für lesbare Logs.
- 7 Unit-Tests für den Planer (Neuanlage, Idempotenz, Änderungen, Fehler, Test-Präfix, Reiter-Zuordnung).

### 4.3 CI und Versionierung
- `.github/workflows/enaf-ci.yml` auf jedem Push/PR: Unit-Tests (20), Syntax-Check **aller** Playbooks,
  Integrationstest Sammler ↔ Simulator unter **pwsh/Linux** (der Sammler ist damit plattformübergreifend
  geprüft), H6-Lauf mit simulierten PCs, PowerShell-Syntax, **Ende-zu-Ende-Test des Linux-Installers**.
- Versionierung: Feature-Branch → PR → `main`; Releases per Tag `vX.Y.Z` (SemVer), `CHANGELOG.md`,
  Release-Workflow baut `.deb` + Windows-ZIP + SHA256SUMS.
- Branch-Protection ist im Free-Plan für private Repos nicht verfügbar → Regel „nur über PR mit grüner CI“
  ist Teamabsprache.

## 5. Fork-Analyse und Produkt (12.11.2026)

### 5.1 Fork
Ergebnis der Nutzwertanalyse (`docs/H7_Semaphore_Fork_Analyse.md`): **kein Code-Fork** (38 % vs. 92 % für
Konfiguration als Code). Hauptgründe: keine Wartung nach Projektende (N4), 24 Upstream-Releases in 90 Tagen,
mehrere Sicherheits-Advisories 2026, Open-Core (Pro-Funktionen nicht im offenen Code), Server zu klein für Builds.
Die „maßgeschneiderte Version“ ist daher die **ENAF-Edition**: gepinntes Upstream-Image + Selbsteinrichtung +
Installer. Für Selbstkontrolle durch Schüler wäre später ein kleines Portal über die API der richtige Weg.

### 5.2 Produkt „ENAF-Server“
| Teil | Inhalt |
|---|---|
| `product/stack/docker-compose.yml` | Semaphore `v2.19.17` gepinnt, SQLite, Volumes, Log-Rotation |
| `product/stack/bootstrap.yml` | läuft **im** Container (Ansible ist dort vorhanden) → identisch für Linux und Windows; legt Projekt-Skelett an, erzeugt API-Token als Secret, startet „ENAF Semaphore einrichten“ |
| `product/linux/` | Debian-Paket `enaf-server` (systemd, CLI `enaf`, Zufalls-Geheimnisse in `/etc/enaf/enaf.env` 0600) |
| `product/windows/` | `Install-ENAF.ps1`/`Uninstall-ENAF.ps1` für Docker Desktop |

Tests: Bootstrap gegen eine frische lokale Semaphore (Skelett + Idempotenz); `.deb` gebaut und Inhalt geprüft;
**CI-Ende-zu-Ende**: Installation auf frischem Ubuntu 24.04 → Setup mit dem privaten Repo → 5 Reiter,
5 Templates, Dropdowns per API geprüft → zweiter Lauf „OK“ → Backup → Neustart → Deinstallation: **grün**.
Windows: Skripte syntaktisch geprüft (PowerShell 5.1 und 7); **nicht** Ende-zu-Ende getestet, weil Docker
Desktop am Entwicklungs-PC nicht startet und GitHub-Windows-Runner keine Linux-Container können.

## 6. Offene Punkte (Stand 12.11.2026, 03:40)
- Echter Gerätetest von H6 am UCS-Client: Client war vom Server aus nicht erreichbar, danach auch der Server
  selbst nicht mehr (Netzwerk/VPN) → nachholen, dann PR mergen.
- TEST-Templates der Workflows in der Team-Semaphore anlegen (geht, sobald der Server erreichbar ist).
- Abhängigkeiten an das Team: `docs/Abhaengigkeiten_Team.md`.

---

## 7. Auftrag 2 (12.11.2026): Ende-zu-Ende-Test, einfaches Anlegen von Aufgaben, Handbuch

### 7.1 Neue Aufgaben einfach anlegen – Überlegungen
- **Wer legt Aufgaben an?** Lehrende, ohne Programmier- oder Git-Kenntnisse. Händisch YAML schreiben ist fehleranfällig.
- **Bester Weg: „Musterlösung erfassen“.** Die Lehrkraft löst die Topologie einmal in GNS3; ENAF liest Projekt und
  Geräte aus und erzeugt Topologie **und** Bewertungsschema. Der Selbsttest garantiert, dass die Musterlösung 100 %
  ergibt. So entsteht in Minuten ein vollständiges Schema (NovaTech: 111 Prüfpunkte).
- **Topologie** wird mit Henrys `tools/gns3_to_yaml.py` erzeugt (Wiederverwendung statt zweitem Format);
  die `.gns3`-Datei kommt über die GNS3-Controller-API (`/v2/projects/<id>/files/<datei>`), funktioniert damit
  auch mit entfernter GNS3-VM.
- **Format: YAML + JSON-Schema.** YAML erlaubt Kommentare und mehrzeilige Begründungen und ist das Format von
  Ansible und H2. JSON hätte keine Kommentare; Excel/CSV passt nicht zu verschachtelten Checks. Das JSON-Schema
  macht YAML streng (VS Code: Autovervollständigung, Tippfehler werden sofort markiert; gleiche Prüfung in CLI,
  Semaphore-Template und CI). Der eingebaute Validator kommt ohne Zusatzpakete aus.
- **Ping-Matrix aus der Musterlösung:** Erwartete Erreichbarkeit = Ergebnis in der Lösung. Erkannt beim Testen:
  „nicht erreichbar“ würde ein unkonfiguriertes Netz belohnen → nur Feedback (0 Punkte). Daraus allgemein das neue
  Feld **`voraussetzung`** (z. B. Provider-Check zählt erst mit konfiguriertem Provider) → unkonfiguriert = 0 Punkte.
- **Werkseinstellungen** (`spanning-tree mode pvst`, `vlan internal allocation policy`) werden nicht bewertet.
- **Regex lesbar halten:** eigene Maskierung nur echter Sonderzeichen statt `re.escape` (das auch Leerzeichen maskiert).

### 7.2 Umgesetzt
`playbooks/enaf_aufgabe_erfassen.yml` (Template „Neue Aufgabe aus Musterlösung“), `roles/enaf_eval/filter_plugins/enaf_aufgabe.py`
(Generator), `playbooks/enaf_aufgaben_pruefen.yml` (Template „Aufgaben prüfen“), `tools/enaf_aufgabe.py`
(neu/topologie/aus-loesung/pruefen/bewerten), `schemas/enaf-bewertung.schema.json`, Reiter „Aufgaben“,
Sammler mit Projektdatei und `show`-Befehlen für alle IOS-Geräte, VPCS-DHCP-Erkennung, CI-Schritte.

### 7.3 Ende-zu-Ende-Test
- Vorbereitet: `tests/e2e/` (Musterlösung und Fehlervariante im H3/H4-Format, VPCS-Testskript, Ablauf E1–E11).
  H4 wird mit `enaf_backup_root` aus dem Repository gespeist → am Server wird nichts abgelegt.
- **Blockiert:** Die FortiClient-VPN-Verbindung des Entwicklungs-PCs war getrennt; Semaphore-Server und UCS-Client
  waren nicht erreichbar. Teil E der Testmatrix war daher zunächst OFFEN (am selben Tag nachgeholt, siehe 8).

### 7.4 Ergebnisse
- 34 Unit-Tests, 2 Integrationstests (PowerShell 5.1 lokal, PowerShell 7 in CI), alle CI-Läufe grün.
- `docs/Testmatrix.md` (alle Testfälle mit Nachweis), `docs/ENAF_Handbuch.md` (Funktionsweise und Anwendung).

## 8. Ende-zu-Ende-Test am UCS-Client (12.11.2026, 08:50–10:10 UTC)

### 8.1 Vorgehen und Sicherheitsentscheidungen
- **Zugang:** VPN verbunden, Semaphore über die angemeldete Browser-Sitzung bedient (kein API-Token erzeugt).
  Das WinRM-Passwort des Clients wurde **nicht** verwendet – die Team-Semaphore hat es bereits als Secret in der
  Variable Group „windows“. Kein direkter Zugriff vom Entwicklungs-PC auf den Client.
- **Team-Semaphore nur ergänzt:** Reiter „TEST“ und TEST-Templates (Repository „ENAF Test-Branch“ →
  `feature/h6-auswertung`); bestehende Templates unverändert. Planer-Vorschau vorher offline geprüft.
- **Eigenes Testprojekt** `ENAF_E2E_NovaTech`, damit Henrys `PLF_Vorbereitung_NovaTech` unberührt bleibt
  (Bestandsaufnahme davor und danach mit „GNS3 Discover“: identisch).
- Vor dem ersten Gerätezugriff die Testdateien offline mit **H4s eigener Umwandlungsfunktion** geprüft (aus dem
  Playbook extrahiert) – so fiel auf, dass H4 nur Dateien mit `Current configuration` annimmt.

### 8.2 Was echte Geräte zeigten, der Simulator aber nicht
| Befund | Ursache | Entscheidung |
|---|---|---|
| Client verschwindet mitten im Lauf | Standby nach 15 min ohne Benutzereingabe (Ereignis 42) | Kein dauerhafter Eingriff am Team-Client: Hintergrundprozess hält ihn 90 min wach (`SetThreadExecutionState`); dauerhafte Lösung an Henry (H1) gemeldet |
| `'str' object has no attribute 'get'` | `win_powershell` gibt standardmäßig nur bis Tiefe 2 zurück | `depth` überall setzen + Strukturprüfung `check_state()` – lieber klarer Abbruch als stille Fehlbewertung; statischer Test, dass jeder Aufruf `depth` setzt |
| 2,5 Punkte im leeren Netz | IOSv hat `no ip domain lookup` ab Werk | `voraussetzung` gerätegenau; Check zählt erst mit richtigem Hostnamen (Schema + Generator) |
| H4-Kontrolle „Abweichung“ trotz vollständiger Config | IOSv speichert `enable secret 5` als Typ 9 (`$14$`), IOSvL2 `no ip domain-lookup` | Testdaten im echten Geräteformat (echte H3-Sicherungen haben es ohnehin) |
| Banner fehlt nach H4 | H4 überspringt `^C`-Banner absichtlich | an Mattias gemeldet; im Test eigene Version `banner` |
| VPCS-Fehler „gesetzt“, aber nicht vorhanden | VPCS lehnt Gateway außerhalb des Netzes ab | Testskript kontrolliert mit `show ip`; realistischer Fehler `.1/24` |
| `.33` auf R-ZENTRALE Gi0/1 nicht übernommen | IOSv-Verhalten (Adresse des Nachbarn), Ursache offen | aus den Gerätetests genommen, bleibt mit Testdaten abgedeckt |

### 8.3 Ergebnis
- Musterlösung: **95/95 → Sehr gut (1)**, x = 5 automatisch erkannt, Topologie 27/27, echte Pings 8/8 (#62).
- Fehlerfall: **81,5/95 → Gut (2)**, jeder gesetzte Fehler mit richtiger Diagnose und Begründung (#69).
- Unkonfiguriert: **0/95** (#56); ohne Katalognummer klare Meldung (#51); Client weg → PC als FEHLER in der Übersicht (#49).
- Aufgabe aus Musterlösung: Topologie + Schema (114 Prüfpunkte), **Selbsttest 100 %**, Ablage am PC (#63).
- Laufzeiten: Auswertung eines PCs mit 14 Geräten 50–53 s (davon ~25 s Collection-Installation in Semaphore).
- Unit-Tests 34 → 44. Testmatrix Teil E: `docs/Testmatrix.md`.

## 9. Merge und Produktivsetzung (12.11.2026, 10:52 UTC)
- Team-Review ok → PR #1 per Merge-Commit nach `main` (`0a38257`); der Feature-Branch bleibt als Nachweis bestehen.
- **Team-Semaphore produktiv gesetzt**, ohne Löschungen: Die sechs TEST-Templates der ENAF-Funktionen wurden
  umbenannt (ohne „TEST · “) und auf das Repository „ENAF Ansible Playbook“ (`main`) umgestellt. Löschen und neu
  anlegen hätte in Semaphore die Task-Historie mitgelöscht – die Tasks #44–#72 sind aber der Nachweis des
  Ende-zu-Ende-Tests. Reiter nur für Templates angelegt, die es gibt (Unterricht, Auswertung, Aufgaben); leere
  Reiter würden nur verwirren. Die Templates der Teamkollegen sind unverändert (Zuordnung zu Reitern bleibt Opt-in).
- **Bewusst behalten:** Repository „ENAF Test-Branch“, Reiter „TEST“ (ans Ende verschoben) und die
  TEST · E2E-Templates – das ist die Testumgebung für den nächsten Feature-Branch (Branch im Repository umstellen).
- **Nicht angelegt:** „ENAF Semaphore einrichten“ – braucht ein API-Token in der Variable Group „ENAF Semaphore API“,
  das ein Admin erzeugen muss.
- Smoke-Test mit dem Produktiv-Template „Aufgaben prüfen“ auf `main`: 3 Schemata, 0 Fehler (Task #73).

## 10. Durchlauf mit den Team-Skripten (12.11.2026, 11:20–11:50 UTC)
Auftrag: eine Topologie mit den Skripten der Kollegen komplett durchspielen, Musterlösung und unvollständigen Stand
als `.cfg` anlegen, auswerten, alles dokumentieren (`tests/durchlauf/README.md`).
- **Entscheidung GNS3-VM:** Henrys H1-Deploy stellt GNS3 fest auf die lokale VMware-GNS3-VM um (`engine: vmware`),
  v6 im Labormodus entfernt zusätzlich fremde Remote-Server. Am UCS-Client läuft aber die Remote-GNS3-VM am Blade.
  Rückfrage → Laurin: Remote-VM behalten. Deshalb H1 nur als Prüfung, „GNS3-VM verbunden“ über Henrys H2-Check.
- **Dateiformat:** `.cfg` im Format der H3-Sicherung unter `<root>/<pc>/<projekt>/<version>/`, damit Mattias' H4
  sie ohne Änderung lädt (nur `enaf_backup_root` per Extra-Variable). Banner mit `#`, weil H4 `^C`-Banner überspringt.
  Endgeräte als `.vpc` (H4 kann kein VPCS). Ein Generator erzeugt beide Stände reproduzierbar; ein Unit-Test
  bewertet sie vorab ohne Geräte (Vorhersage 58/95 bzw. 95/95).
- **Reihenfolge:** erst der unvollständige Stand auf frische Geräte, dann die Musterlösung darüber (H4 arbeitet im
  Merge-Modus – eine unvollständige Datei könnte eine fertige Konfiguration nicht „zurückbauen“).
- **Ergebnis:** Schülerstand 58,5/95 → Genügend (4), Musterlösung 95/95 → Sehr gut (1), jeweils x = 12 automatisch.
- **Gefunden und behoben:** VPCS verschlucken Eingaben direkt nach dem Start (Skript wiederholt jetzt); die Meldung
  „x nicht erkannt“ nennt jetzt gestoppte Geräte (fremder Lauf #74). An Mattias: H4-Kontrolle direkt nach dem Booten.

## 11. „Neue Aufgabe aus Musterlösung“ scheitert am Namen (13.11.2026)

- **Befund (Semaphore-Läufe #98, #99):** Aufgabenname `PLF_Vorbereitung_NovaTech` → Abbruch bei „Eingaben pruefen“,
  weil nur `a–z`, `0–9`, `_` erlaubt waren. Das GNS3-Projekt (`aufgabe_projekt`) darf Großbuchstaben haben, der
  Aufgabenname nicht – der Unterschied der beiden Felder war im Formular nicht erkennbar.
- **Warum überhaupt klein:** Der Aufgabenname wird zum Dateinamen (`topologies/<klasse>/<name>.yml`,
  `evaluation/<klasse>/<name>.yml`) und zum Wert in den Auswahllisten. Der Linux-Server unterscheidet Groß/Klein
  (`NovaTech.yml` ≠ `novatech.yml` → zwei Aufgaben), Windows nicht; Leerzeichen/Umlaute machen Pfade und
  Semaphore-Werte fehleranfällig. Die Regel bleibt, wird aber nicht mehr vom Lehrer verlangt.
- **Änderung:** Der Name wird jetzt automatisch umgewandelt (klein, Umlaute → ae/oe/ue, alles andere → `_`), im
  Log steht der verwendete Name. CI testet das mit `"NovaTech Auto"` → `novatech_auto`.
- **Nebenbefund (Lauf #97, H6):** In der Variable Group „windows“ steht noch `enaf_eval_project_name =
  ENAF_Durchlauf_NovaTech` aus dem Durchlauf (Abschnitt 10) → die Auswertung sucht das alte Projekt. Eintrag
  entfernen, dann wird wieder das geöffnete Projekt genommen.

## 12. Aufräumen: nur noch Team-Templates (14.11.2026)

- **Vorgabe von Laurin:** keine eigenen Test-Playbooks, Lösungen nur über Mattias' „Backup“/„Config-Recovery“
  einspielen, Änderungen nur in den Zielen H5–H7.
- **Anlass:** Für eine neue NovaTech-Erfassung hatte ich ein eigenes Testprojekt `ENAF_E2E_NovaTech` aufgebaut
  (Henrys H2, Lauf #116) und mit dem TEST-Template (H4-Playbook + eigene Lösungsdateien, #117) und dem eigenen
  VPCS-Playbook (#119) befüllt. H4 kam nur bei 2 von 8 Geräten sauber durch, die Auswertung ergab 68/95 (#120).
- **Entfernt:** Testprojekt `ENAF_E2E_NovaTech` (Henrys H2_Delete, #121), in Semaphore die TEST-Templates #18–#23,
  das Repository „ENAF Test-Branch“ und der Reiter „TEST“; im Repo `tests/e2e/` und `tests/durchlauf/`
  (samt `tests/unit/test_durchlauf.py`). Die CI-Tests der Auswertung (`tests/unit`, `tests/sim`) bleiben.
- **Nebenbefund:** Erfassung #106 (13.11.) stammt aus einem Teilstand (keine PCs, Pings, Banner; 52 statt 95 Punkte)
  und ersetzt das Repo-Schema deshalb nicht. Eine neue Erfassung braucht eine vollständige Musterlösung am Gerät,
  eingespielt über „Config-Recovery“ aus einer „Backup“-Sicherung.

## 13. Aufgaben ohne GitHub, Musterlösung über Config-Recovery (14.11.2026)

- **Auftrag:** Musterlösung soll mit den Team-Playbooks eingespielt werden (H2 baut auf, H4 spielt ein) und
  nicht über GitHub hochgeladen werden müssen; Ablage am Server. Nur eigene Dateien (H5–H7) ändern.
- **Erfassen (H7):** nach Selbsttest 100 % am Controller ablegen: `enaf_aufgaben_dir/evaluation|topologies/
  <klasse>/<name>.yml` und je Router/Switch `enaf_backup_root/<pc>/<Projekt>/musterloesung/<Gerät>.cfg` für alle
  PCs im Inventory – genau das Layout von `gns3_config_backup.yml`, darum spielt `Config-Recovery` mit Version
  `musterloesung` die Lösung ein, ohne dass Mattias' Playbook geändert wird. VPCS deckt H4 nicht ab.
- **Auswertung (H6):** sucht Schemata im Repository und am Server; der Server hat Vorrang, das Log nennt die Herkunft.
- **Unterricht starten (H5):** gibt Henrys Rolle nur `gns3topo_dir` (Server-Ordner, wenn die Topologie dort liegt).
  Henrys eigene H2-Templates bleiben bei `@topologien` (nur Repository), weil seine Playbooks nur dort lesen.
- **Auswahllisten (H5):** neue Listen `@lerntopologien` / `@auswertungen` mit Server-Aufgaben („(Server)“);
  Modus `enaf_semaphore_nur_auswahllisten` ändert nur die Werte bestehender Auswahlfelder (Template „Auswahllisten
  aktualisieren“), legt nichts an und lässt manuelle Änderungen an Templates stehen.
- **Tests:** Unit-Tests 48/48; CI erfasst im Simulator, prüft Ablage + Sicherungsformat und wertet mit dem Schema
  vom Server aus.

## 14. Alle Templates des Schul-Semaphore in `enaf_projekt.yml` (14.11.2026)
**Auftrag:** alle fehlenden Templates aus dem UCS-Semaphore (Henry, Mattias, Laurin) in die Datei eintragen.

**Vorgehen:**
1. Live-Stand über die API gelesen (nur lesend): 19 Templates, Reiter Unterricht/Auswertung/Aufgaben/H1_GNS3VM/H2_Topologie.
2. Vergleich: 10 Templates fehlten (H1 Check, H1 v4, H1 v6, Windows Test, H2 Check Novatec, H2 NovaTech aufbauen,
   Backup, Config-Recovery, GNS3 Discover, Update). Henrys H2-Einträge hießen anders als live
   (`H2_Check_Topologie`/`H2_Build_Topologie`, Reiter `H2`) – ein „Anwenden“ hätte Duplikate angelegt.
3. Einträge 1:1 wie live übernommen (Name, Playbook, Inventory, Variable Groups, Argumente, Survey inkl. Texte).
   Henrys H2-Einträge auf die Live-Namen/-Felder gebracht (kleine Anpassung, an Henry gemeldet).
4. Planer erweitert: `environment` darf eine Liste sein (H1-Templates nutzen windows + ENAF Secrets).
5. Reiter-Reihenfolge so gewählt, dass die Positionen live passen (nur „Server“ ist neu).
6. Prüfung offline gegen eine Kopie des Live-Stands: alle 13 Team-Templates „OK“ (keine Änderung), neu nur
   „ENAF Semaphore einrichten“ und „Auswahllisten aktualisieren“, geändert nur eigene Auswahllisten/Texte.
7. Installer: Variable Group `standard` (Template „Update“). CI prüft die neuen Reiter und Team-Templates.

**Nicht gemacht:** in Semaphore selbst nichts geändert; Henrys/Mattias' Playbooks unverändert.

## 15. Variable Groups in `enaf_projekt.yml` (14.11.2026)
**Auftrag:** Variable Group `standard` auch in der Projektdatei anlegen, damit alles gleich funktioniert.

- Neuer Abschnitt `variablen_gruppen` (windows, ENAF Secrets, standard) mit Variablen/Umgebung ohne Secrets.
- Planer `enaf_sem_env_actions`: legt nur **fehlende** Gruppen an; bestehende werden nie geändert, weil dort
  Passwörter/Secrets stehen, die nur in der Oberfläche gepflegt werden (Datenschutz/Sicherheit).
- Vorschau meldet keinen Fehler, wenn eine Gruppe erst beim Anwenden entsteht; Anwenden legt sie vor den Templates an.
- „ENAF Semaphore API“ bleibt beim Installer (braucht ein API-Token, das ich nicht erzeuge).
- Prüfung gegen den Live-Stand: alle drei Gruppen existieren → keine Aktion. Unit-Tests 56/56.
