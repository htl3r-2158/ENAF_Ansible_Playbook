# ENAF – Zentrale Verwaltung und Auswertung (H5, H6, H7, O4) – Anleitung

Für Lehrende und das Projektteam. Technischer Hintergrund und Entscheidungen: `docs/H5-H7_Arbeitsprotokoll.md`.

## 1. Überblick in Semaphore

| Reiter | Template | Wofür |
|---|---|---|
| **Unterricht** | Unterricht starten | Topologie auf allen/ausgewählten PCs aufbauen und Geräte starten (H1-Prüfung + H2) |
| | Abgabe & Auswertung | (optional Configs sichern, H3) und alles bewerten (H6) |
| **Auswertung** | H6 Auswertung | Punkte, Note und Feedback je Fehler im Log, Klassenübersicht am Ende |
| | H6 Selbstkontrolle (ohne Punkte) | Für Übungsstunden: nur „erfüllt / nicht erfüllt“, Feedback-Seite am Schüler-PC |
| **Aufgaben** | Neue Aufgabe aus Musterlösung, Aufgaben prüfen, Auswahllisten aktualisieren | eigene Aufgaben |
| **Server** | ENAF Semaphore einrichten | Reiter/Templates/Auswahllisten aus dem Repo erzeugen |
| **H2_Topologie** | H2_Check_Topology, H2_Build_Topology, H2_Delete_Topologie | Henry |
| *All* | H1-Templates, Windows Test, Backup, Config-Recovery, GNS3 Discover, Update | Henry, Mattias |

Alle Felder beim Start sind Auswahllisten oder optional – Kommandozeile ist nicht nötig.

## 2. Ablauf einer Übungs- oder Prüfungsstunde
1. **Unterricht starten** → Lerntopologie wählen → *Run*. Bei „Projekt existiert schon“ bleibt die Schülerarbeit
   standardmäßig erhalten.
2. Schüler arbeiten in GNS3 (Projekt öffnen, Geräte laufen).
3. **Abgabe & Auswertung** → dieselbe Aufgabe wählen → *Run*.
   - Pro PC: `ERGEBNIS: 77.5 / 95 Punkte (81.6 %) -> Gut (2)` und darunter jede Aufgabe mit
     `[OK]`, `[TEIL]` oder `[FEHL]`; bei Fehlern **erwartet / gefunden / Diagnose / Warum / Tipp**.
   - Am Ende die **Klassenübersicht** (alle PCs, Punkte, Prozent, Note; nicht erreichbare PCs als FEHLER).
   - Der Lauf ist **rot**, wenn ein PC nicht ausgewertet werden konnte – nie wegen schlechter Punkte.
4. Optional „Feedback-Seite am Schüler-PC ablegen“: `C:\ENAF\Auswertung\<Projekt>_<Datum>.html` auf dem PC.

Beispiel Feedback (gekürzt):
```
3. Router-Schnittstellen  [20/24 P]
  [FEHL] R-ZENTRALE Gi0/1 (V-EMP)
      x R-ZENTRALE: erwartet Gi0/1 172.31.5.34 255.255.255.252 aktiv (no shutdown)
        gefunden: Gi0/1 172.31.5.33 255.255.255.252
        Diagnose: richtiges Netz, aber falsche Hostadresse (erwartet .34)
        Warum: Im /30-Transfernetz 172.31.5.32 gibt es nur die Hosts .33 und .34. R-ZENTRALE bekommt laut
               Plan die höchste Hostadresse (.H = .34), R-EMPFANG die niedrigste.
```

### Katalognummer (Parameter x)
Wird automatisch aus der Konfiguration erkannt (Mehrheitsentscheid über alle passenden Adressen) und im Log
angezeigt („x = 5, automatisch erkannt: 14 von 14 Fundstellen“). Sind die Fundstellen uneinheitlich, steht
`ACHTUNG uneinheitlich` dabei. Vorgeben: Feld „Katalognummer x“ beim Start (ein PC) oder pro PC im Inventory
(`enaf_eval_params: {x: 5}`).

