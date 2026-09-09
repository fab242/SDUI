# Sdui → Home Assistant Bridge – Grundgerüst (v2)

Sauber modularer Aufbau für zwei Accounts (1 Kind, 1 Erwachsener). Aktuell
lauffähig: Login-Test + Status-Sensor je Account. Alles Weitere (Stundenplan,
Nachrichten, Hausaufgaben, Krankmeldung) kommt als eigenes Modul dazu, ohne
dass am Grundgerüst etwas geändert werden muss.

## Warum so gebaut

- **`config.py`** liest beliebig viele `ACCOUNT_N_*`-Blöcke, jeder mit eigener
  Rolle (`kind` / `erwachsener`). Für euch aktuell zwei, aber die Struktur
  trägt auch ein drittes Kind, ohne Codeänderung.
- **`core/sdui_client.py`** ist pro Account eine eigene Instanz mit eigenem
  Token-Cache (`/data/token_<slug>.json`) – die Accounts stören sich nicht
  gegenseitig, und ein abgelaufener Token beim einen loggt nicht den anderen
  aus.
- **`modules/base.py`** definiert den Vertrag: ein Modul bekommt Account +
  eingeloggten Client + HA-Client und pusht selbst. `applies_to()` steuert,
  ob ein Modul für eine Rolle überhaupt läuft (Stundenplan später nur für
  `kind`, Krankmeldung z.B. nur für `erwachsener`).
- **`main.py`** iteriert nur `Accounts × Module`. Fehler in einem Modul/Account
  werden geloggt, stoppen aber nicht die anderen (siehe `run_cycle`).

## Nächstes Modul bauen (Beispiel-Fahrplan)

1. `app/modules/timetable.py` anlegen, `Module` erben, `key = "timetable"`,
   `applies_to()` auf `role == "kind"` einschränken.
2. In `run()`: `client.get(f"timetables/users/{account.timetable_id}/timetable", ...)`
   aufrufen, Antwort normalisieren, per `ha.push(...)` als Sensor ablegen.
3. In `app/main.py` bei `MODULES` eintragen (eine Zeile).
4. `dashboard/status_view.yaml` um die neuen Entities erweitern.

Damit landet die volle Stundenplan/Vertretungslogik aus der ersten Version
sauber als eigenständiges Modul in dieser Struktur – ich baue es dir, sobald
das Grundgerüst bei dir läuft.

## Setup

```bash
mkdir -p /mnt/user/appdata/sdui-ha/data
cd /mnt/user/appdata/sdui-ha
# app/, Dockerfile, docker-compose.yml, sdui.env.example hierher kopieren
cp sdui.env.example sdui.env && chmod 600 sdui.env
nano sdui.env      # SDUI_SLINK, beide Accounts, HA_URL, HA_TOKEN eintragen
docker compose build
```

### Test: Login beider Accounts

```bash
docker compose run --rm sdui-ha --once
docker compose logs --tail 20
```

Erwartet: zwei Zeilen `X (rolle): verbunden`, in HA erscheinen
`sensor.sdui_<slug>_status` mit State `verbunden`.

Gezielt einen einzelnen Account/ein einzelnes Modul testen:

```bash
docker compose run --rm sdui-ha --account Kind1 --module status
```

### Dauerbetrieb

```bash
docker compose up -d
```

### Dashboard

`dashboard/status_view.yaml` Inhalt in HA → Dashboard → ⋮ →
Raw-Konfigurationseditor unter `views:` einfügen. Zeigt den Verbindungsstatus
beider Accounts plus Warnkarte bei Login-Fehler.

## Account-Rollen (aktueller Stand)

| Rolle | Aktuell genutzt für |
|---|---|
| `kind` | Stundenplan-ID vorhanden – Basis für das kommende Timetable-Modul |
| `erwachsener` | keine Stundenplan-ID nötig – Basis für spätere Module wie Nachrichten/Krankmeldung, die eher der Elternsicht entsprechen |
