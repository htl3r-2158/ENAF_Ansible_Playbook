# ENAF GNS3 – Ziel H1 über Semaphore

Alle Pfade relativ zum Repo-Root (gilt mit der Root-`ansible.cfg`).

| Datei / Ordner | Zweck |
|---|---|
| `bootstrap/Enable-AnsibleWinRM.ps1` | einmal pro Windows-Client als Administrator: User `ansible`, WinRM HTTPS 5986, Firewall, zeigt die IP |
| `playbooks/h1_check_client.yml` | Prüfung ohne Änderungen: Verbindung, Admin-Rechte, VMware, GNS3, OVA, RAM/CPU, VT |
| `playbooks/h1_deploy_gns3vm_v4.yml` | getestete Version 4 (Host-Only/NAT, beide Punkte grün), Rolle `roles/gns3vm_v4` |
| `playbooks/h1_deploy_gns3vm_v6.yml` | Version 6: wie v4 (`dev`) oder Labormodus mit `inventory/labor.yml`, Rolle `roles/gns3vm_v6` |
| `inventory/windows.yml` | Test-Client auf dem UCS-Blade (`win-client`, gemeinsam mit H3/H4) |
| `inventory/labor.yml` | Raum 076 / 061 (Labormodus) |
| `inventory/group_vars/gns3_hosts/` | WinRM-Verbindung (`connection.yml`), Pfade OVA/VMware und Desktop-User (`gns3vm.yml`) |
| `inventory/group_vars/labor/` | Einstellungen nur für den Labormodus |
| `collections/requirements.yml` | wird von Semaphore vor jedem Lauf installiert |

H1/H2 laufen auf der Gruppe `gns3_hosts`. Am UCS-Client geht das auch mit `inventory/windows.yml` (Semaphore-Inventory
"windows", Variable Group "windows"): dort ist `windows` Untergruppe von `gns3_hosts`, verbunden wird mit WinRM HTTP 5985.
Das Labor-Inventory `inventory/labor.yml` verwendet HTTPS 5986 ("ENAF Secrets").

Beispiel ohne Semaphore (`secrets.yml` = mit ansible-vault verschluesselte Datei mit `windows_user`/`windows_password`, nicht committen):

    ansible-playbook -i inventory/windows.yml playbooks/h1_check_client.yml -e @secrets.yml --ask-vault-pass
    ansible-playbook -i inventory/windows.yml playbooks/h1_deploy_gns3vm_v6.yml -e @secrets.yml --ask-vault-pass

Passwörter stehen **nicht** im Repo, sondern in Semaphore unter *Variable Groups > Secrets* (`vault_ansible_password`).
