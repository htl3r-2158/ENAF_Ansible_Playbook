# ENAF – Machbarkeitsanalyse: eigener Fork von Semaphore? (Ziel H7)

Stand: 12.11.2026 · Laurin Wolf (H5/H6/H7)

## 1. Frage
Lohnt es sich, Semaphore UI zu forken und die Oberfläche auf eine zentrale **Lernumgebung** zuzuschneiden
(Unterricht starten, Abgaben auswerten, Ergebnisse ansehen) – oder erreicht man das Ziel ohne eigenen Code-Fork?

## 2. Anforderungen der Lernplattform

| Nr. | Anforderung | Quelle |
|---|---|---|
| A1 | Topologie für eine Klasse/einen Raum mit wenigen Klicks ausrollen | H5 |
| A2 | Abgaben zentral auswerten, Ergebnis + Feedback leicht abrufbar | H6, O4 |
| A3 | Keine Kommandozeile für Lehrende | H5 |
| A4 | Möglichst wenige manuelle Einrichtungsschritte | H7 |
| A5 | Datenschutz: Ergebnisse nicht dauerhaft am Server, Passwörter nie im Klartext | Auftrag |
| A6 | Lernende können ihre **eigene** Lösung prüfen lassen | Antrag 1.2 |
| A7 | Betrieb nach Projektende ohne Wartungsvertrag | N4 |
| A8 | Läuft auf dem vorhandenen Server (2 vCPU, 1,6 GB RAM, 1,6 GB freie Disk) | Bestand |

## 3. Was Semaphore CE 2.19 schon kann (ohne Fork)

| Anforderung | Semaphore-Funktion | Umsetzung in ENAF |
|---|---|---|
| A1 | Templates, Survey-Variablen mit **Auswahllisten**, Limit/PC-Auswahl | Template „Unterricht starten“, Dropdown aller Topologien |
| A2 | Task-Log je Lauf, Verlauf, API | H6 schreibt Punkte, Note und Feedback je Fehler ins Log, Klassenübersicht am Ende |
| A3 | Web-Oberfläche, Reiter (Views), Beschreibungen | Reiter Unterricht / Auswertung / Konfigurationen / Einrichtung / Server |
| A4 | REST-API | **Semaphore als Code** (`semaphore/enaf_projekt.yml` + Setup-Playbook), Dropdowns erzeugen sich aus dem Repo |
| A5 | Secrets in Variable Groups, `no_log` | Configs nur im Speicher, Masken für Passwörter, HTML-Bericht nur auf Windows-PCs |
| A6 | Rollen pro Projekt (Owner, Manager, Task Runner, Guest) | **Lücke**: Rechte gelten für das ganze Projekt, nicht pro PC |
| A7 | Upstream-Releases | Version gepinnt, Upgrade = Image-Tag ändern |
| A8 | Ein Container, SQLite | unverändert |

Nicht in der CE: **Workflows** (Endpunkt `/workflows` ist im Quellcode `pro/api/projects/workflows.go` nur ein
Stub: „Workflows are a Pro feature“). Ersatz: Workflows als Playbooks (`import_playbook`, Rollen) und
Build→Deploy-Verkettung (`autorun`).

## 4. Fakten zum Upstream-Projekt (GitHub `semaphoreui/semaphore`, 12.11.2026)
- Lizenz MIT (Fork rechtlich möglich), aber **Open-Core**: Pro-Funktionen liegen in einem geschlossenen Teil,
  im offenen Code nur Stubs → ein Fork bekommt Workflows *nicht* „geschenkt“.
- Codebasis: ca. 3,3 MB Go und 1,9 MB Vue/JavaScript (Vue 3.5, Vuetify 4).
- Tempo: **24 Releases in 90 Tagen** (11 stabile), über 100 Commits im selben Zeitraum.
- Sicherheit: 2026 mehrere Advisories, u. a. *kritische* OS-Command-Injection (behoben 2.18.20), CSRF und
  Rechteausweitung (hoch), zuletzt am 9./10.11.2026 zwei mittlere (Manager-Rolle, behoben ab 2.19.20/2.19.22).
  → Ein Fork müsste jeden dieser Fixes nachziehen.

## 5. Varianten

