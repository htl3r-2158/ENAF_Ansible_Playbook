# ENAF – Handbuch: Wie das Tool funktioniert und wie man es anwendet

Enterprise Network Automation Framework · Diplomarbeit HTL Rennweg 2026/27 · Teil H5/H6/H7/O4 (Laurin Wolf)

Dieses Handbuch erklärt ENAF von oben nach unten: **was** es tut, **wie** es intern arbeitet und **wie** man es als
Lehrkraft, Aufgaben-Autor:in, Administrator:in oder Entwickler:in benutzt. Detail-Dokumente sind jeweils verlinkt.

---

## 1. Was ist ENAF?

ENAF ist eine **zentrale Lernplattform für Netzwerktechnik-Labore mit GNS3**. Aus einem Webbrowser heraus kann eine
Lehrkraft:

1. auf allen Schüler-PCs eines Raums eine **Lerntopologie aufbauen** (Router, Switches, PCs, Kabel, Angabe-Texte),
2. die Schüler die Aufgabe in GNS3 lösen lassen,
3. alle Lösungen **automatisch auswerten**: Punkte, Note und für jeden Fehler eine Erklärung
   (*erwartet / gefunden / Diagnose / warum ist das falsch*),
4. **neue Aufgaben** anlegen, indem sie die Topologie einmal selbst löst – das Bewertungsschema entsteht daraus automatisch.

Niemand braucht dafür eine Kommandozeile. Alles läuft über die Web-Oberfläche **Semaphore UI**, die Logik steckt in
**Ansible-Playbooks** in einem **Git-Repository**.

| Rolle | macht | braucht |
|---|---|---|
| Lehrkraft | Unterricht starten, auswerten, Aufgaben erfassen | Browser, Semaphore-Login |
| Schüler:in | löst die Aufgabe in GNS3, liest Feedback | GNS3 am Labor-PC |
| Aufgaben-Autor:in | baut Topologien, prüft Bewertungsschemata | GNS3, GitHub (Web) |
| Administrator:in | installiert/aktualisiert den ENAF-Server, pflegt PCs und Secrets | Linux-Server oder Windows mit Docker |
| Entwickler:in (Team) | erweitert Playbooks, Tests, CI | Git, Python, Ansible |

---

## 2. Architektur

```
                         ┌──────────────────────────── ENAF-Server ────────────────────────────┐
 Lehrkraft (Browser) ───►│ Semaphore UI (Upstream-Image, Version gepinnt)                       │
                         │  ├─ Reiter: Unterricht · Auswertung · Aufgaben · Konfig. · Einr. · Server
                         │  ├─ Ansible führt Playbooks aus dem Git-Repository aus ◄── git clone ─┼── GitHub-Repo
                         │  └─ Secrets (WinRM-Passwort, API-Token) verschlüsselt                 │   (Playbooks, Topologien,
                         └──────────────┬───────────────────────────────────────────────────────┘    Bewertungsschemata)
                                        │ WinRM (5985/5986)
                 ┌──────────────────────┼──────────────────────┐
                 ▼                      ▼                      ▼
          Schüler-PC 1            Schüler-PC 2   …       Schüler-PC n      (Windows, GNS3-GUI geöffnet)
          GNS3-Controller ──API──► GNS3-VM (lokal oder auf ESXi) ──► IOSv / IOSvL2 / VPCS
                 └─ Telnet auf die Gerätekonsolen (Auslesen, Pings)
```

- **Semaphore** ist nur die Oberfläche und der Ausführer. Es speichert Templates, Verlauf und Secrets.
- **Das Repository** enthält alles Fachliche: Playbooks (Was passiert?), Topologien (Was wird gebaut?),
  Bewertungsschemata (Was wird geprüft?). Änderungen = Commit; Semaphore holt bei jedem Lauf den aktuellen Stand.
