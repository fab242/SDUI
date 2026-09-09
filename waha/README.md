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

Die produktive WAHA-Konfiguration, API-Schlüssel und die WhatsApp-Sitzung bleiben
außerhalb dieses Repositories. Der Wert `WAHA_API_KEY` muss in den sendenden Apps
als `WAHA_APIKEY` hinterlegt werden.
