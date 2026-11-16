# Projektentscheidungen – SDUI

| Datum | Entscheidung | Begründung |
| --- | --- | --- |
| 2026-10-24 | Projektspezifische Fakten und Arbeitsstände werden im eigenen Repository dokumentiert | Keine konkurrierenden Kopien im zentralen KI-Verwaltungs-Repository |
| 2026-10-24 | Codeänderungen werden per Branch/Pull Request vorgeschlagen | Nachvollziehbare Prüfung vor Merge nach `main` |

Weitere Entscheidungen nur mit belastbarem Kontext, Datum und Begründung ergänzen.

## 2026-11-15 – sdui-ha Welle 2b, R3-Codeumfang

- Die verifizierten Container-Exporte bilden die Grundlage der Funktionsübernahme; Git-main bleibt Basis für unveränderte Dateien. Die historische Herkunft von 1.0.13 wird nicht als geklärt behauptet.
- Bestehendes Live-Verhalten bleibt erhalten: Chatöffnen versucht einen Lesestatus-Schreibzugriff; keine zusätzliche Bedienaktion oder Abschaltung. Externe Routengültigkeit ist offline nicht beweisbar.
- Ein Bootstrap für App-Optionen; die ursprüngliche Services-Start-Entscheidung aus PR #10 wird durch die Korrektur vom 2026-11-16 unten ersetzt. Die vier classbook-Optionen bleiben wie im Live-Bootstrap ohne Übergabe; ihre spätere Aktivierung wäre eine eigene Verhaltensänderung.
- Der ursprünglich in PR #10 eingeführte Kandidat 1.0.14 wird durch den maßgeblichen installierten Versionsstand 1.0.13 ersetzt. Beide Python-Quellkopien bleiben erhalten.
- Merge und produktive Aktionen bleiben getrennt freizugeben; der Quellenabgleich beauftragt keine Veröffentlichung oder Installation.

## 2026-11-16 – HA ist der maßgebliche Stand

- GitHub bildet die bestätigten Quellen und den beobachteten Start des installierten Standes 1.0.13 ab; keine neue Kandidatenversion.
- Direkter Containerstart über `python /app/bootstrap.py` ohne Entrypoint; der zusätzliche Services-Start entfällt. Das historische vollständige Build-Rezept bleibt unbekannt.
- Bestehendes Funktionsverhalten bleibt erhalten. Zusätzliche Build-, Release- und Installationsaufgaben entfallen für diesen Auftrag; keine neuen Testläufe. Bereits belegte Ergebnisse bleiben als historische Ergebnisse dokumentiert.