- **Die Schüler-PCs** werden per WinRM angesprochen. Alle Skripte laufen dort **im Speicher** – es wird nichts
  installiert. Der Zugang zum lokalen GNS3 wird zur Laufzeit aus der `gns3_server.ini` des angemeldeten
  Benutzers gelesen; das GNS3-Passwort verlässt den PC nicht.

### Die Ziele und ihre Bausteine

| Ziel | Was | Playbook / Rolle | Verantwortlich |
|---|---|---|---|
| H1 | GNS3-VM bereitstellen | `h1_*`, Rollen `gns3vm_v4/v6` | Henry |
| H2 | Topologie aus YAML aufbauen | `h2_*`, Rolle `gns3topo`, `topologies/` | Henry |
| H3 | Router-Konfigurationen sichern | `gns3_config_backup.yml` | Mattias |
| H4 | Konfigurationen einspielen | `gns3_config_restore.yml` | Mattias |
| **H5** | Zentrale Verwaltung: Workflows, Semaphore als Code | `enaf_unterricht_starten.yml`, `enaf_abgabe_auswertung.yml`, `enaf_semaphore_setup.yml`, Rolle `enaf_semaphore`, `semaphore/enaf_projekt.yml` | Laurin |
| **H6/O4** | Auswertung mit Punkten und Feedback | `h6_auswertung.yml`, Rolle `enaf_eval`, `evaluation/` | Laurin |
| **H7** | Konsolidierung: Aufgaben-Generator, Prüfwerkzeug, CI, Installer | `enaf_aufgabe_erfassen.yml`, `enaf_aufgaben_pruefen.yml`, `tools/enaf_aufgabe.py`, `schemas/`, `product/`, `.github/` | Laurin |
| H8 | Lerntopologien und Angaben | `topologies/`, Angaben | Theo, Nikola |

---

## 3. Bedienung für Lehrende

### 3.1 Die Oberfläche
Nach der Anmeldung im Projekt **ENAF** gibt es diese Reiter:

| Reiter | Templates | Wofür |
|---|---|---|
| **Unterricht** | Unterricht starten · Abgabe & Auswertung | der normale Stundenablauf |
| **Auswertung** | H6 Auswertung · H6 Selbstkontrolle (ohne Punkte) | Auswertung einzeln starten |
| **Aufgaben** | Neue Aufgabe aus Musterlösung · Aufgaben prüfen · Auswahllisten aktualisieren | eigene Aufgaben erstellen |
| **Server** | ENAF Semaphore einrichten | Verwaltung |
| **H1_GNS3VM** | – (H1-Templates stehen unter *All*) | PCs / GNS3 VM vorbereiten (Henry) |
| **H2_Topologie** | H2_Check_Topology · H2_Build_Topology · H2_Delete_Topologie | Lerntopologien (Henry) |
| *All* | zusätzlich: H1 Check · H1 v4 · H1 v6 · Windows Test · H2 Check Novatec · H2 NovaTech aufbauen · Backup · Config-Recovery · GNS3 Discover · Update | Templates ohne eigenen Reiter |

Ein Template startet man mit ▶ (*Run*). Es erscheint ein Formular mit Auswahllisten (z. B. „Lerntopologie“).
Der Verlauf jedes Laufs (Log) bleibt unter *History* abrufbar.

### 3.2 Eine Unterrichtsstunde
1. **Unterricht starten** → Lerntopologie wählen → optional „Nur diese PCs“ (z. B. `raum076` oder `r076-pc03`) → Run.
   ENAF prüft, ob die PCs erreichbar sind, ob GNS3 bereit ist, baut die Topologie und startet die Geräte.
   Ausgeschaltete PCs werden gemeldet, der Rest läuft weiter. Gibt es das Projekt schon, bleibt die Arbeit der
   Schüler:innen standardmäßig erhalten.
2. Schüler:innen öffnen in GNS3 *File → Open project* und bearbeiten die Angabe.
3. **Abgabe & Auswertung** → dieselbe Aufgabe wählen → Run. Optional „Configs vorher am Server sichern“ (H3).
4. Im Log steht pro PC das Ergebnis, am Ende die **Klassenübersicht**:

