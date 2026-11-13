# ENAF – Ziel H2: Lerntopologien automatisch in GNS3 aufbauen

Alle Pfade relativ zum Repo-Root. Ein Semaphore-Lauf baut auf jedem Client eine Lerntopologie als GNS3-Projekt auf: alle Geräte an ihrer Position, alle Verbindungen auf den richtigen Ports und optional das Design (Texte, farbige Rahmen, Symbole, Linienstile). Grundlage ist eine YAML-Datei pro Topologie, die man aus einem fertigen GNS3-Projekt erzeugt.

```
Semaphore (Ansible)                                  Windows-Client (GNS3 + GNS3 VM aus H1)
 1. topologies/klasse1/<name>.yml laden
 2. Bauplan erstellen und prüfen
    (Namen, Templates, Ports doppelt?)
 3. ---------------- WinRM, EIN Aufruf ----------->  Invoke-Gns3Topology.ps1
                                                       - Zugang aus gns3_server.ini des Desktop-Users
                                                       - GNS3 VM verbunden? Templates vorhanden?
                                                       - Projekt -> Geräte -> Verbindungen -> Texte/Formen
                                                       - Kontrolle: Ist-Stand in GNS3 == Bauplan
 4. Protokoll + Ergebnis anzeigen  <-----------------
```

## Dateien

| Datei / Ordner | Zweck |
|---|---|
| `playbooks/h2_deploy_topology.yml` | Topologie aufbauen (Semaphore-Template **H2_Build_Topologie**) |
| `playbooks/h2_check_topology.yml` | **H2_Check_Topologie**: nur prüfen, ändert nichts: Datei fehlerfrei? GNS3 erreichbar, GNS3 VM verbunden, alle Templates da? |
| `playbooks/h2_remove_topology.yml` | **H2_Delete_Topologie**: Projekt am Client löschen (z. B. vor einer Prüfung zurücksetzen) |
| `topologies/klasse1/`, `topologies/klasse3/` | eine `.yml` pro Lerntopologie |
| `tools/gns3_to_yaml.py` | wandelt ein GNS3-Projekt (`.gns3` / `.gns3project`) in eine Topologie-Datei um |
| `roles/gns3topo/` | die Rolle: Bauplan (`filter_plugins/gns3topo.py`) und API-Skript (`files/Invoke-Gns3Topology.ps1`) |
| `inventory/group_vars/gns3_hosts/gns3topo.yml` | welcher Gerätetyp welches GNS3-Template verwendet |

## Zugangsdaten
Das alte Skript hatte das Passwort des lokalen GNS3-Servers fest im Code. Dieses Passwort erzeugt GNS3 selbst und speichert es beim Desktop-User in `%APPDATA%\GNS3\2.2\gns3_server.ini`. Das Skript liest es dort zur Laufzeit am Client aus, so wie es H1 auch tut. Das Passwort steht damit weder im Repo noch in Semaphore und verlässt den Client nicht. Für die WinRM-Verbindung reicht das vorhandene Secret `vault_ansible_password` aus der Variable Group **ENAF Secrets**.

Nur wenn später ein anderer GNS3-Server angesprochen werden soll (z. B. ein zentraler Server), setzt man `gns3topo_controller_url` und `gns3topo_controller_user` und legt das Passwort als Secret `vault_gns3_controller_password` in **ENAF Secrets** an.

## Semaphore einrichten (Projekt ENAF)
Voraussetzung: H1 lief auf dem Client, GNS3 ist offen und beide Punkte sind grün.

Die Templates werden nicht von Hand angelegt, sondern stehen in `semaphore/enaf_projekt.yml` und werden mit dem Template **ENAF Semaphore einrichten** angelegt (erst *Nur Vorschau*, dann *Anwenden*). Es gibt pro Aktion **ein** Template, die Topologie wählt man beim Start aus einer Auswahlliste:

| Template (Reiter **H2**) | Playbook | Auswahl beim Start |
|---|---|---|
| `H2_Check_Topologie` | `playbooks/h2_check_topology.yml` | Topologie, Version (leer = Original) |
| `H2_Build_Topologie` | `playbooks/h2_deploy_topology.yml` | Topologie, „Projekt existiert schon“ (abbrechen / neue Version `_2.0`), Geräte starten |
| `H2_Delete_Topologie` | `playbooks/h2_remove_topology.yml` | Topologie, Version (leer = Original) |

Die Auswahlliste entsteht aus allen Dateien unter `topologies/`. Neue Topologie committen und **ENAF Semaphore einrichten** noch einmal anwenden, dann steht sie im Dropdown. Mit „Bestehende Templates einsortieren“ = Ja kommen `H1 Check`, `H1 v4` und `H1 v6` in den Reiter **H1**, und die alten Einzel-Templates pro Topologie (`H2 Check Novatec`, `H2 NovaTech aufbauen`) werden gelöscht.

**Projektname:** Das GNS3-Projekt heißt wie die Topologie (`name:` in der Datei), und auch der Projektordner unter `GNS3\projects` heißt so (nicht mehr nach der Projekt-ID). Gibt es das Projekt schon, bricht `H2_Build_Topologie` standardmäßig ab: zuerst mit dem Backup-Template sichern und mit `H2_Delete_Topologie` löschen. Alternativ „als neue Version anlegen“ wählen, dann entsteht `<Name>_2.0` (bzw. `_3.0`, …).

