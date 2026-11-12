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
| E5 | TEST · E2E Lösung einspielen (H4 `gns3_config_restore.yml`, Version `latest`) + `tests/e2e/e2e_vpcs.yml` (loesung) | 8/8 Router wiederhergestellt, 5 VPCS konfiguriert |
| E6 | TEST · H6 Auswertung (x automatisch) | 95/95 → Sehr gut (1), x = 5 erkannt |
| E7 | TEST · Neue Aufgabe aus Musterlösung (`aufgabe_parameter=x=5`, Muster `172.31.x.,10.11.x.,10.12.x.,10.13.x.`) | Selbsttest 100 %, Dateien unter `C:\ENAF\Aufgaben\klasse1_e2e_novatech\` |
| E8 | TEST · E2E Fehler einspielen (H4 Version `fehler`, `enaf_enable_password=cisco`) + VPCS `fehler` | Fehler gesetzt |
| E9 | TEST · Abgabe & Auswertung (`enaf_abgabe_sichern=true`) | H3-Sicherung ok; H6: genau die eingebauten Fehler mit Diagnose |
| E10 | TEST · H6 Selbstkontrolle | ohne Punkte, Feedback-Seite am PC |
| E11 | H2 Topologie entfernen (`gns3topo_project_name=ENAF_E2E_NovaTech`) | Testprojekt gelöscht |

Eingebaute Fehler (E8, gleich wie `tests/unit/fixtures.py`): R-ZENTRALE Gi0/1 `.33` statt `.34`, Gi0/2 `shutdown`,
Route mit Netz `.0` statt `.128`, R-PROVIDER Route in privates Netz, SW-EMPFANG ohne Default-Gateway und mit
`enable password` statt `enable secret`, Laptop-Entwicklung `.1` statt `.129`.

## Dateien
- `make_configs.py` → `loesung/novatech_x5/ENAF_E2E_NovaTech/{latest,fehler}/*.cfg` (Format der H3/H4-Sicherung)
- `e2e_vpcs.yml` + `Set-VpcsConfig.ps1` → VPCS über die Konsole konfigurieren (**nur für Tests**, verändert Geräte)
- H4 wird mit `enaf_backup_root={{ playbook_dir }}/../tests/e2e/loesung` und `enaf_backup_source=novatech_x5`
  aufgerufen – die „Sicherung“ kommt aus dem Repository, am Server wird nichts abgelegt.