| | Variante | Beschreibung |
|---|---|---|
| A | **Code-Fork** | Eigene Vue-Seiten „Lernplattform“, eigenes Build (Go + Node), eigenes Image |
| B | **Konfiguration als Code + ENAF-Edition** | Upstream-Image (gepinnt), Projekt/Reiter/Templates/Dropdowns per API aus dem Repo, Workflows als Playbooks, Installer |
| C | Begleit-Portal | Kleine eigene Web-App, die nur die Semaphore-API nutzt (Lehrer-Dashboard, Selbstkontrolle) |
| D | Upstream-Beitrag | Fehlende Funktionen (z. B. Rechte pro Host) als Pull Request bei Semaphore einbringen |

## 6. Nutzwertanalyse (1 = schlecht … 5 = sehr gut)

| Kriterium | Gewicht | A Fork | B Config-as-Code | C Portal | D Upstream |
|---|---:|---:|---:|---:|---:|
| K1 Betrieb nach Projektende ohne Wartung (N4) | 25 % | 1 | 5 | 3 | 5 |
| K2 Sicherheitsupdates übernehmen | 20 % | 1 | 5 | 3 | 5 |
| K3 Passgenauigkeit für Lehrende/Lernende | 20 % | 5 | 3 | 4 | 2 |
| K4 Aufwand im Projektzeitraum | 15 % | 1 | 5 | 2 | 2 |
| K5 Ressourcen (Server, Build) | 10 % | 2 | 5 | 4 | 5 |
| K6 Upgradefähigkeit | 10 % | 1 | 5 | 4 | 5 |
| **Nutzwert** (max. 500) | | **190 (38 %)** | **460 (92 %)** | **325 (65 %)** | **395 (79 %)**¹ |

¹ D ist zeitlich nicht planbar (Annahme durch Upstream ungewiss) und deckt nur Einzelfunktionen ab.

Begründung der wichtigsten Bewertungen:
- **A K1/K2 = 1**: Nach Projektende gibt es laut N4 keine Wartung. Ein Fork, der die wöchentlichen Releases
  und Sicherheitsfixes nicht mehr nachzieht, wird innerhalb weniger Monate zum Sicherheitsrisiko im Schulnetz.
- **A K4 = 1**: Go-Backend und Vue-Frontend in Größenordnung von mehreren MB Code einarbeiten, eigenes Build
  in CI, eigenes Image, Merge-Konflikte bei jedem Update – im Rahmen von 160 Personenstunden nicht seriös machbar.
- **A K5 = 2**: Auf dem Server (1,6 GB RAM, 1,6 GB freie Disk) ist kein Build möglich; nur über GitHub Actions + Registry.
- **B K3 = 3**: Die Oberfläche bleibt generisch, wird aber durch Reiter, sprechende Namen, Beschreibungen und
  Dropdowns für den Unterricht ausreichend vereinfacht; Ergebnisse stehen lesbar im Log.

## 7. Entscheidung
**Kein Code-Fork.** Die „maßgeschneiderte Version“ wird als **ENAF-Edition von Semaphore** umgesetzt (Variante B):

1. **Upstream-Semaphore unverändert, Version gepinnt** – Sicherheitsupdates = Tag ändern und neu starten.
2. **Projekt als Code** (`semaphore/enaf_projekt.yml`): Reiter, Templates, Survey-Auswahllisten werden aus dem
   Repo erzeugt. Neue Topologie committen → erscheint automatisch im Dropdown.
3. **Workflows als Playbooks** (`enaf_unterricht_starten.yml`, `enaf_abgabe_auswertung.yml`), da Semaphore-Workflows Pro sind.
4. **Installer** (Linux-Paket, Windows-Skript), der Semaphore + ENAF-Projekt in einem Schritt einrichtet
   (`product/`, siehe `docs/ENAF_Produkt.md`).

Variante **C (Portal)** ist als Ausbaustufe sinnvoll, sobald **A6 (Selbstkontrolle durch Lernende)** gefordert
ist: Semaphore kann Rechte nicht pro PC vergeben – ein Schüler mit „Task Runner“-Rolle könnte fremde PCs
auswerten und fremde Ergebnisse im Log sehen. Ein kleines Portal mit eigener Anmeldung (Schüler sieht nur
„seinen“ PC) wäre dafür der richtige Ort – **nicht** ein Fork. Bis dahin gilt: Auswertungen startet die
Lehrkraft; die Selbstkontrolle (ohne Punkte) legt das Feedback nur am jeweiligen PC ab.

## 8. Wann wäre ein Fork doch sinnvoll?
Nur wenn (a) eine dauerhafte Betreuung nach Projektende gesichert ist **und** (b) eine Kernfunktion
gebraucht wird, die weder per API/Portal noch per Upstream-Beitrag erreichbar ist. Beides ist derzeit nicht der Fall.