### Wenn Schüler die Konsole mit Passwort schützen
Die Auswertung braucht dann das Passwort. Vorgegebene Übungspasswörter stehen im Bewertungsschema
(`zugang.passwoerter`) oder als Secret `enaf_eval_passwords` (Liste) in der Variable Group. Passt keines,
erscheint das Gerät als „nicht auswertbar: Passwort unbekannt“.

## 3. Wie die Auswertung arbeitet (kurz)
```
Semaphore ──WinRM──► Schüler-PC: Get-EnafDeviceState.ps1 (im Speicher)
                       ├─ GNS3-API (Zugang aus gns3_server.ini): Projekt, Geräte, Kabel
                       └─ Telnet-Konsolen parallel: show running-config, show ip int brief, show …, ping
          ◄── Ist-Stand (JSON) ──
Semaphore: Parameter erkennen → Schema füllen → Checks → Punkte/Note → Text im Log
```
- Am PC und an den Geräten wird **nichts verändert** (nur `show`, `ping`, `terminal length`; die Konsole wird
  in den vorgefundenen Zustand zurückgesetzt). Am Server wird **nichts gespeichert**.
- Passwörter/Hashes aus den Configs werden vor jeder Ausgabe maskiert; der Rohzustand ist `no_log`.
- Neue Aufgabe bewertbar machen: Schema unter `evaluation/` anlegen (Format: `evaluation/README.md`),
  committen, Template „ENAF Semaphore einrichten“ → Auswahlliste aktualisiert sich.

## 4. Semaphore als Code (H5/H7)
`semaphore/enaf_projekt.yml` beschreibt Reiter, Templates und Felder. Template **ENAF Semaphore einrichten**:
erst „Nur Vorschau“ (zeigt NEU/GEÄNDERT/OK), dann „Anwenden“. Die Datei enthält alle Templates des Teams so wie im
Schul-Semaphore (Vorschau dort: alle Team-Templates „OK“). Änderungen an Team-Templates bitte auch dort eintragen.

Einmalig nötig (Admin, in der Oberfläche): Benutzer-Menü → *API Tokens* → Token erzeugen → Variable Group
**ENAF Semaphore API** mit Secret `semaphore_api_token`. Beim ENAF-Server-Installer passiert das automatisch.

## 5. Neue Funktionen testen (Branch-Workflow)
1. `git switch -c feature/<thema>` → ändern → committen → pushen. GitHub Actions („ENAF CI“) prüft automatisch.
2. In Semaphore das Repository **ENAF Test-Branch** auf den Branch stellen und mit den **TEST ·**-Templates
   (Reiter TEST) testen – die normalen Templates laufen weiter auf `main`.
   Anlegen/aktualisieren der Test-Templates: Setup mit
   `enaf_semaphore_name_prefix="TEST · " enaf_semaphore_single_view=TEST enaf_semaphore_repository="ENAF Test-Branch"`.
3. Pull Request nach `main`, CI grün, Test in Semaphore ok → mergen. Release: Tag `vX.Y.Z` (siehe `CHANGELOG.md`).

## 6. Grenzen (ehrlich)
- Geräte müssen in GNS3 **gestartet** und das Projekt am PC **geöffnet** sein (lokaler GNS3-Server läuft nur mit der GUI).
- Unterstützt: Cisco IOS/IOSv/IOSvL2 (Konsole) und VPCS. Andere Hersteller sind laut Antrag Nicht-Ziel (N3).
- Semaphore kann Rechte nicht pro PC vergeben → Schüler sollten selbst **keine** Auswertungen starten
  (sie könnten fremde PCs/Ergebnisse sehen). Lösungsweg: `docs/H7_Semaphore_Fork_Analyse.md`, Variante C.
- Feedback-Seiten am Schüler-PC bleiben dort liegen – bei geteilten Labor-PCs vor der nächsten Klasse löschen
  oder die Option nicht verwenden.
