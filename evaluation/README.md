# ENAF – Aufgaben und Bewertungsschemata (Ziel H6/O4/H7)

Eine **Aufgabe** besteht aus zwei Dateien mit gleichem Namen:

| Datei | Inhalt | wird verwendet von |
|---|---|---|
| `topologies/<klasse>/<name>.yml` | Geräte, Kabel, Texte der Angabe (Format von H2) | „Unterricht starten“ (Aufbau in GNS3) |
| `evaluation/<klasse>/<name>.yml` | **was** geprüft wird, **wie viele Punkte**, **warum** etwas falsch ist | „Abgabe & Auswertung“ |
| `evaluation/<klasse>/<name>.loesung.json` (optional) | Musterlösung (Passwörter maskiert) | automatische Prüfung: Schema muss die Lösung mit 100 % bewerten |

## Neue Aufgabe anlegen – drei Wege

**1. Aus der Musterlösung (empfohlen, ohne Kommandozeile)**
1. Topologie in GNS3 bauen (Geräte, Kabel, Angabe-Texte) und **einmal selbst lösen**. Projekt offen, Geräte gestartet.
2. Semaphore → Reiter **Aufgaben** → **Neue Aufgabe aus Musterlösung**: PC, GNS3-Projekt, Klasse, Name angeben.
   Hat die Angabe eine Katalognummer: „Parameter“ `x=5` (Wert in deiner Lösung) und „Adressteile“
   `172.31.x.,10.11.x.` – dann wird die Nummer im Schema durch `{{ x }}` ersetzt und bei Schülern automatisch erkannt.
3. Ergibt das Schema deine Lösung mit **100 %**, liegt die Aufgabe danach **am Semaphore-Server** – ohne GitHub:
   `/tmp/semaphore/enaf_aufgaben/{evaluation,topologies}/<klasse>/<name>.yml`, die Musterlösung der Router/Switches
   als H3-Sicherung (Version `musterloesung`, für Config-Recovery). Kopie am PC unter `C:\ENAF\Aufgaben\<klasse>_<name>\`.
4. Semaphore → **Auswahllisten aktualisieren** (Aufgabe erscheint mit „(Server)“ in den Auswahllisten).
   Gibt es dieselbe Aufgabe auch hier im Repository, gilt die Version am Server.
5. Optional: `bewertung.yml` durchsehen und dauerhaft ins Repository hochladen (Zielordner laut `LIESMICH.txt`).

Erzeugt werden Checks für: Hostname/enable secret/Konsole/VTY/Banner/Passwort-Verschlüsselung/domain-lookup,
alle Interface-Adressen (inkl. Subinterfaces, SVIs), Switchport-/Trunk-/Encapsulation-/Helper-/ACL-Zeilen je Interface,
statische Routen, Default-Gateway, OSPF/RIP/EIGRP/BGP-Abschnitte, DHCP-Pools und excluded-address, ACLs, NAT,
VLANs (`show vlan brief`), EtherChannel, VTP, Endgeräte (feste IP oder DHCP-Netz) und eine **Ping-Matrix**:
Was in der Musterlösung erreichbar ist, muss erreichbar sein. Was dort *nicht* erreichbar ist, wird nur als Feedback
geprüft (0 Punkte) – sonst bekäme ein unkonfiguriertes Netz Punkte. Werkseinstellungen (z. B. `spanning-tree mode pvst`)
werden nicht bewertet.

**2. Per Kommandozeile** (Python 3 + PyYAML): `python3 tools/enaf_aufgabe.py --help`
```
python3 tools/enaf_aufgabe.py topologie Projekt.gns3project --ziel klasse2/vlan_grundlagen
python3 tools/enaf_aufgabe.py aus-loesung loesung.json --ziel klasse2/vlan_grundlagen --param x=5 --muster 10.1.x.
python3 tools/enaf_aufgabe.py pruefen                      # alle Schemata, Exit-Code 1 bei Fehlern
python3 tools/enaf_aufgabe.py bewerten evaluation/klasse2/vlan_grundlagen.yml zustand.json --html bericht.html
```

**3. Von Hand**: `python3 tools/enaf_aufgabe.py neu klasse2/vlan_grundlagen` legt eine kommentierte Vorlage an
(Gerätenamen aus der Topologie). Das Format steht unten.

## Warum YAML?
Bewertungsschemata sind **YAML** mit einem **JSON-Schema** (`schemas/enaf-bewertung.schema.json`):
- YAML erlaubt Kommentare und mehrzeilige Texte (die „warum“-Begründungen), ist ohne Klammer-/Anführungszeichen-Ballast
  lesbar und ist bereits das Format von Ansible und der H2-Topologien – eine Sprache für alles.
- JSON wäre gleichwertig maschinenlesbar, aber ohne Kommentare und fehleranfälliger beim Tippen. Excel/CSV passt nicht
  zu verschachtelten Checks (Listen von Bedingungen, Geräte-Gruppen).
- Das JSON-Schema macht YAML trotzdem „streng“: VS Code (Erweiterung *YAML* von Red Hat) zeigt dank der ersten Zeile
  `# yaml-language-server: $schema=...` Autovervollständigung und unterstreicht Tippfehler (`punkt:` statt `punkte:`)
  sofort. Dieselbe Prüfung läuft in `tools/enaf_aufgabe.py pruefen`, im Template „Aufgaben prüfen“ und in der CI.

