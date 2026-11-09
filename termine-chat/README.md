# SDUI Termine-Chat 1.1.3

Home-Assistant-App (lokales Add-on), die nur relevante SDUI-Termine per WhatsApp sendet.
Sie liest `sensor.sdui_termine`, merkt sich verarbeitete Termin-IDs in `/data/state.json`
und sendet jeden neuen relevanten Termin als einzelne WAHA-Nachricht.

## Testmodus

- **Dry Run** aus: Produktivversand an den Termine-Chat.
- **Dry Run** an, **Testversand an Fabian Herz** aus: nur Protokoll.
- Beide Schalter an: echter Testversand ausschließlich an Fabian Herz.

Der Testversand-Schalter ist außerhalb des Dry Runs technisch wirkungslos.

## Termine erneut testen

**Termine einmalig erneut senden** einschalten und die App neu starten. Die
Versandhistorie wird genau einmal zurückgesetzt. Zum erneuten Auslösen den Schalter
zuerst ausschalten, die App neu starten und danach wieder einschalten.

Die App aktualisiert bei jedem Durchlauf `sensor.termine_chat_status`. Der Sensor
zeigt `verbunden` oder `Fehler` und liefert Details zum Testmodus und zur letzten
Aktualisierung als Attribute.

## Versandhistorie

Die Historie wird in Versandreihenfolge gespeichert und nach jedem Termin gesichert.
IDs aktuell vorhandener Termine werden nie verworfen; erst ab `MAX_SENT_KEYS`
(Standard 5000) entfallen die ältesten, nicht mehr im Sensor vorhandenen Einträge.
Liefert der Sensor keine Termine, bleibt die Historie unverändert.

## Installation in Home Assistant

Der Ordnerinhalt entspricht dem lokalen App-Ordner `/addons/local/termine_chat`.
Nach einer Änderung dort die App-Liste neu laden; bei geänderter `version` bietet
Home Assistant das Update an.

## Tests

```bash
python -m unittest discover -s termine-chat/tests
```
