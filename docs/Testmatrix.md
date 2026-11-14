# ENAF – Testmatrix H5 / H6 / H7 / O4

Stand: 12.11.2026, nach dem Ende-zu-Ende-Test am UCS-Client · Branch `feature/h6-auswertung` · Status: **OK** bestanden · **FEHLER** nicht bestanden ·
**OFFEN** noch nicht durchgeführt. Jede Zeile nennt Ebene, Umgebung und Nachweis (Test-ID, CI-Lauf, Semaphore-Task).

## Testebenen und Umgebungen

| Ebene | Umgebung | Wie ausführen |
|---|---|---|
| U – Unit | Python 3.12 (Windows) und CI (Ubuntu 24.04) | `python -m unittest discover -s tests/unit` |
| I – Integration | PowerShell 5.1 (Windows) / PowerShell 7 (CI) gegen GNS3/Cisco-Simulator | `python -m unittest discover -s tests/integration` |
| A – Ansible | ansible-core 2.20 (WSL, CI) mit simulierten PCs | `tests/sim/inventory.yml` + `tests/sim/make_state.py` |
| S – Semaphore | lokale Semaphore 2.19.17 (WSL) und Team-Semaphore 2.19.17 | Templates/Tasks |
| P – Produkt | GitHub Actions Ubuntu 24.04 mit Docker | CI-Job `produkt` |
| E – Ende-zu-Ende | UCS-Client (Windows 11, GNS3 2.2.61, GNS3-VM auf ESXi, IOSv 15.9 / IOSvL2 / VPCS) über Team-Semaphore | entfernt am 14.11.2026 (nur Team-Templates) |

## A. Auswertung (H6/O4)

| ID | Ebene | Testfall | Erwartet | Ergebnis | Nachweis |
|---|---|---|---|---|---|
| A01 | U | Interface-Namen normalisieren (Gi0/1, gi 0/1, Gi0/0.10, vlan1, e0, Po1) | Langform | OK | `TestHelpers.test_norm_iface` |
| A02 | U | Passwörter/Hashes maskieren (enable secret, password 7, username secret) | keine Geheimnisse in Text/HTML | OK | `test_mask_secrets`, `test_text_and_html_do_not_leak_secrets` |
| A03 | U | IOS-Config parsen (Hostname, Interfaces, Routen, Banner, line-Abschnitte) | korrekte Struktur | OK | `test_parse_ios` |
| A04 | U | VPCS `show ip` unkonfiguriert / DHCP | IP=None bzw. dhcp=True | OK | `test_parse_vpcs_unconfigured`, `TestGeneratorKlasse3` |
| A05 | U | Schema-Befehle nur `show …` | `reload` abgelehnt | OK | `test_commands_only_show` |
| A06 | U | Musterlösung NovaTech x=5 | 95/95, Sehr gut | OK | `test_solution_full_score` |
| A07 | U | Katalognummer automatisch erkennen (x=17) | x=17, 100 % | OK | `test_param_detection_other_number` |
| A08 | U | Katalognummer vorgeben (falsches x) | < 60 % | OK | `test_param_override` |
| A09 | U | 7 typische Fehler mit Diagnose (falsche Hostadresse, shutdown, falsche Netzadresse, Provider-Route privat, fehlendes Gateway, enable password, PC im falschen Netz, Gerät nicht erreichbar) | je richtige Diagnose | OK | `test_broken_feedback` |
| A10 | U | Unkonfiguriertes Netz | **0 Punkte** (keine Gratispunkte) | OK | `test_unconfigured_gets_no_free_points` |
| A11 | U | Topologie-Kontrolle: Kabel auf falschem Port | genau 1 Fehler „falscher Port“ | OK | `test_topology_check` |
| A12 | U | Alle Schemata laden/füllen, jeder Check hat „warum“ | ohne Fehler | OK | `test_all_rubrics_load_and_render` |
| A13 | A | H6-Lauf mit 2 simulierten PCs | 95/95 Sehr gut und 77,5/95 Gut, Klassenübersicht | OK | CI-Schritt „Kompletter Ansible-Lauf H6“ |
| A14 | A | H6 mit absichtlich ausgeschaltetem PC | PC als FEHLER in Übersicht, Rest bewertet, Lauf rot | OK | WSL-Lauf, Semaphore lokal Task 2 |
| A15 | A | Selbstkontrolle (`show_points=false`, x vorgegeben) | keine Punkte/Note im Log | OK | WSL-Lauf |
| A16 | U | Ist-Stand mit abgeschnittenen Daten (win_powershell-Tiefe) | klare Fehlermeldung statt Fehlbewertung | OK | `TestStateCheck` |
| A17 | U | Voraussetzung gerätegenau, IOSv-Werkseinstellung `no ip domain lookup` | keine Gratispunkte | OK | `TestPreconditionPerDevice`, `test_unconfigured_gets_no_free_points` |
| A18 | U | Jeder ENAF-Aufruf von win_powershell setzt `depth` ≥ 6 | statische Prüfung | OK | `TestWinPowershellDepth` |