## Regeln
- Ablage: `evaluation/<klasse>/<topologie>.yml` – **gleicher Name** wie die H2-Datei unter `topologies/`
  (z. B. `evaluation/klasse1/plf_vorbereitung_novatech.yml`). Dann prüft die Auswertung zusätzlich
  automatisch, ob alle Geräte und Kabel laut Topologie vorhanden sind.
- Nach dem Commit erscheint das Schema in Semaphore in der Auswahlliste (Template „ENAF Semaphore einrichten“).
- Im Ordner `evaluation/` sind nur Schemata `.yml` erlaubt (diese README ist `.md`, Musterlösungen `.loesung.json`).

## Aufbau

```yaml
name: PLF_Vorbereitung_NovaTech          # Name des GNS3-Projekts am Schüler-PC
topologie: klasse1/plf_vorbereitung_novatech
version: 1
beschreibung: Kurztext für die Auswahlliste

zugang:                                  # nur wenn die Angabe Passwörter vorgibt (Konsole/enable)
  passwoerter: [cisco, class]            # Übungspasswörter laut Angabe – KEINE echten Passwörter!

parameter:                               # optional, z. B. Katalognummer
  x:
    beschreibung: Katalognummer
    typ: int
    bereich: [1, 254]
    erkennen:                            # automatisch aus der Schülerkonfiguration (Mehrheitsentscheid)
      - {geraete: '@router', regex: '^ ip address 172\.31\.(\d+)\.\d+ '}

gruppen:                                 # Kurzschreibweise für Gerätelisten, verwendet als '@router'
  router: [R-ZENTRALE, R-EMPFANG]
  switch: [SW-EMPFANG]
  ios: ['@router', '@switch']

topologie_kontrolle: {aktiv: true, punkte_pro_geraet: 0, punkte_pro_link: 0}   # 0 = nur Feedback

notenschluessel:                         # optional, Standard = österreichische Skala unten
  - {ab: 89, note: Sehr gut (1)}
  - {ab: 76, note: Gut (2)}
  - {ab: 63, note: Befriedigend (3)}
  - {ab: 50, note: Genügend (4)}
  - {ab: 0,  note: Nicht genügend (5)}

kategorien:                              # = Aufgaben der Angabe (Feedback „je Aufgabe“, Ziel O4)
  - id: grund
    titel: 1. Grundkonfiguration
    bonus: false                         # true = Punkte zählen zusätzlich, nicht zum Maximum
    checks:
      - id: hostname
        titel: Hostname laut Plan
        typ: hostname
        geraete: '@ios'
        punkte: 0.5                      # Punkte PRO GERÄT -> Teilpunkte entstehen automatisch
        warum: Warum ist das ein Fehler? (wird den Schülern angezeigt)
        hinweis: optionaler Tipp
        typische_fehler:                 # optional: erklärt, WAS stattdessen konfiguriert wurde
          - {regex: '^hostname Router$', diagnose: 'Standardname nicht geändert'}
```

