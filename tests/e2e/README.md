# ENAF – Ende-zu-Ende-Test am UCS-Client (H1 → H2 → H4 → H6, Aufgabe erfassen)

Echter Test mit GNS3, IOSv/IOSvL2 und VPCS über die Team-Semaphore. Ergebnisse: `docs/Testmatrix.md`.
Alles läuft über **TEST-Templates** (Reiter „TEST“, Repository „ENAF Test-Branch“ → Feature-Branch); die normalen
Templates bleiben unberührt. Das Testprojekt heißt **ENAF_E2E_NovaTech**, damit bestehende Projekte am Client
(z. B. Henrys `PLF_Vorbereitung_NovaTech`) nicht verändert werden.

## Voraussetzungen
- Semaphore erreichbar (FortiClient-VPN), UCS-VM „Windows 11 Client_ENAF_Client0“ an, Benutzer angemeldet,
  **GNS3 geöffnet**, GNS3-VM (`ENAF_GNS3VM`) verbunden.
- Übungspasswort aller Testgeräte: `cisco` (nur Testumgebung, steht in `tests/e2e/loesung/`).

## Ablauf
| Schritt | Template / Playbook | Erwartung |
|---|---|---|
| E1 | Windows Test (`win_test.yml`) | WinRM zum Client ok |
| E2 | TEST · Unterricht starten – NovaTech, `gns3topo_project_name=ENAF_E2E_NovaTech` | Projekt mit 14 Geräten/13 Kabeln, Geräte gestartet |
| E3 | TEST · H6 Auswertung – ohne Katalognummer (unkonfiguriert) | PC als FEHLER: „x konnte nicht erkannt werden“ (richtig: nichts konfiguriert) |
| E4 | TEST · H6 Auswertung – `katalognummer=5`, `enaf_eval_timeout=300` | 0 Punkte, Topologie-Kontrolle 27/27, Feedback „fehlt“ |
| E5 | TEST · E2E Lösung einspielen (H4 `gns3_config_restore.yml`, Version `latest`) + `tests/e2e/e2e_vpcs.yml` (loesung) | 8/8 Router wiederhergestellt, H4-Kontrolle ohne Abweichung, 5 VPCS konfiguriert |
| E6a | TEST · H6 Auswertung (x automatisch, `enaf_eval_passwords=["cisco"]`) | 94,5/95: nur „Banner fehlt“ – H4 überspringt Banner im `^C`-Format |
| E6b | H4 Version `banner` (`enaf_fail_on_error=false`), danach TEST · H6 Auswertung | 95/95 → Sehr gut (1), x = 5 erkannt |
| E7 | TEST · Neue Aufgabe aus Musterlösung (`aufgabe_parameter=x=5`, Muster `172.31.x.,10.11.x.,10.12.x.,10.13.x.`) | Selbsttest 100 %, Dateien unter `C:\ENAF\Aufgaben\klasse1_e2e_novatech\` |
| E8 | TEST · E2E Fehler einspielen (H4 Version `fehler`, `enaf_enable_password=cisco`, `enaf_fail_on_error=false`) + VPCS `fehler` | Fehler gesetzt (H4 meldet die `no …`-Zeilen als Abweichung) |
| E9 | TEST · Abgabe & Auswertung (`enaf_abgabe_sichern=true`, dann Standard `false`) | H3-Sicherung ok; H6: genau die eingebauten Fehler mit Diagnose |
| E10 | TEST · H6 Selbstkontrolle | ohne Punkte, Feedback-Seite am PC |
| E11 | TEST · E2E Topologie entfernen (H2) | Testprojekt gelöscht |
| E12 | GNS3 Discover | Endzustand wie vor dem Test |

Eingebaute Fehler (E8): R-ZENTRALE Gi0/2 `shutdown` und Route mit Netz `.0` statt `.128`, R-PROVIDER Route in ein
privates Netz, SW-EMPFANG ohne Default-Gateway und mit `enable password` statt `enable secret`, Laptop-Entwicklung
`.1/24` statt `.129/25`. Nicht am echten Gerät: R-ZENTRALE Gi0/1 mit der Adresse des Nachbarn (`.33`) – IOSv übernimmt
das nicht; dieses Fehlerbild ist nur mit Testdaten (`tests/unit/fixtures.py`) abgedeckt.

Vor längeren Läufen: **TEST · E2E PC wach halten (90 min)** starten – der UCS-Client geht sonst nach 15 min ohne
Benutzereingabe in den Standby (auch mitten in einem Lauf). Ursache prüfen: **TEST · E2E Client-Diagnose**.

Ergebnis des Durchlaufs am 12.11.2026: `docs/Testmatrix.md`, Teil E (Semaphore-Tasks #46–#72).

Konsolen-Passwort: Die NovaTech-Angabe gibt keine Passwörter vor, daher steht im Schema kein `zugang.passwoerter`.
Im Test wird `enaf_eval_passwords=["cisco"]` als Extra-Variable mitgegeben (im Betrieb: `zugang.passwoerter` im
Schema oder Secret `enaf_eval_passwords` in der Variable Group).

## Dateien
- `make_configs.py` → `loesung/novatech_x5/ENAF_E2E_NovaTech/{latest,fehler,banner}/*.cfg` – Format einer
  H3-Sicherung (`show running-config` mit Kopfzeile, `password 7`, Banner mit `^C`), damit H4 die Dateien annimmt
  und die H4-Kontrolle ohne Abweichung durchläuft. Gerätegenau wie am UCS-Client: IOSv 15.9 speichert
  `enable secret 9 $14$…` (wandelt Typ 5 selbst um) und `no ip domain lookup`, IOSvL2 15.2 `enable secret 5` und
  `no ip domain-lookup`. H4 überspringt Banner im `^C`-Format; die Version `banner` zieht es mit `#`-Trennzeichen
  nach (die H4-Kontrolle meldet diese Zeile als Abweichung).
- `e2e_client_info.yml` – Client-Diagnose (nur lesend): Windows-Version, Laufzeit, Energieoptionen, Standby-Ereignisse.
- `e2e_wachhalten.yml` – hält den PC für die Testdauer wach (Hintergrundprozess, Energieoptionen bleiben unverändert).
  Nötig, weil der UCS-Client nach 15 min ohne Benutzereingabe in den Standby geht.
- `e2e_vpcs.yml` + `Set-VpcsConfig.ps1` → VPCS über die Konsole konfigurieren (**nur für Tests**, verändert Geräte)
- H4 wird mit `enaf_backup_root={{ playbook_dir }}/../tests/e2e/loesung` und `enaf_backup_source=novatech_x5`
  aufgerufen – die „Sicherung“ kommt aus dem Repository, am Server wird nichts abgelegt.
