# ENAF – Abhängigkeiten und Hinweise an das Team (aus H5/H6/H7, Laurin)

Stand 12.11.2026. Jeder Punkt: **was**, **warum**, **was gebraucht wird**. Ich habe an fremden Dateien nichts
geändert; alle meine Änderungen sind neue Dateien auf dem Branch `feature/h6-auswertung`.

## Henry (H1/H2)
1. **Semaphore-Inventory „UCS Client“ zeigt auf `inventory/ucs.yml`**, die in `main` gelöscht wurde
   (Commit 12d4bab). Templates, die es noch verwenden, schlagen fehl → Inventory in Semaphore löschen oder
   auf `inventory/windows.yml` umstellen.
2. **Topologie-Dateien fehlen** für Berlin/Paris, VLAN/RoaS/EtherChannel, Linz/Graz/Salzburg und StarTrek
   (es gibt nur `klasse1/plf_vorbereitung_novatech.yml`). Gebraucht für H2-Aufbau **und** für die automatische
   Topologie-Kontrolle in H6. Erzeugen mit `tools/gns3_to_yaml.py` aus den `.gns3`-Dateien.
   Dateinamen bitte so: `klasse1/statisches_default_routing_berlin_paris.yml`,
   `klasse3/uebungsblatt_01_vlan_roas_etherchannel.yml` (dazu gibt es schon Bewertungsschemata).
3. Mein Workflow „Unterricht starten“ ruft eure Rolle `gns3topo` mit `gns3topo_action: check|build`,
   `topologie` und `gns3topo_start_nodes` auf. **Bitte diese Variablennamen stabil halten** (oder mir Bescheid geben).
4. Kleinigkeit: `h1_check_client.yml` sagt im Tasknamen „WinRM (5986)“, mit `inventory/windows.yml` wird
   aber 5985/HTTP verwendet.
