# ubuntu-ansible

Ansible-Repo für einen Ubuntu Server: installiert Docker, legt die Struktur unter `/opt` an
und betreibt Ansible Semaphore als Docker-Stack. Alles aus GitHub.

## Erstinstallation (auf dem Server)

    sudo apt update && sudo apt install -y git pipx
    pipx install --include-deps ansible
    pipx ensurepath && exec $SHELL -l
    ansible --version

    git clone https://github.com/htl3r-2158/ENAF_Ansible_Playbook && cd ENAF_Ansible_Playbook
    ansible-galaxy collection install -r collections/requirements.yml

    cp inventory/group_vars/servers/vault.yml.example inventory/group_vars/servers/vault.yml
    nano inventory/group_vars/servers/vault.yml                      # Werte setzen
    ansible-vault encrypt inventory/group_vars/servers/vault.yml     # Passwort merken!

    ansible-playbook playbooks/site.yml --ask-vault-pass
    # falls sudo ein Passwort will: zusätzlich -K

Danach läuft Semaphore auf http://<server-ip>:3000 (User `admin`, Passwort aus dem Vault).

## Nützliche Aufrufe

    ansible-playbook playbooks/site.yml --tags docker --ask-vault-pass
    ansible-playbook playbooks/site.yml --tags stacks -e '{"only_stacks":["semaphore"]}' --ask-vault-pass
    ansible-playbook playbooks/update.yml --ask-vault-pass            # apt + Images
    ansible-playbook playbooks/update_semaphore.yml --ask-vault-pass  # Semaphore selbst

## Semaphore einrichten

SSH-Zugang für Semaphore (auf dem Server):

    ssh-keygen -t ed25519 -f ~/.ssh/semaphore -N ""
    cat ~/.ssh/semaphore.pub >> ~/.ssh/authorized_keys
    cat ~/.ssh/semaphore        # privaten Key in Semaphore einfügen

In der Weboberfläche:
1. **Key Store**: (a) SSH-Key `server-ssh` (privater Key von oben), (b) Vault-Passwort,
   (c) bei privatem GitHub-Repo: Deploy Key oder Token.
2. **Repository**: GitHub-URL, Branch `main`, Key aus (c) (bei öffentlichem Repo: None).
3. **Inventory**: Typ *File*, Pfad `inventory/semaphore.yml`, SSH-Key `server-ssh`.
4. **Environment**: leer (`{}`).
5. **Task Templates**: `playbooks/site.yml`, `playbooks/update.yml`,
   `playbooks/update_semaphore.yml`, jeweils mit Vault-Passwort.

Hinweis: Der Server-User braucht passwortloses sudo (Standard beim ersten Ubuntu-User, sonst `/etc/sudoers.d/` anpassen),
sonst `ansible_become_password` im Vault ergänzen.

## ENAF-Ziele (Windows-Clients mit GNS3)

Inventory: `inventory/windows.yml` (Semaphore "windows", Variable Group "windows") gilt für H1–H4 am UCS-Client (Host `win-client`). Labor (Raum 076/061): `inventory/labor.yml` (HTTPS 5986, "ENAF Secrets").
WinRM-Verbindung mit `windows.yml`: `inventory/group_vars/windows/main.yml` (HTTP 5985, `windows_user`/`windows_password`); mit `labor.yml`: `inventory/group_vars/gns3_hosts/connection.yml` (HTTPS 5986, `vault_ansible_password`).
Einmal pro Client vorher: `bootstrap/Enable-AnsibleWinRM.ps1` als Administrator ausführen.

| Ziel | Playbook | Zweck |
|---|---|---|
| H1 | `playbooks/h1_check_client.yml` | Client prüfen, ändert nichts (WinRM, Admin, VMware, GNS3, OVA, RAM/CPU) |
| H1 | `playbooks/h1_deploy_gns3vm_v4.yml` | GNS3 VM bereitstellen, Version 4 (Host-Only/NAT), Rolle `gns3vm_v4` |
| H1 | `playbooks/h1_deploy_gns3vm_v6.yml` | GNS3 VM bereitstellen, Version 6 (dev oder Labormodus), Rolle `gns3vm_v6` |
| H2 | `playbooks/h2_check_topology.yml` | Lerntopologie prüfen, ändert nichts (Semaphore: `H2_Check_Topologie`, Auswahlliste) |
| H2 | `playbooks/h2_deploy_topology.yml` | Lerntopologie aus `topologies/` in GNS3 aufbauen, Rolle `gns3topo` (`H2_Build_Topologie`) |
| H2 | `playbooks/h2_remove_topology.yml` | Lerntopologie (GNS3-Projekt) am Client löschen (`H2_Delete_Topologie`) |
| H3 | `playbooks/gns3_config_backup.yml` | Router-Konfigurationen aus GNS3 sichern |
| H4 | `playbooks/gns3_config_restore.yml` | Router-Konfigurationen aus dem Backup zurückspielen |
| H3 | `playbooks/gns3_discover.yml` | geöffnete GNS3-Projekte und Nodes anzeigen |
| H5 | `playbooks/enaf_unterricht_starten.yml` | Workflow: PCs prüfen → Topologie prüfen → aufbauen + Geräte starten |
| H5/H6 | `playbooks/enaf_abgabe_auswertung.yml` | Workflow: (optional H3-Sicherung) → Auswertung |
| H6/O4 | `playbooks/h6_auswertung.yml` | Topologien auslesen, bewerten (Punkte, Note, Feedback), Klassenübersicht |
| H5/H7 | `playbooks/enaf_semaphore_setup.yml` | Semaphore-Reiter/Templates/Auswahllisten aus `semaphore/enaf_projekt.yml` |
| – | `playbooks/win_test.yml` | WinRM-Verbindungstest |

H5–H7: Anleitung `docs/H5_H6_H7_Anleitung.md`, Bewertungsschemata `evaluation/README.md`,
Installer für einen neuen ENAF-Server `docs/ENAF_Produkt.md`, Tests `tests/` (CI: `.github/workflows/enaf-ci.yml`).

Details: `docs/H1_GNS3VM.md`, `docs/H2_Topologien.md`. Neue Topologie aus einem GNS3-Projekt: `tools/gns3_to_yaml.py`.

## Struktur

    inventory/group_vars/servers/stacks.yml   Liste aller Stacks unter /opt (Ordner, Rechte, deploy-Flag)
    roles/docker                Docker-CE + Compose-Plugin aus dem offiziellen Repo
    roles/stacks                Ordner anlegen, Compose kopieren, .env schreiben, Stack starten
    stacks/semaphore/           Compose-Datei von Semaphore
    inventory/local.yml         Erstinstallation direkt auf dem Server
    inventory/semaphore.yml     SSH vom Semaphore-Container auf den Server

Neuen Stack hinzufügen: Eintrag in `stacks.yml`, Compose-Datei nach `stacks/<name>/`,
committen, Playbook laufen lassen.
