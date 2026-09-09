# WAHA-Status für die Vertretungsplan-Kachel

Dieses Update liefert den Status der WhatsApp-WAHA-Session über den vorhandenen
Vertretungsplan-Statusendpunkt an Home Assistant. Bei einem Fehler erscheint
in der Vertretungsplan-Kachel ein roter Wiederherstellen-Button.

Der Plan wird dabei strikt auf **7b** gefiltert. Sammelzeilen mit allen
Klassen werden verworfen; Klassenbereiche wie `7a-7c` werden korrekt als
Änderung für 7b berücksichtigt und in der Kachel als 7b angezeigt.
Wenn die Schule denselben Plan zusätzlich als PDF bereitstellt, wird die
HTML-Tabelle bevorzugt, damit Unterrichtszeilen nicht mehrfach erscheinen.
Die Einträge werden lesbar formatiert; das im Plan angegebene Gültigkeitsdatum
wird als `plan_datum` an Home Assistant übergeben und als WhatsApp-Überschrift
verwendet.

## 4. Prüfzeiten

Standardmäßig wird der Plan in zwei Fenstern geprüft: ab **06:55 Uhr** und
**15:55 Uhr**, jeweils alle fünf Minuten bis einschließlich der 30. Minute.
Unveränderte Einträge werden über eine Inhalts-Prüfsumme weder erneut an
WhatsApp gesendet noch doppelt im Dashboard abgelegt. Optional in `.env`:

```env
CHECK_WINDOW_STARTS=06:55,15:55
CHECK_WINDOW_MINUTES=30
CHECK_INTERVAL_MINUTES=5
RUN_AT_START=false
```

## 1. Vertretungsplan-Container aktualisieren

Diese ZIP-Datei nach `/mnt/user/appdata/vertretungsplan` kopieren und dort
entpacken. Anschließend im Unraid-Terminal ausführen:

```bash
cd /mnt/user/appdata/vertretungsplan
unzip -o vertretungsplan-waha-status-update.zip
docker compose up -d --build
```

## 2. Home-Assistant-Konfiguration ergänzen

Die vollständige Referenz steht in `ha-rest-sensor.yaml`. In der bestehenden
REST-Sensor-Konfiguration des Vertretungsplans unter `json_attributes:` diese
beiden Einträge ergänzen und das Abrufintervall auf 60 Sekunden setzen:

```yaml
      - whatsapp_status
      - whatsapp_fehler
```

Zusätzlich den folgenden Dienst ergänzen. Falls es bereits einen
`rest_command:`-Abschnitt gibt, nur den eingerückten Dienst darunter einfügen
(keinen zweiten `rest_command:`-Abschnitt anlegen):

```yaml
rest_command:
  vertretungsplan_waha_reconnect:
    url: http://192.168.0.83:8199/waha/reconnect
    method: POST
    timeout: 20
```

Danach Home Assistant neu starten (der REST-Sensor und `rest_command` sind
YAML-Konfiguration).

Nach spätestens einer Minute steht im Attribut `whatsapp_status` beispielsweise
`WORKING`, `FAILED` oder `SCAN_QR_CODE`.

Der rote Dashboard-Button wird nur für Fehlerzustände angezeigt und startet die
WAHA-Session über Home Assistant neu. Bei `SCAN_QR_CODE` muss WhatsApp danach
einmalig wieder per QR-Code gekoppelt werden; ein Neustart kann diese
Anmeldung nicht ersetzen.

## 3. WhatsApp zuerst sicher testen

In der Datei `.env` des Vertretungsplan-Containers diese zwei Zeilen ergänzen:

```env
WAHA_TEST_CHAT_ID=DEINE_TEST_CHAT_ID@c.us
WAHA_PRODUCTION_ENABLED=false
```

Danach den Container neu bauen. Solange `WAHA_PRODUCTION_ENABLED=false` ist,
geht **keine** Nachricht an die bisherige `WAHA_CHAT_ID`; nur der Test-Chat
erhält sie. Erst nach deiner Freigabe stellst du auf `true` um.