```
PC r076-pc03 | Projekt PLF_Vorbereitung_NovaTech | x=5
ERGEBNIS: 77.5 / 95 Punkte (81.6 %) -> Gut (2)
  Parameter: x = 5 (Katalognummer, automatisch erkannt: 14 von 14 Fundstellen)
3. Router-Schnittstellen  [20/24 P]
  [FEHL] R-ZENTRALE Gi0/1 (V-EMP)
      x R-ZENTRALE: erwartet Gi0/1 172.31.5.34 255.255.255.252 aktiv (no shutdown)
        gefunden: Gi0/1 172.31.5.33 255.255.255.252
        Diagnose: richtiges Netz, aber falsche Hostadresse (erwartet .34)
        Warum: Im /30-Transfernetz 172.31.5.32 gibt es nur die Hosts .33 und .34 …
...
PC               Projekt                          Punkte       %  Note
r076-pc03        PLF_Vorbereitung_NovaTech       77.5/95    81.6  Gut (2)
r076-pc04        -                                     -       -  FEHLER: PC per WinRM nicht erreichbar
```
`[OK]` erfüllt · `[TEIL]` auf einem Teil der Geräte erfüllt · `[FEHL]` nicht erfüllt. Der Lauf ist **rot**, wenn ein
PC gar nicht ausgewertet werden konnte – nie wegen schlechter Punkte.

### 3.3 Übungsstunde: Selbstkontrolle
**H6 Selbstkontrolle (ohne Punkte)** zeigt nur „erfüllt / nicht erfüllt“ mit Feedback und legt am Schüler-PC eine
Feedback-Seite ab (`C:\ENAF\Auswertung\<Projekt>_<Datum>.html`). Hinweis: Auf geteilten Labor-PCs vor der
nächsten Klasse löschen.

### 3.4 Neue Aufgabe anlegen (ohne Programmieren)
1. Topologie in GNS3 bauen, Angabe-Texte als Textfelder ins Projekt schreiben, **die Aufgabe einmal selbst lösen**.
   Projekt offen lassen, alle Geräte gestartet.
2. **Neue Aufgabe aus Musterlösung**: PC, GNS3-Projekt, Klasse, Name (z. B. `vlan_grundlagen`) angeben.
   - Katalognummer in der Angabe? → „Parameter“ `x=5` (Wert in deiner Lösung) und „Adressteile“
     `172.31.x.,10.11.x.` – ENAF ersetzt die Nummer im Schema durch `{{ x }}` und erkennt sie später bei jedem
     Schüler automatisch.
   - Konsole in der Lösung mit Passwort geschützt? → „Übungspasswörter“ angeben.
