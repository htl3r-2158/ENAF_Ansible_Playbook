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
| `playbooks/h2_deploy_topology.yml` | Topologie aufbauen (Semaphore-Template **H2 Topologie aufbauen**) |
| `playbooks/h2_check_topology.yml` | nur prüfen, ändert nichts: Datei fehlerfrei? GNS3 erreichbar, GNS3 VM verbunden, alle Templates da? |
| `playbooks/h2_remove_topology.yml` | Projekt am Client löschen (z. B. vor einer Prüfung zurücksetzen) |
| `topologies/klasse1/`, `topologies/klasse3/` | eine `.yml` pro Lerntopologie |
| `tools/gns3_to_yaml.py` | wandelt ein GNS3-Projekt (`.gns3` / `.gns3project`) in eine Topologie-Datei um |
| `roles/gns3topo/` | die Rolle: Bauplan (`filter_plugins/gns3topo.py`) und API-Skript (`files/Invoke-Gns3Topology.ps1`) |
| `inventory/group_vars/gns3_hosts/gns3topo.yml` | welcher Gerätetyp welches GNS3-Template verwendet |

## Zugangsdaten
Das alte Skript hatte das Passwort des lokalen GNS3-Servers fest im Code. Dieses Passwort erzeugt GNS3 selbst und speichert es beim Desktop-User in `%APPDATA%\GNS3\2.2\gns3_server.ini`. Das Skript liest es dort zur Laufzeit am Client aus, so wie es H1 auch tut. Das Passwort steht damit weder im Repo noch in Semaphore und verlässt den Client nicht. Für die WinRM-Verbindung reicht das vorhandene Secret `vault_ansible_password` aus der Variable Group **ENAF Secrets**.

Nur wenn später ein anderer GNS3-Server angesprochen werden soll (z. B. ein zentraler Server), setzt man `gns3topo_controller_url` und `gns3topo_controller_user` und legt das Passwort als Secret `vault_gns3_controller_password` in **ENAF Secrets** an.

## Semaphore einrichten (Projekt ENAF)
Voraussetzung: H1 lief auf dem Client, GNS3 ist offen und beide Punkte sind grün.

| Bereich | Eintrag |
|---|---|
| Repository, Inventory, Variable Group | wie bei H1: `ENAF Ansible Playbook`, Inventory `windows`, Variable Group `windows` |
| Task Templates | kommen aus `semaphore/enaf_projekt.yml` (Reiter **H2**), angelegt vom Template **ENAF Semaphore einrichten** |

| Template | Playbook | Auswahl beim Start |
|---|---|---|
| `H2_Check_Topologie` | `playbooks/h2_check_topology.yml` | Lerntopologie (Liste aller Dateien unter `topologies/`), optional PCs, Images (UCS/Labor) |
| `H2_Build_Topologie` | `playbooks/h2_deploy_topology.yml` | Lerntopologie, optional PCs, Images (UCS/Labor), „Projekt existiert schon“: Abbrechen (Standard) / Neue Version `_2.0` / unverändert |
| `H2_Delete_Topologie` | `playbooks/h2_remove_topology.yml` | Lerntopologie, optional Projektname (für eine Version, z. B. `…_2.0`), optional PCs |

Eine neue Topologie-Datei committen und **ENAF Semaphore einrichten** (Anwenden) laufen lassen – dann steht sie in der Auswahlliste.
Das GNS3-Projekt und sein Ordner (`<Profil>\GNS3\projects\<Name>`) heißen wie die Topologie (nicht wie die Projekt-ID).
Gibt es das Projekt schon: zuerst sichern (Backup) und mit `H2_Delete_Topologie` löschen, oder beim Aufbau „Neue Version“ wählen.

Optionale Extra Variables (im Template oder beim Start):

