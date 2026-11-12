# ENAF – Durchlauf mit den Team-Skripten (NovaTech, Katalognummer x = 12)

Kompletter Testdurchlauf einer Topologie am UCS-Client mit den Skripten des Teams: H1 (Henry, Client prüfen),
H2 (Henry, Topologie aufbauen), H3/H4 (Mattias, Sichern/Einspielen) und H6 (Laurin, Auswertung).
Eingespielt werden zwei Stände als Dateien: eine **Musterlösung** und ein **unvollständiger Schülerstand**.

Ergebnisse und Semaphore-Tasks: Abschnitt [Ablauf und Ergebnisse](#ablauf-und-ergebnisse).

## Dateien

```
tests/durchlauf/
├── erzeuge_dateien.py                       erzeugt alle .cfg/.vpc-Dateien (reproduzierbar)
└── win-client/ENAF_Durchlauf_NovaTech/      = <pc>/<projekt> wie in der H3-Sicherung
    ├── musterloesung/    8 × .cfg (Router/Switches) + 5 × .vpc (Endgeräte)
    └── unvollstaendig/   6 × .cfg + 4 × .vpc  (Schülerstand bei Abgabe)
```

- **`.cfg`** – Router/Switch-Konfiguration im Format von `show running-config`, also genau so, wie Mattias' H3
  sie sichert und H4 sie wieder einspielt (`<enaf_backup_root>/<pc>/<projekt>/<version>/<gerät>.cfg`).
  H4 braucht die Kopfzeile `Current configuration`, sonst gilt die Datei als „keine Sicherung“.
  Passwörter stehen wie in einer echten Sicherung verschlüsselt drin (`enable secret 9 …`, `password 7 …`);
  das Übungspasswort ist `cisco`.
- **Banner** mit `#` als Trennzeichen (`banner motd #Zutritt nur fuer Befugte!#`): H4 überspringt Banner im
  `^C`-Format einer Sicherung. Mit `#` spielt H4 das Banner ein, meldet die Zeile in seiner Kontrolle aber als
  „fehlend“, weil `show running-config` sie als `^C` anzeigt (bekannt, an Mattias gemeldet).
- **`.vpc`** – Befehle für die VPCS-Endgeräte (wie die `startup.vpc` von GNS3). H4 kann keine VPCS; geladen
  werden sie mit `tests/e2e/e2e_vpcs.yml` (`e2e_vpc_quelle`), kontrolliert per `show ip`.

### Was im Schülerstand fehlt (`unvollstaendig/`)

| Gerät | Stand | fehlt gegenüber der Musterlösung |
|---|---|---|
| R-PROVIDER | vollständig | – |
| R-EMPFANG | vollständig | – |
| SW-EMPFANG | vollständig | – |
| R-ZENTRALE | fast fertig | Routen nach Entwicklung (`10.12.12.128/25`) und Verwaltung (`10.13.12.224/27`), VTY-Passwort, Banner |
| R-ENTWICKLUNG | nur das Nötigste | `service password-encryption`, `no ip domain lookup`, Banner, Konsolen- und VTY-Passwort, Default-Route |
| SW-ENTWICKLUNG | fast fertig | Default-Gateway, Banner |
| R-VERWALTUNG | **nicht bearbeitet** | alles (keine Datei → H4 lässt das Gerät im Werkszustand) |
| SW-VERWALTUNG | **nicht bearbeitet** | alles (keine Datei) |
| PC-Empfang, DNS-Server, Webserver | vollständig | – |
| Laptop-Entwicklung | fast fertig | DNS-Server 9.9.9.9 |
| PC-Verwaltung | **nicht bearbeitet** | alles (keine Datei) |

Vorab ohne Geräte geprüft (`tests/unit/test_durchlauf.py`): Musterlösung **95/95**, Schülerstand **58/95 →
Genügend (4)**, x = 12 wird in beiden Ständen automatisch erkannt.

## Ablauf und Ergebnisse

Durchgeführt am 12.11.2026 (11:20–11:50 UTC) über die Team-Semaphore. Client: UCS-VM `win-client`
(192.168.10.123), GNS3 2.2.61 mit der **Remote-GNS3-VM** „vm“ am Blade (192.168.10.181). Die Team-Templates laufen
mit `main`; die TEST-Templates mit dem Repository „ENAF Test-Branch“ = Branch `test/durchlauf-teamskripte`.

| # | Schritt | Skript (Ziel, von) | Semaphore-Template und Parameter | Ergebnis | Task |
|---|---|---|---|---|---|
| 1 | PC wach halten | `tests/e2e/e2e_wachhalten.yml` (Test-Hilfe) | TEST · E2E PC wach halten (90 min) | Hintergrundprozess aktiv (der Client geht sonst nach 15 min in den Standby) | #75 |
| 2 | Verbinden | `win_test.yml` | Windows Test | WinRM ok | #76 |
| 3 | Client prüfen | `h1_check_client.yml` (H1, Henry) | H1 Check | Admin-Rechte, VMware, GNS3, angemeldeter User, 24 GB RAM, 8 CPUs, VT-x – alles OK | #77 |
| 4 | GNS3-Bestand | `gns3_discover.yml` (Mattias) | GNS3 Discover | GNS3 läuft, Konsolen über die GNS3-VM 192.168.10.181 | #78 |
| 5 | GNS3-VM und Plan prüfen | `h2_check_topology.yml` (H2, Henry) | H2 Check Novatec, `gns3topo_project_name=ENAF_Durchlauf_NovaTech` | GNS3-Server 2.2.61 erreichbar, **GNS3-VM „vm“ (192.168.10.181) verbunden**, alle Vorlagen da, Plan 14 Geräte / 13 Verbindungen | #79 |
| 6 | Topologie aufbauen + starten | `h2_deploy_topology.yml` (H2, Henry) | H2 NovaTech aufbauen, `gns3topo_project_name=ENAF_Durchlauf_NovaTech`, `gns3topo_start_nodes=true` | Projekt angelegt, 14 Geräte, 13 Verbindungen, 50 Zeichnungen, Kontrolle OK, alle gestartet (13 s) | #80 |
| 7 | Schülerstand einspielen (Router) | `gns3_config_restore.yml` (H4, Mattias) | TEST · Config-Recovery (H4), Version `unvollstaendig`, `enaf_backup_root={{ playbook_dir }}/../tests/durchlauf`, `enaf_console_timeout=300`, `enaf_fail_on_error=false` | 6 Geräte eingespielt, keine Router-Fehlermeldung; R-VERWALTUNG/SW-VERWALTUNG „keine Sicherung“ (gewollt); 8 min 22 s inkl. Bootzeit | #81 |
| 8 | Schülerstand (Endgeräte) | `tests/e2e/e2e_vpcs.yml` | TEST · E2E VPCS konfigurieren, `e2e_vpc_quelle=…/unvollstaendig` | 1. Versuch: VPCS gerade erst gestartet, Eingaben verschluckt – per `show ip` erkannt; 2. Lauf: 4 PCs OK | #82, #83 |
| 9 | Abgabe sichern | `gns3_config_backup.yml` (H3, Mattias) | Backup, `gns3_project_name=ENAF_Durchlauf_NovaTech`, Passwort `cisco` | 8 von 8 gesichert: Server `enaf_backups/win-client/ENAF_Durchlauf_NovaTech/2026-11-12_11-35-08/` + Kopie am PC `C:\ENAF\Backups\ENAF_Durchlauf_NovaTech\` | #84 |
| 10 | **Auswertung Schülerstand** | `h6_auswertung.yml` (H6, Laurin) | H6 Auswertung (Produktiv), Projekt `ENAF_Durchlauf_NovaTech`, Passwort `cisco`, Feedback am PC | **58,5 / 95 (61,6 %) → Genügend (4)**, x = 12 automatisch (11/11), Topologie 27/27 | #85 |
| 11 | Musterlösung einspielen (Router) | `gns3_config_restore.yml` (H4, Mattias) | TEST · Config-Recovery (H4), Version `musterloesung`, Passwort `cisco` | alle 8 eingespielt, keine Router-Fehlermeldung (3 min 8 s) | #86 |
| 12 | Musterlösung (Endgeräte) | `tests/e2e/e2e_vpcs.yml` | TEST · E2E VPCS konfigurieren, `e2e_vpc_quelle=…/musterloesung` | 5 PCs OK | #87 |
| 13 | **Auswertung Musterlösung** | `h6_auswertung.yml` (H6, Laurin) | H6 Auswertung (Produktiv) | **95 / 95 (100 %) → Sehr gut (1)**, x = 12 automatisch (15/15), alle Kategorien voll | #88 |

### Auswertung des Schülerstands im Detail (#85)

| Kategorie | Punkte | Was die Auswertung meldet (Auszug) |
|---|---|---|
| 0. Topologie | 27/27 OK | alle Geräte und Kabel wie geplant |
| 1. Grundkonfiguration | 17,5/28 | Hostname 6/8 (Verwaltung unbearbeitet), VTY 4/8 „es fehlt ^password“, Banner 3/8, Konsole 5/8 … |
| 3. Router-Schnittstellen | 20/24 | R-VERWALTUNG Gi0/0: „Interface hat keine IP-Adresse; Interface ist deaktiviert (shutdown) – no shutdown fehlt“ |
| 4. Switches | 5/9 | SW-ENTWICKLUNG: „kein Default-Gateway konfiguriert“, SW-VERWALTUNG ohne Adresse |
| 5. Endgeräte | 6/10 | Laptop-Entwicklung: „DNS-Server fehlt“, PC-Verwaltung unkonfiguriert |
| 6. Statisches Routing | 8/16 | R-ZENTRALE: „keine Route nach 10.12.12.128/25“ (+ Verwaltung), Default-Routen von R-ENTWICKLUNG/R-VERWALTUNG fehlen |
| 7. Konnektivität | 2/8 | 3 Pings „nicht erreichbar“ (fehlende Routen), Webserver → R-ZENTRALE erreichbar |

Jeder Fehler steht im Semaphore-Log mit *erwartet / gefunden / Diagnose / Warum*; zusätzlich liegt die
Feedback-Seite (HTML) am PC unter `C:\ENAF\Auswertung`.

**Vorhersage gegen echtes Ergebnis:** Vorab berechnet waren 58/95, am Gerät waren es 58,5/95. Der Unterschied
ist R-ENTWICKLUNG: IOSv hat `no ip domain lookup` ab Werk, und weil der Schüler den Hostnamen gesetzt hat, zählt der
Punkt zu Recht (Voraussetzung „Hostname“ erfüllt). Die Vorab-Prüfung kennt die Werkseinstellung nur bei
unbearbeiteten Geräten.

### Beobachtungen
- **H4-Kontrolle und Banner:** Bei Dateien mit `#`-Banner meldet H4 die Banner-Zeile als „fehlend“
  (`show running-config` zeigt `^C`). Deshalb fasst H4 die Musterlösung formal als „0 von 8 wiederhergestellt“
  zusammen, obwohl alles eingespielt ist – die Auswertung bestätigt 95/95. An Mattias gemeldet.
- **H4-Kontrolle direkt nach dem Booten:** Beim ersten Router (R-PROVIDER, gerade gebootet) konnte H4
  `show running-config` zur Kontrolle nicht vollständig lesen (Hostname leer, „ABWEICHUNG“), obwohl alle Befehle
  ankamen (#81). Die Auswertung zeigt R-PROVIDER vollständig konfiguriert. An Mattias gemeldet.
- **VPCS direkt nach dem Start:** Eingaben in den ersten Sekunden gehen verloren. Das Testskript versucht es
  jetzt bis zu 3-mal und meldet echte Ablehnungen weiter als Fehler.
- **Fremder Lauf #74** („H6 Auswertung“ ohne Projektangabe): Gewählt wurde das einzige offene Projekt mit
  gestoppten Geräten, „x nicht erkannt“ war korrekt. Die Meldung nennt jetzt zusätzlich die nicht gestarteten Geräte.

### Zustand nach dem Durchlauf
- GNS3-Projekt `ENAF_Durchlauf_NovaTech` bleibt am Client geöffnet und gestartet (Musterlösung, zum Ansehen).
  Entfernen: H2 mit `gns3topo_action=remove` (`playbooks/h2_remove_topology.yml`, `gns3topo_project_name=ENAF_Durchlauf_NovaTech`).
- H3-Sicherung des Schülerstands: Server (Semaphore-Container) und PC, siehe Schritt 9.
- Henrys Projekt `PLF_Vorbereitung_NovaTech` und die GNS3-Einstellungen (Remote-GNS3-VM) wurden nicht verändert;
  Henrys H1-Deploy (`h1_deploy_gns3vm_v4/v6`) wurde bewusst **nicht** ausgeführt, weil es GNS3 fest auf die lokale
  VMware-GNS3-VM umstellt (Entscheidung Laurin, 12.11.2026).
