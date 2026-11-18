# Projektentscheidungen – SDUI

| Datum | Entscheidung | Begründung |
| --- | --- | --- |
| 2026-10-24 | Projektspezifische Fakten und Arbeitsstände werden im eigenen Repository dokumentiert | Keine konkurrierenden Kopien im zentralen KI-Verwaltungs-Repository |
| 2026-10-24 | Codeänderungen werden per Branch/Pull Request vorgeschlagen | Nachvollziehbare Prüfung vor Merge nach `main` |

Weitere Entscheidungen nur mit belastbarem Kontext, Datum und Begründung ergänzen.

## 2026-11-18 – Basisimage-Pin im Dockerfile

- Der Supervisor akzeptiert `@sha256` nicht in `build.yaml` (`build_from`). Basisimage-Pins stehen deshalb im Dockerfile, ausgewählt über `BUILD_ARCH`; `build.yaml` bleibt als Quelle der Pins und Paketvertrag bestehen. Paket- und Release-Werkzeuge prüfen die Übereinstimmung. Release `v1.0.14` bleibt unverändert veröffentlicht, ist aber in HA nicht baubar; der nächste Kandidat ist 1.0.15.

## 2026-11-17 – sdui-ha erster Release

- Erster signierter Release ist `v1.0.14` auf dem Doku-Commit `09d83ae`; der öffentliche Sigstore-Eintrag wurde vom Owner gesondert für genau diesen einen Lauf freigegeben.
- Release-Assets lädt und veröffentlicht der Owner im Browser; Claude prüft Assets und Digests per API. Für Owner-Schritte nur den Weg „Releases-Liste → Bearbeiten beim Draft“ nennen, weil Bearbeitungsadressen von Drafts nicht stabil sind (eine Adresse über den Tag legte einen zweiten Draft an).

## 2026-11-17 – sdui-ha Release-Workflows

- `release-checks.yml` läuft ohne Pfadfilter bei jedem Pull Request, damit der spätere Pflicht-Check `release-tools` in `main-protection` Merges anderer Unterprojekte im Monorepo nicht blockiert.
- Workflow-Datei heißt `sdui-ha-release.yml` (bindet die Signatur-Identität); sonst unveränderte Kopie der geprüften Vorlage.

## 2026-11-17 – sdui-ha Release (Beschlüsse Eigentümer)

- Tag-Format `v<MAJOR.MINOR.PATCH>` (gemeinsame Werkzeuge erwarten das). Aus diesem Monorepo wird nur sdui-ha veröffentlicht; weitere Apps brauchen eine eigene Entscheidung.
- Mindestversion Home Assistant 2026.11.0; erste Release-Version 1.0.14. Manifest meldet `rollback.supported: false` (Rückweg über HA-App-Backup, `requires_backup: true`), weil das Schema für `supported: true` eine feste vorherige Version verlangt.
- Release-Werkzeuge liegen im Repo-Wurzelverzeichnis, weil der Freigabe-Helfer `release_tools/cli.py` dort erwartet; Signatur-Workflow-Datei wird `.github/workflows/sdui-ha-release.yml`.

## 2026-11-17 – sdui-ha Paketvorbereitung

- Paketquelle ist `sdui-ha/home-assistant-addon/`; die Wurzelkopie `sdui-ha/app` bleibt, bis `docker-compose` und Test angepasst werden (eigener Schritt).
- `armv7` entfällt, Basisimages werden per GHCR-Digest gepinnt, Dockerfile nutzt `BUILD_FROM`. Begründung: Executor-Vertrag verlangt gepinnte Basis und bytegenaue Dockerfile/build.yaml-Digests. Digest-Erneuerung nur bewusst freigegeben.

## 2026-11-15 – sdui-ha Welle 2b, R3-Codeumfang