| Variable | Standard | Bedeutung |
|---|---|---|
| `gns3topo_if_exists` | `skip` (Template H2_Build_Topologie: `fail`) | Projekt gibt es schon: `skip` nichts tun, `replace` löschen und neu bauen, `fail` Abbruch mit Hinweis „zuerst löschen“, `version` neues Projekt `<Name>_2.0`, `_3.0` … |
| `gns3topo_images` | leer (Survey: `ucs`) | Image-Satz aus `gns3topo_template_sets` in `inventory/group_vars/gns3_hosts/gns3topo.yml`: `ucs` = IOSv 15.9(3)M4 / IOSvL2 15.2(6.0.81)E (Windows-VM im UCS), `labor` = IOSv 15.9(3)M6 / IOSvL2 15.2(20170321:233949) (Lab-PCs). Leer = `gns3topo_templates` |
| `gns3topo_design` | `true` | `false` = nur Geräte und Verbindungen |
| `gns3topo_start_nodes` | `false` | `true` = alle Geräte nach dem Aufbau starten |
| `gns3topo_project_name` | Name aus der Datei | anderer Projektname in GNS3 |

## Fehlende Images
Die Router und Switches (IOSv, IOSvL2) laufen in der GNS3 VM. Nach einem frischen Import der VM durch H1 fehlen dort die Image-Dateien (`.qcow2`).
H2 prüft das vor dem Aufbau: **H2 Check** meldet fehlende Images als Warnung, **H2 Topologie aufbauen** lädt sie automatisch vom PC in die GNS3 VM hoch – auch wenn das Projekt schon existiert (danach lässt es sich in GNS3 wieder öffnen).
Gesucht wird im `images_path` aus der `gns3_server.ini`, sonst in `<Profil>\GNS3\images` und `<Profil>\Documents\GNS3\images` (jeweils auch im Unterordner `QEMU`).
Der erste Aufbau nach einem VM-Import dauert dadurch länger. Abschalten mit `gns3topo_upload_images: false`.

## Reihenfolge beim ersten Test
1. **H2 Check** mit `klasse1/plf_vorbereitung_novatech`. Meldet er ein fehlendes Template, steht in der Ausgabe die Liste aller Templates am Client. Den passenden Namen in `inventory/group_vars/gns3_hosts/gns3topo.yml` eintragen.
2. **H2 Topologie aufbauen**. Am Ende steht `Kontrolle OK`.
3. In GNS3: *File > Open project* > `PLF_Vorbereitung_NovaTech`. Ist GNS3 schon offen, erscheint das neue Projekt dort erst nach dem Öffnen.
4. Zweiter Lauf: meldet „bleibt unverändert“ und ändert nichts (idempotent).
5. **H2 Topologie entfernen**, dann noch einmal aufbauen. Die Dauer zeigt der `timer`-Callback (Ziel-O1).

## Neue Topologie aufnehmen (z. B. 3. Klasse)
1. In GNS3 das fertige Projekt öffnen. Entweder *File > Export portable project* (`.gns3project`) oder den ganzen Projektordner nehmen (`.gns3`-Datei mit `project-files/images` daneben). Nur dann sind eingefügte Bilder enthalten. Die `.gns3`-Datei allein reicht für Geräte, Verbindungen und Texte.
2. Umwandeln (Python 3 mit PyYAML, z. B. auf dem Ansible-Server):
   ```
   cd ENAF_Ansible_Playbook        # Repo-Root
   python3 tools/gns3_to_yaml.py ~/Topologie_Klasse3.gns3project --klasse 3 -o topologies/klasse3/vlan_grundlagen.yml
   ```
   Das Werkzeug übersetzt jede Zeichnung zur Kontrolle zurück und vergleicht sie mit dem Original. Eingefügte Bilder (jpg/png/gif, z. B. ein Hintergrund) legt es neben die Topologie unter `images/` und trägt sie als `image:` ein. Am Ende zeigt es Warnungen an, z. B. bei einem Bild, das fehlt, oder einem Gerätetyp, den es nicht erkennt.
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
drawings:                              # Design: text / rect / ellipse / line / image / svg
  - {x: -1705, y: -1012, z: -10, locked: true, image: images/hintergrund.jpg, w: 3409, h: 2024}   # Bild, Pfad relativ zur .yml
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
* Bilder werden beim Aufbau in den Bauplan eingebettet und über WinRM übertragen. Pro Topologie insgesamt höchstens etwa 1,5 MB an Bildern (Grenze von `ConvertFrom-Json` in Windows PowerShell 5.1); größere Bilder vorher verkleinern.
* GNS3-Desktop zeigt ein über die API angelegtes Projekt erst nach *File > Open project*.
* Gerätekonfigurationen (Startup-Configs) sind Ziel H4, nicht Teil von H2.
