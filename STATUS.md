# Projektstatus – SDUI

**Stand: 2026-11-19**

## Add-on-Quellen Vertretungsplan und WAHA gesichert (2026-11-19)

- Die bisher nur auf Home Assistant liegenden Add-on-Quellen sind jetzt im Repository: `vertretungsplan/home-assistant-addon/` (Live-Stand **1.0.4**) und `waha/home-assistant-addon/` (Live-Stand **1.0.6**), jeweils dateigleich mit `/addons/local/…` ohne `*.bak-*` und `__pycache__`.
- Geprüft: alle Zugangsfelder in `config.yaml` leer, keine WhatsApp-Sitzungen (liegen unter `/data/sessions`), keine Chat-IDs oder Schlüssel.
- Live in Home Assistant nichts geändert. Die Unraid-Variante in `vertretungsplan/` ist älter als der Add-on-Code; Angleichung bleibt eine eigene Entscheidung.

## sdui-ha: 1.0.15 live auf Home Assistant (2026-11-18)

- Buildfix (PR #18, gemergt, main `c79f33c`): Basisimage-Pins im Dockerfile (`ARG BUILD_ARCH`, je Architektur eine gepinnte Stufe, `FROM base-${BUILD_ARCH}`); `build.yaml` unverändert. Grund: Der Supervisor lehnt `@sha256` in `build.yaml` ab und baute 1.0.14 auf einem Basisimage ohne Python (Install-Abbruch, App blieb auf 1.0.13). Testbuild der amd64-Stufe auf Unraid bestanden (Python 3.12.12, requests 2.32.3).
- Release **`v1.0.15`** signiert und veröffentlicht (Tag auf `c79f33c` per Deploy-Key, Lauf #2 mit externer Ed25519-Freigabe, öffentlicher Sigstore-Eintrag mit gesonderter Zustimmung). Assets: `sdui-ha-1.0.15.zip` (95 103 Bytes, sha256 `2b83218239d5bc36ef00be5cce066c9ea31e0f2ed59b113110009f57236b1619`), `release-manifest.json`, `release-manifest.sigstore.json`.
- HA-Pilot über den HA-App-Ausführer (`fab242/MCP`, `mcp_app_executor` 0.1.1): `install` 1.0.15 → Build auf aarch64 erfolgreich (ca. 13 s) → `rollback` auf 1.0.13 (Teilsicherung) → `install` 1.0.15. Live: **1.0.15**, gestartet, sechs ID-Optionen erhalten, keine neuen Fehler. `auto_update` der App ist aus.
- `v1.0.14` bleibt als veröffentlichtes Release bestehen, ist in HA aber nicht installierbar.

## sdui-ha: erster signierter Release P4 (veröffentlicht 2026-11-17)

- Release `v1.0.14` (Tag auf `09d83ae`, per Deploy-Key) am 2026-11-17 veröffentlicht; ist „latest“. Assets (Digest per API geprüft):
  - `sdui-ha-1.0.14.zip` (94 830 Bytes, sha256 `2e8bbcd242c216b11117dc352497cabd06379f24dd8678a10e586bf901cb40fd`)
  - `release-manifest.json` (sha256 `8ce0d0b91fed5a140aa21c82ad024b8018632e8ff10a7b079b89c9f9161d7bf5`)
  - `release-manifest.sigstore.json` (sha256 `b6e99c47a22d0d1ac6f875ac97a967b6b6eea2b90462e9d030ba34ebf177d92f`)
- Ablauf: Probe `--dry-run`, externe Ed25519-Freigabe, Workflow-Lauf `sdui-ha-release.yml` #1 mit snapshot, authorize, sign und verify grün; öffentlicher Sigstore-Eintrag mit gesonderter Zustimmung des Owners.
- Nichts in Home Assistant installiert; Installation erst im Pilot (HA-Backup, Rollback auf 1.0.13).

## sdui-ha: Schutz P3 (umgesetzt 2026-11-17)

- Deploy-Key `sdui-release-tag` (Schreibrecht; Schlüsseldatei nur auf dem Release-Server, nie im Repo) und zwei Rulesets sind aktiv (per API und Browser bestätigt):
  - `release-tags` (id 27479347): Tags `v*`; Bypass nur Deploy-Key; Anlegen, Ändern, Löschen und Force-Push gesperrt.
  - `main-protection` (id 27479473): Standardbranch; kein Bypass; Löschen und Force-Push gesperrt; Pull Request erforderlich (0 Freigaben); Pflicht-Check `release-tools`.
- Actions-Einstellungen geprüft, nicht geändert (Workflow-Rechte nur lesend, „Create and approve pull requests“ aus).
- Tag-Probe mit dem Deploy-Key bestanden (Probe-Tag angelegt und wieder gelöscht; danach keine Tags, keine Releases). Zu diesem Zeitpunkt gab es noch keinen Release-Tag und keinen Release.

## sdui-ha: Release-Workflows P2 (seit PR #15 in main, `102afc3`)

- Neu `.github/workflows/sdui-ha-release.yml` (nur `workflow_dispatch` auf Tag `v<semver>`, OIDC nur im Job `sign`), `.github/workflows/release-checks.yml` (Check `release-tools` bei jedem Pull Request, ohne Pfadfilter), `requirements-release-signing.lock` (byteidentisch zur Vorlage), Workflow-Tests, `docs/RELEASE_SDUI_HA.md`. Offline-Tests: 77 Release-Tests (1 übersprungen: sigstore nur in den Signier-Jobs installiert) und 34 sdui-ha-Tests bestanden. Der Merge hat nichts ausgelöst (kein Tag, Release oder HA-Eingriff); der Check `release-tools` lief grün auf PR #15.

## sdui-ha: Release-Werkzeuge P1 (seit PR #14 in main, `8c84765`)

- Neu im Repo-Wurzelverzeichnis `release_tools/` und `tests_release/`, abgeleitet aus spotify-flex (512b8d5): deterministisches Paket-ZIP aus den Git-Objekten (nur Dateien des Executor-Vertrags, Ordner `sdui-ha/home-assistant-addon/`), Manifest mit `target: ha_app`, Mindestversion HA 2026.11.0, Freigabe-/Signaturprüfung mit projektspezifischer Domäne und Zweck. Der gemeinsame Freigabeschlüssel bleibt derselbe (Fingerprint aus der Vorlage).
- Version in `config.yaml` auf 1.0.14 (Release-Kandidat; Code unverändert, nur Paket/Basisimage). Seit 2026-11-17 als Release `v1.0.14` veröffentlicht, nicht installiert.
- Offline-Tests: 57 Release-Tests und 34 sdui-ha-Tests bestanden. Kein Workflow, Tag, Release, Build oder HA-Eingriff.

## sdui-ha: Paketvorbereitung U7k-1c (seit PR #13 in main, `37f560a`)

- `config.yaml` und `build.yaml` sind strikt JSON (gültiges YAML); `arch` nur `aarch64` und `amd64` (armv7 entfernt, vom Executor-Vertrag nicht zugelassen). Version bleibt 1.0.13.
- `build.yaml` pinnt die HA-Basisimages per GHCR-Digest (`…-base-python:3.12-alpine3.20`, Digests am 17.11.2026 per `docker buildx imagetools inspect` ermittelt); `Dockerfile` nutzt `ARG BUILD_FROM` / `FROM ${BUILD_FROM}`. Das Basisimage ändert sich damit gegenüber dem laufenden 1.0.13 (`python:3.12-alpine`); die Lauffähigkeit mit `init: false` ist erst im HA-Pilot belegt.
- Neu `sdui-ha/tools/build_package.py` (nur Standardbibliothek, offline): Dateiliste nach Executor-Vertrag, Prüfung, deterministisches ZIP, SHA-256 und Policy-Digests. Gegenprobe mit `verify_archive` des MCP-Executors (main d7c2205) erfolgreich.
- Offline-Testlauf: 34 Tests bestanden (`tests/test_package.py` neu, bestehende Tests an JSON-Format angepasst). Kein Workflow, Tag, Release, Container-Build oder HA-Eingriff.
- Doppelte App-Kopie `sdui-ha/app` bleibt vorerst; Quelle für das Paket ist `sdui-ha/home-assistant-addon/`.

## sdui-ha: personenbezogene Standardwerte entfernt (Branch `fix/sdui-ha-personal-defaults`)

- Schul-Slink, Namen und feste IDs (Cloud, Nutzer, Klassenbuch, Rückfall-Kurs) stehen nicht mehr im Code und in den Standardwerten von `config.yaml`. Sie kommen aus neuen optionalen App-Optionen (`classbook_id`, `classbook_fallback_course_id`, `kind_cloud_id`, `adult_cloud_id`, `kind_user_id`, `adult_user_id`), die `bootstrap.py` durchreicht.
- Ohne `classbook_id` wird das Klassenbuch-Modul mit Warnung übersprungen. **Vor einem Update der laufenden App müssen die Werte in den HA-App-Optionen eingetragen werden**, sonst fällt der Klassenbuch-Sensor aus (der laufende Stand 1.0.13 nutzt die fest eingebauten Werte).
- Offline-Testlauf 17.11.2026: 24 Tests bestanden. Kein Build, Release oder HA-Eingriff. Die Werte bleiben in der Git-Historie des privaten Repos.

## SDUI Welle 2b – Quellenabgleich mit HA 1.0.13

- Maßgeblich ist der bestätigte installierte HA-Stand 1.0.13.
- PR #10 wurde nach main gemergt (Merge-Commit `d0b9c1fc24aa638b8a085e0a2c0997d22afa9dbe`); die verifizierten Live-Quelldateien bleiben erhalten.
- Dieser Korrekturbranch setzt die Versionsangabe auf 1.0.13 und übernimmt `Dockerfile` und `config.yaml` bytegleich aus dem laufenden Quellordner `/addons/local/sdui_ha` (Prüfsummenvergleich 17.11.2026, Host `aarch64`). App-Code, `bootstrap.py` und `build.yaml` sind dort gleich wie im Repo; das Services-Skript wird im Image nicht verwendet und bleibt entfernt.
- Auf dem HA-Host liegen zwei identische Ordner mit dem Slug `sdui_ha` (`/addons/local/sdui_ha`, `/addons/local/sdui-ha`) und eine veraltete Kopie 1.0.8 in `/addons/sdui-ha`; `auto_update` der App ist eingeschaltet. Aufräumen und Abschalten sind eigene, freizugebende Aufgaben.
- Historisches Ergebnis aus PR #10: 21 Offline-Tests bestanden mit Python 3.9 und Requests 2.32.3. Der Verpackungstest wurde an das Live-Dockerfile angepasst; Offline-Testlauf am 17.11.2026 siehe unten.
- Offline-Testlauf 17.11.2026 (`test_live_reconciliation.py`, Netz gesperrt): 21 Tests bestanden. Kein Container-Build.
- Die historische vollständige Build-Herkunft von 1.0.13 bleibt unbelegt. Der Quellenabgleich behauptet keine vollständige Image-Reproduktion; das Basisimage `python:3.12-alpine` ist ohne Digest.
- Die Korrektur ist erst nach ihrem eigenen Merge main-Stand. Kein Release, Publish oder produktiver Eingriff; keine zusätzliche Build-/Installationsplanung.

## Bestätigt
- Das bestehende Projekt-Repository ist `fab242/SDUI`.
- Eine grundlegende KI-Projektdokumentation wird über einen eigenen Onboarding-PR vorgeschlagen.
- Home Assistant: Die Vertretungsplan-App prüft seit 2026-11-01 in den Fenstern 06:55, 17:55 und 19:55 Uhr jeweils 120 Minuten lang alle fünf Minuten.
- Ein nach 18:25 Uhr veröffentlichter Montags-Vertretungseintrag wurde beim kontrollierten Sofortabruf erkannt; der Home-Assistant-Sensor wurde erfolgreich aktualisiert.
- Vertretungsplan-Nachrichten gehen ausschließlich an die produktive Vertretungsgruppe; der persönliche Testchat ist deaktiviert.
- Die SDUI-Ansichten in `dashboard-home` und `dashboard-home-flex` starten am Samstag und Sonntag auf der Montagskarte; Montag bis Freitag bleibt der jeweilige aktuelle Wochentag vorausgewählt.
- termine-chat: Am 2026-11-09 sendete die HA-App ab mehr als 200 Terminen dieselben Termine alle fünf Minuten erneut. Ursache war die Kürzung der Versandhistorie auf 200 Einträge. Live wurde die Kürzung entfernt (App 1.1.2 neu gebaut, stummer Dry-Run, danach produktiv); seit 13:36 Uhr läuft der Versand ohne Wiederholungen.
- termine-chat: Der Quellcode der HA-App liegt im Repository (`termine-chat/`, Version 1.1.3 mit vollständiger Historienkorrektur und Regressionstests).

## Noch offen
- Aktueller fachlicher Entwicklungsstand: aus der vorhandenen Projektarbeit prüfen und hier dokumentieren.
- Schreibfähigkeit von Claude/Claude Code für dieses Repository testen.

## Arbeitsweise
Nur bestätigte Änderungen und überprüfte Commits/PRs als erledigt markieren. Diese Datei ist keine automatisch erzeugte Live-Statusanzeige.
