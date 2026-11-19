# WAHA – Home-Assistant-App

Diese App führt WAHA auf dem ARM64-Home-Assistant-Server aus und speichert die
WhatsApp-Session dauerhaft unter `/data/sessions`.

## Sichere Migration

1. Die bisherige WAHA-API-Key und Dashboard-Zugangsdaten in der App-Konfiguration
   übernehmen.
2. WAHA auf HA mit noch laufendem Unraid-WAHA starten und den QR-Code im neuen
   Dashboard scannen.
3. Das Dashboard ist über `http://HA-IP:9998/dashboard/` erreichbar. Die Brücke
   vermeidet den Browser-Basic-Dialog; API-Anfragen bleiben per API-Key gesichert.
4. Erst nach erfolgreichem Test die URLs in Vertretungsplan und Termine-Chat auf
   `http://192.168.0.127:9999` umstellen.
5. Danach Unraid-WAHA stoppen.

Die Daten bleiben bei App-Neustarts erhalten, weil `WAHA_LOCAL_STORE_BASE_DIR`
auf den persistenten Add-on-Datenordner zeigt.
