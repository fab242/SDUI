# Vertretungsplan 7b → Home Assistant + WhatsApp

Holt zweimal täglich (07:30 / 18:00) den Vertretungsplan der Evangelischen
Gemeinschaftsschule Erfurt, filtert die Klasse 7b, erkennt Änderungen und
meldet sie per WhatsApp. Der Stand steht zusätzlich über einen kleinen
HTTP-Statusendpunkt bereit, den Home Assistant per REST-Sensor abfragt und
als Karte anzeigt.

Unraid-Server: `192.168.0.83` (Container läuft hier)
Home-Assistant-Server: `192.168.0.127` (fragt den Container per HTTP ab)

```
Unraid-Container (Python), 192.168.0.83:8199
   ├─ Formular-Login auf der Schulseite (Session-Cookie)
   ├─ HTML-Tabellen + verlinkte PDFs parsen
   ├─ Zeilen mit "7b" filtern → SHA256-Fingerprint je Plandatum → /data/state.json
   ├─ HTTP GET /status liefert aktuellen Stand als JSON
   └─ WhatsApp nur bei Änderung

Home Assistant, 192.168.0.127
   └─ REST-Sensor fragt http://192.168.0.83:8199/status ab
      → sensor.vertretungsplan_7b
```

## 1. Installation auf Unraid

```bash
mkdir -p /mnt/user/appdata/vertretungsplan
cd /mnt/user/appdata/vertretungsplan
# Dateien hierher kopieren
cp .env.example .env && nano .env       # Zugangsdaten eintragen
docker compose up -d --build
docker logs -f vertretungsplan
```

Ohne Compose:

```bash
docker build -t vplan:latest .
docker run -d --name vertretungsplan --restart unless-stopped \
  --env-file /mnt/user/appdata/vertretungsplan/.env \
  -v /mnt/user/appdata/vertretungsplan:/data \
  vplan:latest
```

Im Unraid-Docker-Tab taucht der Container danach ganz normal auf.

## 2. Erster Testlauf (wichtig)

Beim allerersten Mal einmal manuell mit Debug laufen lassen:

```bash
docker run --rm --env-file .env -e RUN_ONCE=1 -e VERBOSE=1 -e DUMP_RAW=1 \
  -v /mnt/user/appdata/vertretungsplan:/data vplan:latest
```

Danach in `/mnt/user/appdata/vertretungsplan/debug/` nachsehen:

* `raw-*.txt` – alle extrahierten Zeilen
* `page-*.html` – die eingeloggte Seite

Wenn dort die 7b-Zeilen auftauchen, aber das Skript nichts findet, liegt es an
der Struktur der Seite (z. B. Plan als Bild oder JS-nachgeladen) – dann muss
der Parser angepasst werden. Die Datei `raw-*.txt` ist dafür die Grundlage.

## 3. WhatsApp

**Variante A – CallMeBot** (kostenlos, in 2 Minuten fertig, sendet nur an deine
eigene Nummer): Nummer `+34 644 51 95 23` als Kontakt speichern, ihr
`I allow callmebot to send me messages` schicken, den zurückgeschickten API-Key
in `.env` eintragen.

**Variante B – WAHA** (Container auf Unraid, beliebige Empfänger/Gruppen,
inoffizielle WhatsApp-Web-Anbindung):

```bash
docker run -d --name waha --restart unless-stopped -p 3000:3000 devlikeapro/waha
```

Auf `http://SERVER:3000` QR-Code scannen, dann in `.env`
`WA_PROVIDER=waha` und `WAHA_CHAT_ID=49151...@c.us` setzen.

Hinweis: WAHA nutzt keine offizielle API – WhatsApp kann solche Sessions
grundsätzlich sperren. Für den offiziellen Weg bräuchtest du die WhatsApp
Business Cloud API (Meta-Account, außerhalb des 24-h-Fensters nur genehmigte
Template-Nachrichten).

## 4. Home Assistant

Kein MQTT nötig. Home Assistant fragt den Container direkt per HTTP ab.

1. `ha-rest-sensor.yaml` Inhalt in die `configuration.yaml` von Home
   Assistant einfügen (oder per `!include` einbinden). Die dort hinterlegte
   Adresse `http://192.168.0.83:8199/status` zeigt auf den Unraid-Server.
2. **Entwicklerwerkzeuge → YAML → Konfiguration neu laden** (oder HA neu
   starten).
3. Testen: `http://192.168.0.83:8199/status` im Browser von einem Gerät im
   selben Netz öffnen - sollte JSON mit den 7b-Einträgen zeigen.

Der Sensor `sensor.vertretungsplan_7b` fragt alle 15 Minuten den aktuellen
Stand ab (`scan_interval` in `ha-rest-sensor.yaml` anpassbar). Der Container
selbst prüft die Schulseite weiterhin nur zu den festen Zeiten
(`SCHEDULE_TIMES`) - der Sensor zeigt also einfach den letzten bekannten
Stand zeitnah in HA an.

Attribute:

| Attribut | Inhalt |
|---|---|
| `eintraege` | Liste der 7b-Zeilen |
| `text` | fertig formatierter Block |
| `anzahl` | Anzahl Einträge |
| `geaendert` | ob sich seit dem letzten Lauf etwas geändert hat |
| `letzte_pruefung` | Zeitstempel |
| `fehler` | Fehlertext, falls der Abruf scheiterte |

Karte: Inhalt von `ha-lovelace-card.yaml` in eine manuelle Karte einfügen.
Optionale Automationen: `ha-automation.yaml`.
Sensor-Konfiguration: `ha-rest-sensor.yaml`.

## 5. Stellschrauben

| ENV | Wirkung |
|---|---|
| `KLASSE` | andere Klasse, z. B. `8a` |
| `SCHEDULE_TIMES` | z. B. `06:45,13:00,18:00` |
| `NOTIFY_ALWAYS` | `true` = jeder Lauf sendet, auch ohne Änderung |
| `NOTIFY_ON_EMPTY` | `false` = keine Meldung, wenn Einträge wegfallen |
| `RUN_AT_START` | Sofortprüfung beim Containerstart |

Der Zeitplan läuft im Container (TZ Europe/Berlin, Sommerzeit passt also).
Willst du stattdessen Home Assistant den Takt vorgeben lassen, setz
`SCHEDULE_TIMES=` leer, `RUN_AT_START=true` und starte den Container per
`shell_command` mit `docker start vertretungsplan` aus einer HA-Automation.
