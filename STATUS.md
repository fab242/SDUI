# Projektstatus – SDUI

**Stand: 2026-11-16**

## SDUI Welle 2b – Quellenabgleich mit HA 1.0.13

- Maßgeblich ist der bestätigte installierte HA-Stand 1.0.13.
- PR #10 wurde nach main gemergt (Merge-Commit `d0b9c1fc24aa638b8a085e0a2c0997d22afa9dbe`); die verifizierten Live-Quelldateien bleiben erhalten.
- Dieser Korrekturbranch setzt die Versionsangabe auf 1.0.13 und bildet den belegten direkten Start `python /app/bootstrap.py` ab. Das zusätzliche Services-Skript entfällt.
- Historisches Ergebnis aus PR #10: 21 Offline-Tests bestanden mit Python 3.9 und Requests 2.32.3. Der vorhandene Verpackungstest wurde an den direkten Start angepasst; keine neuen Testläufe oder Builds für diese Korrektur.
- Die historische vollständige Build-Herkunft von 1.0.13 bleibt unbelegt. Der Quellenabgleich behauptet keine vollständige Image-Reproduktion.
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
