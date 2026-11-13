# Übergabe an Claude (Mattias / Henry): offene Schritte H6/H7 NovaTech

Stand: 13.11.2026. Laurin erreicht das Schulnetz gerade nicht. Der FortiClient-Tunnel steht, aber
`172.20.1.14` und `10.40.1.250` antworten nicht. Diese Schritte braucht einen Rechner, der ins Netz kommt.

## Kontext in 30 Sekunden

- **Repo:** `htl3r-2158/ENAF_Ansible_Playbook`. Neue Funktionen kommen immer über einen eigenen Branch und einen PR mit grüner CI nach `main`. Gemergt wird erst, wenn Laurin zustimmt.
- **Semaphore:** `http://10.40.1.250:3000`, Projekt 1. Die IP hat sich heute von `10.40.22.164` geändert.
- **Client:** `win-client` (192.168.10.123) mit GNS3 2.2.61 und einer Remote-GNS3-VM. Dort ist das Projekt `PLF_Vorbereitung_NovaTech` geöffnet und gelöst.
- **Zuständigkeiten:** H6 (Auswertung) und H7 (Aufgabe erfassen) sind Laurins Teil, Rolle `roles/enaf_eval`. Deine eigenen Playbooks und Dateien (H1–H4) sind davon nicht betroffen.

## Sicherheitsregeln (bitte einhalten)

- Kein Passwort in Dateien, Commits oder das Log schreiben. Das WinRM-Passwort liegt nur als Secret in der Variable Group „windows“.
- Keine API-Tokens anlegen.
- Keine Repo-Einstellungen auf GitHub ändern.
- CI nicht in einer Schleife abfragen.
- Nichts am Server unter `/opt` ändern, außer es ist wirklich nötig.

## Was zu tun ist

### 1. Fehlgeschlagene Auswertung ansehen

In Semaphore unter **History** die letzten Läufe von „Abgabe & Auswertung“ bzw. „H6 Auswertung“ öffnen, den Fehler im Log
suchen (`fatal` / `FAILED`) und die Ursache an Laurin melden. Wahrscheinlich ist es eine dieser beiden:

- **„Projekt 'ENAF_Durchlauf_NovaTech' nicht gefunden“:** In der Variable Group **„windows“** steht noch
  `enaf_eval_project_name = ENAF_Durchlauf_NovaTech` aus einem alten Test. Laurin fragen, ob der Eintrag gelöscht
  werden darf. Danach nimmt die Auswertung automatisch das geöffnete Projekt.
- **Verwechslung der Templates:** „Abgabe & Auswertung“ bewertet nur mit einem Schema, das es schon gibt. Ein
  neues Schema legt erst „Neue Aufgabe aus Musterlösung“ an (siehe Schritt 2).

Danach den Lauf mit denselben Eingaben noch einmal starten. Für NovaTech im Feld **Aufgabe**
„Klasse 1 – PLF Vorbereitung NovaTech“ wählen.

### 2. Neue Aufgabe aus der Musterlösung erfassen

Template **„Neue Aufgabe aus Musterlösung“** (Playbook `playbooks/enaf_aufgabe_erfassen.yml`) starten:

| Feld | Wert |
|---|---|
| PC | `windows` (bzw. `win-client`) |
| GNS3-Projekt | `PLF_Vorbereitung_NovaTech` (genau wie in der GNS3-Titelleiste) |
| Klasse | `klasse1` |
| Name der Aufgabe | `plf_vorbereitung_novatech` (seit PR #6 wird jede Schreibweise automatisch klein mit `_`) |
| Parameter | `x=<Katalognummer der geöffneten Lösung>` |
| Muster | `172.31.x.,10.11.x.,10.12.x.,10.13.x.` |
| Passwörter | `cisco,class` |

Ohne Parameter und Muster gilt das erzeugte Schema nur für eine einzige Variante. Erfolgreich war der Lauf, wenn im Log
`Selbsttest: OK - Musterloesung ergibt 100 %` steht. Die Dateien liegen dann **am Client** unter
`C:\ENAF\Aufgaben\klasse1_plf_vorbereitung_novatech\` (`bewertung.yml`, `topologie.yml`, `loesung.json`,
`LIESMICH.txt`). Laurin den Inhalt von `bewertung.yml` schicken. Das Log zeigt ihn auch an, mit ausgeblendeten Passwörtern.

### 3. Altes Schema ersetzen (Laurin macht das, oder du nach Absprache)

- Neuer Branch von `main`, z. B. `feature/novatech-schema-neu`.
- `evaluation/klasse1/plf_vorbereitung_novatech.yml` durch die neue `bewertung.yml` ersetzen.
  `topologies/klasse1/plf_vorbereitung_novatech.yml` **nicht** ersetzen, die Datei gehört Henry (H2).
  Weicht die erzeugte `topologie.yml` davon ab, Henry Bescheid geben.
- Branch `feature/novatech-musterloesungen` (PR #4) einbeziehen: `tests/unit/test_musterloesungen.py` muss mit dem
  neuen Schema für **alle 40** Musterlösungen weiterhin 100 % ergeben.
  Ausführen mit `python -m unittest discover -s tests/unit`.
- Prüfen mit `python tools/enaf_aufgabe.py pruefen evaluation/klasse1/plf_vorbereitung_novatech.yml`. Erwartet sind 0 Fehler.
- PR öffnen, auf grüne CI warten, Laurin zum Merge fragen.

## Nützliche Stellen im Repo

- `roles/enaf_eval/tasks/erfassen.yml`: Ablauf beim Erfassen
- `roles/enaf_eval/tasks/main.yml` und `pc.yml`: Ablauf der Auswertung
- `evaluation/README.md`: Format der Bewertungsschemata
- `docs/H5-H7_Arbeitsprotokoll.md`: Verlauf und Entscheidungen (zuletzt Abschnitt 11)
- `docs/Abhaengigkeiten_Team.md`: was H6/H7 von H1–H4 braucht
