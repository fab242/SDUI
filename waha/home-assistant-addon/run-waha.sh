#!/bin/sh
set -eu

OPTIONS_FILE=/data/options.json
if [ ! -f "$OPTIONS_FILE" ]; then
  echo "WAHA-Konfiguration fehlt: /data/options.json" >&2
  exit 1
fi

# Options-Datei sicher nach Umgebungsvariablen übertragen. Base64 vermeidet
# Probleme mit Sonderzeichen in API-Keys und Passwörtern.
node - "$OPTIONS_FILE" <<'NODE' >/tmp/waha-options.env
const fs = require('fs');
const data = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const values = {
  WAHA_API_KEY: data.api_key || '',
  // WAHA 2026 akzeptiert je nach Build einen der beiden Namen. Beide erhalten
  // denselben Schlüssel, damit Dashboard und bestehende X-Api-Key-Clients
  // kompatibel bleiben.
  WHATSAPP_API_KEY: data.api_key || '',
  WAHA_DASHBOARD_ENABLED: String(data.dashboard_enabled ?? true),
  WAHA_DASHBOARD_USERNAME: data.dashboard_username || 'admin',
  WAHA_DASHBOARD_PASSWORD: data.dashboard_password || '',
  WHATSAPP_DEFAULT_ENGINE: data.default_engine || 'WEBJS',
  WAHA_LOG_LEVEL: data.log_level || 'info',
  WAHA_LOCAL_STORE_BASE_DIR: '/data/sessions',
  TZ: 'Europe/Berlin',
};
for (const [key, value] of Object.entries(values)) {
  // Das Trennzeichen darf nicht im Base64-Alphabet vorkommen. "=" wäre
  // ungeeignet, da viele Base64-Werte damit enden.
  process.stdout.write(`${key}|${Buffer.from(String(value)).toString('base64')}\n`);
}
NODE

while IFS='|' read -r key encoded; do
  value=$(printf '%s' "$encoded" | base64 -d)
  export "$key=$value"
done </tmp/waha-options.env

if [ -z "${WAHA_API_KEY:-}" ] || [ -z "${WAHA_DASHBOARD_PASSWORD:-}" ]; then
  echo "WAHA_API_KEY oder Dashboard-Passwort fehlt in der App-Konfiguration." >&2
  exit 1
fi

mkdir -p /data/sessions
# Die Brücke beseitigt eine Browser-Eigenheit bei HTTP-Basic-Login. Sie stellt
# ausschließlich die Dashboard-Dateien bereit; API-Anfragen brauchen weiter den
# WAHA-API-Key und werden nicht mit Dashboard-Zugangsdaten versehen.
node /dashboard-proxy.js &
# WAHA meldet seinen Session-Zustand ohne Schlüssel/Chatdaten an Home Assistant.
# So kann das Dashboard einen echten Ausfall anzeigen, auch wenn gerade keine
# Nachricht verschickt wird.
node - <<'NODE' &
const token = process.env.SUPERVISOR_TOKEN || '';
const apiKey = process.env.WAHA_API_KEY || '';
async function publish() {
  if (!token) return;
  let state = 'fehler', error = '';
  try {
    const response = await fetch('http://127.0.0.1:3000/api/sessions/default', {headers: {'X-Api-Key': apiKey}});
    if (!response.ok) throw new Error(`WAHA HTTP ${response.status}`);
    const session = await response.json();
    if (session.status !== 'WORKING') throw new Error(`WAHA-Session: ${session.status || 'UNBEKANNT'}`);
    state = 'verbunden';
  } catch (err) { error = String(err.message || err); }
  try {
    await fetch('http://supervisor/core/api/states/sensor.waha_status', {
      method: 'POST', headers: {'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json'},
      body: JSON.stringify({state, attributes: {friendly_name: 'WAHA Status', icon: state === 'verbunden' ? 'mdi:check-network-outline' : 'mdi:network-off-outline', letzte_pruefung: new Date().toISOString(), fehler: error}}),
    });
  } catch (_) {}
}
setTimeout(publish, 15000); setInterval(publish, 300000);
NODE
echo "WAHA startet: Daten dauerhaft in /data/sessions, Dashboard auf Port 9998."
exec /usr/bin/tini -- /entrypoint.sh