3. Der Lauf prüft: **Das Schema bewertet deine Lösung mit 100 %.** Nur dann legt er am **Semaphore-Server** ab
   (kein GitHub nötig, ersetzt eine frühere Erfassung mit gleichem Namen):
   - Bewertungsschema und Topologie unter `/tmp/semaphore/enaf_aufgaben/` (dauerhaftes Volume),
   - die Musterlösung der Router/Switches als **H3-Sicherung, Version `musterloesung`**, für jeden PC.
   Eine Kopie liegt zusätzlich am PC unter `C:\ENAF\Aufgaben\<klasse>_<name>\` (mit `LIESMICH.txt`).
4. **Auswahllisten aktualisieren** starten → die Aufgabe steht in „Unterricht starten“, „Abgabe & Auswertung“
   und „H6 Auswertung“ (Kennzeichen „(Server)“).
5. Musterlösung auf einem PC einspielen: Topologie aufbauen (Unterricht starten / H2), dann Mattias'
   **Config-Recovery** mit Version `musterloesung`. Endgeräte (VPCS) spielt Config-Recovery nicht ein.
6. Optional dauerhaft ins Repository (überlebt einen Server-Neuaufbau): Dateien laut `LIESMICH.txt` hochladen.

Was automatisch geprüft wird: Grundkonfiguration, alle Interface-Adressen (auch Subinterfaces und SVIs),
Switchport-/Trunk-/ACL-/Helper-Einstellungen je Interface, statische Routen, Default-Gateway, Routing-Protokolle,
DHCP, ACLs, NAT, VLANs, EtherChannel, VTP, Endgeräte (feste IP oder DHCP) und eine Ping-Matrix (was in der
Musterlösung erreichbar ist, muss erreichbar sein). Werkseinstellungen geben keine Punkte; „nicht erreichbar“
zählt nur als Feedback.

### 3.5 Konfigurationen sichern und einspielen (H3/H4)
**Backup** liest die Router-Konfigurationen eines Projekts aus und legt sie am Server ab (optional auch am PC).
**Config-Recovery** spielt eine Sicherung zurück (Merge). Details: Doku von Mattias.

---

## 4. Wie die Auswertung arbeitet

```
Semaphore ─ WinRM ─► Schüler-PC: Get-EnafDeviceState.ps1 (im Speicher)
                       1. GNS3-API: Projekt, Geräte, Kabel (Topologie-Kontrolle)
                       2. alle Gerätekonsolen PARALLEL: show running-config, show ip interface brief,
                          zusätzliche show-Befehle aus dem Schema, VPCS: show ip
          ◄── Ist-Stand (JSON, nur im Speicher) ──
Semaphore: Parameter erkennen (x) → Schema füllen → zweiter Aufruf am PC: Pings → Checks → Punkte → Note
          → Text im Log (+ optional HTML am PC)
