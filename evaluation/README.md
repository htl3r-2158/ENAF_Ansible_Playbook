# ENAF – Bewertungsschemata (Ziel H6/O4)

Ein Bewertungsschema beschreibt, **was** an einer Lerntopologie geprüft wird, **wie viele Punkte** es gibt
und **warum** etwas falsch ist. Programmieren ist dafür nicht nötig.

- Ablage: `evaluation/<klasse>/<topologie>.yml` – **gleicher Name** wie die H2-Datei unter `topologies/`
  (z. B. `evaluation/klasse1/plf_vorbereitung_novatech.yml`). Dann prüft die Auswertung zusätzlich
  automatisch, ob alle Geräte und Kabel laut Topologie vorhanden sind.
- Nach dem Commit erscheint das Schema in Semaphore in der Auswahlliste (Template „ENAF Semaphore einrichten“).
- Prüfen ohne Router: `python -m unittest discover -s tests/unit` (lädt jedes Schema einmal leer durch).
  Die Datei hier darf **keine** `.yml` außer Schemata enthalten (diese README ist `.md`).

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
