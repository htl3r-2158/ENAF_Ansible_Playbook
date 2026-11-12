# ENAF-Server – Installation und Betrieb

Der ENAF-Server ist die **ENAF-Edition von Semaphore UI**: das unveränderte Semaphore (Version gepinnt) plus
automatische Einrichtung des Projekts „ENAF“ aus dem Git-Repository. Nach der Installation stehen die Reiter
**Unterricht, Auswertung, Konfigurationen, Einrichtung, Server** mit allen Templates und Auswahllisten bereit –
ohne Klicken in der Oberfläche. Warum kein eigener Fork: siehe `docs/H7_Semaphore_Fork_Analyse.md`.

```
Lehrer-Browser ──► ENAF-Server (Docker: semaphoreui/semaphore, gepinnt)
                      │  Ansible im Container
                      ├─ WinRM ─► Schüler-PCs (GNS3)  ─ Telnet ─► Router/Switches/VPCS
                      └─ Git   ─► ENAF-Repository (Playbooks, Topologien, Bewertungsschemata)
```

## Linux (Ubuntu 24.04 empfohlen) – getestet

Getestet: Ubuntu 24.04 (CI, frische Maschine mit Docker CE). Auf Ubuntu ohne Docker zieht `apt` die Pakete
`docker.io` und `docker-compose-v2` aus den Ubuntu-Quellen nach. Debian 12 und Ubuntu 22.04 haben kein
`docker-compose-v2` → vorher Docker CE aus dem offiziellen Docker-Repository installieren (`docker-compose-plugin`).

```bash
sudo apt install ./enaf-server_0.1.0_all.deb     # Abhängigkeiten (Docker, Compose) werden mitinstalliert
sudo enaf passwort                               # Admin-Zugang anzeigen
sudo enaf setup                                  # Projekt "ENAF" einrichten (idempotent, jederzeit wiederholbar)
```

Privates Repository: vor `enaf setup` in `/etc/enaf/enaf.env` `ENAF_REPO_USER` und `ENAF_REPO_TOKEN`
(GitHub *fine-grained token*, nur **Contents: read** auf dieses eine Repository) eintragen.

| Befehl | Zweck |
|---|---|
| `sudo enaf status` | Dienst, Container, Erreichbarkeit |
| `sudo enaf setup [--branch X]` | Projekt einrichten/aktualisieren (z. B. Test-Branch) |
| `sudo enaf update v2.19.22` | Semaphore auf eine neue Version heben (vorher automatisches Backup) |
| `sudo enaf backup` | Datenbank nach `/var/backups/enaf/` sichern |
| `sudo enaf logs` | Container-Logs |

Deinstallation: `sudo apt remove enaf-server` (Daten bleiben) · `sudo apt purge enaf-server` (Konfiguration weg,
Datenbank-Volumes bleiben – endgültig: `docker volume rm enaf_enaf-data enaf_enaf-config enaf_enaf-tmp`).

## Windows 10/11 (mit Docker Desktop)

Voraussetzung: Docker Desktop mit **Linux-Containern** läuft. Dann im entpackten Ordner als Administrator:

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-ENAF.ps1                     # öffentliches Repository
powershell -ExecutionPolicy Bypass -File .\Install-ENAF.ps1 -RepoUser enaf-bot   # privat: fragt nach dem Token
```

Konfiguration: `C:\ProgramData\ENAF\enaf.env` (nur Administratoren). Entfernen: `.\Uninstall-ENAF.ps1`
(mit `-RemoveData` inklusive Datenbank). Ansible läuft auch unter Windows **im Linux-Container** – deshalb ist
der Ablauf identisch mit Linux und es braucht kein WSL-Setup durch Lehrende.

## Nach der Installation (einmalig, in der Weboberfläche)
1. Mit `admin` anmelden, **Passwort ändern** (Benutzer-Menü).
2. *Variable Groups*: `windows` → Secret `windows_password` (WinRM-Passwort der PCs); `ENAF Secrets` →
   `vault_ansible_password` (H1/H2 im Labor), optional `enaf_eval_passwords` (Konsolen-Passwörter der Angaben).
3. Inventory `labor` (Raum 076/061) oder `windows` (Test-Client) in den Templates wählen – Standard ist `windows`.

## Was die Installation am System verändert
- Linux: `/opt/enaf` (Compose-Datei, Bootstrap), `/etc/enaf/enaf.env` (0600), `/usr/bin/enaf`,
  systemd-Dienst `enaf-server`, Docker-Volumes `enaf_enaf-*`, Port 3000.
- Windows: `C:\ProgramData\ENAF`, Docker-Volumes `enaf_enaf-*`, Port 3000.
- Es werden **keine** Schülerdaten am Server gespeichert; die Auswertung schreibt nur ins Task-Log
  (bzw. optional HTML-Dateien auf Windows-PCs).

## Sicherheit
- Zufalls-Passwort und Schlüssel werden bei der Installation erzeugt, nie im Repo gespeichert.
- Das Repo-Token wird nur beim Setup per Umgebungsvariable an den Container gegeben und in Semaphore
  verschlüsselt abgelegt (`SEMAPHORE_ACCESS_KEY_ENCRYPTION`).
- Semaphore-Sicherheitsupdates: `sudo enaf update <version>` – Advisories:
  https://github.com/semaphoreui/semaphore/security/advisories
- Port 3000 nur im Schulnetz freigeben; für Zugriff von außen einen Reverse-Proxy mit HTTPS vorschalten.
