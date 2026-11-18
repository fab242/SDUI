# Changelog

## Unreleased

- sdui-ha: Buildfix für 1.0.15 – das Dockerfile pinnt die Basisimages selbst je Architektur (`ARG BUILD_ARCH`, je Architektur eine gepinnte Stufe, finale Stufe `FROM base-${BUILD_ARCH}`), weil der Supervisor `@sha256` in `build.yaml` ablehnt und bei 1.0.14 mit dem Standard-Basisimage ohne Python baute (Build-Fehler im HA-Pilot, App blieb auf 1.0.13). `build.yaml` bleibt Quelle der Pins; `tools/build_package.py` und `release_tools` prüfen, dass die Pins im Dockerfile denen in `build.yaml` entsprechen. Version 1.0.15 als Release-Kandidat. Kein Tag, kein Release, kein HA-Update.
- sdui-ha: Release `v1.0.14` signiert und veröffentlicht (Workflow-Lauf #1, Manifest und Sigstore-Bundle als Assets); Doku nachgezogen. Kein HA-Update.
- sdui-ha: Schutz eingerichtet (Rulesets `release-tags` und `main-protection`, Deploy-Key); Doku auf Ist-Stand. Kein Tag, kein Release.

- sdui-ha: Release-Workflows `sdui-ha-release.yml` (nur manuell auf Tag) und `release-checks.yml`, Signier-Lock, Workflow-Tests, Doku `docs/RELEASE_SDUI_HA.md`. Kein Tag, kein Release.

- sdui-ha: Release-Werkzeuge (`release_tools/`, `tests_release/`) für signierte Releases (`ha_app`); Version 1.0.14 als Release-Kandidat in `config.yaml`. Kein Workflow, kein Release, kein HA-Update.

- sdui-ha: Paketvorbereitung – `config.yaml`/`build.yaml` als strikt JSON, `armv7` entfernt, Basisimages per Digest gepinnt, Dockerfile mit `BUILD_FROM`, neues Offline-Skript `tools/build_package.py` (deterministisches ZIP, Digests) samt Tests. Kein Release, kein HA-Update.

- sdui-ha: Schul-Slink, Namen und feste IDs aus Code und Standardwerten entfernt; neue optionale App-Optionen `classbook_id`, `classbook_fallback_course_id`, `kind_cloud_id`, `adult_cloud_id`, `kind_user_id`, `adult_user_id`. Klassenbuch-Modul läuft nur mit gesetzter `classbook_id`. Kein Release, kein HA-Update.
- sdui-ha: Quellenabgleich mit dem maßgeblichen HA-Stand 1.0.13. Die in PR #10 übernommenen Live-Funktionen bleiben erhalten; Kandidatenversion 1.0.14 und zusätzlicher Services-Start werden korrigiert. `Dockerfile` und `config.yaml` bytegleich aus dem laufenden Quellordner übernommen (Direkter Start über `python /app/bootstrap.py`, keine `classbook_*`-Optionen); kein neues Release oder HA-Update. Bisherige Testergebnisse und Herkunftsgrenzen bleiben dokumentiert.

- termine-chat 1.2.0: Testmodus mit eigenem Test-Empfänger (z. B. Testgruppe, Rückfall auf die bisherige Chat-ID), „🧪 TEST“-Kennzeichnung aller Testnachrichten und einzelne Testnachricht per HA-Button (`input_button`), ohne Einfluss auf die Versandhistorie. Erster Lauf wird nur noch an fehlender Versandhistorie erkannt.
- termine-chat: Quellcode der produktiven Home-Assistant-App übernommen (Version 1.1.3, inklusive Statussensor und einmaligem Neuversand) und die vollständige Historienkorrektur eingearbeitet. Die veraltete Unraid-Docker-Variante mit fehlerhaftem Relevanzfilter wurde entfernt.
- termine-chat: Endlos-Doppelversand ab mehr als 200 Terminen behoben. Die Versandhistorie wurde sortiert auf 200 Einträge gekürzt, wodurch die Termine mit den kleinsten IDs bei jedem Lauf erneut gesendet wurden. Die Historie behält jetzt alle aktuell vorhandenen Termine, wird nach jedem Versand gesichert und bei leerem Sensor nicht verändert; Regressionstests ergänzt.
- SDUI-Monorepository vorbereitet.
