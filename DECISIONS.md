# Projektentscheidungen – SDUI

| Datum | Entscheidung | Begründung |
| --- | --- | --- |
| 2026-10-24 | Projektspezifische Fakten und Arbeitsstände werden im eigenen Repository dokumentiert | Keine konkurrierenden Kopien im zentralen KI-Verwaltungs-Repository |
| 2026-10-24 | Codeänderungen werden per Branch/Pull Request vorgeschlagen | Nachvollziehbare Prüfung vor Merge nach `main` |

Weitere Entscheidungen nur mit belastbarem Kontext, Datum und Begründung ergänzen.

## 2026-11-15 – sdui-ha Welle 2b, R3-Codeumfang

- Die verifizierten Container-Exporte bilden die Grundlage der Funktionsübernahme; Git-main bleibt Basis für unveränderte Dateien. Die historische Herkunft von 1.0.13 wird nicht als geklärt behauptet.
- Bestehendes Live-Verhalten bleibt erhalten: Chatöffnen versucht einen Lesestatus-Schreibzugriff; keine zusätzliche Bedienaktion oder Abschaltung. Externe Routengültigkeit ist offline nicht beweisbar.
- Ein Bootstrap für App-Optionen; Services-Start delegiert an ihn. Die vier classbook-Optionen bleiben wie im Live-Bootstrap ohne Übergabe; ihre spätere Aktivierung wäre eine eigene Verhaltensänderung.
- Kandidat 1.0.14 dient der nachvollziehbaren Quellversionierung, nicht als Behauptung einer Veröffentlichung. Beide vorhandenen Python-Quellkopien bleiben identisch und werden darauf getestet.
- Merge, signierte Veröffentlichung und HA-Installation benötigen getrennte Freigaben. Vor einer späteren Installation sind Zielimage-Test und ein geprüfter Rückkehrweg aus laufendem Image plus App-Daten erforderlich; der lokale Quellordner 1.0.8 allein reicht nicht.
