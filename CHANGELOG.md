# Changelog

## Unreleased

- termine-chat: Quellcode der produktiven Home-Assistant-App übernommen (Version 1.1.3, inklusive Statussensor und einmaligem Neuversand) und die vollständige Historienkorrektur eingearbeitet. Die veraltete Unraid-Docker-Variante mit fehlerhaftem Relevanzfilter wurde entfernt.
- termine-chat: Endlos-Doppelversand ab mehr als 200 Terminen behoben. Die Versandhistorie wurde sortiert auf 200 Einträge gekürzt, wodurch die Termine mit den kleinsten IDs bei jedem Lauf erneut gesendet wurden. Die Historie behält jetzt alle aktuell vorhandenen Termine, wird nach jedem Versand gesichert und bei leerem Sensor nicht verändert; Regressionstests ergänzt.
- SDUI-Monorepository vorbereitet.