In allen Texten kann `{{ x }}` (bzw. jeder andere Parameter) verwendet werden, z. B. `ip: '172.31.{{ x }}.34/30'`.

## Check-Typen

| `typ` | Felder | prüft |
|---|---|---|
| `hostname` | `erwartet` (Standard: Gerätename) | `hostname` in der Running-Config |
| `config` | `muss` (Liste Regex), `eines_von`, `darf_nicht`, `erwartet_text` | Zeilen der Running-Config |
| `abschnitt` | `abschnitt` (Regex der Kopfzeile), `muss` | Unterbefehle eines Abschnitts, z. B. `^line vty 0 4`, `^interface GigabitEthernet0/0\.10$` |
| `interface` | `interface` (Gi0/1, Vlan1, Gi0/0.10), `ip` (`a.b.c.d/nn`), `aktiv` (Standard true) | IP, Maske, `no shutdown`; Diagnose: falsche Hostadresse / falsche Maske / falsches Netz / shutdown |
| `route` | `ziel` (Netz/Präfix), `next_hop`, `interface`, `nur_next_hop` | statische Route; Diagnose: falsche Netzadresse, falscher Next-Hop, nur Exit-Interface |
| `keine_route` | `netze` (Liste) | es darf keine Route in diese Netze geben (z. B. Provider → RFC 1918) |
| `default_gateway` | `ip` | `ip default-gateway` (Layer-2-Switch) |
| `vpcs` | `ip` **oder** `netz` + `ab` (DHCP), `gateway`, `dns` | VPCS `show ip` |
| `ping` | `ziel` (eine oder mehrere IPs), `erwartet_erreichbar` (Standard true) | Ping vom Gerät (IOS oder VPCS) |
| `ausgabe` | `befehl` (nur `show …`), `muss`, `eines_von`, `darf_nicht` | Ausgabe eines show-Befehls, z. B. `show vlan brief`, `show etherchannel summary`, `show ip route` |

Zusätzlich bei jedem Check: `voraussetzung: <check-id>` – der Check zählt nur, wenn der genannte Check erfüllt ist.
Wichtig für „Abwesenheits“-Checks (`keine_route`, `darf_nicht`, Ping „nicht erreichbar“), die sonst ein
unkonfiguriertes Netz belohnen würden (Beispiel NovaTech: „R-PROVIDER ohne Routen in private Netze“ zählt erst,
wenn das Provider-Interface konfiguriert ist).

Regeln: Regex im Python-Format, Zeilenanfang `^` bezieht sich auf die Zeile **ohne** führende Leerzeichen
(bei `abschnitt`) bzw. auf die Originalzeile (bei `config`, dort haben Unterbefehle ein Leerzeichen am Anfang).
Für `ausgabe` sind nur lesende `show`-Befehle erlaubt (wird geprüft).

## Gute Checks schreiben
1. **Ein Check = eine Aussage der Angabe.** Lieber zwei kleine Checks als ein großer.
2. **`warum` immer ausfüllen** – das ist das Feedback für die Schüler (Test verlangt es).
3. Wo möglich **funktional prüfen** (`ping`, `ausgabe show ip route`) statt nur Konfigurationszeilen.
4. Häufige Fehler als `typische_fehler` hinterlegen – das erklärt den Fehler konkret.
5. VLANs nie über die Running-Config prüfen (bei VTP stehen sie nur in `vlan.dat`) → `ausgabe: show vlan brief`.
6. Vorgegebene Passwörter der Angabe unter `zugang.passwoerter` eintragen, sonst kommt die Auswertung nicht
   auf Geräte, bei denen Schüler die Konsole geschützt haben. Weitere Passwörter: Semaphore-Secret `enaf_eval_passwords`.
