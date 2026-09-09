# SDUI

Privates Monorepository für die SDUI- und Home-Assistant-Integration.

## Anwendungen

- `sdui-ha` – SDUI-Bridge für Stundenplan, Chats, News, Cloud, Kalender, Klassenbuch und Noten.
- `vertretungsplan` – Abruf und Statusaufbereitung für den Vertretungsplan der Klasse 7b.
- `termine-chat` – Versand neu erkannter SDUI-Termine als einzelne WhatsApp-Nachrichten.
- `waha` – Dokumentation und Beispielkonfiguration für den WhatsApp-Dienst.

## Sicherheit

Dieses Repository bleibt privat. Zugangsdaten, API-Schlüssel, Token, WhatsApp-Sitzungen
und Laufzeitdaten gehören niemals in Git. Für jede Anwendung gibt es ausschließlich
eine `.env.example`-Vorlage ohne echte Werte.

## Entwicklung

Jede Anwendung ist eigenständig als Docker-App ausführbar. Die Unterordner werden
schrittweise zusätzlich als Home-Assistant-OS-Add-ons vorbereitet.
