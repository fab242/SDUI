# Vertretungsplan 7b – Home-Assistant-App

Die App übernimmt den bestehenden Vertretungsplan-Parser unverändert und speichert
den Status dauerhaft in ihrem `/data`-Ordner. Sie prüft standardmäßig um **06:55**
und **17:55** jeweils 30 Minuten lang alle fünf Minuten.

## Konfiguration

- `school_user`, `school_pass`: Zugang zur Vertretungsplan-Seite.
- `waha_url`: Adresse des weiterhin auf Unraid laufenden WAHA-Dienstes, zum Beispiel
  `http://192.168.0.83:9999`.
- WhatsApp ist beim ersten Start bewusst deaktiviert (`wa_provider: none`). Erst nach
  erfolgreichem Status-Test auf `waha` umstellen und dann `waha_production_enabled`
  aktivieren.

Die bestehende REST-Sensor-Konfiguration bleibt erhalten. Nach der Migration muss
deren URL von Unraid auf `http://homeassistant:8199/status` geändert werden.
