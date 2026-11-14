# WAHA

WAHA stellt die WhatsApp-Verbindung für `vertretungsplan` und `termine-chat` bereit.

## Unraid-Docker

```bash
cp .env.example .env
cp docker-compose.yml.example docker-compose.yml
docker compose up -d
```

Danach die WAHA-Weboberfläche öffnen und WhatsApp einmalig per QR-Code verbinden.
Die Sitzungsdaten liegen unter `sessions/` und bleiben außerhalb von Git.

## WhatsApp neu koppeln (z. B. nach einem Handywechsel)

Nach einem Handywechsel oder wenn WhatsApp die verknüpften Geräte abmeldet, hilft ein
Neustart der WAHA-App nicht. Die Sitzung muss neu gekoppelt werden:

1. Im Home-Assistant-Dashboard (SDUI-Ansicht) erscheint statt des Neustart-Buttons
   „WhatsApp neu koppeln“, sobald `sensor.waha_status` `SCAN_QR_CODE` meldet. Der Button
   öffnet eine Anleitung mit dem Link zum WAHA-Dashboard (`http://HA-IP:9998/dashboard/`).
2. Im WAHA-Dashboard bei der Sitzung `default` auf „Login“ (Pfeil in die Tür) klicken.
   Steht die Sitzung auf `FAILED`, zuerst „Logout“, dann „Start“.
3. Am Handy: WhatsApp → Einstellungen → Verknüpfte Geräte → Gerät hinzufügen → QR-Code
   scannen.

Hinweise:

- Für Vertretungsplan und Termine-Chat wird nur die Sitzung `default` benötigt. Im Code
  dieses Repositories wird keine weitere Sitzung verwendet.
- Meldet WhatsApp, dass neue Geräte derzeit nicht verknüpft werden können, sperrt WhatsApp
  nach mehreren Kopplungen in kurzer Zeit vorübergehend. Dann einige Stunden warten und
  nicht wiederholt versuchen.
- Ist die Sitzung `WORKING`, verschwindet der Button im Dashboard von selbst.

Die produktive WAHA-Konfiguration, API-Schlüssel und die WhatsApp-Sitzung bleiben
außerhalb dieses Repositories. Der Wert `WAHA_API_KEY` muss in den sendenden Apps
als `WAHA_APIKEY` hinterlegt werden.