## B. Sammler am PC (PowerShell, nur lesend)

| ID | Ebene | Testfall | Erwartet | Ergebnis | Nachweis |
|---|---|---|---|---|---|
| B01 | I | 13 Geräte parallel auslesen (8 IOS, 5 VPCS) | alle ok, < 120 s | OK (3,5 s; 2. Lauf 1,1 s) | lokal + `test_full_cycle` |
| B02 | I | IOS-Setup-Dialog, Konsolen-Login, falsches dann richtiges Passwort, enable secret | Prompt erreicht | OK | `test_full_cycle` |
| B03 | I | Telnet-Steuersequenzen (IAC) | herausgefiltert | OK | Simulator sendet IAC |
| B04 | I | gestopptes Gerät | „nicht gestartet“ | OK | `test_full_cycle` |
| B05 | I | **nur lesende Befehle** an die Konsolen | nur enable/disable/exit/terminal/show/ping | OK | Simulator-Log `/_log` |
| B06 | I | Konsole zurücksetzen | `disable` bzw. Logout | OK | Simulator-Log (16× disable, 16× logout) |
| B07 | I | Passwort nie im Transcript | – | OK | `test_full_cycle` |
| B08 | I | Pings IOS + VPCS | korrekt erkannt, schnell | OK (Fehler gefunden: 28 s → 3,5 s) | lokal |
| B09 | I | Ergebnis Simulator = Ergebnis Testdaten | identische Punkte | OK (77,5 = 77,5) | `test_full_cycle` |
| B10 | I | Projektdatei `.gns3` über API, `show`-Befehle für alle IOS (`*`) | geliefert | OK | `test_capture` |
| B11 | I | Plattformen | PowerShell 5.1 und 7 | OK | lokal + CI |

## C. Neue Aufgabe aus Musterlösung (H7)

