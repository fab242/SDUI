# SDUI Home Assistant Bridge

Lokales Home-Assistant-OS-Add-on für die bestehende SDUI-Bridge.

## Installation

1. Den Ordner `sdui-ha` nach `/addons/sdui-ha` auf dem Home-Assistant-Server kopieren.
2. In Home Assistant: **Einstellungen → Add-ons → Add-on-Shop → Neu laden**.
3. **SDUI Home Assistant Bridge** installieren.
4. Unter **Konfiguration** die Zugangsdaten und die Stundenplan-ID eintragen.
5. Starten und das Protokoll prüfen.

Die Passwortfelder sind in der Oberfläche maskiert. SDUI-Token werden ausschließlich
im persistenten Add-on-Datenordner `/data` gespeichert.

## Installierter Stand 1.0.13 – Quellenabgleich

Maßgeblich ist der bestätigte, in HA installierte Stand 1.0.13. Das Repository
bildet dessen verifizierte Quellen und den beobachteten Startbefehl ab;
dieser Abgleich ist kein neues Update.

Der Container wurde mit `Entrypoint=null`, `Cmd=["python","/app/bootstrap.py"]`
und `WorkingDir="/app"` ausgelesen. Das Dockerfile kopiert den unveränderten
Bootstrap und setzt den direkten Startbefehl; ein geerbter Entrypoint wird
mit `ENTRYPOINT []` aufgehoben. Das zusätzliche Services-Skript entfällt.
Der Bootstrap startet anschließend `python -m app.main`.
Das ist eine Abbildung des belegten Startbefehls, keine Rekonstruktion des
historischen Dockerfiles oder des vollständigen Images.

### Bewusst erhaltenes Verhalten

- `GET /chat/<account>/<id>` lädt den Chat und versucht danach, ihn bei SDUI als
  gelesen zu markieren. Die Route ist somit nicht rein lesend und hat weiterhin
  keine eigene Authentifizierung. Auch wiederholtes Laden kann Schreibaufrufe
  auslösen. Diese Übernahme ergänzt weder neue Authentifizierung noch neue UI.
- Die vier vorhandenen POST-/PUT-Kandidaten für den Lesestatus werden unverändert
  übernommen. Die Offline-Tests belegen deren Reihenfolge und Fehlerbehandlung,
  nicht die Gültigkeit der externen SDUI-Endpunkte oder deren Seiteneffektfreiheit.
- InfoPoint publiziert zusätzlich den Sensor `<entity_prefix>_infopoint_status`.
- `log_level` steuert das Logging; zusätzliche Zyklusmeldungen bleiben erhalten.
- Die bereits im Git-Schema vorhandenen vier `classbook_*`-Optionen werden wie
  im verifizierten Live-Bootstrap **nicht** als Umgebungsvariablen übergeben.
  Ihre UI-Werte werden daher durch diesen Bootstrap nicht wirksam. Das ist eine
  dokumentierte Kompatibilitätsgrenze, keine neu aktivierte Konfigurationsfunktion.

### Herkunft und Grenzen

Vergleichsbasis: `e04ff45cd6f97e072e1a006726558c8b76cb6aca`.
Das laufende Image meldete Version 1.0.13, aber keinen Quellcommit.
Der lokale HA-Quellordner meldete 1.0.8 und wich vom Container ab.
Die historische Build-Herkunft von 1.0.13 bleibt unbekannt; die neue Übernahme
wird durch ihren eigenen Git-Commit nachvollziehbar. Basisimages sind weiterhin
Tag-basiert und transitive Python-Abhängigkeiten nicht vollständig gesperrt;
ein reproduzierbarer oder signierter Release wird hier nicht behauptet.

Verifizierte SHA-256 der übernommenen Container-Exporte:

| Datei | SHA-256 |
| --- | --- |
| `bootstrap.py` | `89370248e86a69cf9bed2b86a044101675ade87a50a65c181483001ff11d36e7` |
| `app/core/sdui_client.py` | `2be0fbe2034bc2192ea8942565e2bd013dc4f8c092e0d101df07520739b3ef81` |
| `app/core/web_server.py` | `9ce3ded3feb10db349e00cfbcedfa919781fb8e9b484d9c51292bf56951edb03` |
| `app/main.py` | `f6fed7a1c6a0ebfe5ee0de8d082b202f73f1bb4f68d89ecf92ff33d933015f78` |
| `app/modules/grades.py` | `e162efe06799603f851d28645568c8f431b017711eef78393c2dba3b8384dbbc` |

Die übrigen 14 Python-Quelldateien entsprechen funktional dem geprüften Git-Stand:
12 bytegleich, Klassenbuch und Kalender nur mit zusätzlichem abschließendem
Zeilenumbruch im Container. Diese zwei Formatabweichungen werden nicht übernommen.

### Bereits dokumentierte Offline-Prüfung (PR #10)

Aus der Repository-Wurzel, in einer isolierten Python-Umgebung mit `requests==2.32.3`:

```bash
python -m unittest discover -s sdui-ha/tests -v
```

Im Stand von PR #10 bestanden 21 Tests lokal mit Python 3.9 und Requests 2.32.3. HTTP-Transport und
Verbindungsaufbau sind während der Tests gesperrt. Alle Daten sind synthetisch.
Die Tests starten keinen HTTP-Server und führen weder Bootstrap-Exec noch echte
HA-/SDUI-/InfoPoint-Anfragen aus. Der vorhandene Verpackungstest wurde auf den
direkten Docker-Start angepasst. Für diese Korrektur wurden keine Tests erneut
ausgeführt und kein Image gebaut. Zusätzliche Build-, Release- oder
Installationsaufgaben gehören nicht zum Quellenabgleich.