5. **Standby am UCS-Client** (gefunden im Ende-zu-Ende-Test, Semaphore-Task #49/#52): Der Client geht nach
   **15 min ohne Benutzereingabe in den Standby** – auch mitten in einem Ansible-Lauf (WinRM hält ihn nicht wach).
   Dann ist er bis zum Aufwecken weg. Vorschlag für die Client-Vorbereitung (H1):
   `powercfg /change standby-timeout-ac 0` und `powercfg /change hibernate-timeout-ac 0`.
   Ich habe am Client nichts dauerhaft geändert (das Wachhalte-Testplaybook ist seit 14.11.2026 entfernt).
6. **Zeitzone des UCS-Clients** ist UTC−8 (Pacific) statt Mitteleuropa – Zeitstempel am PC liegen 9 h daneben.
   Vorschlag für H1: `Set-TimeZone -Id 'W. Europe Standard Time'`.
7. **H1-Deploy und Remote-GNS3-VM:** `h1_deploy_gns3vm_v4/v6` setzen in GNS3 fest `engine: vmware` (lokale VM);
   v6 im Labormodus entfernt außerdem fremde Remote-Server. Am UCS-Client läuft GNS3 aber mit der Remote-GNS3-VM am
   Blade (192.168.10.181) – ein H1-Lauf würde diese Einstellung überschreiben. Vorschlag: Modus „remote“ (nur
   prüfen/verbinden, nichts umstellen) oder ein Hinweis im Template. Im Durchlauf habe ich H1 deshalb nur als
   Prüfung genutzt (Entscheidung Laurin).

## Mattias (H3/H4)
1. **Doppelter Konsolen-Code**: Die Telnet-Logik aus `gns3_config_backup.yml` steckt in ähnlicher Form in
   `roles/enaf_eval/files/Get-EnafDeviceState.ps1` (zusätzlich: VPCS, Konsolen-Login-Passwort, Parallelbetrieb,
   Rücksetzen der Konsole, GNS3-Kabel). Vorschlag: gemeinsame Rolle (z. B. `roles/gns3console`), die beide nutzen.
   Nur nach Absprache – ich ändere eure Playbooks nicht.
2. **Datenschutz H3**: Die Sicherung legt Configs inkl. Passwort-Hashes (Typ 7 ist umkehrbar!) unter
   `/opt/semaphore/container-data/tmp/enaf_backups` am Server ab, ohne Löschfrist. Vorschlag: Aufbewahrungsdauer
   festlegen (z. B. Schuljahr) oder Hash-Zeilen maskiert speichern. In meinem Workflow ist die H3-Sicherung
   deshalb standardmäßig **aus**.
3. `gns3_config_backup.yml` wird von meinem Workflow per `import_playbook` mit `enaf_hosts`, `enaf_fail_on_error`,
   `enaf_show_config`, `enaf_save_on_client` aufgerufen → **Variablennamen bitte stabil halten**.
4. **H4 stellt das MOTD-Banner nicht wieder her** (gefunden im Ende-zu-Ende-Test): `show running-config` zeigt
   Banner als `banner motd ^C…^C`, und `gns3_config_restore.yml` überspringt diese Zeilen absichtlich. Nach
   Sicherung → Wiederherstellung fehlt das Banner (in der Auswertung 0,5 Punkte „Banner fehlt“).
   Vorschlag: beim Einspielen `^C` durch ein Trennzeichen ersetzen, das im Text nicht vorkommt (z. B. `#`), und
   die Kontrolle genauso umwandeln. Im Test ziehe ich das Banner mit einer eigenen „Version“ nach.
5. Klein: Eine Sicherungsdatei ohne `Current configuration` wird als „keine Sicherung“ gemeldet, obwohl sie
   existiert (passiert bei handgeschriebenen Musterlösungen). Eine eigene Meldung „Datei hat kein
   show-running-config-Format“ würde die Fehlersuche abkürzen.
6. **H4-Kontrolle direkt nach dem Booten** (Durchlauf `tests/durchlauf`, Semaphore-Task #81): Beim ersten Router
   (gerade gebootet) konnte H4 `show running-config` nicht vollständig zurücklesen → „ABWEICHUNG“, Hostname leer,
   obwohl alle Befehle angekommen waren. Vorschlag: Kontrolle einmal wiederholen, wenn das Rücklesen unvollständig ist.

## Theo und Nikola (H8a/b/c, O5)
1. **Bewertungsschemata**: Format und drei Beispiele liegen unter `evaluation/` (`evaluation/README.md`).
   Gebraucht: zu jeder Topologie ein Schema – am besten schreibt ihr es zur Angabe dazu (ihr kennt die
   Musterlösung), ich prüfe es. Mindestens bitte die **Musterlösungs-Configs** liefern (H3-Backup einer gelösten
   Topologie reicht), damit ich die Schemata gegen echte Lösungen testen kann.
2. **Passwörter in den Angaben**: Wenn Schüler Konsole/VTY/enable mit Passwort schützen (NovaTech Aufgabe 1),
   kann die Auswertung nur mit bekanntem Passwort auslesen. **Bitte in jeder Angabe die Übungspasswörter
   vorgeben** (StarTrek macht das schon: `NCC1701`/`warp9`). NovaTech nennt keine Passwörter.
3. Linz/Graz/Salzburg: „Console + VTY 0-15 mit Pwd **4xF**, enable secret **4xF**“ – ist `4xF` wörtlich gemeint
   oder ein Platzhalter (z. B. vier Mal ein Buchstabe)? Für die Auswertung muss es eindeutig sein.
4. NovaTech **Ping-Tabelle**: R-PROVIDER darf laut Angabe keine Routen in private Netze haben, ohne NAT erreichen
   die PCs DNS/Webserver also nicht. Ist „nein“ hier die erwartete Antwort? Ich bewerte derzeit nur interne Pings
   (PC↔PC) und Webserver → R-ZENTRALE (öffentliche Adresse). Bitte bestätigen.
5. Hostnamen: Die Auswertung erwartet **Hostname = Gerätename in GNS3** (z. B. `R-ZENTRALE`). Falls die Angaben
   andere Hostnamen verlangen, im Schema `erwartet:` setzen.

## Alle / Server-Admin
1. **Sicherheitsupdate Semaphore**: Der Server läuft auf v2.19.17. Am 9./10.11.2026 wurden zwei Advisories
   (mittel, Rechte der Manager-Rolle) veröffentlicht, behoben ab 2.19.20 bzw. 2.19.22. Solange nur Admins
   Zugang haben, ist das Risiko gering; Update bei der nächsten Gelegenheit einplanen.
2. **Image-Version pinnen**: `/opt/semaphore/docker-compose.yml` und `stacks/semaphore/docker-compose.yml`
   verwenden `semaphoreui/semaphore:latest` → bei jedem Pull ungeplant eine neue Version (24 Releases in 90 Tagen).
   Vorschlag: feste Version, z. B. `v2.19.17`, Update bewusst.
3. **Server-Disk 85 % voll** (1,6 GB frei, Root-LV 11 GB). Docker-Images/Logs belegen Platz → `docker image prune`
   und Log-Rotation (im ENAF-Server-Paket bereits eingestellt) bzw. LV vergrößern.
4. **CI**: Ab dem Merge prüft GitHub Actions jeden Push (Unit-Tests, Syntax-Check *aller* Playbooks,
   Integrationstests). Ein Syntaxfehler in irgendeinem Playbook macht die CI rot – das ist gewollt.
5. **Zeilenenden**: Vorschlag `.gitattributes` mit `* text=auto eol=lf` (Semaphore läuft unter Linux; unter
   Windows mit `autocrlf=true` entstehen sonst CRLF-Dateien). Betrifft alle → nur nach Absprache.
6. **Alle Templates in `semaphore/enaf_projekt.yml`** (14.11.2026): Eure Templates sind dort genau wie im
   Schul-Semaphore eingetragen (Vorschau: alle „OK“, nichts wird geändert). Bitte Änderungen an euren Templates
   künftig auch dort eintragen, sonst setzt „Anwenden“ sie zurück. Henry: die Einträge `H2_Check_Topologie` /
   `H2_Build_Topologie` heißen jetzt wie live `H2_Check_Topology` / `H2_Build_Topology`, Reiter `H2_Topologie`;
   die Topologie-Liste ist fest eingetragen (Klasse 3 Übungsblatt 01 fehlt live noch) – mit `werte: "@topologien"`
   käme jede neue Topologie automatisch dazu.
7. **API-Token**: Für das Template „ENAF Semaphore einrichten“ muss ein Admin einmalig ein API-Token erzeugen und
   als Secret `semaphore_api_token` in eine Variable Group „ENAF Semaphore API“ legen (ich lege keine Tokens an).
