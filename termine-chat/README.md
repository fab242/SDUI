# Termine Chat

Eigenständiger Container für neue SDUI-Termine. Er liest `sensor.sdui_termine`
über die Home-Assistant-API, merkt sich bereits verarbeitete Termin-IDs in
`data/state.json` und sendet jeden neuen Termin als einzelne WAHA-Nachricht.

## Installation

1. Ordner nach `/mnt/user/appdata/termine-chat` kopieren.
2. `.env.example` nach `.env` kopieren und den Home-Assistant-Langzeit-Token eintragen.
3. Zunächst `DRY_RUN=true` lassen und `docker compose up -d --build` ausführen.
4. Logs prüfen. Für einen bewussten Ersttest `SEND_EXISTING_ON_FIRST_RUN=true` und
   `DRY_RUN=false` setzen, Container einmal starten und danach beide Werte wieder
   zurücksetzen.

Der Container verwendet ausschließlich `WAHA_TERMINE_CHAT_ID`; einen
Produktions- oder Vertretungsplan-Chat kennt er nicht.
