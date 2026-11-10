# ENAF GNS3 – Ziel H1 über Semaphore

| Datei / Ordner | Zweck |
|---|---|
| `bootstrap/Enable-AnsibleWinRM.ps1` | einmal pro Windows-Client als Administrator: User `ansible`, WinRM HTTPS 5986, Firewall, zeigt die IP |
| `check_client.yml` | Prüfung ohne Änderungen: Verbindung, Admin-Rechte, VMware, GNS3, OVA, RAM/CPU, VT |
| `v4/deploy_gns3vm.yml` | getestete Version 4 (Host-Only/NAT, beide Punkte grün) |
| `v6/deploy_gns3vm.yml` | Version 6: wie v4 (`dev`) oder Labormodus mit `inventory/labor.yml` |
| `inventory/ucs.yml` | Test-Client auf dem UCS-Blade |
| `inventory/labor.yml` | Raum 076 / 061 (Labormodus) |
| `inventory/group_vars/` | WinRM-Verbindung, Pfade (OVA, VMware), Desktop-User |
| `collections/requirements.yml` | wird von Semaphore vor jedem Lauf installiert |

Passwörter stehen **nicht** im Repo, sondern in Semaphore unter *Variable Groups > Secrets* (`vault_ansible_password`).