```

**Nur lesend.** An die Geräte gehen ausschließlich `enable`, `terminal length`, `show …`, `ping`, `disable`/`exit`.
Hat ENAF selbst `enable` ausgeführt oder sich an der Konsole angemeldet, stellt es den vorgefundenen Zustand wieder
her. Das ist mit einem Simulator nachgewiesen (Protokoll aller empfangenen Befehle, siehe Testmatrix).

**Bewertungsschema** (`evaluation/<klasse>/<aufgabe>.yml`): Kategorien = Aufgaben der Angabe, darin Checks.
Ein Check hat einen **Typ**, die **Geräte**, **Punkte pro Gerät** und die Begründung **warum**:

| Typ | prüft | Beispiel-Diagnose bei Fehler |
|---|---|---|
| `hostname` | Hostname | „kein Hostname (Standard Router)“ |
| `config` | Zeilen der Running-Config (muss / eines_von / darf_nicht) | „enable password statt enable secret verwendet“ |
| `abschnitt` | Unterbefehle eines Abschnitts (`line vty`, `interface …`, `router ospf`) | „es fehlt ^login“ |
| `interface` | IP/Maske, aktiv | „richtiges Netz, falsche Hostadresse“, „Maske falsch (/24 statt /26)“, „shutdown“ |
| `route` / `keine_route` | statische Routen | „falsche Netzadresse“, „falscher Next-Hop“, „nur Exit-Interface“ |
| `default_gateway` | `ip default-gateway` | „kein Default-Gateway konfiguriert“ |
| `vpcs` | IP/Präfix/Gateway/DNS oder DHCP-Netz | „Adresse liegt im Netz 10.12.5.0/25 statt 10.12.5.128/25“ |
| `ping` | Erreichbarkeit | „10.12.5.129: nicht erreichbar“ |
| `ausgabe` | Ausgabe eines `show`-Befehls | z. B. VLAN fehlt in `show vlan brief` |

**Punkte und Note:** Punkte gelten pro Gerät (Teilpunkte entstehen automatisch). Bonus-Kategorien zählen zusätzlich.
Notenschlüssel (Standard, je Schema änderbar): ≥ 89 % Sehr gut, ≥ 76 % Gut, ≥ 63 % Befriedigend, ≥ 50 % Genügend.
**Voraussetzungen** (`voraussetzung: <check>`) verhindern Gratispunkte: Ein unkonfiguriertes Netz bekommt 0 Punkte.

**Parameter:** Werte wie die Katalognummer `x` werden aus der Konfiguration erkannt (Mehrheitsentscheid über alle
passenden Adressen; uneinheitlich → Warnung) oder beim Start vorgegeben.

**Topologie-Kontrolle:** Aus der H2-Datei wird automatisch geprüft, ob alle Geräte vorhanden/gestartet sind und alle
Kabel an den richtigen Ports stecken („falscher Port“, „Kabel fehlt“).

---

## 5. Aufgaben-Format (für Autor:innen)
- **YAML mit JSON-Schema** (`schemas/enaf-bewertung.schema.json`). Begründung, Aufbau und alle Felder:
  `evaluation/README.md`.
- **VS Code**: Erweiterung *YAML* (Red Hat) installieren – dank der ersten Zeile jeder Datei gibt es
  Autovervollständigung und rote Unterstreichung bei Tippfehlern.
- **Prüfen**: Template „Aufgaben prüfen“ oder `python3 tools/enaf_aufgabe.py pruefen`. Liegt eine
  `<aufgabe>.loesung.json` daneben, wird zusätzlich geprüft, dass die Musterlösung 100 % ergibt.
- **Werkzeug** (`tools/enaf_aufgabe.py`): `neu`, `topologie`, `aus-loesung`, `pruefen`, `bewerten` (mit HTML-Bericht).

---

## 6. Betrieb (Administration)

### 6.1 Installation eines ENAF-Servers
- **Linux** (Ubuntu 24.04): `sudo apt install ./enaf-server_<version>_all.deb`, dann `sudo enaf setup`.
- **Windows** (Docker Desktop mit Linux-Containern): `Install-ENAF.ps1` als Administrator.
- Beides installiert Semaphore in fester Version und richtet das Projekt automatisch aus dem Repository ein
  (Reiter, Templates, Auswahllisten). Details, Befehle, Deinstallation: `docs/ENAF_Produkt.md`.
- Warum kein eigener Semaphore-Fork: `docs/H7_Semaphore_Fork_Analyse.md`.

### 6.2 Nach der Installation (einmalig)
1. Als `admin` anmelden, Passwort ändern (Linux: `sudo enaf passwort` zeigt das Startpasswort).
2. *Variable Groups*: `windows` → Secret `windows_password`; `ENAF Secrets` → `vault_ansible_password`
   (H1/H2 im Labor), optional `enaf_eval_passwords` (Konsolen-Passwörter der Angaben, als Liste).
3. Labor-PCs in `inventory/labor.yml` pflegen (pro Raum eine Gruppe) – je PC einmal
   `bootstrap/Enable-AnsibleWinRM.ps1` als Administrator ausführen.

### 6.3 Semaphore als Code
`semaphore/enaf_projekt.yml` beschreibt Reiter, Templates und Formularfelder. Template **ENAF Semaphore einrichten**:
erst *Nur Vorschau* (zeigt NEU / GEÄNDERT / OK), dann *Anwenden*. Die Datei enthält **alle** Templates des Teams
(Henry H1/H2, Mattias H3/H4, Laurin H5–H7) genau so wie im Schul-Semaphore – eine Neuinstallation hat damit dasselbe
Projekt. Auch die Variable Groups (`windows`, `ENAF Secrets`, `standard`) stehen dort: fehlende werden angelegt,
bestehende nie verändert (Secrets/Passwörter nur in der Oberfläche eintragen). Wer ein Template in der Oberfläche ändert, trägt die Änderung auch dort ein, sonst setzt *Anwenden* sie
zurück (die Vorschau zeigt das als GEÄNDERT). Auf einer bestehenden Installation braucht das
Template einmalig ein API-Token als Secret `semaphore_api_token` (Benutzer-Menü → API Tokens).

### 6.4 Updates, Sicherung
- Semaphore-Version: Linux `sudo enaf update v2.19.22` (macht vorher ein Backup), Windows Tag in `enaf.env` ändern.
  Sicherheitshinweise: https://github.com/semaphoreui/semaphore/security/advisories
- Datenbank sichern: `sudo enaf backup` → `/var/backups/enaf/`.
- ENAF selbst aktualisiert sich über Git: Semaphore holt bei jedem Lauf den Stand von `main`.

---

## 7. Entwicklung und Qualität (Team)
- **Branch-Workflow**: `git switch -c feature/<thema>` → Commit → Push. GitHub Actions („ENAF CI“) prüft:
  Unit-Tests, alle Bewertungsschemata, Syntax aller Playbooks, Integrationstests gegen den GNS3/Cisco-Simulator
  (PowerShell 7 unter Linux), kompletten H6-Lauf und „Aufgabe erfassen“ mit simulierten PCs, Ende-zu-Ende-Test des
  Linux-Installers. In Semaphore testen: beim Repository **ENAF Test-Branch** den Branch auf den Feature-Branch
  stellen und TEST-Kopien anlegen (Setup im Testmodus: `enaf_semaphore_name_prefix='TEST · '`,
  `enaf_semaphore_single_view=TEST`, `enaf_semaphore_repository='ENAF Test-Branch'`); die **TEST · E2E**-Templates
  bleiben dafür im Reiter „TEST“.
  Dann Pull Request → `main`. Nach dem Merge laufen die Produktiv-Templates (Reiter Unterricht/Auswertung/Aufgaben)
  automatisch mit dem neuen Stand von `main`.
- **Releases**: Tag `vX.Y.Z` auf `main` (SemVer, `CHANGELOG.md`) → Release-Workflow baut `.deb` + Windows-ZIP.
- **Tests lokal**: `python -m unittest discover -s tests/unit`, `python -m unittest discover -s tests/integration`
  (braucht PowerShell). Simulator allein: `python tests/sim/gns3_sim.py --scenario broken --password cisco`.
- **Test am echten Client** nur mit den Team-Templates: H2 (Topologie), H3 „Backup“, H4 „Config-Recovery“,
  dann H6 „Auswertung“. Eigene Test-Playbooks gibt es nicht mehr (entfernt am 14.11.2026). Ergebnisse früherer
  Tests: `docs/Testmatrix.md` (Teil E und Durchlauf, 12.11.2026).
- **Konsolen-Passwörter im Test**: Die Auswertung braucht die Übungspasswörter (`zugang.passwoerter` im Schema oder
  Secret `enaf_eval_passwords`). Die NovaTech-Angabe nennt keine – im Test wurde `cisco` als Extra-Variable übergeben.

---

## 8. Sicherheit und Datenschutz
- Keine Passwörter im Repository; Secrets nur in Semaphore (verschlüsselt). Installer erzeugen Zufallspasswörter.
- Auswertung: Konfigurationen nur im Speicher, Ausgaben mit `no_log`, Passwörter/Hashes vor jeder Ausgabe maskiert,
  **keine Ergebnisdateien am Server** (nur Log; HTML optional auf Windows-PCs).
- Identifikation nur über PC-Namen, keine Schülernamen.
- Nur lesende Befehle an die Geräte (Whitelist `show …` für Schema-Befehle).
- Rechte: Semaphore kennt keine Rechte pro PC → Schüler:innen bekommen keinen eigenen Semaphore-Zugang.
- Workflow „Abgabe & Auswertung“: Server-Sicherung (H3) ist standardmäßig **aus**.

---

## 9. Fehlerbehebung

| Meldung im Log | Ursache | Lösung |
|---|---|---|
| `PC per WinRM nicht erreichbar` | PC aus, Netzwerk, WinRM-Dienst | PC einschalten; einmalig `Enable-AnsibleWinRM.ps1`; Template „Windows Test“ |
| `GNS3-Server … nicht erreichbar - ist GNS3 geöffnet?` | GNS3-GUI nicht gestartet (der lokale Server läuft nur mit der GUI) | GNS3 am PC öffnen |
| `Projekt '…' existiert, ist aber nicht geöffnet` | Projekt zu | in GNS3 öffnen |
| `Kein Prompt innerhalb von 90 s` | Gerät bootet noch (IOSv braucht einige Minuten) | warten oder `enaf_eval_timeout=300` |
| `Passwort unbekannt` | Konsole geschützt, Passwort nicht hinterlegt | `zugang.passwoerter` im Schema oder Secret `enaf_eval_passwords` |
| `x … konnte nicht erkannt werden` | Gerät (noch) nicht konfiguriert | Katalognummer beim Start angeben |
| `ACHTUNG uneinheitlich` bei x | Schüler hat verschiedene Nummern verwendet | Ergebnis prüfen, x vorgeben |
| `Topologie: Kabel fehlt / falscher Port` | Kabel umgesteckt oder gelöscht | Verkabelung laut Angabe |
| Aufgaben prüfen: `unbekanntes Feld "punkt"` | Tippfehler im Schema | Feldname korrigieren (VS Code zeigt es an) |
| Semaphore: `Failed to install requirements` | kein Internet für Ansible Galaxy | Internet am Server, oder Template-Option „Skip Galaxy“ |
| PC mitten im Lauf `Host is unreachable` | Windows-Standby (am UCS-Client nach 15 min ohne Eingabe) | Standby am Lab-PC abschalten (H1); für Tests „TEST · E2E PC wach halten“ |
| `Ist-Stand vom PC unvollstaendig … depth` | Rückgabetiefe von `win_powershell` zu klein (eigene Playbook-Kopie?) | `enaf_eval_result_depth` ≥ 6 (Standard 10) |
| Nach H4-Wiederherstellung „Banner fehlt“ | H4 überspringt Banner (`^C`-Format) | Banner von Hand setzen; Hinweis an H4 ist gemeldet |
| `zählt erst, wenn „…“ auf diesem Gerät erfüllt ist` | Check mit `voraussetzung` (z. B. `no ip domain lookup` hat IOSv ab Werk) | erst die Voraussetzung lösen (meist Hostname) |

---

## 10. Grenzen und Ausblick
- Cisco IOS/IOSv/IOSvL2 und VPCS (Multi-Vendor ist laut Antrag Nicht-Ziel N3).
- Geräte müssen laufen und das Projekt am PC geöffnet sein.
- Selbstkontrolle durch Schüler:innen mit eigenem Zugang braucht ein kleines Portal über die Semaphore-API
  (Rechte pro PC) – siehe Fork-Analyse, Variante C.
- Gemeinsame Konsolen-Rolle für H3/H4/H6 (derzeit ähnlicher Code an zwei Stellen) – Absprache im Team.

## 11. Begriffe
| Begriff | Bedeutung |
|---|---|
| Template | in Semaphore gespeicherter Startknopf für ein Playbook mit Formular (Survey) |
| Survey | Formularfelder beim Start (Auswahllisten, Text, Secret) |
| Variable Group | Variablen und Secrets für Templates (früher „Environment“) |
| Inventory | Liste der PCs (Gruppen = Räume) |
| Playbook / Rolle | Ansible-Ablauf / wiederverwendbarer Baustein |
| Topologie (H2) | YAML-Bauplan eines GNS3-Projekts (`topologies/`) |
| Bewertungsschema | YAML mit Checks, Punkten, Begründungen (`evaluation/`) |
| Check / Prüfpunkt | eine Bedingung / ein Check auf einem Gerät |
| Musterlösung | von der Lehrkraft gelöste Topologie, Grundlage für das automatisch erzeugte Schema |
