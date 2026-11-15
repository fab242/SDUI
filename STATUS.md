# Projektstatus – SDUI

**Stand: 2026-11-15**

## SDUI Welle 2b – Arbeitsbranch, noch nicht main

- R3-Codeauftrag: verifizierte Live-Unterschiede von sdui-ha 1.0.13 in beiden Quellkopien übernommen; App-Kandidat 1.0.14.
- Startpfad konsolidiert: Dockerfile kopiert bootstrap.py; Services-Skript ruft ausschließlich diesen Bootstrap auf.
- 21 Offline-Tests bestanden (Python 3.9, Requests 2.32.3, synthetische Daten, Netzwerk gesperrt).
- Nicht verifiziert: Container-Build/Python-3.12-Zielimage, HA-Start, externe SDUI-Schreibrouten, historische vollständige Build-Herkunft von 1.0.13. Docker ist in der Arbeitsumgebung nicht vorhanden.
- Kein Merge, Release, Publish oder produktiver Eingriff. Details und Export-Prüfsummen: `sdui-ha/home-assistant-addon/README.md`.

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