| ID | Ebene | Testfall | Erwartet | Ergebnis | Nachweis |
|---|---|---|---|---|---|
| C01 | U | Schema aus NovaTech-Lösung (x=5), bewertet x=5/17/31 | 100 % jeweils | OK | `test_solution_100_percent_for_any_x` |
| C02 | U | Fehlerhafte Lösung mit erzeugtem Schema | eingebaute Fehler erkannt | OK | `test_broken_detected` |
| C03 | U | Parameter-Ersetzung nur in Mustern | 172.31.{{ x }}., 81.217.64.33 unverändert | OK | `test_parameter_templated` |
| C04 | U | Klasse-3-Funktionen: VLANs, Trunk/Native, Access, Router-on-a-Stick, DHCP-Pool/excluded, ACL, OSPF, STP-Priorität, Default-Gateway, DHCP-Client | alle Checks erzeugt | OK | `TestGeneratorKlasse3.test_features` |
| C05 | U | Werkseinstellungen (spanning-tree mode pvst …), shutdown-Interfaces | keine Checks | OK | `test_features` |
| C06 | U | Ping „in Lösung nicht erreichbar“ | 0 Punkte, nur Feedback | OK | `test_unconfigured_gets_no_ping_points` |
| C07 | U | Schülerfehler mit Klasse-3-Schema | genau 3 erwartete Fehler | OK | `test_student_errors` |
| C08 | U | YAML-Ausgabe: Schema-gültig, Modeline, einzeilige Listen | gültig | OK | `test_yaml_roundtrip_and_schema` |
| C09 | U | Musterlösung zum Ablegen | ohne Hashes/Passwörter/Projektdatei | OK | `test_loesung_masked` |
| C10 | I | Erfassen gegen Simulator: Projektdatei → Henrys Konverter → Topologie | 14 Geräte, 13 Kabel, **identisch mit Henrys Original** | OK | `test_capture` |
| C11 | I | Erfassen: Ping-Matrix, Schema, Selbsttest | 100 %, schema-gültig | OK | `test_capture` |
| C12 | A | Playbook `enaf_aufgabe_erfassen.yml` (simulierter PC) | 4 Dateien, Selbsttest 100 % | OK | WSL + CI-Schritt |
| C13 | U | CLI `pruefen` alle / Tippfehler `punkt:` | 0 Fehler / Exit 1 mit Hinweis | OK | `test_pruefen_all`, `test_pruefen_finds_typo` |
| C14 | U | CLI `bewerten` mit HTML | Text + HTML | OK | `test_bewerten` |
| C15 | A | Template-Playbook `enaf_aufgaben_pruefen.yml` | 3 Schemata OK | OK | WSL |
| C16 | – | Prüfwerkzeug findet echten Fehler im VLAN-Schema (Komma im Titel) | Fehler gemeldet | OK → behoben | `tools/enaf_aufgabe.py pruefen` |

## D. Zentrale Verwaltung / Semaphore als Code (H5)

| ID | Ebene | Testfall | Erwartet | Ergebnis | Nachweis |
|---|---|---|---|---|---|
| D01 | U | Planer: neues Projekt | alle Reiter + Templates NEU | OK | `test_new_project` |
| D02 | U | Planer: Idempotenz | 2. Lauf ohne Aktion | OK | `test_idempotent` |
| D03 | U | Planer: Änderungen erkennen (Playbook, Survey) | PUT mit Feldnamen | OK | `test_detects_changes` |
| D04 | U | Planer: unbekanntes Inventory | Fehler | OK | `test_unknown_names_are_errors` |
| D05 | U | Test-Präfix, eigenes Repository, ein Reiter „TEST“ | korrekt | OK | `test_test_prefix_uses_test_repository`, `test_single_test_view` |
| D06 | U | Team-Templates nur Reiter zuordnen (Opt-in) | nur view_id geändert | OK | `test_assign_existing_only_view` |
| D07 | S | Lokale Semaphore 2.19.17: Vorschau → Anwenden → erneut | 5 Reiter + 5 Templates, dann „alles OK“ | OK | WSL-Semaphore |
| D08 | S | Setup-Template läuft **in** Semaphore (Token aus Variable Group) | Vorschau OK | OK | lokale Semaphore Task |
| D09 | S | Mehrere Variable Groups je Template (`environment_ids`) → YAML-Ausgabe | lesbares Log | OK | lokale Semaphore Task |
| D10 | A | Workflow-Import: `import_playbook`-Variablen vor Play-Variablen | Vorrang | OK | WSL-Test |
| D11 | S | Team-Semaphore: Test-Repository auf Feature-Branch, TEST-Template | Checkout + Schema ok | OK | Team-Semaphore Task #44, #45 |
| D12 | S | Team-Semaphore: TEST-Kopien aller ENAF-Templates (Reiter TEST) über die API, Planer-Vorschau ohne Fehler | 1 Reiter, 8 neu, 1 geändert | OK | Team-Semaphore, Templates 13–20 |
| D13 | U | Planer: Komma in ungequotetem Survey-Titel | als Fehler gemeldet | OK (echter Fehler in `enaf_projekt.yml` gefunden und behoben) | `test_comma_in_unquoted_title_is_reported`, `test_project_config_has_no_broken_survey_fields` |
| D14 | S | Produktivsetzung nach dem Merge: TEST-Templates in Produktivnamen umbenannt, Repository → main, Reiter Unterricht/Auswertung/Aufgaben | 6 Templates, Task-Historie erhalten, Team-Templates unverändert | OK | Team-Semaphore, Merge-Commit `0a38257` |
| D15 | S | Smoke-Test Produktiv-Template „Aufgaben prüfen“ auf main | 3 Schemata, 0 Fehler | OK (1 s) | Team-Semaphore Task #73 (`0a38257`) |

