# Musterlösungen (Klasse 1)

Befehle je Gerät, so wie man sie in die Konsole eingibt (Router/Switches: `enable` … `write memory`,
VPCS: `ip …` / `save`). Sie gehören zu den Bewertungsschemata eine Ebene höher:

| Ordner | Schema | Inhalt |
|---|---|---|
| `plf_vorbereitung_novatech/x-01` … `x-40` | `../plf_vorbereitung_novatech.yml` | eine Lösung je Katalognummer x; `x-x` = Vorlage mit Platzhalter |
| `statisches_default_routing_berlin_paris/` | `../statisches_default_routing_berlin_paris.yml` | eine Lösung (ohne Parameter) |

`00_ALLE_GERAETE.txt` enthält alle Geräte hintereinander.

**Ein Schema für alle 40 NovaTech-Varianten:** Das NovaTech-Schema ist mit `{{ x }}` geschrieben und erkennt die
Katalognummer am Gerät selbst. Es braucht keine eigene Datei pro x.

**Abgleich:** `tests/unit/test_musterloesungen.py` bewertet jede Musterlösung mit ihrem Schema, so wie das Gerät
sie in `show running-config` bzw. `show ip` zeigen würde. Erwartet ist jedes Mal 100 % und die richtige
Katalognummer. Läuft bei jedem Push in der CI. Ändert jemand eine Musterlösung oder ein Schema, fällt eine
Abweichung dort sofort auf.

Übungspasswörter der NovaTech-Angabe: Konsole/VTY `cisco`, enable secret `class`. Sie stehen im Schema unter
`zugang.passwoerter`, damit die Auswertung die Geräte auslesen kann.