Wer die Topologie beim Start leer lässt, bekommt im Fehler die Liste aller verfügbaren Topologien angezeigt.

Optionale Extra Variables (im Template oder beim Start):

| Variable | Standard | Bedeutung |
|---|---|---|
| `gns3topo_if_exists` | `skip` (in `H2_Build_Topologie`: `fail`) | Projekt gibt es schon: `skip` nichts tun, `replace` löschen und neu bauen, `fail` Fehler, `version` als `<Name>_2.0`, `_3.0`, … anlegen |
| `gns3topo_version` | leer | z. B. `2.0`: Prüfen/Löschen betrifft das Projekt `<Name>_2.0` |
| `gns3topo_design` | `true` | `false` = nur Geräte und Verbindungen |
| `gns3topo_start_nodes` | `false` | `true` = alle Geräte nach dem Aufbau starten |
| `gns3topo_project_name` | Name aus der Datei | anderer Projektname in GNS3 |

## Reihenfolge beim ersten Test
1. **H2_Check_Topologie** mit `klasse1/plf_vorbereitung_novatech`. Meldet er ein fehlendes Template, steht in der Ausgabe die Liste aller Templates am Client. Den passenden Namen in `inventory/group_vars/gns3_hosts/gns3topo.yml` eintragen.
2. **H2_Build_Topologie**. Am Ende steht `Kontrolle OK`.
3. In GNS3: *File > Open project* > `PLF_Vorbereitung_NovaTech`. Ist GNS3 schon offen, erscheint das neue Projekt dort erst nach dem Öffnen.
4. Zweiter Lauf mit „abbrechen“: meldet, dass das Projekt schon existiert, und ändert nichts. Mit „als neue Version“ entsteht `PLF_Vorbereitung_NovaTech_2.0`.
5. **H2_Delete_Topologie** (Version leer bzw. `2.0`), dann noch einmal aufbauen. Die Dauer zeigt der `timer`-Callback (Ziel-O1).

## Neue Topologie aufnehmen (z. B. 3. Klasse)
1. In GNS3 das fertige Projekt öffnen. Am besten *File > Export portable project* wählen (`.gns3project`). Nur dann sind eingefügte Bilder enthalten. Für Geräte, Verbindungen und Texte reicht auch die `.gns3`-Datei aus dem Projektordner.
2. Umwandeln (Python 3 mit PyYAML, z. B. auf dem Ansible-Server):
   ```
   cd ENAF_Ansible_Playbook        # Repo-Root
   python3 tools/gns3_to_yaml.py ~/Topologie_Klasse3.gns3project --klasse 3 -o topologies/klasse3/vlan_grundlagen.yml
   ```
   Das Werkzeug übersetzt jede Zeichnung zur Kontrolle zurück und vergleicht sie mit dem Original. Am Ende zeigt es Warnungen an, z. B. bei einem Bild, das fehlt, oder einem Gerätetyp, den es nicht erkennt.
3. Committen. Ab dann steht die Topologie in Semaphore unter ihrem Namen zur Verfügung (`klasse3/vlan_grundlagen`).

## Aufbau einer Topologie-Datei
```yaml
name: PLF_Vorbereitung_NovaTech        # Projektname in GNS3
klasse: 1
compute: vm                            # Geräte laufen in der GNS3 VM
nodes:                                 # type -> Template laut gns3topo_templates
  - {name: R-PROVIDER, type: iosv, x: -43, y: -325, symbol: ':/symbols/classic/iosv_virl.svg', label: {x: 72, y: 16}}
  - {name: SW-INTERNET, type: ethernet_switch, x: -46, y: -463}
links:                                 # [Gerät, Port] - Port wie in GNS3 oder '@Adapter/Port'
  - {a: [R-PROVIDER, Gi0/1], b: [SW-INTERNET, Ethernet0]}
  - {a: [R-ZENTRALE, Gi0/0], b: [R-PROVIDER, Gi0/0], style: {color: '#cc0000', width: 3, type: solid}}
drawings:                              # Design: text / rect / ellipse / line / svg
  - {x: -370, y: -552, z: -1, rect: {w: 720, h: 330, fill: '#f8cecc', stroke: '#b85450', stroke_width: 2}}
  - x: -358
    y: -544
    font: {family: Arial, size: 11.0, bold: true}
    text: |-
      INTERNET / PROVIDER
      9.9.9.0/24
```
Pflicht sind nur `name`, `nodes` (mit `name`, `type`, `x`, `y`) und `links`. Alles andere ist Design und wird mit `gns3topo_design: false` weggelassen. Ein Gerät kann statt `type` auch direkt `template: "<Name in GNS3>"` haben, oder mit `properties:` Template-Werte überschreiben (z. B. `adapters`).

## Bekannte Grenzen
* Gegen einen Nachbau der GNS3-2.2-API getestet, noch nicht gegen echtes GNS3 2.2.61 am Client.
* Das Bild in der NovaTech-Topologie (rechts oben, x=767/y=-545) ist in der `.gns3`-Datei nur als Verweis gespeichert. Mit einem `.gns3project`-Export kommt es mit.
* GNS3-Desktop zeigt ein über die API angelegtes Projekt erst nach *File > Open project*.
* Gerätekonfigurationen (Startup-Configs) sind Ziel H4, nicht Teil von H2.