## E. Ende-zu-Ende am UCS-Client (echte Geräte)

Ablauf: ehemals `tests/e2e/` (am 14.11.2026 entfernt, Ergebnisse bleiben hier dokumentiert). Projekt `ENAF_E2E_NovaTech` (NovaTech, x = 5), Übungspasswort `cisco`.

| ID | Schritt | Erwartet | Ergebnis | Semaphore-Task |
|---|---|---|---|---|
| E0 | Bestandsaufnahme „GNS3 Discover“ (Team-Template, nur lesend) | Projekte am Client | OK: Henrys `PLF_Vorbereitung_NovaTech` geöffnet, gestoppt; Konsolen auf der Remote-GNS3-VM 192.168.10.181 | #47 |
| E1 | WinRM zum Client | ok | OK | #46 |
| E2 | Unterricht starten (H1-Prüfung + H2 + Geräte starten) | 14 Geräte, 13 Kabel, gestartet | OK: GNS3 2.2.61, Server „vm“ (192.168.10.181), Templates gefunden, 14 Geräte, 13 Verbindungen, 50 Zeichnungen, Kontrolle OK, alle gestartet (22 s) | #48 |
| E3a | H6 unkonfiguriert ohne Katalognummer (1. Versuch) | – | Client ging mitten im Lauf in den Standby → PC als FEHLER „nicht erreichbar“ in der Übersicht, Lauf rot (Fehlerbehandlung bestätigt) | #49 |
| E3d | Client-Diagnose (nur lesend) | Ursache | Standby nach 15 min ohne Benutzereingabe (Netzbetrieb), Ereignis 42 „entering sleep“ um 09:09 UTC; Zeitzone des PCs UTC−8 | #52 |
| E3w | PC für 90 min wach halten (Hintergrundprozess, Energieoptionen unverändert) | Anforderung aktiv | OK: `powercfg /requests` zeigt powershell.exe unter SYSTEM | #54 |
| E3 | H6 unkonfiguriert ohne Katalognummer | FEHLER „x nicht erkannt“ | OK: „x (Katalognummer) konnte nicht erkannt werden – bitte beim Start vorgeben“, Lauf rot (36 s) | #51 |
| E4a | H6 unkonfiguriert, x=5 (1. Versuch) | 0 Punkte | **FEHLER** → behoben: `'str' object has no attribute 'get'` – win_powershell gibt nur bis Tiefe 2 zurück (H-14) | #53 |
| E4b | H6 unkonfiguriert, x=5 (2. Versuch) | 0 Punkte | **FEHLER** → behoben: 2,5/95 – IOSv hat `no ip domain lookup` ab Werk (H-15) | #55 |
| E4 | H6 unkonfiguriert, x=5 | 0 Punkte, Topologie 27/27 | OK: 0/95, Topologie-Kontrolle 27/27 (14 Geräte, 13 Verbindungen), 51 s | #56 |
| E5v | VPCS konfigurieren (Musterlösung) | 5 VPCS | OK: 5/5 (21 s) | #58 |
| E5a | Musterlösung einspielen (H4, 1. Versuch) | 8/8 Router | Konfiguration vollständig, keine Router-Fehlermeldung, aber H4-Kontrolle **ABWEICHUNG** → behoben in den Testdateien: IOSv 15.9 wandelt `enable secret 5` in Typ 9 (`$14$`), IOSvL2 schreibt `no ip domain-lookup` (H-16) | #57 |
| E5 | Musterlösung einspielen (H4, Testdateien im echten Geräteformat) | 8/8 Router, Kontrolle ohne Abweichung | OK: 8 von 8 wiederhergestellt, Kontrolle „stimmt überein“ bei allen, 3 min 6 s | #59 |
| E6a | H6 Musterlösung (x automatisch, Passwort `cisco`) | nur Abzug „Banner“ (H4 überspringt `^C`-Banner) | OK: **91/95 → Sehr gut (1)**; x = 5 automatisch erkannt (15/15 Fundstellen); einziger Abzug „Banner fehlt“ auf 8 Geräten (8 × 0,5); Pings 8/8 echt; 50 s | #60 |
| E6h | Banner nachziehen (H4 Version `banner`, `enaf_fail_on_error=false`) | Banner gesetzt | OK: keine Router-Fehlermeldung; H4-Kontrolle meldet die `#`-Zeile erwartungsgemäß als fehlend (Anzeige `^C`) | #61 |
| E6 | H6 Musterlösung komplett | 95/95 Sehr gut, x=5 erkannt | OK: **95/95 (100 %) → Sehr gut (1)**, alle 7 Kategorien voll, Topologie 27/27, x = 5 automatisch (15/15) | #62 |
| E7 | Neue Aufgabe aus Musterlösung (x=5, Muster `172.31.x.,10.11.x.,10.12.x.,10.13.x.`, Passwort `cisco`) | Selbsttest 100 %, Dateien am PC | OK: Topologie 14 Geräte/13 Verbindungen (Henrys Konverter), Schema mit 114 Prüfpunkten/74 Punkten, Parameter x = 5, **Selbsttest 100 %**, Ablage `C:\ENAF\Aufgaben\klasse1_e2e_novatech\` mit LIESMICH.txt (1 min 35 s); Pings vom Webserver in private Netze als „nicht erreichbar, 0 Punkte“ erkannt (Provider ohne private Routen) | #63 |
| E8v | VPCS-Fehler (Laptop-Entwicklung `.1` statt `.129`) | gesetzt | OK | #65 |
| E8 | Fehler einspielen (H4 Version `fehler`, Passwort `cisco`, `enaf_fail_on_error=false`) | Fehler gesetzt | TEILWEISE: R-PROVIDER, SW-EMPFANG und bei R-ZENTRALE Gi0/2 `shutdown` + Route `.0` gesetzt; **R-ZENTRALE Gi0/1 blieb auf `.34`** – IOSv übernimmt `.33` (Adresse des direkt verbundenen Nachbarn R-EMPFANG) auch im 2. Versuch nicht, ohne Meldung, die H4 erkennt (Beobachtung, siehe I); `no …`-Zeilen erwartungsgemäß als „fehlend“ gemeldet | #64, #68 |
| E8va | VPCS-Fehler `.1/25` mit Gateway `.254` (1. Fassung) | gesetzt | **FEHLER im Testskript** → behoben: VPCS lehnt ein Gateway außerhalb des Netzes ab, das Skript meldete trotzdem ok (H-17) | #65 |
| E8vb | VPCS-Fehler `.1/24` (Kontrolle per `show ip`) | gesetzt | OK: `10.12.5.1/24` bestätigt | #67 |
| E9 | Abgabe & Auswertung mit H3-Sicherung (`enaf_abgabe_sichern=true`) | H3-Sicherung, Fehler mit Diagnose | OK: H3 „8 von 8 Routern gesichert“ (Container `/tmp/semaphore/enaf_backups/win-client/ENAF_E2E_NovaTech/2026-11-12_09-56-07`); H6 83,5/95 → Gut (2) mit allen tatsächlich gesetzten Fehlern (Laptop-Fehler war noch nicht gesetzt, s. E8va) | #66 |
| E9b | Abgabe & Auswertung ohne Sicherung (Standard) | H3 übersprungen, alle Fehler mit Diagnose | OK: **81,5/95 → Gut (2)**; erkannt: SW-EMPFANG „enable password statt enable secret“, R-ZENTRALE Gi0/2 „shutdown – no shutdown fehlt“, SW-EMPFANG ohne Default-Gateway, Laptop „Adresse liegt im Netz 10.12.5.0/24 statt 10.12.5.128/25“, R-ZENTRALE „Route mit falscher Maske/Netzadresse“, R-PROVIDER Route ins private Netz, 2 Pings „nicht erreichbar“; Summe der Abzüge 13,5 = 95 − 81,5 | #69 |
| E10 | H6 Selbstkontrolle | ohne Punkte, HTML am PC | OK: keine Punkte/Note im Log, Übersicht „110/118 Checks erfüllt“, Feedback-Seite unter `C:\ENAF\Auswertung` am PC; Kopfzeile der Übersicht nannte noch „Punkte/Note“ → behoben (H-18) | #70 |
| E11 | Testprojekt entfernen (H2) | gelöscht | OK: „Projekt 'ENAF_E2E_NovaTech' geloescht“ (7 s) | #71 |
| E12 | Endzustand (GNS3 Discover) | wie vor dem Test | OK: nur Henrys `PLF_Vorbereitung_NovaTech` geöffnet, unverändert (1 gestartet, 13 gestoppt) | #72 |

**Zusammenfassung Teil E:** Der komplette Ablauf H1-Prüfung → H2-Aufbau → H6 leer → H4-Musterlösung → H6 95/95 →
Aufgabe erfassen (Selbsttest 100 %) → Fehler → H3+H6 mit Diagnosen → Selbstkontrolle → H2-Entfernen läuft auf echten
Geräten (IOSv 15.9, IOSvL2 15.2, VPCS) über die Team-Semaphore. Gefunden und behoben wurden dabei 2 Fehler im Auswerter
(H-14, H-15), 1 kosmetischer (H-18) und 4 in den Testdaten/-skripten (H-12, H-16, H-17, Survey H-13); Hinweise an das Team
stehen in `docs/Abhaengigkeiten_Team.md` (Standby/Zeitzone am Client, H4 und Banner).

## F. Produkt / Installer (H7)

| ID | Ebene | Testfall | Erwartet | Ergebnis | Nachweis |
|---|---|---|---|---|---|
| F01 | P | `.deb` bauen | Paket mit Dienst, CLI, Stack | OK (9 KB) | CI `produkt` |
| F02 | P | Installation auf frischem Ubuntu 24.04 (Docker CE) | Dienst läuft, Semaphore antwortet | OK | CI 43141759056 |
| F03 | P | `enaf setup` mit privatem Repository (Job-Token) | 5 Reiter, 5 Templates, Dropdowns ≥ 3 Einträge | OK | CI 43141759056 |
| F04 | P | zweites `enaf setup` | Setup-Lauf meldet nur OK | OK | CI 43141759056 |
| F05 | P | `enaf backup`, Neustart, Deinstallation | Backup-Datei, Dienst weg | OK | CI 43141759056 |
| F06 | S | Bootstrap gegen frische Semaphore, zweimal | Skelett, dann keine Änderung | OK | WSL-Semaphore Port 3001 |
| F07 | U | Windows-Installer: PowerShell-Syntax 5.1/7 | 0 Fehler | OK | lokal + CI |
| F08 | E | Windows-Installer mit Docker Desktop | Semaphore + Projekt | OFFEN (Docker Desktop am Entwicklungs-PC startet nicht; GitHub-Windows-Runner können keine Linux-Container) | – |

## G. CI-Läufe (GitHub Actions „ENAF CI“)

| Lauf | Commit | Inhalt | Ergebnis |
|---|---|---|---|
| 43140141554 | 758ea74 | Unit, Syntax, Integration (pwsh), H6-Lauf | OK |
| 43141759056 | c12d1cf | + Installer Ende-zu-Ende | OK |
| 43142338361 / 43142345308 | cdecd06 | push / pull_request | OK |
| 43145636452 / 43145640058 | d7254d5 | + Aufgaben-Generator, Schemaprüfung, Erfassen-Playbook | OK |
| 43146413628 / 43146417136 | 5f1b879 | + Voraussetzungen, E2E-Bausteine | OK |
| 43192464404 / 43192475764 | 9a2bbf0 | + Fixes aus dem E2E-Test (depth, Voraussetzung gerätegenau) | OK |
| 43193491031 / 43193497266 | 6726522 | + E2E-Testdaten im echten Geräteformat | OK |
| 43196580233 / 43196584864 | d3ef361 | + VPCS-Kontrolle | OK |
| 43198247499 / 43198252082 | 7202b33 | Stand des Merges (PR #1 → main, `0a38257`) | OK |

## H. Während der Tests gefundene und behobene Fehler

| Nr. | Fehler | Ursache | Behebung |
|---|---|---|---|
| 1 | HTTP 404 im Sammler | PowerShell 5.1 gibt JSON-Arrays als ein Objekt in die Pipeline | Antwort mit `foreach` zerlegen |
| 2 | Ping-Phase 28 s | Prompt-Muster zu streng | `(?s)Success rate is.*\n<prompt>#` |
| 3 | Default-Route als „überlappend“ gemeldet | 0.0.0.0/0 überlappt alles | /0 ausgenommen |
| 4 | Lauf bricht ohne Übersicht ab, wenn alle PCs aus sind | Ansible beendet Playbook | `ignore_unreachable` + `block/rescue` |
| 5 | Leeres `delegate_to` | wird vor `when` ausgewertet | `or 'localhost'` |
| 6 | Komma im Titel erzeugt falsches Feld (VLAN-Schema) | YAML-Flow-Map | Titel in Anführungszeichen; Prüfwerkzeug erkennt so etwas |
| 7 | `fail_msg` wird auch bei Erfolg ausgewertet (Ansible 2.20) | fehlendes Feld | `default()` |
| 8 | PyYAML kann Ansible-Werte nicht schreiben | Data Tagging (str-Unterklassen) | Eingaben in reine Python-Typen wandeln |
| 9 | Unkonfiguriertes Netz bekam Punkte (Abwesenheits-Checks) | Design | Feld `voraussetzung`, negative Pings 0 Punkte |
| 10 | Unlesbare Regex (`switchport\ mode\ trunk`) | `re.escape` maskiert Leerzeichen | eigene Maskierung nur von Sonderzeichen |
| 11 | Setup-Lauf in Offline-Testumgebung scheitert | Ansible Galaxy ohne Internet | nur Testumgebung: `skip_galaxy_install` |
| 12 | E2E-Musterlösung wäre von H4 ignoriert worden | H4 nimmt nur Dateien mit `Current configuration` an und vergleicht danach mit `show running-config` | Testdateien im Format einer echten H3-Sicherung (`enable secret 5`, `password 7`); vorab offline mit H4s eigener Umwandlungsfunktion geprüft |
| 13 | Survey-Titel „GNS3-Projekt (geöffnet“ abgeschnitten | Komma in YAML-Flow-Map (`enaf_projekt.yml`) | Titel gequotet; Planer meldet unbekannte Felder als Fehler (D13) |
| 14 | Bewertung bricht am echten PC ab (`'str' object has no attribute 'get'`) | `win_powershell` gibt Ergebnisse standardmäßig nur bis Tiefe 2 zurück → Pings/Ports als „System.Collections.Hashtable“; Simulator-Test rief das Skript direkt auf | `depth: 10` in allen Aufrufen; `check_state()` meldet abgeschnittene Daten klar; Regressionstests `test_enaf_robustheit.py` |
| 15 | 2,5 Gratispunkte im unkonfigurierten Netz | IOSv 15.9 hat `no ip domain lookup` ab Werk | `voraussetzung` jetzt gerätegenau; NovaTech und Generator: domain_lookup zählt erst mit Hostname; Test mit echter Werkseinstellung |
| 16 | H4-Kontrolle meldet Abweichung, obwohl alles eingespielt ist | Testdaten nicht gerätegenau: IOSv 15.9 speichert `enable secret 5` als Typ 9 (`$14$`), IOSvL2 15.2 schreibt `no ip domain-lookup` | Testdateien im echten `show running-config`-Format je Gerätetyp (betrifft nur Testdaten; echte H3-Sicherungen haben diese Form ohnehin) |
| 17 | VPCS-Testskript meldet „ok“, obwohl VPCS die Eingabe ablehnt | `ip 10.12.5.1/25 10.12.5.254`: Gateway außerhalb des Netzes; Skript prüfte die Antwort nicht | Kontrolle per `show ip` mit VPCS-Antwort in der Meldung; realistischer Fehler `.1/24` |
| 18 | Klassenübersicht im Modus Selbstkontrolle mit Kopf „Punkte/Note“ | Kopfzeile fest | Kopf „Checks/Stand“ ohne Punkte (`TestOverviewSelfCheck`) |

## I. Nicht abgedeckt / Grenzen
- Windows-Installer Ende-zu-Ende (F08).
- Fehlerbild „falsche Hostadresse = Adresse des Nachbarn“ auf echtem IOSv: IOSv übernahm `ip address 172.31.5.33`
  auf R-ZENTRALE Gi0/1 (Adresse von R-EMPFANG) in 2 Versuchen nicht, ohne Meldung, die H4 auswertet (#64, #68);
  Ursache offen. Die Diagnose dieses Fehlers ist mit Testdaten abgedeckt (A09).
- Nur ein echter Client (UCS); mehrere PCs gleichzeitig nur mit simulierten PCs (A13).
- Lasttest mit vielen PCs gleichzeitig (Antrag: Nicht-Ziel N6). Parallelität je PC: 6 Geräte gleichzeitig.

## J. Durchlauf mit den Team-Skripten (NovaTech, x = 12)

Ablauf und Dateien: ehemals `tests/durchlauf/` (am 14.11.2026 entfernt). Projekt `ENAF_Durchlauf_NovaTech`, Konfigurationen als
`.cfg` (Router/Switches, Format der H3-Sicherung) und `.vpc` (Endgeräte) unter `tests/durchlauf/win-client/…`.

| ID | Schritt (Skript, Ziel) | Erwartet | Ergebnis | Semaphore-Task |
|---|---|---|---|---|
| J1 | Verbinden (`win_test.yml`) und Client prüfen (H1 `h1_check_client.yml`) | ok | OK: alle Punkte OK (Admin, VMware, GNS3, User, RAM, CPU, VT-x) | #76, #77 |
| J2 | GNS3-VM verbunden? (H2-Check) | Remote-GNS3-VM grün | OK: „Server 'vm' verbunden (192.168.10.181)“, Vorlagen vorhanden | #79 |
| J3 | Topologie aufbauen + starten (H2) | 14 Geräte, 13 Kabel | OK (13 s) | #80 |
| J4 | Schülerstand einspielen (H4, `unvollstaendig`) + VPCS | 6 Geräte + 4 PCs, 2 Geräte + 1 PC unbearbeitet | OK (H4-Kontrolle: Banner-Zeile und beim frisch gebooteten R-PROVIDER unvollständiges Rücklesen gemeldet); VPCS im 2. Lauf (1. Lauf: PCs gerade gestartet → Wiederholung eingebaut) | #81, #82, #83 |
| J5 | Abgabe sichern (H3) | 8/8 | OK: Server + Kopie am PC | #84 |
| J6 | Auswertung Schülerstand (H6) | ≈ 58/95, Lücken mit Diagnose | OK: **58,5/95 → Genügend (4)**, x = 12 automatisch; Abweichung +0,5 zur Vorhersage erklärt (IOSv-Werkseinstellung) | #85 |
| J7 | Musterlösung einspielen (H4, `musterloesung`) + VPCS | 8 Geräte + 5 PCs | OK (H4-Kontrolle meldet nur die Banner-Zeile) | #86, #87 |
| J8 | Auswertung Musterlösung (H6) | 95/95 | OK: **95/95 → Sehr gut (1)**, x = 12 automatisch (15/15) | #88 |
| J9 | Vorab-Prüfung der Dateien ohne Geräte | Musterlösung 100 %, Schülerstand mit genau den Lücken | OK | `test_durchlauf.py` |