- Die verifizierten Container-Exporte bilden die Grundlage der Funktionsübernahme; Git-main bleibt Basis für unveränderte Dateien. Die historische Herkunft von 1.0.13 wird nicht als geklärt behauptet.
- Bestehendes Live-Verhalten bleibt erhalten: Chatöffnen versucht einen Lesestatus-Schreibzugriff; keine zusätzliche Bedienaktion oder Abschaltung. Externe Routengültigkeit ist offline nicht beweisbar.
- Ein Bootstrap für App-Optionen; die ursprüngliche Services-Start-Entscheidung aus PR #10 wird durch die Korrektur vom 2026-11-16 unten ersetzt. Die vier classbook-Optionen bleiben wie im Live-Bootstrap ohne Übergabe; ihre spätere Aktivierung wäre eine eigene Verhaltensänderung.
- Der ursprünglich in PR #10 eingeführte Kandidat 1.0.14 wird durch den maßgeblichen installierten Versionsstand 1.0.13 ersetzt. Beide Python-Quellkopien bleiben erhalten.
- Merge und produktive Aktionen bleiben getrennt freizugeben; der Quellenabgleich beauftragt keine Veröffentlichung oder Installation.

## 2026-11-16 – HA ist der maßgebliche Stand

- GitHub bildet die bestätigten Quellen und den beobachteten Start des installierten Standes 1.0.13 ab; keine neue Kandidatenversion.
- Direkter Containerstart über `python /app/bootstrap.py`; der zusätzliche Services-Start entfällt. Das historische vollständige Build-Rezept bleibt unbekannt.

## 2026-11-17 – Personenbezogene Werte nur über App-Optionen

- Feste IDs und Namen werden aus Code und `config.yaml`-Standardwerten entfernt; Rückfallwerte kommen ausschließlich aus optionalen App-Optionen, die `bootstrap.py` als Umgebungsvariablen setzt. Verhalten bleibt gleich, sofern die Optionen befüllt sind.
- Das Klassenbuch-Modul läuft ohne `classbook_id` nicht (Warnung statt Anfrage mit leerer ID).
- Git-Historie wird nicht umgeschrieben (privates Repo, keine Zugangsdaten).
- Treffer außerhalb von `sdui-ha` (`sdui.env.example`, `termine-chat`, `vertretungsplan`) sind eigene Teilprojekte und nicht Teil dieser Änderung.

## 2026-11-17 – Dockerfile und Optionen aus dem laufenden Quellordner

- Maßgeblich ist der Quellordner `/addons/local/sdui_ha` (nicht `/addons/sdui-ha`, das ist 1.0.8). `Dockerfile` und `config.yaml` werden bytegleich übernommen: Basisimage `python:3.12-alpine` mit `tzdata`, kein `ENTRYPOINT []`, keine `classbook_*`-Optionen.
- Personenbezogene Standardwerte (`config.yaml`, feste IDs in `cloud.py`) bleiben in diesem PR unverändert und werden in einem eigenen PR entfernt.
- Digest-Pinnung des Basisimages und Paketierung folgen im Release-Umfang, nicht hier.
- Bestehendes Funktionsverhalten bleibt erhalten. Zusätzliche Build-, Release- und Installationsaufgaben entfallen für diesen Auftrag; keine neuen Testläufe. Bereits belegte Ergebnisse bleiben als historische Ergebnisse dokumentiert.

## 2026-11-17 – sdui-ha Schutz (Beschlüsse Eigentümer)

- `main-protection` gilt für das ganze Monorepo: Änderungen an `main` nur per Pull Request mit grünem Check `release-tools` (0 erforderliche Freigaben, kein Bypass).
- Tags `v*` kann nur der Deploy-Key `sdui-release-tag` anlegen, ändern oder löschen; der Schlüssel liegt nur auf dem Release-Server.
- Actions-Einstellungen bleiben unverändert (alle Actions erlaubt, SHA-Pinning nicht erzwungen); die Workflows pinnen ihre Actions selbst.
