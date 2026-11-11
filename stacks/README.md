# stacks/

Hier liegen die docker-compose-Dateien, ein Ordner pro Stack (Name = Ordner unter /opt).

Aktuell: nur `semaphore`.

Neuen Stack hinzufügen:
1. Compose-Datei nach `stacks/<name>/` legen.
2. In `inventory/group_vars/servers/stacks.yml` einen Eintrag ergänzen (`name`, `compose`, `deploy: true`, `dirs`).
3. Passwörter nicht in die Compose-Datei, sondern als `${VARIABLE}` + `env:`-Block mit Vault-Werten.
