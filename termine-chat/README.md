# SDUI Termine-Chat 1.2.0

Home-Assistant-App (lokales Add-on), die nur relevante SDUI-Termine per WhatsApp sendet.
Sie liest `sensor.sdui_termine`, merkt sich verarbeitete Termin-IDs in `/data/state.json`
und sendet jeden neuen relevanten Termin als einzelne WAHA-Nachricht.

## Testmodus

- **Dry Run** aus: Produktivversand an den Termine-Chat.
- **Dry Run** an, **Testversand an Testgruppe** aus: nur Protokoll.
- Beide Schalter an: echter Testversand ausschließlich an den Test-Empfänger.

Test-Empfänger ist die **Test-Chat-ID** (z. B. eine WhatsApp-Testgruppe `…@g.us`);
ist sie leer, gilt die Fabian-Herz-Chat-ID. Alles, was an den Test-Empfänger geht,
beginnt mit „🧪 TEST“. Der Testversand-Schalter ist außerhalb des Dry Runs wirkungslos.

## Testnachricht auf Knopfdruck

Die App prüft alle 15 Sekunden den HA-Helfer aus **Test-Button** (Standard
`input_button.termine_chat_testnachricht`). Jeder Druck sendet genau eine
Testnachricht an den Test-Empfänger – auch im Produktivbetrieb, aber nie an den
Termine-Chat. Inhalt ist der nächste anstehende relevante Termin im echten Format,
sonst ein Beispieltermin. Die Versandhistorie bleibt unverändert; der erste nach
einem Start gesehene Button-Zustand löst nichts aus.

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
