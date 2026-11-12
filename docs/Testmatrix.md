# ENAF – Testmatrix H5 / H6 / H7 / O4

Stand: 12.11.2026 · Branch `feature/h6-auswertung` · Status: **OK** bestanden · **FEHLER** nicht bestanden ·
**OFFEN** noch nicht durchgeführt. Jede Zeile nennt Ebene, Umgebung und Nachweis (Test-ID, CI-Lauf, Semaphore-Task).

## Testebenen und Umgebungen

| Ebene | Umgebung | Wie ausführen |
|---|---|---|
| U – Unit | Python 3.12 (Windows) und CI (Ubuntu 24.04) | `python -m unittest discover -s tests/unit` |
| I – Integration | PowerShell 5.1 (Windows) / PowerShell 7 (CI) gegen GNS3/Cisco-Simulator | `python -m unittest discover -s tests/integration` |
| A – Ansible | ansible-core 2.20 (WSL, CI) mit simulierten PCs | `tests/sim/inventory.yml` + `tests/sim/make_state.py` |
| S – Semaphore | lokale Semaphore 2.19.17 (WSL) und Team-Semaphore 2.19.17 | Templates/Tasks |
| P – Produkt | GitHub Actions Ubuntu 24.04 mit Docker | CI-Job `produkt` |
| E – Ende-zu-Ende | UCS-Client (Windows 11, GNS3 2.2.61, GNS3-VM auf ESXi, IOSv 15.9 / IOSvL2 / VPCS) über Team-Semaphore | `tests/e2e/README.md` |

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
| D12 | S | Team-Semaphore: TEST-Kopien aller ENAF-Templates (Reiter TEST) | angelegt | OFFEN | siehe E |

## E. Ende-zu-Ende am UCS-Client (echte Geräte)

Ablauf: `tests/e2e/README.md`. Projekt `ENAF_E2E_NovaTech` (NovaTech, x = 5), Übungspasswort `cisco`.

| ID | Schritt | Erwartet | Ergebnis | Semaphore-Task |
|---|---|---|---|---|
| E1 | WinRM zum Client | ok | OFFEN | |
| E2 | Unterricht starten (H1-Prüfung + H2 + Geräte starten) | 14 Geräte, 13 Kabel, gestartet | OFFEN | |
| E3 | H6 unkonfiguriert ohne Katalognummer | FEHLER „x nicht erkannt“ | OFFEN | |
| E4 | H6 unkonfiguriert, x=5 | 0 Punkte, Topologie 27/27 | OFFEN | |
| E5 | Musterlösung einspielen (H4 + VPCS) | 8/8 Router, 5 VPCS | OFFEN | |
| E6 | H6 Musterlösung | 95/95 Sehr gut, x=5 erkannt | OFFEN | |
| E7 | Neue Aufgabe aus Musterlösung | Selbsttest 100 %, Dateien am PC | OFFEN | |
| E8 | Fehler einspielen (H4 „fehler“ + VPCS) | gesetzt | OFFEN | |
| E9 | Abgabe & Auswertung inkl. H3-Sicherung | eingebaute Fehler mit Diagnose | OFFEN | |
| E10 | H6 Selbstkontrolle | ohne Punkte, HTML am PC | OFFEN | |
| E11 | Testprojekt entfernen (H2) | gelöscht | OFFEN | |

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
| 43146413628 / 43146417136 | 5f1b879 | + Voraussetzungen, E2E-Bausteine | läuft |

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

## I. Nicht abgedeckt / Grenzen
- Echte Geräte (Teil E) – abhängig von VPN und UCS-Client.
- Windows-Installer Ende-zu-Ende (F08).
- Lasttest mit vielen PCs gleichzeitig (Antrag: Nicht-Ziel N6). Parallelität je PC: 6 Geräte gleichzeitig.
