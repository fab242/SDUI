# Changelog

## Unreleased

- sdui-ha: Kandidat 1.0.14 übernimmt die verifizierten Live-Unterschiede von 1.0.13 (Chat-Lesestatus, Logging, InfoPoint-Status), vereinheitlicht den Services-Start über bootstrap.py und ergänzt 21 Offline-Regressionstests. Kein Release oder HA-Update. Klassenbuch-Optionsübergabe bleibt wie live deaktiviert; Herkunftslücke und Build-Grenzen stehen in der App-README.

- termine-chat 1.2.0: Testmodus mit eigenem Test-Empfänger (z. B. Testgruppe, Rückfall auf die bisherige Chat-ID), „🧪 TEST“-Kennzeichnung aller Testnachrichten und einzelne Testnachricht per HA-Button (`input_button`), ohne Einfluss auf die Versandhistorie. Erster Lauf wird nur noch an fehlender Versandhistorie erkannt.
- termine-chat: Quellcode der produktiven Home-Assistant-App übernommen (Version 1.1.3, inklusive Statussensor und einmaligem Neuversand) und die vollständige Historienkorrektur eingearbeitet. Die veraltete Unraid-Docker-Variante mit fehlerhaftem Relevanzfilter wurde entfernt.
- termine-chat: Endlos-Doppelversand ab mehr als 200 Terminen behoben. Die Versandhistorie wurde sortiert auf 200 Einträge gekürzt, wodurch die Termine mit den kleinsten IDs bei jedem Lauf erneut gesendet wurden. Die Historie behält jetzt alle aktuell vorhandenen Termine, wird nach jedem Versand gesichert und bei leerem Sensor nicht verändert; Regressionstests ergänzt.
- SDUI-Monorepository vorbereitet.
